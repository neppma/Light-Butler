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
        self.items = items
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


def _wled_post(url, data, timeout=2.0):
    import json
    import urllib.request
    req = urllib.request.Request(url, data=json.dumps(data).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        r.read(2000)


PLAIN = {"mi": False, "rev": False, "grp": 1, "spc": 0, "of": 0}   # Segment-Einstellungen, die DDP-Daten verschieben oder spiegeln


def ddp_shift(host, get=None):
    """WLED verschiebt DDP-Daten um DMX-Startadresse / 3 LEDs (29.11.2026, Effektband mit Startadresse 401: LED 0 sass 133 LEDs
    weiter, die ersten 133 waren per DDP nie erreichbar). (Verschiebung, Hinweis oder "")."""
    try:
        addr = int((((get or _wled_json)(f"http://{host}/json/cfg").get("if") or {}).get("live") or {}).get("dmx", {}).get("addr") or 0)
    except (OSError, ValueError, TypeError, AttributeError):
        return 0, ""
    off = addr // 3
    if off <= 0:
        return 0, ""
    return off, (f"WLED verschiebt die LEDs um {off} (DMX-Startadresse {addr}): die ersten {off} sind so nicht erreichbar. Im WLED unter "
                 f"Config → Sync Interfaces die DMX-Startadresse auf 1 stellen und im Light-Butler die Adresse des Geräts ebenso.")


class SegGuard:
    """WLED wendet die Segment-Einstellungen (gespiegelt, umgekehrt, Gruppieren, Abstand, Versatz) auch auf DDP an (29.11.2026,
    Effektband: vier Punkte statt einem, LED 0 mittendrin). Solange der Light-Butler LED fuer LED sendet, stellt er sie schlicht und
    danach genau auf die alten Werte zurueck; die Presets bleiben unveraendert."""

    WAIT_S = 0.6                     # erst Art-Net an das Band pausieren, dann warten: sonst laedt WLED das Preset (mit Spiegelung)
                                     # aus dem naechsten Art-Net-Bild neu (29.11.2026: Umstellen hielt nicht)

    def __init__(self, host, get=None, post=None, sleep=None):
        import time as _t
        self.host, self.get, self.post = host, get or _wled_json, post or _wled_post
        self.sleep = sleep or _t.sleep
        self.saved = None

    @staticmethod
    def _mixed(segs):
        return any(any(s.get(k) != v for k, v in PLAIN.items() if k in s) for s in segs)

    def plain(self):
        self.sleep(self.WAIT_S)
        st = self.get(f"http://{self.host}/json/state")
        segs = [s for s in st.get("seg") or [] if isinstance(s, dict) and "id" in s]
        self.saved = [{"id": s["id"], **{k: s[k] for k in PLAIN if k in s}} for s in segs]
        for _try in range(3):                                # umstellen und nachsehen, ob es gehalten hat
            if not self._mixed(segs):
                break
            self.post(f"http://{self.host}/json/state", {"seg": [{"id": s["id"], **PLAIN} for s in segs]})
            self.sleep(0.3)
            st = self.get(f"http://{self.host}/json/state")
            segs = [s for s in st.get("seg") or [] if isinstance(s, dict) and "id" in s]
        if self._mixed(segs):
            raise ValueError("WLED behaelt Spiegelung/Umkehrung der Segmente")
        return st

    def restore(self):
        if self.saved:
            try:
                self.post(f"http://{self.host}/json/state", {"seg": self.saved})
            except (OSError, ValueError):
                pass
        self.saved = None


class PixelStrip:
    def __init__(self, name, host, items, rd, get=None):
        self.name, self.host, self.rd = name, host, rd
        self.items = [items[k] for k in sorted(items, key=lambda k: (k.count("#"), k))]
        self.get = get or _wled_json
        self.count, self.segs, self.ang = 0, [], []
        self.pos = []                                       # je LED (Stueck, Lage 0..1, x, y) oder None (band_fx)
        self.dsda = []                                      # je LED: Meter am Band pro Bogenmass des Strahls (fuer die Streifenlaenge)
        self.ready, self.err = False, ""
        self.guard = None                                   # SegGuard: Segmente schlicht, solange das Radar laeuft
        self.shift, self.warn = 0, ""                       # DDP-Verschiebung durch die DMX-Startadresse im WLED, Hinweis

    def fetch(self):
        """Pixelzahl und Segmente einmal lesend vom WLED holen (/json/info, /json/state). Fehler: das Band bleibt bei Art-Net."""
        try:
            info = self.get(f"http://{self.host}/json/info")
            self.count = int((info.get("leds") or {}).get("count") or 0)
            if not 0 < self.count <= 4096:
                raise ValueError("unbekannte Pixelzahl")
            try:
                if self.guard is not None:
                    st = self.guard.plain()                 # gespiegelt/umgekehrt aus, alte Werte gemerkt
                else:
                    st = self.get(f"http://{self.host}/json/state")
                segs = sorted((int(s.get("start", 0)), int(s.get("stop", 0))) for s in st.get("seg") or []
                              if isinstance(s, dict) and int(s.get("stop", 0)) > int(s.get("start", 0)))
            except (OSError, ValueError, TypeError, AttributeError):
                segs = []
            self.segs = [(a, min(b, self.count)) for a, b in segs if a < self.count] or [(0, self.count)]
            self.shift, self.warn = ddp_shift(self.host, self.get)
            self.layout()
            self.ready = True
        except (OSError, ValueError, TypeError, AttributeError) as e:
            self.err = str(e)[:120]

    def layout(self):
        """Winkel je Pixel. Eingemessen (px0/px1 je Stueck, Seite Raumplan): die LEDs von px0 (Ende A) bis px1 (Ende B) liegen
        gleichmaessig auf dem Stueck, alles andere bleibt dunkel. Sonst: Segment i liegt auf Stueck i (mehr Segmente: aufgeteilt)."""
        ang = [None] * self.count
        self.dsda = [1.0] * self.count
        self.pos = [None] * self.count
        segs, items = self.segs, self.items
        if not items:
            self.ang = ang
            return
        cal = [it for it in items if isinstance(it.get("px0"), int) and isinstance(it.get("px1"), int)]
        if cal:
            for it in cal:
                a, b = it["px0"], it["px1"]
                x, y, n = float(it.get("x", 0)), float(it.get("y", 0)), float(it.get("len", 0) or 0)
                r = math.radians(float(it.get("rot", 0) or 0))
                for p in range(min(a, b), min(self.count - 1, max(a, b)) + 1):
                    f = 0.5 if a == b else (p - a) / (b - a)     # 0 = Ende A, 1 = Ende B
                    px, py = x + math.cos(r) * (f - 0.5) * n, y + math.sin(r) * (f - 0.5) * n
                    ang[p] = angle_of(self.rd.cx, self.rd.cy, px, py)
                    self.dsda[p] = self._dsda(px, py, r)
                    self.pos[p] = (self.items.index(it), f, px, py)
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
                self.dsda[p] = self._dsda(px, py, r)
                self.pos[p] = (self.items.index(it), f, px, py)
        self.ang = ang

    def _dsda(self, px, py, r):
        """Wie viele Meter am Band der Strahl je Bogenmass ueberstreicht, an dieser Stelle: r^2 / Abstand der Linie zur Mitte."""
        dx, dy = px - self.rd.cx, py - self.rd.cy
        h = abs(dx * math.sin(r) - dy * math.cos(r))
        return max(0.05, (dx * dx + dy * dy) / max(h, 0.05))

    def level_px(self, p, t, band_m=None):
        """Helligkeit einer LED: ohne band_m wie alle Geraete (Nachleuchten in Sekunden), mit band_m so, dass hinter dem Strahl
        etwa band_m Meter nachleuchten (29.11.2026, Rueckmeldung: leuchtete zu lange, das ganze Band wurde gruen)."""
        a = self.ang[p]
        if not band_m:
            return self.rd.level(a, t)
        rd = self.rd
        if t < rd.t0:
            return 0.0
        since = ((rd.angle(t) - a) % TAU) / TAU * rd.period
        if t - rd.t0 < since:
            return 0.0
        speed = self.dsda[p] * TAU / rd.period               # Meter pro Sekunde am Band an dieser Stelle
        tau = max(0.02, band_m / (2.35 * speed))             # sichtbar (ueber etwa 5 %) etwa band_m lang
        return max(0.0, (math.exp(-since / tau) - 0.05) / 0.95)

    def frame(self, t, master=1.0, green=True, band_m=None):
        """RGB-Bytes aller Pixel (gruen bzw. weiss nach dem Radar), Pixel ausserhalb der Segmente schwarz."""
        out = bytearray(3 * self.count)
        for p, a in enumerate(self.ang):
            if a is None:
                continue
            v = int(255 * self.level_px(p, t, band_m) * master + 0.5)
            if green:
                out[3 * p + 1] = v
            else:
                out[3 * p:3 * p + 3] = bytes((v, v, v))
        return bytes(out[3 * self.shift:]) if self.shift else bytes(out)   # WLED schiebt um shift weiter: vorne kuerzen
