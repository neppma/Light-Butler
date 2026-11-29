"""Datenpflege der Musik-Datenbank unter Windows (29.11.2026, Surface eines Freundes: "SongRec fehlt", Loeschen ging nicht).
Nachgestellt mit Windows-Pfaden und Windows-Verhalten, ohne echtes Windows:
- Eine geoeffnete Datei laesst sich unter Windows nicht verschieben (WinError 32): kurz warten, sonst klare Meldung; das
  Vorhoeren haelt die Datei nicht mehr offen; Papierkorb oben auf dem Laufwerk nicht beschreibbar: im obersten Ordner.
- Titelerkennung: SongRec gibt es nur unter Linux, sonst das Python-Paket shazamio (vom Nutzer erlaubt); fehlt beides, arbeitet
  der Tag-Assistent ohne Shazam weiter (Dateiname, Online-Suche) statt abzubrechen.
- Pfade mit "\\" in den Seiten (Doppelte, Tag-Editor, MP3-Schwestern, Ordner-Spalte), Papierkorb-Texte je System.
- ffmpeg auch ohne Neuanmeldung (winget-Orte), Kodierung der ffmpeg-Ausgabe, Cover verkleinern mit ffmpeg (Spiegeln: test_spiegeln_windows)."""
import json
import ntpath
import os
import subprocess
import sys
import tempfile
import types

from _common import PI, ROOT, check, finish

tmp = os.path.realpath(tempfile.mkdtemp())
os.environ["S2L_DATA"] = os.path.join(tmp, "daten")
MB = os.path.join(ROOT, "mac", "mixxx_bridge")
sys.path.insert(0, MB)
import auto_tag as at  # noqa: E402
import convert_mp3 as cm  # noqa: E402
import damaged as dm  # noqa: E402
import file_check as fc  # noqa: E402
import klang_fp as kf  # noqa: E402
import music_serve as ms  # noqa: E402
import pfad  # noqa: E402
import songrec_id as sr  # noqa: E402

SM = os.path.join(PI, "static", "sm")
src = {n: open(os.path.join(SM, n), encoding="utf-8").read() for n in ("core.js", "dupes.js", "music.js", "tagedit.js", "autotag.js",
                                                                       "defekt.js", "care.js", "merge.js", "import.js")}


# ---- 1. Geoeffnete Datei (WinError 32) ----
class Ren:
    def __init__(self, fails, exc=PermissionError):
        self.n, self.fails, self.exc, self.calls = 0, fails, exc, []

    def __call__(self, a, b):
        self.calls.append((a, b))
        self.n += 1
        if self.n <= self.fails:
            raise self.exc(32, "Der Prozess kann nicht auf die Datei zugreifen")


real_rename, slept = os.rename, []
try:
    os.rename = r = Ren(2)
    pfad.rename("G:\\M\\a.mp3", "G:\\P\\a.mp3", win=True, sleep=slept.append)
    check(r.n == 3 and len(slept) == 2, "Windows: Datei noch offen, nach kurzem Warten verschoben")
    os.rename = r = Ren(99)
    try:
        pfad.rename("G:\\M\\a.mp3", "G:\\P\\a.mp3", win=True, sleep=slept.append)
        check(False, "bleibt offen: Fehler")
    except pfad.FileBusy as e:
        check(r.n == pfad.BUSY_TRIES and "noch geöffnet" in str(e) and "Vorhören" in str(e), "bleibt offen: klare Meldung (Vorhören)")
    os.rename = r = Ren(99, FileNotFoundError)
    try:
        pfad.rename("G:\\M\\a.mp3", "G:\\P\\a.mp3", win=True, sleep=slept.append)
        check(False, "fehlt: Fehler")
    except FileNotFoundError:
        check(r.n == 1, "Datei fehlt: sofort Fehler, kein Warten")
    os.rename = r = Ren(1)
    try:
        pfad.rename("/a", "/b", win=False)
        check(False, "Mac: Fehler wie bisher")
    except PermissionError:
        check(r.n == 1, "Mac: os.rename wie bisher, kein Warten")
    os.rename = r = Ren(0)
    pfad.rename("G:\\" + "x" * 250 + ".mp3", "G:\\P\\a.mp3", win=True)
    check(r.calls[0][0].startswith("\\\\?\\G:\\"), "Windows: lange Pfade mit Vorsatz")
