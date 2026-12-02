"""Effektband mit eigenen Effekten per DDP (02.12.2026, Wunsch von Markus): Standard aus = wie frueher, jede Preset-Nummer hat einen
Effekt, Blitzgrenze ohne Strobe-Erlaubnis, BLACKOUT schwarz, Aufbau/Drop, WLED-Segmente vorher schlicht und danach zurueck, Band
antwortet nicht = Presets, Vorschau. Ohne Hardware."""
import base64
import math
import os
import tempfile
import time

from _common import PI, build, check, finish

import band_fx
import webpanel

os.environ["S2L_ROOM_FILE"] = os.path.join(tempfile.mkdtemp(), "raum.json")
PLAN = {"effektband": {"x": 4, "y": 4.95, "rot": 0, "len": 8, "px0": 0, "px1": 472},
        "effektband#2": {"x": 4, "y": 0.05, "rot": 0, "len": 8, "px0": 945, "px1": 474}}


def music(fx, effect, secs=20.0, strobe=False, bpm=180.0, **kw):
    out, step = [], int(round(60 / bpm / 0.025))
    for i in range(int(secs / 0.025)):
        t = 1000 + i * 0.025
        s = {"t": t, "dt": 0.025, "bpm": bpm, "beat": i % step == 0, "kick": i % step == 0, "level": 0.8, "bass": math.exp(-(i % step) * 0.12), "mid": 0.5,
             "high": 0.5, "hue": 0.6, "cmode": "hue", "state": "normal", "build_p": 0.0, "strobe": strobe, **kw}
        out.append(fx.render(s, effect))
    return out


def band():
    b = band_fx.Band("effektband", "10.9.9.9", dry=True)
    b.set_items(PLAN)
    return b


b = band()
check(b.strip.count == 946 and b.fx.live.sum() == 945, f"Lage aus dem Raumplan ({b.strip.count} LEDs, {b.fx.live.sum()} am Platz)")
check(set(band_fx.EFFECT_OF) == set(range(1, 40)) and all(e in band_fx.EFFECTS + ["weiss"] for e, _p in band_fx.EFFECT_OF.values()),
      "jede Preset-Nummer 1-39 hat einen Effekt")
for e in band_fx.EFFECTS[1:]:
    fr = music(band().fx, e, 4.0, build_p=0.6)
    last = fr[-1]
    ok = all(f.shape == (946, 3) and f.min() >= 0 and f.max() <= 1.001 for f in fr) and max(f.max() for f in fr) > 0.3
    check(ok and not last[473].any(), f"{e}: Werte 0..1, leuchtet, LED ausserhalb des Plans dunkel")
import numpy as np
for e in band_fx.EFFECTS[1:]:
    ms = [float(f.mean()) for f in music(band().fx, e, 20.0, bpm=180.0)]        # 3 Schlaege pro Sekunde
    lo, hi, up, flashes = min(ms), max(ms), False, 0
    thr = max(0.06, 0.35 * (hi - lo))
    ref = ms[0]
    for m in ms:                                                                 # Anstiege um mehr als thr zaehlen
        if not up and m > ref + thr:
            up, flashes, ref = True, flashes + 1, m
        elif up and m < ref - thr:
            up, ref = False, m
        ref = max(ref, m) if up else min(ref, m)
    if hi - lo > 0.06:
        check(flashes / 20.0 <= 2.05, f"{e}: ohne Strobe-Erlaubnis hoechstens 2 Aufhellungen pro Sekunde ({flashes / 20.0:.1f})")
