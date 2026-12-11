"""Ziel mit Farbe (11.12.2026, Wunsch: King Kong beim Ziel): ohne Farbwahl leuchten die Geraete am Ziel weiss wie frueher,
mit gewaehlter Farbe in dieser Farbe (Docooler, King Kong, Spot-Farbrad)."""
from _common import build, Clock, check, finish

rig, sh = build(seed=3)
sh.pilot = False
clk = Clock(sh)
clk.run(2)
sh.command({"aim": "bank"})
clk.run(2)
bar = sh.bars[0][0]
v = lambda k: bar.get(k + "1")
check(v("w") > 200 and v("r") == 0 and v("g") == 0 and v("b") == 0, "Ziel ohne Farbwahl: weiss wie frueher (%s)" % bar.name)
sh.command({"color": "rot"})
clk.run(6)
check(v("r") > 200 and v("w") == 0 and v("g") < 40 and v("b") < 40, "Ziel mit Farbe Rot: rot (r=%d g=%d b=%d w=%d)"
      % (v("r"), v("g"), v("b"), v("w")))
check(sh.aim == "bank", "Ziel bleibt dabei gewaehlt")
for fx in sh.spot:
    white = fx.presets.get("colorwheel", {}).get("white") if isinstance(fx.presets, dict) else None
    if white is not None:
        check(fx.get("colorwheel") != white, "Spot: Farbrad nicht mehr weiss")
sh.command({"color": "rot"})                      # nochmal = wieder ohne Farbwahl
clk.run(2)
if sh.auto_color is None:
    check(v("w") > 200 and v("r") == 0, "Farbe abgewaehlt: wieder weiss")
finish("test_ziel_farbe")