finally:
    os.rename = real_rename
check(pfad.io("//?/G:/" + "a" * 250, win=True).startswith("\\\\?\\G:\\"), "Vorsatz mit / bleibt ein Laufwerk (kein Netzlaufwerk)")
check("pfad.rename(v, dst)" in open(os.path.join(MB, "file_check.py"), encoding="utf-8").read(), "Umbenennen (Import, Ordner) wartet auch")
check("pfad.rename(src, dst)" in open(os.path.join(MB, "cd_assist.py"), encoding="utf-8").read(), "Ordner umbenennen wartet auch")
serve = open(os.path.join(MB, "music_serve.py"), encoding="utf-8").read()
i = serve.index("pos, left = a, b - a + 1")
check("with open(f, \"rb\") as fh:" in serve[i:i + 400] and "self.wfile.write(chunk)" in serve[i:i + 600]
      and serve[i:i + 600].index("with open") < serve[i:i + 600].index("self.wfile.write"),
      "Vorhoeren: Datei je Stueck geoeffnet und geschlossen (haelt sie nicht fest)")

# Papierkorb: Laufwerk oben nicht beschreibbar -> oberster Ordner
real_os = ms.os
try:
    ms.os = types.SimpleNamespace(path=ntpath, sep="\\", makedirs=os.makedirs, rename=os.rename)
    check(ms.win_trash_dir("G:\\Musik\\A\\x.mp3") == "G:\\Light-Butler Papierkorb", "Papierkorb oben auf dem Laufwerk")
    check(ms.win_trash_fallback("G:\\Musik\\A\\x.mp3") == "G:\\Musik\\Light-Butler Papierkorb", "Ausweich: im obersten Ordner")
    check(ms.win_trash_fallback("\\\\nas\\musik\\Pop\\x.mp3") == "\\\\nas\\musik\\Pop\\Light-Butler Papierkorb", "Ausweich auf der Netzfreigabe")
    check(ms.win_trash_dir("\\\\?\\G:\\Musik\\" + "y" * 250) == "G:\\Light-Butler Papierkorb", "lange Pfade: richtiges Laufwerk")
finally:
    ms.os = real_os
d = os.path.join(tmp, "musik", "Pop")
os.makedirs(d)
f = os.path.join(d, "Lied.mp3")
open(f, "wb").write(b"x")
ro = os.path.join(tmp, "nur_lesen")
os.makedirs(ro)
os.chmod(ro, 0o555)
real_w, real_fb = ms.win_trash_dir, ms.win_trash_fallback
try:
    ms.win_trash_dir = lambda p: os.path.join(ro, ms.OWN_TRASH)
    ms.win_trash_fallback = lambda p: os.path.join(tmp, "musik", ms.OWN_TRASH)
    dest = ms.to_trash(f, platform="win32")
    check(not os.path.exists(f) and os.path.isfile(dest) and dest.startswith(os.path.join(tmp, "musik", ms.OWN_TRASH)),
          "Windows: oben nicht beschreibbar, Datei im Ausweich-Papierkorb")
finally:
    ms.win_trash_dir, ms.win_trash_fallback = real_w, real_fb
    os.chmod(ro, 0o755)
fl = open(os.path.join(MB, "folder_lib.py"), encoding="utf-8").read()
check('x != "Light-Butler Papierkorb"' in fl and "light-butler papierkorb" in fc.SKIP_DIRS, "Ordner-Liste und Pruefung lassen den Papierkorb aus")

# ---- 2. Titelerkennung ----
real_win, real_found = sr.WIN, sr.songrec_found
try:
    sr.WIN, sr.songrec_found = True, (lambda c: False)
    k, s_, m = sr.recognize_wav("songrec", "x.wav", runner=lambda *a, **k: None)
    check(k == "missing" and "shazamio" in m, "Windows ohne SongRec und ohne Paket: fehlt, mit Hinweis auf shazamio")
    seen = []

    def run(args, **kw):
        seen.append(args)
        return types.SimpleNamespace(returncode=0, stdout="", stderr="No match")
    sr.songrec_found = lambda c: True
    sr.recognize_wav("C:\\Programme\\songrec.exe", "x.wav", runner=run)
    check(seen and seen[0][0] == "C:\\Programme\\songrec.exe", "Windows: kein nice, Backslashes im Befehl bleiben")
    sr.WIN = False
    seen.clear()
    sr.recognize_wav("/snap/bin/songrec", "x.wav", runner=run)
    check(seen[0][:3] == ["nice", "-n", "15"], "Pi: SongRec wie bisher mit nice")
