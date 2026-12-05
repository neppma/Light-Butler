"""Matrix-Test im DMX-Debugger (02.12.2026, Wunsch von Markus: zwei gedruckte 4x4-Diffusoren vergleichen): zwei Felder in Rot, Gruen,
Blau, Weiss mit vier Helligkeiten und Mustern, roh, Rest schwarz; BLACKOUT, Stopp und 30 min beenden ihn."""
import os

import numpy as np

from _common import PI, build, check, finish

import wled_matrix as wm

rig, sh = build()
sh.matrix = wm.Matrix(dry=False)
m = sh.matrix
m.host = "10.9.9.9"


class Snd:
    sent = errors = 0

    def __init__(self):
        self.d = []

    def send(self, d):
        self.d.append(d)

    def close(self):
        pass


m.sender = Snd()
sh.cfg.set("pm_gamma", 2.2)
sh.update(1000.0)
check(not m.sender.d and m.test is None, "Senden aus, kein Test: nichts geht hinaus")
sh.command({"matrix_test": {}})
sh.update(1000.025)
T = m.test
check(T["pattern"] == "voll" and T["a"]["color"] == "weiss" and len(m.sender.d) == 1, "Start: zwei weisse Felder, sendet auch bei Senden aus")
img = np.frombuffer(m.sender.d[-1], np.uint8)
check(sorted(set(img.tolist())) == [0, 128] and (img == 128).sum() == 2 * 16 * 3, "genau 2 x 16 LEDs mit halbem Wert, roh, Rest schwarz")
check(T["a"]["x"] + 4 <= T["b"]["x"], "Felder liegen nebeneinander")
sh.command({"matrix_test": {"a": {"color": "rot", "level": 100}, "b": {"color": "blau", "level": 25}}})
sh.update(1000.05)
a, b = m.test["a"], m.test["b"]
check(tuple(m.last[a["y"], a["x"]]) == (255, 0, 0) and tuple(m.last[b["y"], b["x"]]) == (0, 0, 64), "Farbe und Helligkeit je Feld")
on = {}
for p in wm.TEST_PATTERNS:
    sh.command({"matrix_test": {"pattern": p, "a": {"color": "weiss", "level": 100}}})
    sh.update(1000.1)
    f = m.last[a["y"]:a["y"] + 4, a["x"]:a["x"] + 4]
    on[p] = int((f.max(axis=2) > 0).sum())
check(on == {"voll": 16, "schach": 8, "zelle": 1, "spalten": 8, "farben": 16, "stufen": 16}, f"Muster ({on})")
check([int(v) for v in f[0, :, 0]] == [64, 128, 191, 255], "vier Stufen nebeneinander")
sh.command({"matrix_test": {"a": {"x": 999, "y": -5}}})
check(m.test["a"]["x"] == 28 and m.test["a"]["y"] == 0, "Lage bleibt auf der Matrix")
bad = 0
for d in ({"pattern": "x"}, {"a": {"color": "lila"}}, {"a": {"level": 33}}, {"a": {"x": "1"}}, {"a": 5}, "x"):
    try:
        sh.command({"matrix_test": d})
    except (ValueError, TypeError):
        bad += 1
check(bad == 6 and m.test["a"]["x"] == 28, f"falsche Angaben werden abgelehnt ({bad})")
sh.command({"matrix_test": None})
sh.update(1000.2)
check(m.test is None and not any(m.sender.d[-1]) and not m.was_on, "Stopp: Matrix schwarz, danach wieder wie eingestellt (aus)")
sh.command({"matrix_test": {}})
sh.command({"blackout": True})
sh.update(1000.3)
check(m.test is None, "BLACKOUT beendet den Test")
sh.command({"blackout": False})
sh.command({"matrix_test": {}})
sh.update(1000.3 + wm.TEST_S + 1)
check(m.test is None, "nach 30 min von selbst aus")
m2 = wm.Matrix(dry=True)
m2.set_test({}, sh.cfg, 5.0)
m2.sender = Snd()
m2.preview_until = 99
m2.tick({"t": 6.0}, sh.cfg)
check(not m2.sender.d and m2.last.any(), "Trockenlauf: nur Vorschau")
html = open(os.path.join(PI, "static", "sm", "debug.html"), encoding="utf-8").read()
check('id="mtest"' in html and "matrix_test" in open(os.path.join(PI, "static", "sm", "debug.js"), encoding="utf-8").read(), "Bereich im DMX-Debugger")
finish("test_matrix_test")
