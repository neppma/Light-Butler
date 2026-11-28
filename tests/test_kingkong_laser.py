"""Szene Laser mit dem Six-armed King Kong (28.11.2026, Markus: "der Laser vom King Kong war nicht aktiv"): bei Pi steuert
Laser Rot/Gruen im Takt, Kopf dreht sich; Sound/Auto ueber den Makro-Kanal (151/51); ausserhalb der Szene, ohne Musik und
bei Blackout bleiben die Laser 0; Reset (251-255) nie."""
import os
import tempfile

import yaml

from _common import PI, Clock, build, check, finish

with open(os.path.join(PI, "fixtures.yaml"), encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
cfg["nanoleaf_file"] = ""
cfg["fixtures"].append({"name": "kk", "nr": 30, "label": "King Kong", "type": "kingkong_6arm", "address": 451, "group": "bars"})
path = os.path.join(tempfile.mkdtemp(prefix="s2l_kkl_"), "fixtures.yaml")
yaml.safe_dump(cfg, open(path, "w", encoding="utf-8"), allow_unicode=True)

rig, sh = build(seed=5, config=path)
kk = rig["kk"]
g = lambda p: rig.render_all()[rig.target][kk.address - 1 + kk.map[p] - 1]
check(kk in sh.lasers, "King Kong zaehlt als Laser-Geraet")
seen = {"red": 0, "green": 0, "z": set(), "mode": set()}


def watch(t):
    seen["red"] = max(seen["red"], g("laser_red"))
    seen["green"] = max(seen["green"], g("laser_green"))
    seen["z"].add(g("axis_x"))
    seen["mode"].add(g("mode"))


clk = Clock(sh)
clk.run(20, watch)
check(seen["red"] == 0 and seen["green"] == 0, "ohne Szene Laser: Laser immer 0")
sh.cfg.set("laser_mode", 0)
sh.command({"scene": "Laser"})
seen.update(red=0, green=0, z=set(), mode=set())
clk.run(30, watch)
check(seen["red"] == 255 and seen["green"] == 255, "Szene Laser, Pi steuert: Rot und Gruen leuchten im Takt")
check(max(seen["z"]) - min(seen["z"]) > 100, "Karussell schwenkt, damit die Strahlen wandern")
check(seen["mode"] == {0}, "Makro bleibt auf DMX (0)")
for lm, want in ((1, 151), (2, 51)):
    sh.cfg.set("laser_mode", lm)
    seen.update(mode=set(), red=0)
    clk.run(3, watch)
    check(want in seen["mode"] and seen["red"] == 0, f"Laser-Betrieb {lm}: Makro {want}, das Geraet steuert sich selbst")
check(not any(m > 250 for m in seen["mode"]), "Reset (251-255) nie")
sh.cfg.set("laser_mode", 0)
sh.command({"blackout": True})
clk.run(0.5)
check(g("laser_red") == 0 and g("laser_green") == 0, "BLACKOUT: Laser sofort aus")
# Szene Laser: Karussell und Arme bewegen sich (28.11.2026, "statische Laser sind fad")
sh.command({"blackout": False})
sh.cfg.set("laser_mode", 0)
sh.command({"scene": "Laser"})
xs, t1, sp = set(), set(), set()
clk.run(20, lambda t: (xs.add(g("axis_x")), t1.add(g("tilt1")), sp.add(g("axis_x_speed"))))
check(max(xs) - min(xs) > 150 and max(t1) - min(t1) > 150 and 255 not in sp, "Szene Laser: Karussell und Arme bewegen sich weit, kein Stillstand")
finish("test_kingkong_laser")
