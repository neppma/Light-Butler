"""Helfer und Mixxx-App am Mac bekommen alle Programmteile (29.11.2026, Fehlerbericht von Markus: kein Ton vom Mac am Pi, der
Helfer stuerzte beim Start mit "No module named 'ffmpeg_hint'" ab: die Installer kopierten eine feste Dateiliste, die neue Datei
fehlte darin; die Tests liefen im Projektordner und sahen es nicht). Dieser Test prueft fuer jede kopierte Datei, dass jedes
Modul aus dem Projekt, das sie importiert (auch innerhalb von Funktionen), in der Liste steht."""
import ast
import glob
import os
import re

from _common import ROOT, check, finish

MB = os.path.join(ROOT, "mac", "mixxx_bridge")
HP = os.path.join(ROOT, "mac", "helper")
local = {os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(MB, "*.py")) + glob.glob(os.path.join(HP, "*.py"))}


def copied(script, here):
    """Dateien, die ein Installer nach $BASE kopiert (cp-Zeilen mit "$BASE/" am Ende), als Pfade im Projekt."""
    src = open(script, encoding="utf-8").read()
    out = set()
    for m in re.finditer(r'^cp (.+?)"\$BASE/"', src, re.M | re.S):
        for tok in re.findall(r'"([^"]+)"(/\*\.py)?', m.group(1)):
            path = tok[0].replace("$HERE", here).replace("$SRC", MB) + tok[1]
            out |= set(glob.glob(path)) if "*" in path else {os.path.normpath(path)}
    return out


def imports(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            names.add(n.module.split(".")[0])
    return names & local


for name, script, here in (("Helfer", os.path.join(HP, "install_helper.sh"), HP),
                           ("Mixxx-App", os.path.join(MB, "install_launcher.sh"), MB)):
    files = {f for f in copied(script, here) if f.endswith(".py")}
    have = {os.path.splitext(os.path.basename(f))[0] for f in files}
    missing = {}
    for f in files:
        if os.path.isfile(f):
            for m in imports(f) - have:
                missing.setdefault(m, os.path.basename(f))
    check(not missing, f"{name}: jedes importierte Modul kommt mit ({missing})")
    check("ffmpeg_hint" in have, f"{name}: ffmpeg_hint.py dabei (Fehlerbericht)")

finish("test_installer_dateien")
