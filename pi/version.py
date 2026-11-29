"""Stand des Programms (29.11.2026, Wunsch von Markus: beim Freund unter Windows war nicht zu erkennen, ob er die neueste
Fassung hat). VERSION schreiben deploy.sh (Einspielen auf den Pi) und veroeffentlichen.py (GitHub, damit auch Installer und
Pakete): {"datum": "JJJJ-MM-TT HH:MM", "commit": "kurze Kennung"}. Ohne Datei (Entwicklung): aus git, sonst das Datum der
juengsten Programmdatei. Nur Anzeige."""
import json
import os
import subprocess
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = "VERSION"                 # ohne Endung: Pakete lassen *.json (Zustandsdateien) weg


def _from_file(base):
    try:
        with open(os.path.join(base, FILE), encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict) and d.get("datum"):
            return {"datum": str(d["datum"])[:16], "commit": str(d.get("commit") or "")[:20], "src": "datei"}
    except (OSError, ValueError):
        pass
    return None


def _from_git(base):
    try:
        r = subprocess.run(["git", "log", "-1", "--format=%cd|%h", "--date=format:%Y-%m-%d %H:%M"], cwd=base,
                           capture_output=True, text=True, timeout=3)
        if r.returncode == 0 and "|" in r.stdout:
            d, h = r.stdout.strip().split("|", 1)
            dirty = subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=base, capture_output=True, text=True, timeout=3)
            return {"datum": d, "commit": h + ("+" if dirty.stdout.strip() else ""), "src": "git"}
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def _from_mtime(base):
    t = 0.0
    for d in (base, os.path.join(base, "showman")):
        try:
            for n in os.listdir(d):
                if n.endswith(".py"):
                    t = max(t, os.path.getmtime(os.path.join(d, n)))
        except OSError:
            pass
    return {"datum": time.strftime("%Y-%m-%d %H:%M", time.localtime(t)) if t else "", "commit": "", "src": "dateien"}


def info(base=HERE):
    """{datum, commit, src, text}: text zum Anzeigen, etwa "29.11.2026 18:05 · a5db17e"."""
    v = _from_file(base) or _from_git(base) or _from_mtime(base)
    d = v["datum"]
    try:
        shown = time.strftime("%d.%m.%Y %H:%M", time.strptime(d, "%Y-%m-%d %H:%M"))
    except ValueError:
        shown = d
    v["text"] = shown + (" · " + v["commit"] if v["commit"] else "") + (" (Dateidatum)" if v["src"] == "dateien" and d else "")
    return v


def write(path, datum, commit):
    """VERSION schreiben (deploy.sh, veroeffentlichen.py)."""
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"datum": datum, "commit": commit}, f)
        f.write("\n")


if __name__ == "__main__":                                  # deploy.sh: python3 pi/version.py schreiben (aus git, im Projekt)
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "schreiben":
        g = _from_git(HERE)
        if g:
            write(os.path.join(HERE, FILE), g["datum"], g["commit"])
    print(info()["text"])
