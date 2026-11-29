"""Spiegeln unter Windows (29.11.2026, Wunsch von Markus fuer das Surface eines Freundes): kein rsync, sondern Vergleich in Python
(wie rsync -rt: Groesse, Zeit auf 2 s) und robocopy zum Kopieren; was am Ziel ersetzt oder geloescht wird, kommt vorher in den
Papierkorb des Ziels. Laufwerke aus den Laufwerksbuchstaben. Nachgestellt am Mac (Windows-Weg eingeschaltet, Kopieren in Python
statt robocopy); dieselbe Lage wie test_nas_spiegeln, dasselbe Ergebnis."""
import os
import shutil
import sys
import tempfile
import time
import types

from _common import ROOT, check, finish

tmp = os.path.realpath(tempfile.mkdtemp())
os.environ["S2L_DATA"] = os.path.join(tmp, "daten")
sys.path.insert(0, os.path.join(ROOT, "mac", "mixxx_bridge"))
import export_files as ef  # noqa: E402
import nas_mirror as nm  # noqa: E402


def put(base, rel, data, mtime=None):
    p = os.path.join(base, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "wb") as f:
        f.write(data)
    if mtime is not None:
        os.utime(p, (mtime, mtime))


# ---- Vergleich wie rsync -rt ----
a, b = os.path.join(tmp, "A"), os.path.join(tmp, "B")
t0 = time.time() - 1000
put(a, "neu.mp3", b"neu")
put(a, "gleich.mp3", b"gleich", t0)
put(b, "gleich.mp3", b"gleich", t0 + 1.5)                    # 1,5 s daneben: gilt als gleich (FAT32)
put(a, "zeit.mp3", b"zeit", t0)
put(b, "zeit.mp3", b"zeit", t0 - 100)                        # gleich gross, aelter: ersetzen
put(a, "gross.mp3", b"gross!!", t0)
put(b, "gross.mp3", b"gross", t0)                            # andere Groesse: ersetzen
put(b, "zuviel.mp3", b"weg")
put(b, "Alt/leer/x.mp3", b"x")                               # Ordner nur am Ziel
put(a, "._neu.mp3", b"mac")                                  # Mac-Begleitdatei: nie
put(b, ".DS_Store", b"ds")                                   # am Ziel ausgeschlossen: bleibt, zaehlt nicht
put(b, "@eaDir/thumb.jpg", b"t")
r = nm.tree_plan(a, b)
check((r["new"], r["replace"], r["delete"]) == (1, 2, 2), f"neu 1, ersetzen 2, loeschen 2 ({r['new']}, {r['replace']}, {r['delete']})")
check(sorted(r["_copy"]) == ["gross.mp3", "neu.mp3", "zeit.mp3"] and "gleich.mp3" not in r["_away"], "gleiche Datei (2 s) bleibt")
check(sorted(r["deleted"]) == ["Alt/leer/x.mp3", "zuviel.mp3"] and ".DS_Store" not in r["_away"], "Ausgeschlossenes am Ziel bleibt unberuehrt")
check(r["_rmdirs"] == ["Alt/leer", "Alt"], "Ordner nur am Ziel: tiefste zuerst")
check(r["bytes"] == len(b"neu") + len(b"zeit") + len(b"gross!!") and set(nm.public(r)) == {"new", "replace", "delete", "bytes", "deleted"},
      "Menge und Ergebnis wie parse() (ohne interne Listen)")
check(nm.tree_plan(a, os.path.join(tmp, "gibtsnicht"))["new"] == 4, "Ziel fehlt: alles neu (kein leerer Hilfsordner noetig)")
cmd = nm.robocopy_cmd("robocopy", "G:\\Musik\\Pop\\", "\\\\nas\\musik\\Pop")
check(cmd[:3] == ["robocopy", "G:\\Musik\\Pop", "\\\\nas\\musik\\Pop"] and "/E" in cmd and "/FFT" in cmd and "/MIR" not in cmd
      and "/PURGE" not in cmd and cmd[cmd.index("/XF") + 1:cmd.index("/XD")] == ["._*", ".DS_Store"]
      and cmd[cmd.index("/XD") + 1:] == ["#recycle", "@eaDir", "Spiegel-Papierkorb"], "robocopy: nur kopieren, nie selbst loeschen")
