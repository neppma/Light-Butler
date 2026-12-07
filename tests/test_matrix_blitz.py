"""Pixel-Matrix bei STROBE und Sonnenbrille (06.12.2026, Rueckmeldung Markus: bei STROBE blieb die Matrix beim Muster, bei
Sonnenbrille nur schwach weiss). STROBE: weiss im selben Bild wie das Licht, hart; ohne Strobe-Erlaubnis hoechstens 2 Blitze/s.
Sonnenbrille: voll weiss bis zur Matrix-Helligkeit. BLACKOUT: schwarz. WOW!: je Prozent wilder und heller, Blitze wie das Licht,
am Ende voll weiss."""
import numpy as np

from _common import build, check, finish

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
sh.cfg.set("pm_on", 1.0)
sh.cfg.set("pm_bright", 1.0)
t = 1000.0
for _ in range(40):
    sh.update(t)
    t += 0.025


def run(n):
    global t
    vals, lit = [], []
    for _ in range(n):
        sh.update(t)
        t += 0.025
        img = np.frombuffer(m.sender.d[-1], np.uint8)
        vals.append((int(img.min()), int(img.max())))
        lit.append(sh.mx_flash)
    return vals, lit


# Sonnenbrille: voll weiss
sh.override = "allbright"
v, _ = run(10)
check(v[-1] == (255, 255), f"Sonnenbrille: alle LEDs voll weiss ({v[-1]})")
sh.cfg.set("pm_bright", 0.5)
v, _ = run(3)
check(v[-1] == (128, 128), f"Sonnenbrille: Matrix-Helligkeit bleibt Obergrenze ({v[-1]})")
sh.cfg.set("pm_bright", 1.0)
sh.override = None

# STROBE mit Erlaubnis: weiss im selben Bild wie das Licht
sh.strobe = True
sh.command({"blitz": True})
v, lit = run(80)
check(all((a == b == (255 if l else 0)) for (a, b), l in zip(v, lit) if l is not None), "STROBE: Matrix ganz weiss/schwarz im selben Bild wie das Licht")
rises = sum(1 for i in range(1, len(v)) if v[i][0] == 255 and v[i - 1][0] == 0)
check(rises >= 5, f"STROBE mit Erlaubnis: blitzt mehrmals in 2 s ({rises})")

# ohne Erlaubnis hoechstens 2 Blitze/s
sh.strobe = False
sh.blitz_hz = 10.0
v, lit = run(160)
rises = [i for i in range(1, len(v)) if v[i][0] == 255 and v[i - 1][0] == 0]
gaps = [b - a for a, b in zip(rises, rises[1:])]
check(rises and min(gaps) >= 20, f"ohne Erlaubnis: Abstand mindestens 0,5 s ({gaps})")

# BLACKOUT: schwarz, auch bei STROBE
sh.override = "blackout"
v, _ = run(10)
check(all(x == (0, 0) for x in v), "BLACKOUT: Matrix schwarz trotz STROBE")
sh.override = None
sh.command({"blitz": False})
v, lit = run(5)
check(all(x is None for x in lit), "STROBE aus: Matrix zeigt wieder das Muster")

# WOW!: Muster immer heller, Blitze (ganze Matrix gleich hell) im Takt des Lichts, am Ende Dauerweiss; ohne Erlaubnis <= 2/s
for perm in (True, False):
    sh.strobe = perm
    sh.command({"build": True})
    rows = []
    for _ in range(int(8 / 0.025)):
        sh.build_seen = t
        sh.update(t)
        t += 0.025
        img = np.frombuffer(m.sender.d[-1], np.uint8)
        wv = sh.mx_wow
        rows.append((wv["p"], wv["on"], wv["solid"], int(img.min()), int(img.max()), float(img.mean())))
    sh.command({"build": False})
    sh.update(t); t += 0.025
    tag = "mit" if perm else "ohne"
    pat = [(p, mean) for p, on, solid, mn, mx, mean in rows if not on and 0 < p < 1]
    lo = [x for p, x in pat if p < 0.25]
    hi = [x for p, x in pat if 0.45 < p < 0.8]
    check(lo and hi and sum(hi) / len(hi) > 1.3 * sum(lo) / len(lo), f"WOW! {tag} Erlaubnis: Muster wird heller ({sum(lo)/max(1,len(lo)):.0f} -> {sum(hi)/max(1,len(hi)):.0f})")
    check(rows[-1][2] and rows[-1][3] == 255, f"WOW! {tag} Erlaubnis: am Ende voll weiss")
    flash = [i for i, r in enumerate(rows) if not r[2] and r[3] == r[4] and r[3] > 100]
    check(all(rows[i][1] for i in flash), f"WOW! {tag} Erlaubnis: weisse Blitze nur, wenn das Licht blitzt")
    rises = [i for i in flash if i - 1 not in flash]
    lv = [rows[i][3] for i in rises]
    check(len(rises) >= 3 and lv[-1] > lv[0], f"WOW! {tag} Erlaubnis: blitzt weiss, immer heller ({lv})")
    if not perm:
        g = [b - a for a, b in zip(rises, rises[1:])]
        check(min(g) >= 20, f"WOW! ohne Erlaubnis: Abstand mindestens 0,5 s ({g})")
v, lit = run(3)
check(sh.mx_wow is None and v[-1][0] < 255, "WOW! aus: wieder das Muster")
finish("test_matrix_blitz")