fr = np.array([x[200].max() for x in music(band().fx, "wirbel", 4.0, drop_age=None)])
pas = [i for i in range(1, len(fr)) if fr[i] > fr[i - 1] + 0.3]
check(all(b - a >= 19 for a, b in zip(pas, pas[1:])), f"Wirbel: je Stelle hoechstens 2 Durchgaenge pro Sekunde ({pas})")
f = music(band().fx, "takt", 2.0)[-1]
check(f[:, 2].max() > f[:, 0].max(), "Farbe der Show (blau)")
x = band().fx
s = {"t": 1.0, "dt": 0.025, "hue": 0.6, "cmode": "hue", "state": "normal"}
w = x.render(s, "wolken", [band_fx.RED, band_fx.GREEN, band_fx.GOLD])
check(not w[:, 2].any() and w[:, 0].any() and w[:, 1].any(), "Weihnachten: nur Rot, Gruen, Gold")
a = x.render(s, "flaeche", [band_fx.RED, band_fx.WHITE, band_fx.RED])
check(a[20, 2] == 0 and a[236, 2] > 0.5 and a[450, 2] == 0, "Austria: rot-weiss-rot")


class Snd:
    sent, errors = 0, 0

    def __init__(self):
        self.d = []

    def send(self, d):
        self.d.append(d)
        self.sent += 1

    def close(self):
        pass


SEG = [{"id": 0, "start": 0, "stop": 946, "mi": True, "rev": True, "grp": 1, "spc": 0, "of": 0}]
posts = []


def get(url):
    if url.endswith("/json/info"):
        return {"leds": {"count": 946}}
    if url.endswith("/json/cfg"):
        return {"if": {"live": {"dmx": {"addr": 1}}}}
    return {"seg": [dict(x) for x in SEG]}


def post(url, d, timeout=2.0):
    posts.append(d)
    for x in d["seg"]:
        SEG[x["id"]].update({k: v for k, v in x.items() if k != "id"})


def wait(c):
    for _ in range(200):
        if c():
            return True
        time.sleep(0.01)
    return False


b = band_fx.Band("effektband", "10.9.9.9", dry=False, get=get, post=post, guard_sleep=lambda s: None)
b.set_items(PLAN)
b.run(True, False)
check(wait(lambda: b.ready) and b.takes_over(True) and SEG[0]["mi"] is False and SEG[0]["rev"] is False, "Verbinden: Segmente schlicht, Art-Net pausiert")
b.sender = Snd()
st = {"t": 5.0, "dt": 0.025, "hue": 0.0, "cmode": "hue", "state": "normal", "preset": 31, "dimmer": 1.0, "black": False, "auto": True, "frozen": False}
b.tick(dict(st), True, False, "auto", 2.2, 1.0, 0)
d = b.sender.d[-1]
check(len(d) == 3 * 946 and d[0] > 150 and d[1] == 0, "Preset 31 (Solid red) wird rote Flaeche")
b.tick(dict(st, preset=35), True, False, "welle", 2.2, 1.0, 0)
check(b.sender.d[-1][:3] == bytes([255] * 3), "Blitz (Preset 35) weiss, auch wenn ein Effekt fest gewaehlt ist")
b.tick(dict(st, black=True), True, False, "auto", 2.2, 1.0, 4)
check(not any(b.sender.d[-1]), "BLACKOUT: sofort schwarz, trotz Verzoegerung")
b.tick(dict(st, dimmer=0.0), True, False, "auto", 2.2, 1.0, 0)
check(not any(b.sender.d[-1]), "Dimmer der Show wirkt")
b.tick(dict(st, state="build", build_p=0.5), True, False, "auto", 2.2, 1.0, 0)
e1 = b.effect
b.tick(dict(st, state="drop"), True, False, "auto", 2.2, 1.0, 0)
e2 = b.effect
b.tick(dict(st, state="drop", auto=False), True, False, "auto", 2.2, 1.0, 0)
check(e1 == "aufbau" and e2 in band_fx.DROPS and b.effect == "flaeche", "AUTO: Aufbau und Drop eigene Bilder, Szene/Hand bleibt")
seen, prev, rep = set(), "", False
for k in range(60):
    b.tick(dict(st, t=100.0 + 10 * k, state="normal"), True, False, "auto", 2.2, 1.0, 0)
    b.tick(dict(st, t=103.0 + 10 * k, state="drop"), True, False, "auto", 2.2, 1.0, 0)
    d1 = b.effect
    b.tick(dict(st, t=106.0 + 10 * k, state="normal"), True, False, "auto", 2.2, 1.0, 0)
    d2 = b.effect
    b.tick(dict(st, t=107.5 + 10 * k, state="normal"), True, False, "auto", 2.2, 1.0, 0)
    rep = rep or d1 == prev or d2 != d1 or b.effect != "flaeche"
    seen.add(d1)
    prev = d1
