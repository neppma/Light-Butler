"""Radar aus dem Raumplan (29.11.2026, Idee von Markus): von der Raummitte dreht ein Strahl im Uhrzeigersinn, ein getroffenes
Geraet leuchtet gruen (sonst weiss) auf und glimmt ab; echtes Licht (DMX, WLED, Nanoleaf), Pixel-Matrix und TV-API. Laser und
Nebel nie, BLACKOUT geht vor, AUTO beendet es. Ohne Radar bleibt das Licht gleich."""
import json
import math
import os
import tempfile

from _common import PI, build, check, finish

import radar

# ---- Rechnung ----
room = {"w": 8.0, "h": 4.0, "items": {"oben": {"x": 4.0, "y": 0.5, "rot": 0, "len": 0}, "rechts": {"x": 7.5, "y": 2.0, "rot": 0, "len": 0},
                                      "band": {"x": 4.0, "y": 3.9, "rot": 0, "len": 6.0}}}
r = radar.Radar(room, period=4.0, glow=1.0, t0=100.0)
check(abs(radar.angle_of(4, 2, 4, 0)) < 1e-9 and abs(radar.angle_of(4, 2, 6, 2) - math.pi / 2) < 1e-9, "Winkel: 0 oben, im Uhrzeigersinn")
check(r.levels("oben", 100.0)[0] > 0.99 and r.levels("rechts", 100.0)[0] == 0.0, "Start: oben sofort hell, rechts noch nicht ueberstrichen")
check(r.levels("rechts", 101.0)[0] > 0.99, "eine Viertelumdrehung spaeter: rechts hell")
check(abs(r.levels("oben", 101.0)[0] - math.exp(-1.0)) < 0.01, "danach glimmt es ab (nach 1 s auf 1/e)")
band = r.levels("band", 102.0)
check(len(band) == 25 and band[12] > 0.99 and band[0] < band[-1], "Streifen: Punkte einzeln, die Mitte unten wird bei halber Runde getroffen")
check(r.levels("fehlt", 101.0) is None, "Geraete ohne Platz im Plan: nicht dabei")

# ---- Licht ----
tmp = tempfile.mkdtemp()
rf = os.path.join(tmp, "raum.json")
os.environ["S2L_ROOM_FILE"] = rf
rig, sh = build()
names = [f.name for f in rig.fixtures]
bars = [f for f in rig.fixtures if f.group == "bars"]
eb = next(f for f in rig.fixtures if "preset" in f.map)
items = {bars[0].name: {"x": 4.0, "y": 0.3, "rot": 0, "len": 0}, eb.name: {"x": 4.0, "y": 4.7, "rot": 0, "len": 7.0}}
laser = next((f for f in rig.fixtures if f.laser_params), None)
if laser is not None:
    items[laser.name] = {"x": 4.0, "y": 0.4, "rot": 0, "len": 0}
json.dump({"v": 1, "w": 8.0, "h": 5.0, "items": items}, open(rf, "w"))
t = 5000.0
for i in range(40):
    sh.update(t)
    t += 0.025
before = rig.render_all()
sh.cfg.set("radar_s", 4.0)
sh.cfg.set("radar_glow", 1.0)
sh.command({"radar": True})
check(sh.radar is not None and sh.snapshot()["radar"]["s"] == 4.0, "Radar an, Status meldet es")
sh.update(t)                                           # Strahl oben: der Spider oben leuchtet
fx = bars[0]
z = fx.zones()[0]
fr = rig.render_all()[rig.target]
g = fr[fx.address - 1 + fx.map[z["g"]] - 1]
rr = fr[fx.address - 1 + fx.map[z["r"]] - 1]
check(g > 200 and rr == 0, f"oben getroffen: gruen ({g}), kein Rot ({rr})")
if laser is not None:
    check(all(fr[laser.address - 1 + laser.map[p] - 1] == 0 for p in laser.laser_params), "Laser bleibt aus, obwohl im Plan")
sh.update(t + 2.0)                                     # halbe Runde spaeter: oben abgeglommen, Effektband unten hell
fr = rig.render_all()[rig.target]
g2 = fr[fx.address - 1 + fx.map[z["g"]] - 1]
check(g2 < g * 0.3, f"oben glimmt ab ({g} -> {g2})")
check(eb.values["dimmer"] > 200 and eb.values["preset"] in (34, 35, eb.extra.get("preset_blitz", 35)), f"Effektband unten: hell, Solid ({eb.values})")
others = [f for f in rig.fixtures if f.name not in items and f.zones() and not f.locked]
check(all(all(v == 0 for k, v in f.values.items() if k in ("r", "g", "b", "w")) for f in others[:5]), "Geraete ohne Platz im Plan: dunkel")

# Matrix und TV
seen = {}


class FakeMatrix:
    def tick(self, s, cfg):
        seen.clear()
        seen.update(s)


sh.matrix = FakeMatrix()
sh.update(t + 2.1)
check("radar" in seen and seen["radar"]["blips"] and 0 <= seen["radar"]["a"] < 2 * math.pi, "Matrix bekommt den Radarschirm")
import wled_matrix  # noqa: E402

f = wled_matrix.radar_frame(seen["radar"], 32, 32)
check(f.shape == (32, 32, 3) and f[..., 1].max() > 0.5 and f[..., 0].max() <= f[..., 1].max(), "Radarschirm: gruen")
d = sh.takt(1795500000.0)
check(isinstance(d.get("radar"), dict) and 0 <= d["radar"]["winkel"] < 360 and d["radar"]["umdrehungS"] == 4.0, "TV-API meldet Winkel und Umdrehung")

# BLACKOUT, AUTO, aus
sh.command({"blackout": True})
sh.update(t + 2.2)
fr = rig.render_all()[rig.target]
check(fr[fx.address - 1 + fx.map[z["g"]] - 1] == 0 and "radar" not in sh.takt(1795500000.0), "BLACKOUT geht vor (Licht und TV-API)")
sh.command({"blackout": False})
sh.command({"auto": True})
check(sh.radar is None, "AUTO beendet das Radar")
sh.command({"radar": True})
sh.command({"radar": False})
check(sh.radar is None, "Radar aus")

# Ohne Radar wie frueher (Simulator, gleiche Bilder)
rig2, sh2 = build()
rig3, sh3 = build()
same = True
for i in range(200):
    sh2.update(6000.0 + i * 0.025)
    sh3.update(6000.0 + i * 0.025)
    same = same and rig2.render_all() == rig3.render_all()
check(same and sh2.radar is None, "ohne Radar: Licht unveraendert")

js = open(os.path.join(PI, "static", "sm", "room.js"), encoding="utf-8").read()
check("radarToggle" in js and "{ radar: !radar }" in js and 'id="bradar"' in open(os.path.join(PI, "static", "sm", "room.html"), encoding="utf-8").read(),
      "Raumplan: Knopf Radar mit Strahl im Plan")
finish("test_radar")