check(nm.robocopy_cmd("r", "G:\\", "H:\\")[1:3] == ["G:\\", "H:\\"], "Laufwerkswurzel bleibt G:\\")

# ---- Laufwerke unter Windows ----
nm.WIN = True
real_home = nm.home
try:
    os.environ["SystemDrive"] = "C:"
    check(nm.win_vol("G:\\Musik\\x") == "G:\\" and nm.win_vol("C:\\Users\\x") == "" and nm.win_vol("\\\\nas\\musik\\Pop") == "\\\\nas\\musik",
          "Laufwerk eines Pfads (Systemplatte nicht)")
    check(nm.inside("g:/musik/pop", "G:\\Musik") and nm.inside("G:\\Musik", "G:\\") and not nm.inside("G:\\Musik2", "G:\\Musik"),
          "ineinander: Trenner und Gross/klein egal")
    nm.home = lambda: "C:\\Users\\Freund"
    check(nm.allowed("G:\\Musik") and nm.allowed("\\\\nas\\musik") and nm.allowed("C:\\Users\\Freund\\Musik-Spiegel")
          and not nm.allowed("C:\\Windows") and not nm.allowed("C:\\Users\\Freund\\AppData\\Local") and not nm.allowed("C:\\Users\\Freund"),
          "erlaubt: Laufwerke, Freigaben, Benutzerordner (nicht AppData, nicht C:\\)")
    info = {"G:\\": ("usb", "MUSIKSTICK", "FAT32", ""), "H:\\": ("net", "musik", "NTFS", "\\\\Diskstation\\musik"),
            "E:\\": ("", "DVD", "", ""), "C:\\": ("usb", "OS", "NTFS", "")}
    dv = nm.win_drives("G:\\Musik", info=lambda r: info[r], isdir=lambda p: p in info, with_mac=True)
    check([d["path"] for d in dv] == ["G:\\", "H:\\", "C:\\Users\\Freund"], "Laufwerke: Stick (mit Musik zuerst), Netz, Dieser PC; ohne C: und DVD")
    check(dv[0]["music"] and dv[0]["name"] == "MUSIKSTICK (G:)" and dv[0]["fs_name"] == "FAT32" and dv[1]["kind"] == "net"
          and dv[1]["host"] == "Diskstation" and dv[2]["kind"] == "int" and dv[2]["name"] == "Dieser PC", "Name, Dateisystem, Netz mit Host")
    seen = []

    def run(args, **k):
        seen.append(args)
        return types.SimpleNamespace(stdout="  192.168.1.20        90-09-d0-0b-0a-c3     dynamisch\n", returncode=0)
    nm.socket_ip = None
    import socket
    real_ghbn = socket.gethostbyname
    socket.gethostbyname = lambda h: "192.168.1.20"
    try:
        check(nm.lookup_mac("diskstation", run) == "90:09:d0:0b:0a:c3" and seen[0][:2] == ["ping", "-n"] and seen[1][:2] == ["arp", "-a"],
              "MAC der NAS unter Windows (ping -n, arp -a)")
    finally:
        socket.gethostbyname = real_ghbn
    check("robocopy" in nm.tool_missing() and "brew" not in nm.tool_missing(), "Meldung ohne Mac-Anleitung")
finally:
    nm.home = real_home

