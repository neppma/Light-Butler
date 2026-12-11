"""Aktualisieren aus dem Panel (29.11.2026, Wunsch von Markus): nur die Programme vom GitHub-Projekt tauschen, Einstellungen,
Szenen, Shows und Geraete bleiben, vorher Sicherung, Zurueck moeglich, bei fehlenden Python-Paketen nichts aendern, nie im
Entwicklungsordner. Ohne Internet: der Download ist hier nachgebaut."""
import io
import json
import os
import tempfile
import zipfile

from _common import build, check, finish

import update
import version
import webpanel

tmp = os.path.realpath(tempfile.mkdtemp())
base = os.path.join(tmp, "Light-Butler", "lichtshow")
helfer = os.path.join(tmp, "Light-Butler", "helfer")
os.makedirs(os.path.join(base, "shows"))
os.makedirs(os.path.join(helfer, "helper"))
os.makedirs(os.path.join(helfer, "mixxx_bridge"))
OLD = {"show.py": "# alt\n", "settings.json": '{"mein": 1}', "show.conf": "SHOW_ARGS=--meins\n", "fixtures.yaml": "fixtures: [meine]\n",
       "VERSION": '{"datum": "2026-11-29 17:00", "commit": "alt1234"}', "shows/meine_show.json": "{}"}
for n, t in OLD.items():
    open(os.path.join(base, n), "w").write(t)
open(os.path.join(helfer, "helper", "helper.py"), "w").write("# alt\n")


def fake_zip(extra_import=""):
    buf = io.BytesIO()
    top = "Light-Butler-main/"
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(top + "pi/show.py", "# neu\nimport os\n" + extra_import)
        z.writestr(top + "pi/VERSION", '{"datum": "2026-11-29 18:30", "commit": "neu5678"}')
        z.writestr(top + "pi/fixtures.yaml", "types:\n  par_test:\n    channels: 3\nfixtures: []\n")
        z.writestr(top + "pi/settings.json", '{"fremd": 1}')
        z.writestr(top + "pi/show.conf", "SHOW_ARGS=--fremd\n")
        z.writestr(top + "pi/showman/neu.py", "import json\n")
        z.writestr(top + "docs/HANDBUCH.md", "# Handbuch neu\n")
        z.writestr(top + "mac/helper/helper.py", "# neu\nimport neu_im_helfer\n")
        z.writestr(top + "mac/mixxx_bridge/neu_im_helfer.py", "# neu\n")
        z.writestr(top + "mac/stems/stems_show.py", "# stems\n")
        z.writestr(top + "README.md", "nicht kopieren")
        z.writestr(top + "pi/../../boese.py", "nie")
    return buf.getvalue()


ZIP = fake_zip()


def get(url, timeout=20, limit=0):
    if url == update.VERSION_URL:
        return b'{"datum": "2026-11-29 18:30", "commit": "neu5678"}'
    if url == update.ZIP_URL:
        return ZIP
    raise AssertionError(url)


check(update.VERSION_URL.startswith("https://raw.githubusercontent.com/neppma/Light-Butler/") and
      update.ZIP_URL.startswith("https://codeload.github.com/neppma/Light-Butler/"), "nur die feste Adresse des Projekts")

u = update.Updater(base, get=get)
check(not u.state["dev"] and u.state["local"].startswith("29.11.2026 17:00"), "Stand der Installation")
u.check()
check(u.state["newer"] and "18:30" in u.state["remote"], "Nachsehen: neuer Stand auf GitHub")
u.run()
rd = lambda p: open(p).read()  # noqa: E731
check(rd(os.path.join(base, "show.py")).startswith("# neu"), "Programme getauscht")
check(rd(os.path.join(base, "showman", "neu.py")) == "import json\n", "neue Dateien dazu")
check(rd(os.path.join(base, "settings.json")) == '{"mein": 1}' and rd(os.path.join(base, "show.conf")) == "SHOW_ARGS=--meins\n"
      and rd(os.path.join(base, "fixtures.yaml")) == "fixtures: [meine]\n" and rd(os.path.join(base, "shows", "meine_show.json")) == "{}",
      "Einstellungen, Startoptionen, Geraete, Shows bleiben")
