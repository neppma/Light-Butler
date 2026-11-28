"""Ohne Musik (Ruhe) gilt eine von Hand gewaehlte Farbe auch fuer Ambiente und das sanfte Atmen (28.11.2026, beim Freund:
Rot gewaehlt, die Nebelmaschine wanderte nach Gruen und Tuerkis). Ohne Wahl und mit AUTO wie bisher (langsame Farbwanderung)."""
from _common import Clock, build, check, finish

import show as sw


def amb_rgb(rig, sh):
    fx = rig["theke"]
    return tuple(int(fx.values.get(p, 0)) for p in ("r", "g", "b"))


rig, sh = build(seed=3, pilot=False)
sh.update(1000.0)
sh.command({"color": "rot"})
seen = []
t = 1000.0
for _ in range(400):                                    # 10 s Ruhe (ohne Musik: Simulator liefert erst nach dem Start Ton)
    t += 0.025
    sh.state = "idle"
    with sh.rig.lock:
        sh._render_idle(t, 0.025)
    seen.append(amb_rgb(rig, sh))
check(all(r > g and r > b for r, g, b in seen if r + g + b > 0), "Ruhe mit Rot von Hand: Ambiente bleibt rot")
sh.command({"color": "rot"})                             # nochmal tippen = keine Wahl
hues = set()
for k in range(3):
    with sh.rig.lock:
        sh._render_idle(1000.0 + 30 * k, 0.025)
    hues.add(amb_rgb(rig, sh))
check(len(hues) == 3, "ohne Wahl: Farbe wandert wie bisher")
finish("test_ruhe_farbe")