# Export und Ordnerauswahl: Laufwerksbuchstaben statt /Volumes
ef.WIN = True
real_wd = nm.win_drives
try:
    gd = os.path.join(tmp, "G")
    os.makedirs(os.path.join(gd, "Party"))
    nm.win_drives = lambda music_root="", with_mac=True, **k: [{"path": gd, "name": "STICK (G:)", "kind": "usb", "host": "", "free": 1}] + (
        [{"path": os.path.expanduser("~"), "name": "Dieser PC", "kind": "int", "host": "", "free": 1}] if with_mac else [])
    d0 = ef.dirs("")
    check([x["kind"] for x in d0["drives"]] == ["usb", "home"], "Export: Laufwerke wie beim Spiegeln, Benutzerordner als home")
    d1 = ef.dirs(gd)
    check(d1["dirs"] == ["Party"] and d1["parent"] == "", "Laufwerk: Unterordner, hoeher geht es zur Liste")
    check(ef.dirs(os.path.join(gd, "Party"))["parent"] == gd, "im Ordner: eine Ebene hoeher")
    check(ef.check_dest(os.path.join(gd, "Party")) == os.path.join(gd, "Party"), "Export-Ziel auf dem Laufwerk erlaubt")
finally:
    nm.win_drives = real_wd
    ef.WIN = False

# ---- ganzer Lauf auf dem Windows-Weg (dieselbe Lage wie test_nas_spiegeln) ----
stick = os.path.join(tmp, "STICK")
root = os.path.join(stick, "musik")
nas = os.path.join(tmp, "NAS")
put(root, "U-MUSIK/a.mp3", b"neu-a")
put(root, "U-MUSIK/b.mp3", b"b")
put(stick, "musik-import/neu/x.mp3", b"x")
put(nas, "U-MUSIK/b.mp3", b"b")
put(nas, "U-MUSIK/alt.mp3", b"alt")
put(nas, "U-MUSIK/a.mp3", b"alt-a")
put(nas, "U-MUSIK/Leer/weg.mp3", b"w")                       # Ordner nur am Ziel: Datei in den Papierkorb, Ordner weg
put(nas, "OLDIES/o.mp3", b"o")
put(nas, "FLAC/f.flac", b"f")
os.makedirs(os.path.join(nas, "#recycle"))
os.utime(os.path.join(nas, "U-MUSIK/a.mp3"), (time.time() - 86400,) * 2)
os.utime(os.path.join(nas, "U-MUSIK/b.mp3"), (os.path.getmtime(os.path.join(root, "U-MUSIK/b.mp3")),) * 2)
before = {p: open(os.path.join(dp, p), "rb").read() for dp, _ds, fs in os.walk(stick) for p in fs}
copied = []


def copier(s, t):                                           # statt robocopy /E: Fehlendes kopieren, Zeiten mit
    for d, ds, fs in os.walk(s):
        ds[:] = [x for x in ds if not nm.excluded(x)]
        for f in fs:
            if nm.excluded(f):
                continue
            src = os.path.join(d, f)
            dst = os.path.join(t, os.path.relpath(src, s))
            if not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                copied.append(os.path.relpath(dst, nas))


m = nm.Mirror(lambda: root)
m.volumes_only = False
m.copier = copier
m.kind_of = lambda p: "net" if nm.inside(p, nas) else "usb"
m.set_dest(nas)
m.start("plan")
m.thread.join(30)
st = m.status()
by = {f["name"]: f for f in st["folders"]}
check(st["state"] == "planned" and set(by) == {"U-MUSIK", "musik-import"} and st["os"] == sys.platform, "Probelauf: Ordner und Wartebereich")
check((by["U-MUSIK"]["new"], by["U-MUSIK"]["replace"], by["U-MUSIK"]["delete"]) == (0, 1, 2)
      and sorted(by["U-MUSIK"]["deleted"]) == ["Leer/weg.mp3", "alt.mp3"], "Probelauf zaehlt wie mit rsync: " + str(by["U-MUSIK"]))
