"""Ordner-Liste: eine seltsame Datei haelt den Durchgang nie an (28.11.2026, Surface eines Freundes: nach neuen MP3s kam die
Liste nie fertig, "Liste im Aufbau" blieb stehen und Vorhoeren gab "nicht in der Bibliothek"). Jede Datei fuer sich: ein
unerwarteter Fehler beim Lesen oder beim Eintrag ueberspringt nur sie und nennt sie im Protokoll."""
import os
import struct
import sys
import tempfile

from _common import ROOT, check, finish

tmp = tempfile.mkdtemp()
os.environ["S2L_DATA"] = os.path.join(tmp, "daten")
sys.path.insert(0, os.path.join(ROOT, "mac", "mixxx_bridge"))
import folder_lib  # noqa: E402

mdir = os.path.join(tmp, "musik")
os.makedirs(mdir)
for n in ("gut1.mp3", "kaputt.mp3", "gut2.mp3", "eintrag.mp3"):
    with open(os.path.join(mdir, n), "wb") as f:
        f.write(b"x" * 100)


def fake_read(p):
    b = os.path.basename(p)
    if b == "kaputt.mp3":
        raise struct.error("unpack requires a buffer of 4 bytes")      # nicht OSError/ValueError/IndexError
    return {"duration": 200.0, "title": b, "artist": "A", "tt": 1}


real_rec = folder_lib.song_record


def fake_rec(p, info, kid):
    if os.path.basename(p) == "eintrag.mp3":
        raise KeyError("bpm")
    return real_rec(p, info, kid)


folder_lib.read_mp3, folder_lib.song_record = fake_read, fake_rec
logs = []
fl = folder_lib.FolderLib(base=os.path.join(tmp, "fl"), log=logs.append)
fl.start(mdir, wait=True)
names = sorted(os.path.basename(s["path"]) for s in fl.songs)
check(names == ["gut1.mp3", "gut2.mp3"], "die guten Lieder kommen trotzdem in die Liste")
check(fl.done_t > 0 and fl.n_files == 4, "Durchgang fertig (Status: Liste vollstaendig moeglich)")
check(any("kaputt.mp3" in t and "error" in t for t in logs), "nicht lesbare Datei steht mit Namen im Protokoll")
check(any("eintrag.mp3" in t and "KeyError" in t for t in logs), "Datei mit Fehler im Eintrag ebenso")

# ---- Musikordner beim Start nicht erreichbar (Netzlaufwerk G: am Surface): neuer Versuch nach RETRY_S, nicht erst nach 10 min ----
import time  # noqa: E402

fl2 = folder_lib.FolderLib(base=os.path.join(tmp, "fl2"), log=logs.append)
fl2.start(os.path.join(tmp, "noch_nicht_da"), wait=True)
now = time.time()
check(any("nicht erreichbar" in t and "neuer Versuch" in t for t in logs), "Meldung mit neuem Versuch")
check(not fl2.due(os.path.join(tmp, "noch_nicht_da"), now + folder_lib.RETRY_S - 5), "nicht sofort wieder")
check(fl2.due(os.path.join(tmp, "noch_nicht_da"), now + folder_lib.RETRY_S + 1), "nach RETRY_S (30 s) neuer Versuch statt 10 min")
fl.start(mdir, wait=True)
check(not fl.due(mdir, time.time() + folder_lib.RETRY_S + 1), "erreichbarer Ordner: weiter alle 10 Minuten")

# ---- Hintergrund-Analyse: Ordner fuer die Liste der unlesbaren fehlt (neuer PC) ----
import threading  # noqa: E402

import mixxx_bridge as mb  # noqa: E402

out = os.path.join(tmp, "daten_neu", "analysis")
sys.modules["analyze_track"] = type(sys)("analyze_track")
sys.modules["analyze_track"].analyze_record = lambda rec, o: (_ for _ in ()).throw(RuntimeError("Datei nicht lesbar"))
ev = threading.Event()                          # nicht gesetzt = keine Pause
prog = [0, 0]
try:
    os.makedirs(os.path.dirname(out), exist_ok=True)
    mb.background_analysis([("k1", {"path": os.path.join(mdir, "gut1.mp3"), "title": "t", "artist": "a", "dur": 200})], out, ev, prog, pause_s=0)
    ok = True
except Exception as e:  # noqa: BLE001
    ok = False
    print("   ", type(e).__name__, e)
check(ok and prog[1] == 1, "unlesbare Datei: gemerkt, kein Absturz ohne Ordner analysis")

finish("test_ordner_liste_robust")
