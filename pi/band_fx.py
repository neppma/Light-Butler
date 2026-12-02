#!/usr/bin/env python3
"""
band_fx.py - eigene Effekte fuer das Effektband, LED fuer LED per DDP (02.12.2026, Wunsch von Markus: statt der WLED-Presets,
in den Farben der Show, mit dem Takt der Show).

Die Automatik, Knoepfe, Szenen und Shows waehlen weiter eine Preset-Nummer; EFFECT_OF uebersetzt sie in einen eigenen Effekt.
Helligkeit, BLACKOUT, Gruppen-Regler, Blitz und Testpuls kommen aus dem Dimmer, den die Show fuer das Band rechnet.
Einstellung band_on (Standard aus): aus = WLED-Presets wie bisher. BandFx ist reine Rechnung, Band verbindet sie mit der Show.
"""
import base64
import collections
import math
import random
import threading
import time

import numpy as np

import radar
from wled_matrix import DdpSender, gap_s, hsv_arr

EFFECTS = ["auto", "flaeche", "wolken", "sterne", "pegel", "welle", "takt", "scanner", "karussell", "aufbau", "explosion",
           "regen", "feuer", "regenbogen", "spektrum", "baelle", "disco", "gewitter", "pingpong", "spirale",
           "zusammenprall", "feuerwerk", "wirbel", "farbsturz", "wandwechsel"]   # neue hinten
# Bilder fuer den Drop in AUTO: zufaellig, nie zweimal dasselbe hintereinander, DROP_S lang
DROPS = ["explosion", "zusammenprall", "feuerwerk", "wirbel", "farbsturz", "wandwechsel"]
DROP_S = 4.0
LABELS = ["Auto", "Farbfläche", "Farbwolken", "Sternenhimmel", "Pegel", "Welle", "Taktpuls", "Scanner", "Karussell", "Aufbau", "Explosion",
          "Regen", "Feuer", "Regenbogen", "Spektrum", "Bälle", "Disco", "Gewitter", "Pingpong", "Spirale",
          "Zusammenprall", "Feuerwerk", "Wirbel", "Farbsturz", "Wandwechsel"]
# Preset-Nummer der Show -> (Effekt, feste Farben oder None = Farben der Show)
RED, GREEN, BLUE, WHITE, GOLD = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (1.0, 1.0, 1.0), (1.0, 0.55, 0.0)
EFFECT_OF = {
    1: ("flaeche", [RED, WHITE, RED]), 2: ("scanner", None), 3: ("sterne", None), 4: ("feuer", "fire"), 5: ("feuerwerk", None),
    6: ("pegel", None), 7: ("baelle", None), 8: ("gewitter", None), 9: ("regen", None), 10: ("wolken", None), 11: ("wolken", None),
    12: ("baelle", None), 13: ("regenbogen", "rainbow"), 14: ("regen", None), 15: ("pingpong", None),
    16: ("wolken", [RED, GREEN, GOLD]), 17: ("spektrum", None), 18: ("pegel", None), 19: ("pegel", None), 20: ("baelle", None),
    21: ("wolken", None), 22: ("wolken", None), 23: ("spirale", None), 24: ("welle", None), 25: ("welle", None),
    26: ("wolken", None), 27: ("takt", [RED]), 28: ("takt", None), 29: ("flaeche", [BLUE]), 30: ("welle", None),
    31: ("flaeche", [RED]), 32: ("takt", None), 33: ("pingpong", None), 34: ("flaeche", [GREEN]), 35: ("weiss", None),
    36: ("wolken", None), 37: ("sterne", None), 38: ("karussell", None), 39: ("disco", "multi"),
}


def effect_of(pid):
    return EFFECT_OF.get(int(pid), ("wolken", None))


