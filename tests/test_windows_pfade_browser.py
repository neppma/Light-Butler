"""Dateinamen aus Pfaden im Browser auch unter Windows (28.11.2026, Surface eines Freundes: Doppelte loeschen meldete
"Dateiname passt nicht"). Die Seiten trennten den Namen nur an "/", Windows-Pfade haben "\\": der Musik-Teil bekam den
ganzen Pfad als Namen und lehnte zu Recht ab (Loeschen, Tags, Gruppen, Favoriten). Jetzt an beiden Zeichen."""
import glob
import os
import subprocess

from _common import PI, check, finish

SM = os.path.join(PI, "static", "sm")
for f in sorted(glob.glob(os.path.join(SM, "*.js"))):
    src = open(f, encoding="utf-8").read()
    check("split('/').pop()" not in src, "Name nicht nur an / getrennt: " + os.path.basename(f))
dupes = open(os.path.join(SM, "dupes.js"), encoding="utf-8").read()
check("name: f.path.split(/[\\\\/]/).pop()" in dupes, "Doppelte: Name fuer /trash an / und \\ getrennt")
try:
    out = subprocess.run(["node", "-e", r"""const n=p=>String(p).split(/[\\/]/).pop();
console.log(n('G:\\04_Privat\\Musik\\a b.mp3')+'|'+n('/Volumes/music/x/y.mp3')+'|'+n('\\\\?\\G:\\lang\\z.mp3'))"""],
                         capture_output=True, text=True, timeout=20).stdout.strip()
    check(out == "a b.mp3|y.mp3|z.mp3", "Windows-, Mac- und lange Windows-Pfade ergeben den Dateinamen")
except FileNotFoundError:
    print("  (node fehlt: Ausfuehrung nicht geprueft)")

finish("test_windows_pfade_browser")