check(by["musik-import"]["new"] == 1 and not by["musik-import"]["exists"], "Wartebereich neu")
check(st["gone"] == ["OLDIES"] or st["gone"] == [], "aufgeloeste Ordner wie bisher")
check(open(os.path.join(nas, "U-MUSIK/a.mp3"), "rb").read() == b"alt-a" and os.path.exists(os.path.join(nas, "U-MUSIK/alt.mp3")),
      "Probelauf aendert nichts")
m.start("run", gone=[])
m.thread.join(30)
st = m.status()
check(st["state"] == "ok", "gespiegelt: " + str(st.get("error", "")))
check(open(os.path.join(nas, "U-MUSIK/a.mp3"), "rb").read() == b"neu-a" and not os.path.exists(os.path.join(nas, "U-MUSIK/alt.mp3"))
      and os.path.isfile(os.path.join(nas, "musik-import/neu/x.mp3")) and not os.path.exists(os.path.join(nas, "U-MUSIK/Leer")),
      "Ziel hat den Stand der Quelle, leerer Ordner weg")
day = time.strftime("%Y-%m-%d")
rec = os.path.join(nas, "#recycle", "Spiegel-" + day, "U-MUSIK")
check(open(os.path.join(rec, "a.mp3"), "rb").read() == b"alt-a" and os.path.isfile(os.path.join(rec, "alt.mp3"))
      and os.path.isfile(os.path.join(rec, "Leer", "weg.mp3")), "Ersetztes und Geloeschtes im Papierkorb, mit Ordnern")
check(sorted(copied) == sorted([os.path.join("U-MUSIK", "a.mp3"), os.path.join("musik-import", "neu", "x.mp3")]),
      "kopiert wird nur Neues und Ersetztes")
check(os.path.isfile(os.path.join(nas, "FLAC/f.flac")) and os.path.isfile(os.path.join(nas, "OLDIES/o.mp3")), "nur am Ziel und ohne Haken: bleibt")
check({p: open(os.path.join(dp, p), "rb").read() for dp, _ds, fs in os.walk(stick) for p in fs} == before, "an der Quelle aendert sich nichts")
m.start("plan")
m.thread.join(30)
check(sum(f["new"] + f["replace"] + f["delete"] for f in m.status()["folders"]) == 0, "zweiter Probelauf: nichts zu tun")

# robocopy-Fehler (ab 8) wird gemeldet, unter 8 ist geklappt
m2 = nm.Mirror(lambda: root)
put(root, "U-MUSIK/c.mp3", b"c")
for rc, ok in ((1, True), (3, True), (8, False), (16, False)):
    m2._rsync = lambda cmd, paths=(), rc=rc: (rc, "", "FEHLER 5 (0x00000005) Zugriff verweigert" if rc >= 8 else "")
    code, msg = m2._win_run("robocopy", os.path.join(root, "U-MUSIK"), os.path.join(tmp, "Z" + str(rc)), os.path.join(tmp, "P"), ())
    check((code == 0) == ok and (ok or "Zugriff verweigert" in msg), f"robocopy {rc}: {'geklappt' if ok else 'Fehler mit Grund'}")
nm.WIN = False

# Seite und Musik-Server
mj = open(os.path.join(ROOT, "pi", "static", "sm", "mirror.js"), encoding="utf-8").read()
ms = open(os.path.join(ROOT, "mac", "mixxx_bridge", "music_serve.py"), encoding="utf-8").read()
care = open(os.path.join(ROOT, "pi", "static", "sm", "care.js"), encoding="utf-8").read()
check("st.os === 'win32' ? 'Netzlaufwerk: trennt der Explorer'" in mj and "fehlt robocopy" in mj, "Seite: Texte fuer Windows")
check("MIRROR_WIN_MSG" not in ms and "st.os === 'win32' && mi" not in care, "Spiegeln unter Windows nicht mehr ausgeblendet")

finish("test_spiegeln_windows")