class BandFx:
    """Rechnet die Farben aller LEDs (n, 3), Werte 0..1. pos: je LED (Stueck, Lage 0..1 am Stueck, x, y in m) oder None (dunkel)."""

    def __init__(self, seed=11):
        self.rng = np.random.default_rng(seed)
        self.rnd = random.Random(seed)
        self.clk = self.clk_to = 0.0
        self.pulse, self.last_pulse, self.last_trig, self.last_beat = 0.0, -1e9, -1e9, -1e9
        self.ptime = 0.0
        self.lim = {}                                    # Name -> [Wert, steigt gerade, Zeit des letzten Anstiegs]
        self.bolts = []                                  # (Start, Lage, Breite)
        self.ping_n, self.ping_t, self.ping_beat = 0, -1e9, -1e9
        self.wall, self.wall_to = 0.0, 0.0
        self.disco_hue, self.disco_v, self.disco_to = None, None, None
        self.waves = []                                  # (Start, Lage 0..1, Farbversatz)
        self.state, self.state_t = "", -1e9
        self.layout([])

    def layout(self, pos):
        n = len(pos)
        self.n = n
        self.live = np.array([p is not None for p in pos], bool)
        z = [p if p is not None else (0, 0.0, 0.0, 0.0) for p in pos]
        self.piece = np.array([p[0] for p in z], int)
        self.u = np.array([p[1] for p in z], float)
        self.x = np.array([p[2] for p in z], float)
        self.y = np.array([p[3] for p in z], float)
        if n and self.live.any():
            lo, hi = self.x[self.live].min(), self.x[self.live].max()
            cx, cy = (lo + hi) / 2, (self.y[self.live].min() + self.y[self.live].max()) / 2
            self.wx = (self.x - lo) / max(0.01, hi - lo)  # 0..1 quer durch den Raum, an allen Waenden gleich
            self.ring = np.mod(np.arctan2(self.y - cy, self.x - cx) / (2 * math.pi), 1.0)
            if np.ptp(self.y[self.live]) < 0.2:           # nur eine Wand: im Kreis = laengs
                self.ring = self.wx
        else:
            self.wx = self.ring = np.zeros(n)
        self.stars = np.zeros(n)
        self.star_hue = np.zeros(n)

    def color(self, s, hue, v, pal=None):
        mode = pal if pal in ("rainbow", "multi") else s.get("cmode", "hue")
        if isinstance(pal, list):
            k = np.mod(hue, 1.0) * len(pal)
            c = np.array(pal)
            return c[k.astype(int) % len(pal)] * v[:, None]
        if mode == "white":
            return np.repeat(v[:, None], 3, axis=1)
        if mode == "uv":
            return hsv_arr(np.full(self.n, 0.78), 1.0, v * 0.6)
        if mode == "multi":
            hue = hue + 0.6 * self.wx
        elif mode == "rainbow":
            hue = hue + self.ring + s["t"] * 0.05
        return hsv_arr(s.get("hue", 0.0) + hue, np.ones(self.n), v)

    def clock(self, s):
        t, dt = s["t"], s.get("dt", 0.025)
        if s.get("beat") or (s.get("kick") and not s.get("bpm")):
            self.clk_to += 1.0
            self.last_beat = t
            if t - self.last_pulse >= gap_s(s.get("strobe")) - 1e-6:
                self.pulse, self.last_pulse = 1.0, t
        elif t - self.last_beat > 2.0:
            self.clk_to += dt * 0.4
        self.clk += (self.clk_to - self.clk) * (1 - math.exp(-dt / 0.12))
        self.pulse *= math.exp(-dt / 0.22)
        self.ptime += dt * (0.3 + 0.7 * s.get("level", 0.0))
        tgt = min(1.0, max(0.0, 0.25 * s.get("level", 0.0) + 0.75 * max(s.get("bass", 0.0), 0.6 * s.get("mid", 0.0))))
        self.lvl = self._limit("lvl", tgt, s)
        if s.get("state") != self.state:
            self.state, self.state_t = s.get("state"), t

    def _limit(self, key, tgt, s):
        """Pegel mit Blitzgrenze: ohne Strobe-Erlaubnis hoechstens 2 Anstiege pro Sekunde, schnell auf, langsam ab."""
        v = self.lim.setdefault(key, [0.0, False, -1e9])
        t, dt = s["t"], s.get("dt", 0.025)
        if tgt > v[0] + 0.08 and not v[1]:
            if t - v[2] >= gap_s(s.get("strobe")) - 1e-6:
                v[1], v[2] = True, t
        elif tgt <= v[0] + 0.02:
            v[1] = False
        if tgt <= v[0] or v[1]:
            v[0] += (tgt - v[0]) * (1 - math.exp(-dt / (0.05 if tgt > v[0] else 0.3)))
        return v[0]

    def _trig(self, s):
        if s["t"] - self.last_trig < gap_s(s.get("strobe")) - 1e-6:
            return False
        self.last_trig = s["t"]
        return True

    # ---- Effekte ---------------------------------------------------------------------------------
    def flaeche(self, s, pal=None):
        v = np.full(self.n, 0.85 + 0.15 * math.sin(self.ptime * 1.2))
        return self.color(s, self.wx * 0.999 if isinstance(pal, list) else np.zeros(self.n), v, pal)

    def wolken(self, s, pal=None):
        p = self.ptime
        a = np.sin(self.wx * 5.1 + p * 0.9) + np.sin(self.wx * 9.7 - p * 0.6 + self.piece * 1.7) + np.sin(self.ring * 12.6 + p * 0.5)
        v = np.clip(0.5 + 0.17 * a + 0.12 * self.pulse, 0.05, 1.0)
        if isinstance(pal, list):
            return self.color(s, self.wx * 1.5 + p * 0.08, v, pal)
        return self.color(s, 0.05 * a, v, pal)

    def sterne(self, s, pal=None):
        dt = s.get("dt", 0.025)
        self.stars *= math.exp(-dt / 0.7)
        k = 0.15 + 0.5 * s.get("level", 0.0)
        new = self.rng.random(self.n) < dt * k * 0.6     # einzelne LEDs, ueber die Zeit verteilt: kein gemeinsames Blitzen
        self.stars[new] = self.rng.uniform(0.5, 1.0, int(new.sum()))
        self.star_hue[new] = self.rng.uniform(-0.06, 0.06, int(new.sum()))
        return np.maximum(self.color(s, np.zeros(self.n), np.full(self.n, 0.05), pal), self.color(s, self.star_hue, self.stars, pal))

    def pegel(self, s, pal=None):
        d = np.abs(self.u - 0.5) * 2                      # von der Mitte jedes Stuecks nach aussen
        edge = self.lvl
        v = np.clip((edge - d) / 0.04 + 0.5, 0, 1) * (0.45 + 0.55 * d / max(0.05, edge))
        return self.color(s, -0.22 * d, np.clip(v + 0.03, 0, 1), pal)

    def welle(self, s, pal=None):
        t = s["t"]
        if (s.get("beat") or (s.get("kick") and not s.get("bpm"))) and self._trig(s):
            self.waves.append((t, self.rnd.uniform(0.2, 0.8), self.rnd.uniform(-0.08, 0.08)))
        life = max(0.9, 2.4 * (60.0 / s["bpm"] if s.get("bpm") else 0.5))
        self.waves = [w for w in self.waves if 0 <= t - w[0] < life][-6:]
        v, h = np.full(self.n, 0.06), np.zeros(self.n)
        for t0, c, ho in self.waves:
            a = (t - t0) / life
            g = (1 - a) * np.exp(-((np.abs(self.wx - c) - a * 0.9) / 0.05) ** 2)
            h = np.where(g > v, ho + 0.12 * a, h)
            v = np.maximum(v, g)
        return self.color(s, h, v, pal)

    def takt(self, s, pal=None):
        stripes = 0.5 + 0.5 * np.sin(2 * math.pi * (self.wx * 3 - self.clk * 0.5))
        v = (0.12 + 0.35 * stripes) + (0.2 + 0.33 * stripes) * self.pulse
        return self.color(s, 0.08 * stripes if not isinstance(pal, list) else np.zeros(self.n), np.clip(v, 0, 1), pal)

    def scanner(self, s, pal=None):
        c = 0.5 - 0.5 * math.cos(math.pi * self.clk / 2)  # in zwei Schlaegen quer durch den Raum
        d = np.abs(self.wx - c)
        back = np.abs(self.wx - (1 - c))
        v = np.exp(-(d / 0.045) ** 2) + 0.35 * np.exp(-(d / 0.14) ** 2)
        w = 0.45 * np.exp(-(back / 0.04) ** 2)
        return np.clip(self.color(s, np.zeros(self.n), np.clip(v, 0, 1), pal) + self.color(s, np.full(self.n, 0.33), w, pal), 0, 1)

    def karussell(self, s, pal=None):
        k = np.mod(self.ring * 3 - self.clk / 8.0, 1.0)    # drei Lichter im Kreis, Schweif dahinter
        v = np.exp(-(1.0 - k) * 4.5)
        return self.color(s, self.ring * 0.3, 0.04 + 0.96 * v, pal)

    def aufbau(self, s, pal=None):
        p = min(1.0, max(0.0, s.get("build_p", 0.0)))
        d = np.minimum(self.u, 1 - self.u) * 2             # 0 an den Enden, 1 in der Mitte
        edge = p * 1.05
        fill = np.clip((edge - d) / 0.05 + 0.5, 0, 1)
        run = 0.5 + 0.5 * np.sin(2 * math.pi * (d * 4 - self.clk * 0.5))
        v = fill * (0.25 + 0.35 * p + (0.15 + 0.25 * p) * run)
        return self.color(s, -0.1 * d, np.clip(v, 0, 1), pal)

    def explosion(self, s, pal=None):
        age = self._age(s)
        d = np.abs(self.wx - 0.5) * 2
        a = min(1.0, age / 0.7)
        front = np.exp(-((d - a) / 0.12) ** 2) * (1 - 0.5 * a)
        glow = np.where(d < a, 0.5 * math.exp(-age / 1.5), 0.0)
        return np.maximum(self.color(s, 0.1 * d, np.clip(front + glow, 0, 1), pal), self.welle(s, pal))

    @staticmethod
    def _age(s):
        """Zeit seit dem Drop; ohne Drop (Probe, von Hand gewaehlt) laeuft das Bild alle DROP_S von vorne."""
        return s["drop_age"] if s.get("drop_age") is not None else s["t"] % DROP_S

    def zusammenprall(self, s, pal=None):
        age = self._age(s)
        a = min(1.0, age / 0.7)
        p = 0.5 * a * a
        d = np.minimum(self.wx, 1 - self.wx)
        run = np.where(d <= p, np.exp(-(p - d) / 0.09), np.exp(-((d - p) / 0.012) ** 2)) * (1.0 if a < 1 else math.exp(-(age - 0.7) / 0.25))
        hit = 0.0
        if a >= 1.0:
            r = (age - 0.7) / 0.9
            hit = np.exp(-((np.abs(self.wx - 0.5) * 2 - r) / 0.1) ** 2) * max(0.0, 1 - 0.6 * r) + 0.35 * math.exp(-(age - 0.7) / 0.9)
        return np.maximum(self.color(s, 0.15 * d, np.clip(np.maximum(run, hit), 0, 1), pal), 0.8 * self.welle(s, pal))

    def feuerwerk(self, s, pal=None):
        age = self._age(s)
        v, hue = np.full(self.n, 0.03), np.zeros(self.n)
        for k in range(int(age / 0.55) + 1):              # alle 0,55 s platzt eine Kugel (unter der Blitzgrenze)
            b = age - k * 0.55
            if b > 1.4:
                continue
            c = (0.21 + k * 0.618) % 1.0
            pc = k % (int(self.piece.max()) + 1 if self.n else 1)
            d = np.abs(self.wx - c)
            r = 0.16 * (1 - math.exp(-b / 0.25))
            g = (np.exp(-((d - r) / 0.02) ** 2) + 0.6 * np.exp(-(d / 0.02) ** 2) * math.exp(-b / 0.1)) * math.exp(-b / 0.45)
            g = np.clip(g * (0.5 + 0.5 * self._noise(self.u * 220 + k * 9)) * np.where(self.piece == pc, 1.0, 0.35), 0, 1)
            hue = np.where(g > v, (k * 0.23) % 1.0 * 0.6, hue)
            v = np.maximum(v, g)
        return self.color(s, hue, v, pal)

    def wirbel(self, s, pal=None):
        age = self._age(s)
        arms, turns = (2, 3.2) if s.get("strobe") else (1, 2.5)   # ohne Strobe-Erlaubnis hoechstens 2 Durchgaenge pro Sekunde je Stelle
        turn = turns * (1 - math.exp(-age / 1.3))
        k = np.mod(self.ring * arms - turn * arms, 1.0)
        v = np.exp(-(1.0 - k) * 3.5) * (0.45 + 0.55 * math.exp(-age / 2.5))
        return self.color(s, 0.25 * k, np.clip(v, 0, 1), pal)

    def farbsturz(self, s, pal=None):
        age = self._age(s)
        out = self.color(s, np.zeros(self.n), np.full(self.n, 0.15), pal)
        for k, (t0, h, sgn) in enumerate(((0.0, 0.33, 1), (1.3, 0.6, -1), (2.6, 0.0, 1))):
            b = age - t0
            if b <= 0:
                continue
            x = self.wx if sgn > 0 else 1 - self.wx
            front = b / 0.8
            behind = np.clip((front - x) / 0.03, 0, 1)
            lead = np.exp(-((x - front) / 0.04) ** 2)
            c = self.color(s, np.full(self.n, h), np.clip(0.3 + 0.3 * math.exp(-b / 1.0) + 0.5 * lead, 0, 1), pal)
            m = np.maximum(behind, lead)[:, None]
            out = out * (1 - m) + c * m
        return out

    def wandwechsel(self, s, pal=None):
        if (s.get("beat") or (s.get("kick") and not s.get("bpm"))) and self._trig(s):
            self.wall_to = 1.0 - self.wall_to
        self.wall += (self.wall_to - self.wall) * (1 - math.exp(-s.get("dt", 0.025) / 0.06))
        side = (self.piece % 2).astype(float) if self.n and self.piece.max() > 0 else (self.wx > 0.5).astype(float)
        on = side * self.wall + (1 - side) * (1 - self.wall)
        v = 0.06 + 0.8 * on * (0.75 + 0.25 * np.sin(self.wx * 18 - self.ptime * 5))
        return self.color(s, 0.3 * side, np.clip(v, 0, 1), pal)

    def regen(self, s, pal=None):
        v = np.full(self.n, 0.03)
        p = self.ptime * 0.35
        for k in range(9):                                # neun Tropfen je Stueck, jeder mit eigenem Tempo und Schweif
            sp, ph = 0.6 + 0.09 * ((k * 7) % 9), (k * 0.618) % 1.0
            head = np.mod(p * sp + ph + 0.37 * self.piece, 1.25)
            d = head - self.u
            v = np.maximum(v, np.where(d >= 0, np.exp(-d / 0.05), 0.0) * (0.55 + 0.45 * ((k * 5) % 9) / 8.0))
        return self.color(s, 0.06 * np.sin(self.u * 9), v, pal)

    @staticmethod
    def _noise(x):
        i = np.floor(x)
        f = x - i
        f = f * f * (3 - 2 * f)
        h = lambda q: np.mod(np.sin(q * 127.1 + 11.7) * 43758.5453, 1.0)     # noqa: E731
        return h(i) * (1 - f) + h(i + 1) * f

    def feuer(self, s, pal=None):
        t = self.ptime * 2.2
        x = self.u * 26 + self.piece * 91
        a = 0.6 * self._noise(x + t * 0.7 + 3 * np.sin(t * 0.3)) + 0.4 * self._noise(x * 2.3 - t * 1.9)
        a = np.clip((a - 0.25) * 1.5 * (0.75 + 0.25 * s.get("level", 0.0)), 0, 1)
        if pal == "fire":
            return np.stack([np.clip(a * 1.7, 0, 1), np.clip(a * 1.3 - 0.35, 0, 1) * 0.75, np.clip(a * 2 - 1.75, 0, 1) * 0.4], axis=1)
        return self.color(s, 0.09 * a, np.clip(a * 1.2, 0, 1), pal)

    def regenbogen(self, s, pal=None):
        h = self.ring if np.ptp(self.ring) > 0 else self.wx
        return hsv_arr(h - self.ptime * 0.07, np.ones(self.n), np.full(self.n, 0.75 + 0.2 * self.pulse))

    def spektrum(self, s, pal=None):
        z = np.minimum((self.u * 3).astype(int), 2)
        d = np.abs(np.mod(self.u * 3, 1.0) - 0.5) * 2      # je Drittel aus der Mitte: Bass, Mitten, Hoehen
        lv = np.array([self._limit("b%d" % i, min(1.0, max(0.0, s.get(k, 0.0))), s) for i, k in enumerate(("bass", "mid", "high"))])
        e = lv[z]
        v = np.clip((e - d) / 0.08 + 0.5, 0, 1) * (e > 0.02) * (0.6 + 0.4 * (1 - d))
        return self.color(s, np.array([0.0, 0.16, 0.36])[z], np.clip(v + 0.02, 0, 1), pal)

    def baelle(self, s, pal=None):
        out = np.zeros((self.n, 3))
        for k in range(6):
            c = np.abs(np.mod(self.clk / (2.0 + 0.5 * k) + k * 0.31 + 0.5 * self.piece, 2.0) - 1.0)
            v = np.exp(-((self.u - c) / 0.022) ** 2)
            out = np.maximum(out, self.color(s, np.full(self.n, k / 6.0 * (1.0 if s.get("cmode") == "multi" else 0.45)), v, pal))
        return out

    def disco(self, s, pal=None):
        cells = np.minimum((self.u * 18).astype(int), 17) + 18 * self.piece
        m = int(cells.max()) + 1 if self.n else 1
        if self.disco_to is None or len(self.disco_to) != m:
            self.disco_hue, self.disco_v, self.disco_to = self.rng.random(m), np.zeros(m), self.rng.random(m)
        if (s.get("beat") or (s.get("kick") and not s.get("bpm"))) and self._trig(s):
            self.disco_hue = self.rng.random(m)
            self.disco_to = self.rng.permutation(np.linspace(0.0, 1.0, m)) ** 1.5      # Summe bleibt gleich: kein gemeinsames Blitzen
        self.disco_v += (self.disco_to - self.disco_v) * (1 - math.exp(-s.get("dt", 0.025) / 0.09))
        return self.color(s, (self.disco_hue * 0.5)[cells], self.disco_v[cells], pal)

    def gewitter(self, s, pal=None):
        t = s["t"]
        if (s.get("beat") or s.get("kick")) and self.rnd.random() < 0.45 and self._trig(s):
            self.bolts.append((t, self.rnd.random(), self.rnd.uniform(0.05, 0.16)))
        self.bolts = [b for b in self.bolts if 0 <= t - b[0] < 0.8][-4:]
        p = self.ptime
        bg = 0.07 + 0.05 * np.sin(self.wx * 6 + p * 0.7) + 0.03 * np.sin(self.wx * 15 - p)
        f = self.color(s, np.zeros(self.n), np.clip(bg, 0, 1), pal)
        for t0, c, w in self.bolts:
            jag = 0.6 + 0.4 * self._noise(self.u * 60 + t0 * 7)
            v = np.exp(-((self.wx - c) / w) ** 2) * jag * math.exp(-(t - t0) / 0.18)
            f = np.maximum(f, v[:, None] * np.array([0.85, 0.9, 1.0]))
        return f

    def pingpong(self, s, pal=None):
        t = s["t"]
        if int(self.clk_to) != self.ping_n:               # je Schlag zur anderen Wand
            self.ping_n, self.ping_beat, self.ping_t = int(self.clk_to), self.ping_t, t
        n = self.ping_n
        pieces = int(self.piece.max()) + 1 if self.n else 1
        place = lambda k: 0.5 + 0.42 * math.sin(k * 0.9)  # noqa: E731  wandert dabei durch den Raum
        out = np.zeros(self.n)
        for k, age, g in ((n, t - self.ping_t, 1.0), (n - 1, t - self.ping_beat, 0.5)):
            c = place(k)
            on = (self.piece == k % pieces) if pieces > 1 else np.ones(self.n, bool)
            d = np.abs(self.wx - c)
            ball = np.exp(-(d / 0.035) ** 2) * math.exp(-min(age, 5.0) / 0.6)
            ring = np.exp(-((d - min(age, 5.0) * 0.35) / 0.02) ** 2) * math.exp(-min(age, 5.0) / 0.35) * 0.5
            out = np.maximum(out, on * g * np.maximum(ball, ring))
        return np.maximum(self.color(s, np.zeros(self.n), np.full(self.n, 0.03), pal), self.color(s, np.full(self.n, 0.0), out, pal))

    def spirale(self, s, pal=None):
        ph = self.ring * 2 + self.wx * 1.5 - self.clk / 6.0
        a = (0.5 + 0.5 * np.sin(2 * math.pi * ph)) ** 5
        b = (0.5 + 0.5 * np.sin(2 * math.pi * (ph + 0.5) + 1.2)) ** 9
        return np.maximum(self.color(s, 0.06 * a, 0.03 + 0.9 * a, pal), self.color(s, np.full(self.n, 0.3), 0.6 * b, pal))

    def render(self, s, effect, pal=None):
        self.clock(s)
        if effect == "weiss":
            f = np.ones((self.n, 3))
        else:
            f = getattr(self, effect if effect in EFFECTS[1:] else "wolken")(s, pal)
        return f * self.live[:, None]