finally:
    sr.WIN, sr.songrec_found = real_win, real_found


class FakeShazam:
    answer, exc = None, None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def recognize(self, path):
        if FakeShazam.exc:
            raise FakeShazam.exc
        return FakeShazam.answer


old_mod = sys.modules.get("shazamio")
sys.modules["shazamio"] = types.SimpleNamespace(Shazam=FakeShazam)
try:
    FakeShazam.answer = {"matches": [{"offset": 61.5}], "track": {"title": "Titanium", "subtitle": "David Guetta",
                                                                 "genres": {"primary": "Dance"}}}
    k, s_, m = sr.recognize_shazamio("x.wav")
    check(k == "ok" and s_["title"] == "Titanium" and s_["artist"] == "David Guetta" and s_["genre"] == "Dance" and s_["offset"] == 61.5,
          "shazamio: Titel, Interpret, Genre, Stelle wie bei SongRec")
    FakeShazam.answer = {"matches": []}
    check(sr.recognize_shazamio("x.wav")[0] == "nomatch", "shazamio: kein Treffer")
    FakeShazam.exc = OSError("keine Verbindung")
    check(sr.recognize_shazamio("x.wav")[0] == "offline", "shazamio: ohne Internet = offline")
    FakeShazam.exc = RuntimeError("kaputt")
    check(sr.recognize_shazamio("x.wav")[0] == "error", "shazamio: sonstiger Fehler")
    FakeShazam.exc = None
    FakeShazam.answer = {"matches": [], "track": {"title": "X", "subtitle": "Y"}}
    check(sr.recognize_wav("/gibt/es/nicht", "x.wav", use_shazamio=True)[0] == "ok", "ohne SongRec: Weg ueber shazamio")
finally:
    if old_mod is None:
        sys.modules.pop("shazamio", None)
    else:
        sys.modules["shazamio"] = old_mod
for name, txt in (("install_windows.ps1", "pip install -q shazamio"), ("install_lightbutler_mac.sh", "pip install -q shazamio")):
    check(txt in open(os.path.join(PI, name), encoding="utf-8").read(), "Installation mit shazamio: " + name)
check('"shazamio"' in open(os.path.join(ROOT, "windows", "build_exe.py"), encoding="utf-8").read()
      and "pip install shazamio" in open(os.path.join(ROOT, ".github", "workflows", "windows-setup.yml"), encoding="utf-8").read(),
      "Light-Butler.exe mit shazamio")

# Tag-Assistent: Shazam fehlt -> ohne weiter
tg = at.AutoTagger(lambda: [], pi_url="http://pi:8080", base=tmp, ffmpeg="ffmpeg")
tg.shazam_t = -1e9
real_sz, real_ex = at.shazam, at.excerpt_wav
try:
    at.shazam = lambda url, wav: {"kind": "missing", "msg": "SongRec fehlt"}
    at.excerpt_wav = lambda *a: b"RIFF"
    check(tg.recognize({"file": "x.mp3", "dur": 200}) is None, "Shazam fehlt: kein Abbruch, ohne Shazam weiter")
    st = tg.status()
    check(st["shazam"] is False and "SongRec" in st["shazam_msg"], "Status: ohne Shazam, mit Grund")
    at.shazam = lambda url, wav: (_ for _ in ()).throw(AssertionError("darf nicht fragen"))
    check(tg.recognize({"file": "x.mp3", "dur": 200}) is None, "danach eine Weile nicht mehr fragen")
    sug = []
    prop = at.research({"path": "G:\\M\\Avicii - Levels.mp3", "file": "G:\\M\\Avicii - Levels.mp3", "title": "Levels", "artist": "Levels",
                        "dur": 200, "now": {"title": "Levels", "artist": "Levels"}},
                       lookup=lambda a, t, d: sug.append((a, t)) or {"suggest": [{"title": t, "artist": a}]},
                       recognize=tg.recognize, fetch=lambda *a, **k: "", suspect=True)
    check(("Avicii", "Levels") in sug and prop["source"] == "datei", "Titel = Interpret ohne Shazam: Dateiname wird genutzt")
