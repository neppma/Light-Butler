"""Reaktionstest im DMX-Debugger (29.11.2026, die 4in1-Washes reagierten nicht aufs Radar, Verdacht: Timing): acht Muster je 5 s
in Gruen auf einem Geraet: A hart an/aus 1/s, B Rampe in jedem Bild anders, C dieselbe Rampe in Stufen zu 0,1 s, D wie A mit
Mode 0. Ueber Fixture.set (Sicherheitsgrenzen), danach von selbst aus, BLACKOUT beendet ihn, Laser/Nebel nie."""
import os

from _common import PI, build, check, finish

rig, sh = build()
wash = next(f for f in rig.fixtures if f.group == "wash")
z = wash.zones()[0]
ch = lambda p: rig.render_all()[rig.target][wash.address - 1 + wash.map[p] - 1]  # noqa: E731
t0 = 3000.0
sh.update(t0)
sh.command({"react_test": wash.name})
check(sh.react is not None and sh.snapshot()["react_test"]["phase"] == "A", "Start: Muster A")
sh.update(t0 + 0.5)
a_on = ch(z["g"])
sh.update(t0 + 1.5)
a_off = ch(z["g"])
check(a_on == 255 and a_off == 0 and ch(z["r"]) == 0 and ch("dimmer") == 255, f"A: hart an ({a_on}) und aus ({a_off}), nur Gruen")
sh.update(t0 + 6.0)
b1 = ch(z["g"])
sh.update(t0 + 6.025)
b2 = ch(z["g"])
check(b1 != b2, f"B: aendert sich in jedem Bild ({b1} -> {b2})")
sh.update(t0 + 11.01)
c1 = ch(z["g"])
sh.update(t0 + 11.06)
c2 = ch(z["g"])
sh.update(t0 + 11.12)
c3 = ch(z["g"])
check(c1 == c2 and c3 != c2, f"C: Stufen zu 0,1 s gehalten ({c1}, {c2}, {c3})")
sh.update(t0 + 15.5)
check(ch("mode") == 0 and ch(z["g"]) == 255 and sh.snapshot()["react_test"]["phase"] == "D", "D: Mode 0, hart an")
sh.update(t0 + 20.01)
e0 = ch(z["g"])
sh.update(t0 + 20.06)
e1 = ch(z["g"])
sh.update(t0 + 20.12)
e2 = ch(z["g"])
sh.update(t0 + 22.4)
e3 = ch(z["g"])
check(sh.snapshot()["react_test"]["phase"] == "E" and ch("mode") == 5 and e0 == 222 and e1 == e0 and 150 < e2 < e1 and e3 < 10,
      f"E: wie das Radar, Sprung auf 222, Stufen zu 0,1 s, am Ende fast aus ({e0}, {e1}, {e2}, {e3})")
sh.update(t0 + 25.01)
f0 = ch(z["g"])
sh.update(t0 + 25.15)
f1 = ch(z["g"])
sh.update(t0 + 25.22)
f2 = ch(z["g"])
check(sh.snapshot()["react_test"]["phase"] == "F" and f0 == f1 == 222 and f2 < f1, f"F: Stufen zu 0,2 s ({f0}, {f1}, {f2})")
sh.update(t0 + 31.0)
g_on, g_mode = ch(z["g"]), ch("mode")
sh.update(t0 + 33.0)
g_off = ch(z["g"])
sh.update(t0 + 36.0)
check((g_on, g_mode, g_off) == (255, 5, 0) and ch(z["g"]) == 255 and ch("mode") == 0, "G/H: Ablauf des Radars mit Mode 5 und Mode 0")
sh.update(t0 + 40.5)
check(sh.react is None and wash.values["mode"] == 5, "nach 40 s von selbst aus, Mode wieder 5")
sh.command({"react_test": wash.name})
sh.command({"blackout": True})
sh.update(t0 + 41.0)
check(sh.react is None, "BLACKOUT beendet den Test")
sh.command({"blackout": False})
nogo = [f for f in rig.fixtures if f.locked or f.manual_ok]
bad = 0
for f in nogo:
    try:
        sh.command({"react_test": f.name})
    except ValueError:
        bad += 1
check(bad == len(nogo) and all(f.name not in [x["name"] for x in sh.snapshot()["react_fx"]] for f in nogo), "nie gesperrte Geraete oder Nebel")
sh.command({"blackout": False})
sh.command({"react_test": {"name": wash.name, "phase": "D"}})
tD = sh.react["t0"]
sh.update(tD + 62.2)
check(sh.snapshot()["react_test"]["phase"] == "D" and sh.snapshot()["react_test"]["only"] and ch("mode") == 0 and ch(z["g"]) == 255,
      "ein Muster allein: laeuft weiter")
sh.command({"react_test": {"name": wash.name, "phase": "A"}})
sh.update(sh.react["t0"] + 0.2)
check(sh.snapshot()["react_test"]["phase"] == "A" and ch("mode") == 5, "anderes Muster angetippt")
sh.update(sh.react["t0"] + 301.0)
check(sh.react is None and wash.values["mode"] == 5, "spaetestens nach 5 min aus")
try:
    sh.command({"react_test": {"name": wash.name, "phase": "Z"}})