def demo_state(t, effect):
    """Kuenstliche Musik fuer die Probe auf der Seite (120 BPM), ohne Wirkung auf die Show."""
    cyc = t % 12.0
    ph = (t * 2) % 1.0
    k = math.exp(-ph * 4)
    st = {"aufbau": "build", "explosion": "drop"}.get(effect, "normal")
    return {"bpm": 120.0, "level": 0.55 + 0.2 * k, "bass": 0.35 + 0.6 * k, "mid": 0.4, "high": 0.3, "state": st,
            "build_p": (cyc % 6.0) / 6.0}


class Band:
    """Ein Effektband: Lage der LEDs, WLED-Segmente, Versand, Vorschau."""
    RETRY_S, CHECK_S = 30.0, 60.0

    def __init__(self, name, host, dry=True, get=None, post=None, guard_sleep=None):
        self.name, self.host, self.dry = name, host, dry
        self.fx, self.demo = BandFx(), BandFx(seed=5)
        self.items, self.get, self.post, self.guard_sleep = {}, get, post, guard_sleep
        self.strip, self.known = self._strip({}), False  # known: LED-Zahl vom WLED gelesen
        self.guard, self.sender = None, None
        self.ready, self.err, self.warn, self.busy = False, "", "", False
        self.next_try = self.next_check = 0.0
        self.preview_until, self.last, self.effect = 0.0, None, ""
        self.demo_t = 0.0
        self.hold = None
        self.drop_fx, self.drop_t, self.was_drop = "", -1e9, False
        self.rnd = random.Random(23)
        self._dq = collections.deque()
        self.lock = threading.Lock()
        self.set_items({})

    def _strip(self, items):
        class Mid:
            cx, cy = 4.0, 2.5
        return radar.PixelStrip(self.name, self.host, items, Mid(), self.get)

    def set_items(self, items):
        """Stuecke aus dem Raumplan. Ohne Plan: ein gerades Band."""
        self.items = items or {self.name: {"x": 4.0, "y": 4.9, "rot": 0.0, "len": 8.0}}
        st = self._strip(self.items)
        old = self.strip
        if self.known:
            st.count, st.segs, st.shift = old.count, old.segs, old.shift
        else:                                  # noch nicht gelesen (Vorschau): aus dem Einmessen, sonst geschaetzt
            px = [it[k] for it in st.items for k in ("px0", "px1") if isinstance(it.get(k), int)]
            st.count = max(px) + 1 if px else 300 * len(st.items)
            m = len(st.items)
            st.segs = [(i * st.count // m, (i + 1) * st.count // m) for i in range(m)]
        st.layout()
        self.strip = st
        self.fx.layout(st.pos)
        self.demo.layout(st.pos)

    # ---- WLED (eigener Faden, wartet nie in der Show) ---------------------------------------------
    def _open(self):
        try:
            saved = self.guard.saved if self.guard is not None else None
            g = self.guard or radar.SegGuard(self.host, self.get, self.post, self.guard_sleep)
            st = self._strip(self.items)
            st.guard = g
            st.fetch()
            if saved and g.saved is not None:
                g.saved = saved                           # die urspruenglichen Werte behalten, nicht die schon schlichten
            self.guard = g
            if st.err or not st.ready:
                raise ValueError(st.err or "nicht lesbar")
            now_st = g.get(f"http://{self.host}/json/state")  # Spiegelung wirklich aus? sonst lieber die Presets
            if g._mixed([x for x in now_st.get("seg") or [] if isinstance(x, dict) and "id" in x]):
                raise ValueError("WLED behaelt Spiegelung/Umkehrung der Segmente")
            with self.lock:
                self.strip, self.warn, self.err, self.known = st, st.warn, "", True
                self.fx.layout(st.pos)
                self.demo.layout(st.pos)
            self.ready = True
            self.next_check = time.monotonic() + self.CHECK_S
        except Exception as e:                            # noqa: BLE001  dann bleibt das Band bei den Presets
            self.ready, self.err = False, str(e)[:120] or "Fehler"
            self.next_try = time.monotonic() + self.RETRY_S
        self.busy = False

    def _check(self):
        """Neustart des WLED erkennen: Segmente wieder gespiegelt -> neu schlicht stellen; nicht erreichbar -> Presets."""
        try:
            st = self.guard.get(f"http://{self.host}/json/state")
            if self.guard._mixed([x for x in st.get("seg") or [] if isinstance(x, dict) and "id" in x]):
                self._open()
                return
            self.next_check = time.monotonic() + self.CHECK_S
        except Exception as e:                            # noqa: BLE001
            self.ready, self.err = False, str(e)[:120] or "nicht erreichbar"
            self.next_try = time.monotonic() + self.RETRY_S
        self.busy = False

    def run(self, want, other):
        """Je Bild: oeffnen, pruefen oder beenden. other = Radar/Einmessen benutzt das Band gerade."""
        if self.dry or self.busy:
            return
        now = time.monotonic()
        if not want:
            if (self.ready or self.guard is not None) and not other:
                self.close()
            self.err = ""
            return
        if other:
            return
        if not self.ready and now >= self.next_try:
            self.busy = True
            threading.Thread(target=self._open, daemon=True).start()
        elif self.ready and now >= self.next_check:
            self.busy = True
            threading.Thread(target=self._check, daemon=True).start()

    def takes_over(self, want):
        """Art-Net an dieses Band pausieren (auch schon beim Oeffnen, sonst laedt WLED das Preset neu)."""
        return bool(want and not self.dry and (self.ready or self.busy) and not self.err)

    def close(self, wait=False):
        self.ready, self.next_try = False, 0.0
        self._dq.clear()
        if self.sender is not None:
            self.sender.close()
            self.sender = None
        g, self.guard = self.guard, None
        if g is not None:
            if wait:
                g.restore()
            else:
                threading.Thread(target=g.restore, daemon=True).start()

    # ---- Bild ------------------------------------------------------------------------------------
    def tick(self, s, want, other, effect, gamma, bright, delay):
        """Ein Bild rechnen (wenn gesendet wird oder die Vorschau offen ist) und senden."""
        send = want and self.ready and not self.dry and not other
        if not send and s["t"] > self.preview_until:
            return
        pal = None
        drop = s.get("state") == "drop"
        if drop and not self.was_drop:                    # neuer Drop: ein anderes Bild als beim letzten
            self.drop_fx, self.drop_t = self.rnd.choice([e for e in DROPS if e != self.drop_fx]), s["t"]
        self.was_drop = drop
        if effect == "auto":
            effect, pal = effect_of(s["preset"])
            if s.get("auto") and effect != "weiss":       # AUTO ohne Wahl von Hand: Aufbau und Drop haben eigene Bilder
                if s.get("state") == "build":
                    effect, pal = "aufbau", None
                elif 0 <= s["t"] - self.drop_t < DROP_S and s.get("state") in ("drop", "normal"):
                    effect, pal = self.drop_fx, None
                    s = dict(s, drop_age=s["t"] - self.drop_t)
        elif s["preset"] == 35:
            effect = "weiss"                              # Blitz, Testpuls, Erkennen gehen immer vor
        with self.lock:
            strip = self.strip
            if s.get("frozen") and self.hold is not None and len(self.hold) == self.fx.n:
                f = self.hold
            else:
                f = self.hold = self.fx.render(s, effect, pal)
        k = 0.0 if s.get("black") else max(0.0, min(1.0, s["dimmer"]))
        g = 1.0 if effect == "weiss" else gamma
        show = np.clip(f * k, 0, 1)
        self.effect, self.last = effect, (show * 255 + 0.5).astype(np.uint8)
        if not send:
            self._dq.clear()
            return
        out = (np.power(np.clip(f, 0, 1), g) * k * bright * 255 + 0.5).astype(np.uint8)
        data = out.tobytes()[3 * strip.shift:]
        q, n = self._dq, (0 if s.get("black") else max(0, min(60, int(delay))))
        if n == 0:
            q.clear()
        else:
            q.append(data)
            while len(q) > n + 1:
                q.popleft()
            data = q.popleft() if len(q) > n else q[0]
        if self.sender is None:
            self.sender = DdpSender(self.host)
        self.sender.send(data)

    def info(self, now, demo=None, hue=0.6, cmode="hue"):
        """Seite /effektband: je Stueck 160 Farben von Ende A nach B (Base64) und die Lage im Raum."""
        self.preview_until = now + 3.0
        with self.lock:
            if demo in EFFECTS[1:]:
                dt = min(0.2, max(0.01, now - self.demo_t)) if self.demo_t else 0.05
                beat = int(now * 2) != int((now - dt) * 2)
                self.demo_t = now
                s = dict(demo_state(now, demo), t=now, dt=dt, beat=beat, kick=beat, hue=hue, cmode=cmode, strobe=False)
                img = (np.clip(self.demo.render(s, demo), 0, 1) * 255 + 0.5).astype(np.uint8)
            else:
                img = self.last if self.last is not None and len(self.last) == self.fx.n else np.zeros((self.fx.n, 3), np.uint8)
            fx, pieces = self.fx, []
            for i, it in enumerate(self.strip.items):
                idx = np.where((fx.piece == i) & fx.live)[0]
                if not len(idx):
                    continue
                idx = idx[np.argsort(fx.u[idx])]
                pick = idx[np.linspace(0, len(idx) - 1, min(160, len(idx))).astype(int)]
                pieces.append({"px": base64.b64encode(img[pick].tobytes()).decode(), "n": int(len(pick)),
                               "a": [float(fx.x[idx[0]]), float(fx.y[idx[0]])], "b": [float(fx.x[idx[-1]]), float(fx.y[idx[-1]])]})
        return {"pieces": pieces, "ready": self.ready, "err": self.err, "warn": self.warn, "dry": self.dry, "effect": self.effect,
                "count": int(self.strip.count), "effects": LABELS, "keys": EFFECTS,
                "sent": self.sender.sent if self.sender else 0, "errors": self.sender.errors if self.sender else 0}
