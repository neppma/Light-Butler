"""Hinweise oben selbst festlegen (29.11.2026, Wunsch von Markus: der Schalter Disco, an dem die Spider haengen, fehlte bei den
roten Hinweisen; das war nur ueber homematic.yaml (power_watch) einstellbar). Jetzt: je Haus-Schalter der Haken "oben rot, wenn
aus" (homematic_user.json watch, power_watch ist der Startwert) und in den Einstellungen unter Bedienung je Hinweis ein Haken,
ob er oben erscheint (levels.json warn_hide)."""
import json
import os
import tempfile

import yaml

from _common import PI, build, check, finish

import homematic
import webpanel

tmp = tempfile.mkdtemp()
cfg = yaml.safe_load(open(os.path.join(PI, "homematic.beispiel.yaml"), encoding="utf-8"))
yp = os.path.join(tmp, "homematic.yaml")
yaml.safe_dump(cfg, open(yp, "w", encoding="utf-8"), allow_unicode=True)
up = os.path.join(tmp, "homematic_user.json")
sent = []


class Proxy:                                         # nie ins Netz: Schaltbefehle nur merken
    def setValue(self, *a):
        sent.append(a)

    def getValue(self, *a):
        return False


home = homematic.Home(yp, proxy=lambda iface: Proxy(), rega=lambda script: "", log=lambda m: None, user_path=up)
check(home.watched() == {"derby_bar", "musik"}, "Startwert aus homematic.yaml (power_watch)")
home.edit({"watch": {"id": "disco", "on": True}})
home.edit({"watch": {"id": "musik", "on": False}})
check(home.watched() == {"derby_bar", "disco"}, "Haken im Panel: Disco dazu, Musik weg")
check(json.load(open(up))["watch"] == {"disco": True, "musik": False}, "gemerkt in homematic_user.json")
check(yaml.safe_load(open(yp, encoding="utf-8")) == cfg, "homematic.yaml bleibt unveraendert")
for bad in ({"id": "licht_wz", "on": True}, {"id": "nebelmaschine", "on": True}, {"id": "gibtsnicht", "on": True}):
    try:
        home.edit({"watch": bad})
        check(False, "abgelehnt: " + bad["id"])
    except ValueError:
        check(True, "abgelehnt: " + bad["id"] + " (kein Schalter, Nebel, unbekannt)")
st = {d["id"]: d["watch"] for d in home.status()["devices"]}
check(st["disco"] is True and st["musik"] is False and st["derby_bar"] is True, "Status: Haken je Geraet")

rig, sh = build()
sh.home = home
home.state.update({"disco": {"on": False, "ok": True}, "derby_bar": {"on": True, "ok": True}, "musik": {"on": False, "ok": True}})
pf = sh.snapshot()["power_for"]
check(pf["Disco"]["watch"] and pf["Disco"]["ids"] == ["disco"] and "Musik" not in pf, "Disco warnt, Musik nicht mehr")
check(sh.snapshot()["power_off"] == ["Disco"], "oben rot: Disco aus")
sh.command({"power_on": "Disco"})
import time  # noqa: E402
time.sleep(0.3)
check(any("000A1B2C3D4E05:3" in str(a) for a in sent), "Tipp auf 'Disco aus' schaltet den Disco-Schalter ein (nur Attrappe)")

# ---- Hinweise oben ausblenden ----
sh.command({"warn_hide": {"key": "n:Pixel-Matrix", "hide": True}})
sh.command({"warn_hide": {"key": "dmx", "hide": True}})
sh.command({"warn_hide": {"key": "dmx", "hide": False}})
check(sh.snapshot()["warn_hide"] == ["n:Pixel-Matrix"], "ausgeblendet gemerkt, wieder einblenden geht")
sh._levels_save() if sh.levels_path else None
page = webpanel.make_page()
check('id="hintbox"' in page and "function drawHints()" in page and "c({warn_hide:{key:x.dataset.k,hide:!x.checked}})" in page,
      "Einstellungen, Bedienung: Hinweise oben mit Haken")
check("wh=warnl.filter(n=>sh('n:'+n))" in page and "S.dmx_debug&&sh('dmx_debug')" in page, "Zeile oben zeigt nur, was angehakt ist")
check("c({home_edit:{watch:{id:x.dataset.id,on:x.checked}}})" in page and "oben rot, wenn aus" in page, "Haus: Haken je Schalter")

finish("test_hinweise_oben")