finally:
    at.shazam, at.excerpt_wav = real_sz, real_ex
tg2 = at.AutoTagger(lambda: [{"path": "p1", "file": __file__, "title": "a", "artist": "a", "dur": 1}], base=tmp)
tg2.ti_queue = ["p1"]
tg2.stop_ev.set()                                   # Pause sofort vorbei
real_rt = at.te.read_tags
try:
    at.te.read_tags = lambda f: (_ for _ in ()).throw(ConnectionError("Pi weg"))
    check(tg2._ti_step() is True and tg2.ti_queue == ["p1"] and "Pi weg" in tg2.error,
          "Titel = Interpret: Verbindung weg beendet den Faden nicht, Lied bleibt in der Warteschlange")
finally:
    at.te.read_tags = real_rt
check(at.cover_only("G:\\Musik\\SAMPLES\\x.mp3") and at.cover_only("/m/SAMPLES/x.mp3") and not at.cover_only("G:\\Musik\\Pop\\x.mp3"),
      "Samples-Ordner auch mit Windows-Pfad")
calls = []
tg3 = at.AutoTagger(lambda: [], base=tmp, ffmpeg=lambda: calls.append(1) or ("" if len(calls) < 2 else "C:\\ffmpeg.exe"))
tg3.ffmpeg_t = 0
tg3.status()
check(tg3.ffmpeg == "C:\\ffmpeg.exe", "ffmpeg nach der Installation ohne Neustart gefunden")

# ---- 3. Seiten ----
try:
    node = subprocess.run(["node", "-e", r"""
global.window = global; global.localStorage = {getItem() { return null; }, setItem() {}};
require(process.argv[1]); const SM = window.SM;
const tw = SM.mp3Twin([{path: 'G:\\M\\A\\Song.mp3', name: 'Song'}]);
SM.musicOs = 'win32'; const w = SM.trashBack() + '|' + SM.trashWhere() + '|' + SM.trashHelp('Finder');
SM.musicOs = 'darwin'; const m = SM.trashBack() + '|' + SM.trashHelp('Finder');
console.log(JSON.stringify([SM.dirOf('G:\\Musik\\A\\x.mp3'), SM.dirOf('/V/m/x.mp3'), SM.baseOf('G:\\a\\b.mp3'),
  tw({path: 'G:\\M\\A\\Song.wav', name: 'Song'}), tw({path: 'G:\\M\\B\\Other.wav', name: 'Other'}), w, m]));
""", os.path.join(SM, "core.js")], capture_output=True, text=True, timeout=30)
    res = json.loads(node.stdout.strip().splitlines()[-1])
    check(res[:3] == ["G:\\Musik\\A", "/V/m", "b.mp3"], "Ordner und Name aus Windows- und Mac-Pfaden")
    check(res[3] is True and res[4] is False, "MP3-Schwester auch mit Windows-Pfad (Alles in MP3 zaehlt richtig)")
    check("Light-Butler Papierkorb" in res[5] and "Finder" not in res[5], "Windows: Papierkorb-Ordner statt Finder")
    check("Zurücklegen" in res[6] and "macOS" in res[6], "Mac: Finder wie bisher")
except (FileNotFoundError, ValueError, IndexError) as e:
    print("  (node: " + str(e) + ")")
check("p.lastIndexOf('\\\\')" in src["dupes.js"] and ".replace(/\\\\/g, '/').toLowerCase()" in src["dupes.js"],
      "Doppelte: gleicher Ordner auch mit Windows-Pfad (Album-Schutz)")
check("split(/[\\\\/]/).filter(Boolean)" in src["tagedit.js"], "Tag-Editor: Aus Dateiname auch mit Windows-Pfad")
check("SM.dirOf(p.startsWith(prefix)" in src["music.js"] and "root.indexOf('\\\\')" in src["music.js"], "Musik-DB: Spalte Ordner mit Windows-Pfad")
check("im Finder mit „Zurücklegen“ wieder da" not in src["music.js"] + src["autotag.js"], "keine festen Finder-Texte mehr beim Löschen")
check("SM.musicOs = st.os" in src["core.js"] and 'st.setdefault("os", sys.platform)' in serve, "Seiten kennen das System des Musik-Rechners")