check(seen == set(band_fx.DROPS) and not rep, f"Drop: sechs Bilder, nie zweimal dasselbe, {band_fx.DROP_S:.0f} s lang ({len(seen)})")
b.tick(dict(st, t=900.0, state="drop"), True, False, "auto", 2.2, 1.0, 0)
b.tick(dict(st, t=901.0, state="break"), True, False, "auto", 2.2, 1.0, 0)
check(b.effect == "flaeche", "Break direkt nach dem Drop: Drop-Bild zu Ende")
n = len(b.sender.d)
b.tick(dict(st), True, True, "auto", 2.2, 1.0, 0)
check(len(b.sender.d) == n, "Radar/Einmessen: sendet nicht dazwischen")
b.tick(dict(st, preset=3, t=6.0), True, False, "auto", 2.2, 1.0, 0)
h1 = b.sender.d[-1]
b.tick(dict(st, preset=3, t=6.5, frozen=True), True, False, "auto", 2.2, 1.0, 0)
check(b.sender.d[-1] == h1, "FREEZE haelt das Bild")
SEG[0].update(mi=True)                                   # WLED neu gestartet
b.next_check = 0.0
b.run(True, False)
check(wait(lambda: not b.busy) and SEG[0]["mi"] is False and b.ready, "WLED-Neustart erkannt, Segmente wieder schlicht")
b.run(False, False)
check(wait(lambda: SEG[0]["mi"] is True and SEG[0]["rev"] is True) and not b.takes_over(False), "aus: Segmente genau wie vorher")


def dead(url):
    raise OSError("weg")


b = band_fx.Band("effektband", "10.9.9.9", dry=False, get=dead, post=post, guard_sleep=lambda s: None)
b.run(True, False)
check(wait(lambda: not b.busy) and not b.ready and b.err and not b.takes_over(True), "antwortet nicht: Presets (Art-Net) laufen weiter")
d = band().info(time.time(), "karussell")
check(len(d["pieces"]) == 2 and any(base64.b64decode(d["pieces"][0]["px"])) and d["keys"] == band_fx.EFFECTS and len(d["effects"]) == len(band_fx.EFFECTS),
      "Vorschau mit Probe")

# Show: Standard aus, gleiches Licht; an im Trockenlauf aendert das uebrige Licht nicht
rig, sh = build()
check(sh.cfg["band_on"] == 0.0 and not sh.band_active(), "Standard aus")
rig2, sh2 = build()
sh2.band_setup(True)
sh2.cfg.set("band_on", 1.0)
same, t = True, 3000.0
for i in range(1200):
    sh.update(t)
    sh2.update(t)
    same = same and rig.render_all() == rig2.render_all()
    t += 0.025
check(sh2.bands and same, "uebriges Licht Bild fuer Bild gleich")
sh2.bands["effektband"].preview_until = t + 5
sh2.update(t)
check(sh2.bands["effektband"].last is not None, "Vorschau bekommt Bilder aus der Show")
fxb = rig2.by_name["effektband"]
sh2.cfg.set("eb_no_sound", 1.0)
r1 = 6 in sum(sh2.eb_roles(fxb).values(), [])
sh2.bands["effektband"].ready = True
check(not r1 and 6 in sum(sh2.eb_roles(fxb).values(), []), "eigene Effekte: auch Pegel und Welle, obwohl das Band kein Mikrofon-Signal hat")
sh2.bands["effektband"].ready = False
js = open(os.path.join(PI, "static", "sm", "band.js"), encoding="utf-8").read()
check("if(g0.group==='Effektband (Werte)')return" in webpanel.make_page(), "Werte nur auf der Seite Effektband, nicht doppelt in den Einstellungen")
check("/api/band" in js and 'href="/effektband"' in webpanel.make_page(), "Seite und Link")
finish("test_effektband_ddp")
