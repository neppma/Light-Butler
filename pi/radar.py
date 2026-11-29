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
CUT = 0.04                          # unter diesem Rest ist das Abglimmen vorbei: wirklich 0 (29.11.2026: Spider blieben nie ganz dunkel)


def angle_of(cx, cy, x, y):
    """Winkel eines Punkts von der Mitte aus: 0 = oben, im Uhrzeigersinn (Bildschirm: y nach unten)."""
    return math.atan2(x - cx, -(y - cy)) % TAU


DISPLAYS = ("matrix", "api_anzeige")   # Bildschirme: im Plan ein Balken QUER zur Blickrichtung (rot), wie room.js sie zeichnet


def points(it, display=False):
    """Punkte eines Raumplan-Eintrags: Mitte (x, y), bei len > 0 eine Linie in Richtung rot ueber die ganze Laenge (Bildschirme:
    quer dazu, 29.11.2026: die Punkte standen um 90 Grad verdreht)."""
    x, y, n = float(it.get("x", 0)), float(it.get("y", 0)), float(it.get("len", 0) or 0)
    if n <= 0:
        return [(x, y)]
    k = max(2, int(n / STEP_M) + 1)
    r = math.radians(float(it.get("rot", 0) or 0) + (90.0 if display else 0.0))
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
            for x, y in points(items[k], base in DISPLAYS):
                self.pts.setdefault(base, []).append((x, y, angle_of(self.cx, self.cy, x, y)))
        nano = items.get("nanoleaf")
        if nano is not None and rig is not None:            # Panels einzeln um die Stelle des Nanoleaf herum, so wie man davor
            flip = -1.0 if nano.get("rev") else 1.0          # steht: links im Layout = links im Plan (29.11.2026: mit der Drehung
            for fx in rig.fixtures:                           # aus dem Plan war es spiegelverkehrt); "Richtung umdrehen" spiegelt
                if fx.group == "nano":
                    x = nano["x"] + flip * (float(fx.extra.get("x", 0.5)) - 0.5) * NANO_SIZE_M
                    y = nano["y"] + (float(fx.extra.get("y", 0.5)) - 0.5) * NANO_SIZE_M * 0.3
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
        c = self.cut()
        return max(0.0, (math.exp(-since / self.glow) - c) / (1.0 - c))

    def cut(self):
        """Ab diesem Rest ist es dunkel: mindestens CUT, und spaetestens nach 80 % der Runde 0 (sonst glommen bei langem
        Nachleuchten alle Geraete dauernd ein wenig)."""
        return max(CUT, math.exp(-0.8 * self.period / self.glow))

    def levels(self, name, t):
        """Helligkeiten aller Punkte eines Geraets der Reihe nach, None = nicht im Raumplan."""
        p = self.pts.get(name)
        return None if p is None else [self.level(a, t) for _x, _y, a in p]

    def blips(self, t):
        """Fuer die Matrix: [(x 0..1, y 0..1, Helligkeit)] aller Punkte."""
        return [(x / self.w, y / self.h, self.level(a, t)) for pl in self.pts.values() for x, y, a in pl]

    def info(self):
        return {"t0": round(self.t0 * 1000.0), "s": self.period, "glow": self.glow, "cut": round(self.cut(), 4), "cx": self.cx, "cy": self.cy}


# ---- Effektband Pixel fuer Pixel (29.11.2026, Wunsch von Markus) ----------------------------------------------------------------
# Das Effektband laeuft sonst im Art-Net-Modus "Preset" (nur Helligkeit und Preset-Nummer). Fuers Radar bekommt es seine Pixel
# einzeln per DDP wie die Pixel-Matrix; WLED zeigt sie, solange sie kommen, und kehrt danach von selbst zu seinem Preset zurueck.
# Theke und Couchtisch sind ein Licht auf einem Streifen und bleiben bei Art-Net. Segmente von WLED gehoeren der Reihe nach zu den
# Stuecken im Raumplan (NAME, NAME#2, ...); "rev" im Raumplan dreht die Richtung (welches Ende Pixel 1 ist).


def _wled_json(url, timeout=2.0):
    import json
    import urllib.request
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read(200000).decode("utf-8"))


class PixelStrip:
    def __init__(self, name, host, items, rd, get=None):
        self.name, self.host, self.rd = name, host, rd
        self.items = [items[k] for k in sorted(items, key=lambda k: (k.count("#"), k))]
        self.get = get or _wled_json
        self.count, self.segs, self.ang = 0, [], []
        self.ready, self.err = False, ""

    def fetch(self):
        """Pixelzahl und Segmente einmal lesend vom WLED holen (/json/info, /json/state). Fehler: das Band bleibt bei Art-Net."""
        try:
            info = self.get(f"http://{self.host}/json/info")
            self.count = int((info.get("leds") or {}).get("count") or 0)
            if not 0 < self.count <= 4096:
                raise ValueError("unbekannte Pixelzahl")
            try:
                st = self.get(f"http://{self.host}/json/state")
                segs = sorted((int(s.get("start", 0)), int(s.get("stop", 0))) for s in st.get("seg") or []
                              if isinstance(s, dict) and int(s.get("stop", 0)) > int(s.get("start", 0)))
            except (OSError, ValueError, TypeError, AttributeError):
                segs = []
            self.segs = [(a, min(b, self.count)) for a, b in segs if a < self.count] or [(0, self.count)]
            self.layout()
            self.ready = True
        except (OSError, ValueError, TypeError, AttributeError) as e:
            self.err = str(e)[:120]

    def layout(self):
        """Winkel je Pixel: Segment i liegt auf Stueck i des Raumplans (mehr Segmente als Stuecke: aufgeteilt)."""
        ang = [None] * self.count
        segs, items = self.segs, self.items
        if not items:
            self.ang = ang
            return
        if len(items) >= len(segs):
            parts = list(zip(segs, items))
        else:                                                   # weniger Stuecke als Segmente: der Reihe nach verteilen
            parts = [(s, items[min(len(items) - 1, i * len(items) // len(segs))]) for i, s in enumerate(segs)]
        for (a, b), it in parts:
            x, y, n = float(it.get("x", 0)), float(it.get("y", 0)), float(it.get("len", 0) or 0)
            r = math.radians(float(it.get("rot", 0) or 0))
            for p in range(a, b):
                f = (p - a + 0.5) / max(1, b - a)
                if it.get("rev"):
                    f = 1.0 - f
                px, py = x + math.cos(r) * (f - 0.5) * n, y + math.sin(r) * (f - 0.5) * n
                ang[p] = angle_of(self.rd.cx, self.rd.cy, px, py)
        self.ang = ang

    def frame(self, t, master=1.0, green=True):
        """RGB-Bytes aller Pixel (gruen bzw. weiss nach dem Radar), Pixel ausserhalb der Segmente schwarz."""
        out = bytearray(3 * self.count)
        for p, a in enumerate(self.ang):
            if a is None:
                continue
            v = int(255 * self.rd.level(a, t) * master + 0.5)
            if green:
                out[3 * p + 1] = v
            else:
                out[3 * p:3 * p + 3] = bytes((v, v, v))
        return bytes(out)