# ---- 4. ffmpeg, Kodierung, Cover, Meldungen ----
la = os.path.join(tmp, "AppData", "Local")
links = os.path.join(la, "Microsoft", "WinGet", "Links")
os.makedirs(links)
open(os.path.join(links, "ffmpeg.exe"), "wb").close()
check(cm.win_ffmpeg_paths({"LOCALAPPDATA": la})[0] == os.path.join(links, "ffmpeg.exe"), "winget-Ort von ffmpeg")
real_sys, real_which, real_env = cm.sys, cm.shutil.which, dict(os.environ)
try:
    cm.sys = types.SimpleNamespace(platform="win32")
    cm.shutil.which = lambda n: None
    os.environ["LOCALAPPDATA"] = la
    check(cm.find_ffmpeg() == os.path.join(links, "ffmpeg.exe"), "Windows: ffmpeg ohne Neuanmeldung gefunden")
finally:
    cm.sys, cm.shutil.which = real_sys, real_which
    os.environ.clear()
    os.environ.update(real_env)
kw = {}
dm.win_check("G:\\Musik\\Ő.mp3", run=lambda a, **k: kw.update(k) or types.SimpleNamespace(returncode=1, stdout="", stderr=""),
             which=lambda n: "ffmpeg")
check(kw.get("encoding") == "utf-8" and kw.get("errors") == "replace", "ffmpeg-Ausgabe als UTF-8 (Namen mit Ő, č)")
check("afinfo(tmp, self.run, ff=ff)" in open(os.path.join(MB, "damaged.py"), encoding="utf-8").read(), "Reparatur nutzt dasselbe ffmpeg")
cmd = ms.thumb_cmd("in", "out.jpg", 300, platform="win32", ffmpeg="C:\\ff\\ffmpeg.exe")
check(cmd[0] == "C:\\ff\\ffmpeg.exe" and any("min(300,iw)" in x for x in cmd), "Cover verkleinern unter Windows mit ffmpeg")
check(ms.thumb_cmd("in", "out.jpg", 300, platform="darwin")[0] == "sips", "Mac: sips wie bisher")
check("fpcalc.exe" in kf.missing_text("win32") and "brew" not in kf.missing_text("win32") and "brew" in kf.missing_text("darwin"),
      "Chromaprint: Anleitung je System")

sys.path.insert(0, PI)
from showman import api as sm_api  # noqa: E402
check('"C:\\Musik"'.strip().strip(sm_api.PATH_QUOTES) == "C:\\Musik" and "strip(PATH_QUOTES)" in open(sm_api.__file__, encoding="utf-8").read(),
      "Panel: Gaensefuesschen um den Musikordner werden beim Speichern entfernt")

import webpanel  # noqa: E402
pg = webpanel.make_page()
check("Optional, wirkt noch nicht aufs Licht. Kein Rechner holt Arbeit" in pg and "install_stems.ps1" in pg
      and "Noch keine Show mit MP3" in pg, "Vorab-Laeufe: Spur-Kurven als optional erklaert, mit Weg zur Installation")

check("function stemHow(" in pg and "install_stems.ps1 -Pi '+host" in pg and "Python 3.12 von python.org" in pg
      and "bash stems/install_stems.sh" in pg, "Vorab-Laeufe: Anleitung zum Einrichten von Demucs (Windows und Mac)")
import io  # noqa: E402
import zipfile  # noqa: E402
import pakete  # noqa: E402
for zname, data in (("windows", pakete.windows_zip(PI)), ("pi", pakete.pi_zip())):
    names = zipfile.ZipFile(io.BytesIO(data)).namelist()
    check(all(any(n.endswith("lichtshow/helfer/" + f) for n in names) for f in pakete.STEM_FILES), "Paket " + zname + ": Demucs-Dateien fuer /helfer/ dabei")
check("Musik-Stick" not in pg and "Programme beim Musikordner" in pg, "Panel sagt Musikordner statt Musik-Stick")

finish("test_windows_datenpflege")
