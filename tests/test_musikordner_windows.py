"""Musikordner aus den Einstellungen kommt beim Musik-Teil an (28.11.2026, Windows beim Freund: G:\\04_Privat\\Musik gespeichert,
der Musik-Teil meldete keinen Ordner). Der Abgleich startet gleich nach dem Musik-Server, vor allen Zusatzwerkzeugen; ein
Fehler beim Anlegen eines Werkzeugs haelt ihn nicht mehr auf. Windows-Pfade mit Backslash bleiben unveraendert."""
import os
import sys

from _common import ROOT, check, finish

sys.path.insert(0, os.path.join(ROOT, "mac", "mixxx_bridge"))
src = open(os.path.join(ROOT, "mac", "mixxx_bridge", "mixxx_bridge.py"), encoding="utf-8").read()
start = src.index("        if ms.start(tries=tries, retry_bg=True):")
sync = src.index('ms.sync(f"http://{args.send}')
check(src.count('ms.sync(f"http://{args.send}') == 1, "Abgleich genau einmal")
check(start < sync < src.index("from dupes import Dupes", start), "Abgleich gleich nach dem Start, vor den Zusatzwerkzeugen")
blk = src[src.index("# Dateien pruefen (Seite /musik/pruefen)"):src.index("Kurven-Sicherung aus: stems_backup.py fehlt")]
check("except ImportError" not in blk, "Dateipruefung, Genre-Editor, Kurven-Sicherung: jeder Fehler beim Anlegen wird abgefangen")

import music_serve  # noqa: E402

ms = music_serve.MusicServer([], port=0, root="", log=lambda t: None)
got = ms.apply_conf({"root": "G:\\04_Privat\\Musik", "excl": [], "mx": True})
check(got == "G:\\04_Privat\\Musik" and ms.loc.root == "G:\\04_Privat\\Musik", "Windows-Pfad mit Backslash kommt unveraendert an")
check(ms.apply_conf({"root": "G:/04_Privat/Musik/"}) == "G:/04_Privat/Musik", "auch mit Schraegstrichen (abschliessender entfernt)")
# Vorhoeren ohne Mixxx: Lieder aus dem Ordner, die vor dem Server da waren, sind erlaubt (28.11.2026, "n": 0)
fm = src.index("            fw.music = ms\n", start)
check(src.index("ms.loc.paths |=", fm) < src.index("ms.sync(", fm), "beim Start des Servers alle bekannten Lieder erlauben")
loc = music_serve.Locator([], root="")
loc.paths |= {"G:\\04_Privat\\Musik\\2026\\a.mp3"}
check(loc.allowed("G:\\04_Privat\\Musik\\2026\\a.mp3"), "Windows-Pfad aus der Ordner-Liste ist erlaubt")
# Sehr lange Dateinamen (28.11.2026, "Hypnotic ..." fehlte): ab 240 Zeichen die Windows-Schreibweise fuer lange Pfade
import pfad  # noqa: E402
lang = "G:\\04_Privat\\Musik\\2026\\" + "Hypnotic " * 30 + ".mp3"
check(pfad.io(lang, win=True) == "\\\\?\\" + lang, "langer Windows-Pfad bekommt den Vorsatz \\\\?\\")
check(pfad.io("\\\\nas\\musik\\" + "x" * 250 + ".mp3", win=True).startswith("\\\\?\\UNC\\nas\\musik\\"), "Netzlaufwerk: \\\\?\\UNC\\")
check(pfad.io("G:\\kurz.mp3", win=True) == "G:\\kurz.mp3" and pfad.io(lang, win=False) == lang, "kurze Pfade und Mac/Linux unveraendert")
check(pfad.io(pfad.io(lang, win=True), win=True) == pfad.io(lang, win=True), "nie doppelt")
fl = open(os.path.join(ROOT, "mac", "mixxx_bridge", "folder_lib.py"), encoding="utf-8").read()
check("os.stat(_pf.io(p))" in fl and "read_mp3(_pf.io(p))" in fl, "Ordner-Liste liest lange Pfade")
check("os.path.isfile(_pf.io(c))" in open(os.path.join(ROOT, "mac", "mixxx_bridge", "music_serve.py"), encoding="utf-8").read(), "Vorhoeren findet lange Pfade")
finish("test_musikordner_windows")
