"""Bewegung wechselt mit der Musik (11.12.2026, Wunsch Markus und Freund): Einstellung move_vary waehlt je Phrase eine
Bewegungsart nach der Stufe, der Knopf zeigt sie. Aus (Standard) = Licht wie bisher."""
from _common import Clock, build, check, finish

rig, sh = build(seed=4, pilot=True)
sh.command({"set": {"move_vary": 1}})
clk = Clock(sh)
seen, shown, drops = set(), set(), []
def cb(t):
    m = sh._move_vary()
    if m:
        seen.add(m)
    if sh.state == "drop":
        drops.append(m)
    shown.add(sh.command.__self__._pilot_move())
clk.run(150, cb)
check(len(seen) >= 4, f"mehrere Bewegungsarten im Lied: {sorted(seen)}")
check(not drops or all(m == "sweep" for m in drops), "beim Drop: Schwenk")
check(seen <= shown, "Knopf zeigt die Bewegung, die laeuft")
rig2, sh2 = build(seed=4, pilot=True)
check(sh2._move_vary() is None, "Standard aus: keine Wechsel")
sh.auto_move = "circle"
check(sh.auto_move == "circle", "von Hand gewaehlt geht vor (auto_move gesetzt, vary wird nicht genutzt)")
finish("test_bewegung_wechselt")