except ValueError:
    pass
check(sh.react is None, "unbekanntes Muster wird abgelehnt")
# Alle Geraete eines Typs gleichzeitig (30.11.2026: einzeln gingen die Washes, im Radar mit allen vier nicht)
ra = next((a for a in sh.snapshot()["react_all"] if a["name"] == "alle:" + wash.type), None)
check(ra is not None and ra["n"] >= 2, f"Auswahl: alle {ra and ra['n']} gleichzeitig")
mates = [f for f in rig.fixtures if f.type == wash.type and sh.react_ok(f)]
sh.command({"blackout": False})
sh.command({"react_test": ra["name"]})
sh.update(sh.react["t0"] + 20.01)
fr = rig.render_all()[rig.target]
gs = [fr[f.address - 1 + f.map[f.zones()[0]["g"]] - 1] for f in mates]
check(sh.snapshot()["react_test"]["phase"] == "E" and all(g == 222 for g in gs) and all(f.hold_off for f in mates),
      f"alle zugleich: Muster E auf jedem, roh ({gs})")
sh.command({"react_test": None})
check(sh.react is None and not any(f.hold_off for f in mates), "Ende: Haltezeit bei allen wieder an")
try:
    sh.command({"react_test": "alle:gibt_es_nicht"})
    ok = False
except ValueError:
    ok = True
check(ok or sh.react is None, "unbekannter Typ wird abgelehnt")
rf = next(x for x in sh.snapshot()["react_fx"] if x["name"] == wash.name)
check(rf["address"] == wash.address and rf["nr"] == wash.extra.get("nr"), "Auswahl mit Nummer und Startadresse (Wunsch: alle Washes hiessen gleich)")

# ---- Haltezeit dmx_hold (30.11.2026, Ergebnis des Reaktionstests: B leuchtet durch, C geht) ----
check(wash.hold == 0.1, "4in1-Washes: jeder Wert mindestens 0,1 s gehalten")
others = [f for f in rig.fixtures if f.hold == 0]
check(others and all(f.group != "wash" for f in others), "alle anderen Geraete wie bisher (jedes Bild)")
rig2, sh2 = build()
w2 = rig2[wash.name]
z2 = w2.zones()[0]
g_at = lambda: rig2.render_all()[rig2.target][w2.address - 1 + w2.map[z2["g"]] - 1]  # noqa: E731
out = []
for i in range(12):                                     # Rampe in jedem Bild (wie Muster B), Show-Zeit 25 ms je Bild
    rig2.frame_t = 100.0 + i * 0.025
    w2.set(z2["g"], 20 + 10 * i)
    out.append(g_at())
check(out[0] == 20 and out[1] == 20 and out[3] == 20 and out[4] == 60 and out[8] == 100, f"Rampe: Wert 0,1 s gehalten, dann der aktuelle ({out})")
rig2.frame_t = 100.28                                   # innerhalb der Haltezeit seit 100,2
w2.set(z2["g"], 0)
for c in ("r", "b", "uv"):
    if c in z2:
        w2.set(z2[c], 0)
check(g_at() > 0, "auch aus bleibt die Haltezeit stehen (sonst waere ein Blitz zu kurz fuer den Wash)")
rig2.hold_bypass = True
check(g_at() == 0, "BLACKOUT: sofort, ohne Haltezeit")
rig2.hold_bypass = False
w2.hold_off = True
rig2.frame_t = 100.32
w2.set(z2["g"], 77)
check(g_at() == 77, "Reaktionstest prueft roh (ohne Haltezeit)")
js = open(os.path.join(PI, "static", "sm", "debug.js"), encoding="utf-8").read()
check("react_test" in js and 'id="rfx"' in open(os.path.join(PI, "static", "sm", "debug.html"), encoding="utf-8").read(), "DMX-Debugger: Bereich Reaktionstest")

# ---- Washes blitzen mit, bis 5/s (30.11.2026) ----
check(wash.blitz_ok and wash.blitz_max_hz == 5, "Washes blitzen mit (Blitz-Knopf, Strobo-Burst, WOW!), bis 5 pro Sekunde")
check(sh._blitz_skip(wash, 4.0) is False and sh._blitz_skip(wash, 6.7) is True, "bei 4 Hz dabei, bei 6,7 Hz dunkel")
rig3, sh3 = build()
w3 = rig3[wash.name]
g3 = lambda: rig3.render_all()[rig3.target][w3.address - 1 + w3.map[w3.zones()[0]["g"]] - 1]  # noqa: E731
sh3.command({"blitz": True})
sh3.blitz_hz = 2.0
seq = []
for i in range(40):                                   # 1 s mit 2 Blitzen pro Sekunde
    sh3.update(5000.0 + i * 0.025)
    seq.append(g3() > 0)
ons = sum(1 for i in range(1, 40) if seq[i] and not seq[i - 1]) + (1 if seq[0] else 0)
runs = [len(r) for r in "".join("1" if x else "0" for x in seq).split("0") if r]
check(ons >= 2 and min(runs) >= 4, f"Blitz 2/s: der Wash blitzt mit, jeder Blitz mindestens 0,1 s an ({ons} Blitze, an je {runs} Bilder)")
finish("test_reaktionstest")
