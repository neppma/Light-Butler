"""Ambiente auch in Szenen (11.12.2026, Wunsch: Raum beim Freund nie ganz finster): Ambiente-Geraete, die eine Szene
dunkel laesst, leuchten mit der Grundhelligkeit. Standard aus = Licht wie frueher."""
from _common import Clock, build, check, finish

rig, sh = build(seed=3)
sh.pilot = False
clk = Clock(sh)
clk.run(2)
sh.command({"scene_save": {"orig": None, "scene": {"name": "Nur D1", "mix": "static", "color": "blau", "move": "home",
                                                   "names": ["docooler_1"]}}})
sh.command({"scene": "Nur D1"})
clk.run(3)
amb = {fx.name: fx for fx in sh.rgb_amb}
lit = lambda fx: sum(fx.get(k) for k in ("r", "g", "b") if k in fx.map)  # noqa: E731
dark0 = [n for n, fx in amb.items() if lit(fx) == 0]
check(sh.cfg["amb_scenes"] == 0.0, "Standard aus")
check(dark0, "Szene ohne Ambiente: Ambiente dunkel wie frueher (%s)" % dark0)
sh.command({"set": {"amb_idle": 0.3, "amb_scenes": 1}})
clk.run(4)
check(all(lit(amb[n]) > 0 for n in dark0), "an: dunkles Ambiente leuchtet mit Grundhelligkeit")
check(max(amb[dark0[0]].get(k) for k in ("r", "g", "b")) <= int(255 * 0.45), "nur Grundhelligkeit, nicht voll")
sh.command({"scene": "All off"})
clk.run(2)
check(all(lit(fx) == 0 for fx in amb.values()), "Spezialszene Alles aus: bleibt dunkel")
finish("test_ambiente_szenen")
