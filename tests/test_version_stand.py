"""Stand des Programms mit Datum, Uhrzeit und Kennung (29.11.2026, Wunsch von Markus: beim Freund unter Windows war nicht zu
erkennen, ob er die neueste Fassung hat; vorher zeigte "Ueber" nur das Datum der juengsten Datei). deploy.sh und
veroeffentlichen.py schreiben pi/VERSION, die Pakete (und damit Installer und Exe) nehmen sie mit; angezeigt auf der
Einstellungs-Startseite und auf Ueber Light-Butler."""
import io
import os
import tempfile
import zipfile

from _common import PI, ROOT, build, check, finish

import pakete
import version
import webpanel

d = tempfile.mkdtemp()
version.write(os.path.join(d, version.FILE), "2026-11-29 18:05", "a5db17e")
v = version.info(d)
check(v["text"] == "29.11.2026 18:05 · a5db17e" and v["src"] == "datei", f"aus der Datei: Datum, Uhrzeit, Kennung ({v['text']})")
open(os.path.join(d, "show.py"), "w").write("# x\n")
os.remove(os.path.join(d, version.FILE))
v = version.info(d)
check(v["src"] in ("git", "dateien") and ":" in v["text"], f"ohne Datei: trotzdem mit Uhrzeit ({v['text']})")
check(version.FILE == "VERSION" and not version.FILE.endswith(pakete.PI_SKIP_EXT), "Name ohne .json: Pakete lassen ihn nicht weg")

# Pakete nehmen sie mit
tmp = tempfile.mkdtemp()
pi_copy = os.path.join(tmp, "pi")
os.makedirs(pi_copy)
version.write(os.path.join(pi_copy, "VERSION"), "2026-11-29 18:05", "a5db17e")
z = zipfile.ZipFile(io.BytesIO(), "w")
pakete._add_programs(z, pi_copy, "x/")
check("x/VERSION" in z.namelist(), "Pakete (Pi, Windows, Exe) enthalten VERSION")

# Anzeige
rig, sh = build()
check(sh.snapshot().get("version") and ":" in sh.snapshot()["version"], "Status traegt den Stand")
page = webpanel.make_page()
check('id="verline"' in page and "Light-Butler, Stand " in page, "Einstellungs-Startseite zeigt den Stand")
check(":" in webpanel.program_stand(), "Seite Ueber: mit Uhrzeit")

# Schreiben beim Einspielen und Veroeffentlichen
dep = open(os.path.join(ROOT, "deploy.sh"), encoding="utf-8").read()
check("python3 pi/version.py schreiben" in dep, "deploy.sh schreibt den Stand vor dem Kopieren")
vp = os.path.join(ROOT, "veroeffentlichen.py")
if os.path.isfile(vp):                                 # nicht im veroeffentlichten Ordner (dort liegt VERSION schon)
    ver = open(vp, encoding="utf-8").read()
    check('"pi", "VERSION"' in ver and '"add", "-f", "pi/VERSION"' in ver, "Veroeffentlichen schreibt und committet den Stand (fuer den Windows-Installer)")
else:
    check(version.info(PI)["src"] == "datei", "veroeffentlichter Ordner: VERSION liegt bei")
check("pi/VERSION" in open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read(), "im Projekt nicht im Git")
finish("test_version_stand")
