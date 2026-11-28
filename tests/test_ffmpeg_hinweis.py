"""ffmpeg fehlt: Anleitung zum Nachinstallieren je System (28.11.2026, Wunsch von Markus: am Surface eines Freundes fehlte
ffmpeg, die Pruefung auf beschaedigte Dateien ging nicht, und PowerShell ueber die Suche oeffnete eine Webseite). Kurze
Meldung am Musik-Rechner (ffmpeg_hint), ausfuehrlich im Panel (SM.ffmpegHelp) anhand von "os" im Status."""
import glob
import os
import sys
import tempfile

from _common import PI, ROOT, check, finish

tmp = os.path.realpath(tempfile.mkdtemp())
os.environ["S2L_DATA"] = os.path.join(tmp, "daten")
MB = os.path.join(ROOT, "mac", "mixxx_bridge")
sys.path.insert(0, MB)
import auto_tag as at  # noqa: E402
import damaged as dm  # noqa: E402
import ffmpeg_hint as fh  # noqa: E402

w, m, lx = fh.missing("win32"), fh.missing("darwin"), fh.missing("linux")
check("winget install --id Gyan.FFmpeg -e" in w and "Startsymbol" in w and "anmelden" in w, "Windows: Terminal ueber das Startsymbol, winget, neu anmelden")
check("brew install ffmpeg" in m and "brew.sh" in m, "Mac: brew install ffmpeg (Homebrew)")
check("sudo apt install ffmpeg" in lx, "Linux/Pi: apt")
check(fh.command("win32") == fh.WIN_CMD and fh.command("darwin") == fh.MAC_CMD, "Befehl je System")

# keine festen Mac-Befehle mehr in den Meldungen des Musik-Rechners
for f in glob.glob(os.path.join(MB, "*.py")):
    if os.path.basename(f) == "ffmpeg_hint.py":
        continue
    src = open(f, encoding="utf-8").read()
    check('"ffmpeg fehlt' not in src, "keine eigene ffmpeg-Meldung: " + os.path.basename(f))

# Status meldet ffmpeg und das System
D = dm.Damaged(lambda: [], lambda p: p, ffmpeg=lambda: "", base=os.path.join(tmp, "defekt"), gap_s=0)
g = D.get()
check(g["ffmpeg"] is False and g["os"] == sys.platform, "Beschaedigte Dateien: Status mit ffmpeg und System")
D.state["/m/x.mp3"] = {"ok": False}
check(D.repair_file("/m/x.mp3") == fh.missing(), "Reparieren ohne ffmpeg: Anleitung")
T = at.AutoTagger(lambda: [], base=os.path.join(tmp, "tag"))
T.ffmpeg = ""
s = T.status()
check(s["ffmpeg"] is False and s["os"] == sys.platform and s["shazam"] is False, "Auto-Tagger: Status mit ffmpeg und System")

# Panel: Anleitung je System
core = open(os.path.join(PI, "static", "sm", "core.js"), encoding="utf-8").read()
check("SM.ffmpegHelp = " in core and "SM.ffmpegBox = " in core, "core.js: Anleitung und Kasten")
check("winget install --id Gyan.FFmpeg -e" in core and "rechten Maustaste" in core and "Webseite" in core, "Windows: Schritte wie im Chat")
check("brew install ffmpeg" in core and "sudo apt install ffmpeg" in core and "ffmpeg -version" in core, "Mac, Linux, Pruefen")
for page, el in (("defekt.js", "$('st'), D.os"), ("autotag.js", "$('astat'), s.os")):
    js = open(os.path.join(PI, "static", "sm", page), encoding="utf-8").read()
    check("SM.ffmpegBox(" + el in js, page + ": zeigt die Anleitung, wenn ffmpeg fehlt")
    check("brew install ffmpeg" not in js, page + ": kein fester Mac-Befehl mehr")

finish("test_ffmpeg_hinweis")
