"""Six-armed King Kong als einziges Geraet (28.11.2026, Markus): in der Gruppe Spider dreht sich der Kopf nach Stufe (Z-Motor,
in Ruhe still), die X-Achse schwenkt mit, Einzel-Strobe ueber Kanal 11 (nur mit Erlaubnis, hw_strobe). Licht der eigenen
Anlage ohne King Kong bleibt gleich (Regressionslauf separat)."""
import os
import tempfile

import yaml

from _common import PI, Clock, build, check, finish

with open(os.path.join(PI, "fixtures.yaml"), encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
cfg["nanoleaf_file"] = ""
cfg["fixtures"].append({"name": "kk", "nr": 30, "label": "King Kong", "type": "kingkong_6arm", "address": 451, "group": "bars"})
path = os.path.join(tempfile.mkdtemp(prefix="s2l_kkb_"), "fixtures.yaml")
yaml.safe_dump(cfg, open(path, "w", encoding="utf-8"), allow_unicode=True)

rig, sh = build(seed=7, config=path, pilot=True)
kk = rig["kk"]
g = lambda p: rig.render_all()[rig.target][kk.address - 1 + kk.map[p] - 1]
z, x, light = set(), set(), 0


def w(t):
    global light
    z.add(g("axis_z"))
    x.add(g("axis_x"))
    light = max(light, g("r"), g("g"), g("b"), g("w"))


clk = Clock(sh)
clk.run(60, w)
check(light > 0, "leuchtet in AUTO")
check(len(x) > 3, "X-Achse schwenkt mit")
check(kk.tdef.get("hw_strobe", {}).get("param") == "strobe", "Einzel-Strobe ueber den eigenen Strobe-Kanal (nur mit Erlaubnis)")
# Bewegung gewaehlt: Kreis = Kopf dreht, Rechts-Links = Ring weit hin und her, Stop = Mitte und still
sh.pilot = False
for mv, want in (("circle", "c"), ("horizontal", "x"), ("home", "still")):
    sh.command({"move": mv})
    zs, xs, sp = set(), set(), set()
    clk.run(40, lambda t: (zs.add(g("axis_z")), xs.add(g("axis_x")), sp.add(g("axis_x_speed"))))
    if want == "c":
        check(max(xs) - min(xs) > 100 and sp == {150}, "Kreis: Karussell faehrt langsam hinauf und zurueck (Kanal 1/2)")
    elif want == "x":
        check(max(xs) - min(xs) > 150, "Rechts-Links: Karussell schwenkt weit hin und her")
    else:
        check(max(zs) <= 10 and xs == {128} and sp == {255}, "Stop: Karussell in der Mitte, Tempo Stillstand, Center-Beam steht")
# Arme je Bewegung: Kreis = Welle (Arme verschieden), Rauf-Runter = alle gleich, nach der Musik wie die Spider
def arms():
    return [g("tilt%d" % i) for i in range(1, 7)]


sh.command({"move": "home"})
for mv in ("circle", "vertical", "random"):
    sh.command({"move": mv})
    seen = []
    clk.run(20, lambda t: seen.append(arms()))
    tail = seen[-200:]
    if mv == "vertical":
        check(all(len(set(a)) == 1 for a in tail) and len({a[0] for a in tail}) > 5, "Rauf-Runter: alle sechs Arme gemeinsam auf und ab")
    else:
        check(any(len(set(a)) >= 4 for a in tail), f"{mv}: die Arme stehen verschieden (eigenes Muster je Arm)")
sh.command({"move": "random"})                                      # nochmal tippen = wieder nach der Musik
seen = []
clk.run(10, lambda t: seen.append(arms()))
check(len({tuple(a) for a in seen[-200:]}) > 20, "nach der Musik: lebhaft, die Arme wechseln ihre Muster (lively)")
# Center-Beam (Kanal 16 Helligkeit, Kanal 3 Drehung): leuchtet und dreht mit der Musik, BLACKOUT und Szene Laser aus
cb, rz = [], []
clk.run(30, lambda t: (cb.append(g("center_beam")), rz.append(g("axis_z"))))
check(max(cb) > 0 and max(rz) > 10, "Center-Beam leuchtet und dreht sich mit der Musik")
mot = []
clk.run(60, lambda t: mot.append(g("motif")))
check(max(mot) > 0, "bewegte Punkte am Boden (Kanal 17) leuchten mit der Musik")
stp, sps = [], []
clk.run(60, lambda t: (stp.append((g("strip1"), g("strip2"))), sps.append(g("strip1_speed"))))
on = [s for s in stp if s[0] >= 10]
check(on and len(set(on)) >= 2 and all(a != b for a, b in on), "LED-Streifen: wechselnde Muster, zweiter Streifen versetzt")
check(max(sps) <= 255 and all(v == 0 or v >= 60 for v in sps), "LED-Streifen: Tempo nach Stufe")
sh.command({"blackout": True})
clk.run(0.5)
check(g("center_beam") == 0 and g("motif") == 0 and g("strip1") == 0 and g("strip2") == 0, "BLACKOUT: Center-Beam, Punkte und Streifen aus")
sh.command({"blackout": False})
sh.command({"scene": "Laser"})
clk.run(2)
check(g("center_beam") == 0, "Szene Laser: Center-Beam aus")
# lebhaft: die Arme nutzen fast ihren ganzen Weg (28.11.2026, "schauen immer runter, pendeln nur ein bisschen")
from _common import zurueck  # noqa: E402
zurueck(sh)                                                          # Szene Laser von oben beenden
sh.command({"move": "sweep"})
clk.run(5)
span = []
clk.run(30, lambda t: span.append(g("tilt1")))
check(max(span) - min(span) > 180, f"Besen: Arm 1 schwenkt ueber fast den ganzen Weg ({min(span)} bis {max(span)})")
finish("test_kingkong_bewegung")
