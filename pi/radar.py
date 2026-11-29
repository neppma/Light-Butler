"""Radar (29.11.2026, Idee von Markus: wie der Radarschirm eines Fluglotsen). Von der Mitte des Raumplans dreht ein Strahl im
Uhrzeigersinn; ein Geraet, ueber das er streicht, leuchtet sofort voll auf und glimmt dann ab. Streifen (len im Raumplan) leuchten
Stueck fuer Stueck, die Nanoleaf-Panels einzeln nach ihrer Lage.

Reine Rechnung, eine Funktion der Zeit: der Winkel des Strahls ist (t - t0) * 360 / Umdrehung, die Helligkeit eines Punkts haengt
nur davon ab, wie lange der Strahl schon an ihm vorbei ist (exp(-Zeit / Nachleuchten)). So zeigen Licht, Raumplan im Browser,
Pixel-Matrix und Fernseher dasselbe Bild, ohne sich abzustimmen. Winkel: 0 = oben im Plan (y klein), im Uhrzeigersinn."""
import math

TAU = 2.0 * math.pi
STEP_M = 0.25                       # Abstand der Punkte entlang eines Streifens
NANO_SIZE_M = 1.0                   # Ausdehnung des Nanoleaf im Raum (die Panel-Lage kommt als 0..1 aus nanoleaf.json)


def angle_of(cx, cy, x, y):
    """Winkel eines Punkts von der Mitte aus: 0 = oben, im Uhrzeigersinn (Bildschirm: y nach unten)."""
    return math.atan2(x - cx, -(y - cy)) % TAU


def points(it):
    """Punkte eines Raumplan-Eintrags: Mitte (x, y), bei len > 0 eine Linie in Richtung rot ueber die ganze Laenge."""
    x, y, n = float(it.get("x", 0)), float(it.get("y", 0)), float(it.get("len", 0) or 0)
    if n <= 0:
        return [(x, y)]
    k = max(2, int(n / STEP_M) + 1)
    r = math.radians(float(it.get("rot", 0) or 0))
    return [(x + math.cos(r) * (i / (k - 1) - 0.5) * n, y + math.sin(r) * (i / (k - 1) - 0.5) * n) for i in range(k)]


class Radar:
    def __init__(self, room, rig=None, period=4.0, glow=1.5, t0=0.0):
        self.w, self.h = float(room.get("w", 8.0)), float(room.get("h", 5.0))
        self.cx, self.cy = self.w / 2, self.h / 2
        self.period, self.glow, self.t0 = max(0.5, float(period)), max(0.05, float(glow)), float(t0)
        self.pts = {}                                       # Name -> [(x, y, Winkel)] (alle Stuecke NAME, NAME#2 zusammen)
        items = room.get("items") or {}
        for k in sorted(items):
            base = k.split("#")[0]
            for x, y in points(items[k]):
                self.pts.setdefault(base, []).append((x, y, angle_of(self.cx, self.cy, x, y)))
        nano = items.get("nanoleaf")
        if nano is not None and rig is not None:            # Panels einzeln um die Stelle des Nanoleaf herum
            r = math.radians(float(nano.get("rot", 0) or 0))
            for fx in rig.fixtures:
                if fx.group == "nano":
                    dx = (float(fx.extra.get("x", 0.5)) - 0.5) * NANO_SIZE_M
                    dy = (float(fx.extra.get("y", 0.5)) - 0.5) * NANO_SIZE_M
                    x = nano["x"] + dx * math.cos(r) - dy * math.sin(r)
                    y = nano["y"] + dx * math.sin(r) + dy * math.cos(r)
                    self.pts[fx.name] = [(x, y, angle_of(self.cx, self.cy, x, y))]

    def angle(self, t):
        return ((t - self.t0) / self.period * TAU) % TAU

    def level(self, theta, t):
        """Helligkeit 0..1 eines Punkts mit Winkel theta: 1 genau beim Strahl, danach exponentiell abglimmend."""
        if t < self.t0:
            return 0.0
        since = ((self.angle(t) - theta) % TAU) / TAU * self.period
        if t - self.t0 < since:                               # beim Start noch nicht ueberstrichen
            return 0.0
        return math.exp(-since / self.glow)

    def levels(self, name, t):
        """Helligkeiten aller Punkte eines Geraets der Reihe nach, None = nicht im Raumplan."""
        p = self.pts.get(name)
        return None if p is None else [self.level(a, t) for _x, _y, a in p]

    def blips(self, t):
        """Fuer die Matrix: [(x 0..1, y 0..1, Helligkeit)] aller Punkte."""
        return [(x / self.w, y / self.h, self.level(a, t)) for pl in self.pts.values() for x, y, a in pl]

    def info(self):
        return {"t0": round(self.t0 * 1000.0), "s": self.period, "glow": self.glow, "cx": self.cx, "cy": self.cy}