check("par_test" in rd(os.path.join(base, "geraetetypen.yaml")), "mitgelieferte Geraetetypen neu")
check(rd(os.path.join(base, "HANDBUCH.md")) == "# Handbuch neu\n" and os.path.isfile(os.path.join(base, "helfer", "stems_show.py")), "Handbuch und Pegelkurven-Helfer")
check(rd(os.path.join(helfer, "helper", "helper.py")).startswith("# neu") and os.path.isfile(os.path.join(helfer, "mixxx_bridge", "neu_im_helfer.py")),
      "Musik-Teil (helfer) neben lichtshow getauscht")
check(not os.path.exists(os.path.join(tmp, "boese.py")) and not os.path.exists(os.path.join(base, "README.md")), "nur pi/, mac/, docs/, nichts ausserhalb")
check(version.info(base)["text"] == "29.11.2026 18:30 · neu5678" and u.want_restart and u.helper, "neuer Stand, Neustart verlangt, Helfer betroffen")
check(len(update.backups(base)) == 1, "Sicherung angelegt")

# Zurueck
u2 = update.Updater(base, get=get)
u2.undo()
check(rd(os.path.join(base, "show.py")) == "# alt\n" and rd(os.path.join(helfer, "helper", "helper.py")) == "# alt\n"
      and version.info(base)["text"].startswith("29.11.2026 17:00") and u2.want_restart, "Zurueck: alte Programme und alter Stand")
check(rd(os.path.join(base, "settings.json")) == '{"mein": 1}', "Zurueck laesst Einstellungen stehen")

# Neues Python-Paket noetig: nichts aendern
ZIP = fake_zip("import paket_das_es_nicht_gibt_xyz\n")
u3 = update.Updater(base, get=get)
try:
    u3.run()
    err = ""
except ValueError as e:
    err = str(e)
check("paket_das_es_nicht_gibt_xyz" in err and "Installer" in err and rd(os.path.join(base, "show.py")) == "# alt\n" and not u3.want_restart,
      f"fehlendes Paket: nichts geaendert, Hinweis auf den Installer ({err[:60]})")
check(update.missing_modules([os.path.dirname(update.__file__)]) == update.missing_modules([os.path.dirname(update.__file__)]), "Pruefung wiederholbar")

# Download unterwegs beschaedigt (Bad CRC-32, 11.12.2026): neu laden, sonst nichts aendern
GOOD = fake_zip()
i = GOOD.index(b"# neu")
BAD = GOOD[:i] + b"X" + GOOD[i + 1:]
check(update.zip_ok(GOOD) and not update.zip_ok(BAD) and not update.zip_ok(GOOD[:100]), "kaputtes ZIP wird erkannt")
seq = [BAD, GOOD]
def get_seq(url, timeout=20, limit=0):
    return seq.pop(0) if url == update.ZIP_URL else get(url)
u4 = update.Updater(base, get=get_seq)
u4.run()
check(rd(os.path.join(base, "show.py")).startswith("# neu"), "einmal beschaedigt: zweiter Versuch klappt")
update.Updater(base, get=get).undo()
def get_bad(url, timeout=20, limit=0):
    return BAD if url == update.ZIP_URL else get(url)
u5 = update.Updater(base, get=get_bad)
try:
    u5.run()
    err = ""
except ValueError as e:
    err = str(e)
check("beschaedigt" in err and rd(os.path.join(base, "show.py")) == "# alt\n" and not u5.want_restart,
      "immer beschaedigt: nichts geaendert, verstaendliche Meldung")

# Entwicklungsordner
dev = os.path.join(tmp, "projekt", "pi")
os.makedirs(os.path.join(tmp, "projekt", ".git"))
os.makedirs(dev)
open(os.path.join(dev, "show.py"), "w").write("#\n")
ud = update.Updater(dev, get=get)
try:
    ud.start("run")
    refused = False
except ValueError:
    refused = True
check(ud.state["dev"] and refused, "im Entwicklungsordner kein Aktualisieren per Knopf")

# Show: Befehl, Status, Neustart nach getaner Arbeit
rig, sh = build()
check(sh.updater is not None and sh.snapshot()["update"]["dev"], "Status traegt den Stand (hier Entwicklungsordner)")
sh.updater = update.Updater(base, get=get)
sh.updater.want_restart, sh.updater.helper = True, False
sh.update(9000.0)
check(sh.restart_requested, "nach dem Tausch: Neustart wie nach Fixture-Aenderungen")
page = webpanel.make_page()
i = page.index("function updGo")
check('id="updbox"' in page and "data-upd" in page and "\\" not in page[i:page.index("function draw()", i)], "Panel: Bereich Aktualisieren (ohne Backslashes)")
finish("test_aktualisieren")
