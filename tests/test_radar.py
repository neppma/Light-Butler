"""Radar aus dem Raumplan (29.11.2026, Idee von Markus): von der Raummitte dreht ein Strahl im Uhrzeigersinn, ein getroffenes
Geraet leuchtet gruen (sonst weiss) auf und glimmt ab; echtes Licht (DMX, WLED, Nanoleaf), Pixel-Matrix und TV-API. Laser und
Nebel nie, BLACKOUT geht vor, AUTO beendet es. Ohne Radar bleibt das Licht gleich."""
import json
import math
import os
import tempfile

from _common import PI, build, check, finish

import radar

# ---- Rechnung ----
room = {"w": 8.0, "h": 4.0, "items": {"oben": {"x": 4.0, "y": 0.5, "rot": 0, "len": 0}, "rechts": {"x": 7.5, "y": 2.0, "rot": 0, "len": 0},
                                      "band": {"x": 4.0, "y": 3.9, "rot": 0, "len": 6.0}}}
r = radar.Radar(room, period=4.0, glow=1.0, t0=100.0)
check(abs(radar.angle_of(4, 2, 4, 0)) < 1e-9 and abs(radar.angle_of(4, 2, 6, 2) - math.pi / 2) < 1e-9, "Winkel: 0 oben, im Uhrzeigersinn")
check(r.levels("oben", 100.0)[0] > 0.99 and r.levels("rechts", 100.0)[0] == 0.0, "Start: oben sofort hell, rechts noch nicht ueberstrichen")
check(r.levels("rechts", 101.0)[0] > 0.99, "eine Viertelumdrehung spaeter: rechts hell")
check(abs(r.levels("oben", 101.0)[0] - (math.exp(-1.0) - radar.CUT) / (1 - radar.CUT)) < 0.01, "danach glimmt es ab")
check(r.levels("oben", 103.9)[0] == 0.0, "vor dem naechsten Treffer wirklich 0 (Rueckmeldung: Spider wurden nie ganz dunkel)")


class _Fx:
    def __init__(self, name, x):
        self.name, self.group, self.extra = name, "nano", {"x": x, "y": 0.5}


class _Rig:
    fixtures = [_Fx("nano_1", 0.0), _Fx("nano_2", 1.0)]


nr = radar.Radar({"w": 8.0, "h": 5.0, "items": {"nanoleaf": {"x": 4.0, "y": 0.3, "rot": 180.0, "len": 0.8}}}, _Rig(), t0=0.0)
check(nr.pts["nano_1"][0][0] < nr.pts["nano_2"][0][0], "Nanoleaf: links im Layout ist links im Plan, auch mit Drehung 180 (Rueckmeldung: spiegelverkehrt)")
nr2 = radar.Radar({"w": 8.0, "h": 5.0, "items": {"nanoleaf": {"x": 4.0, "y": 0.3, "rot": 0, "len": 0, "rev": True}}}, _Rig(), t0=0.0)
check(nr2.pts["nano_1"][0][0] > nr2.pts["nano_2"][0][0], "Nanoleaf: Richtung umdrehen spiegelt")
band = r.levels("band", 102.0)
check(len(band) == 25 and band[12] > 0.99 and band[0] < band[-1], "Streifen: Punkte einzeln, die Mitte unten wird bei halber Runde getroffen")
check(r.levels("fehlt", 101.0) is None, "Geraete ohne Platz im Plan: nicht dabei")

# ---- Licht ----
tmp = tempfile.mkdtemp()
rf = os.path.join(tmp, "raum.json")
os.environ["S2L_ROOM_FILE"] = rf
rig, sh = build()
names = [f.name for f in rig.fixtures]
bars = [f for f in rig.fixtures if f.group == "bars"]
eb = next(f for f in rig.fixtures if "preset" in f.map)
items = {bars[0].name: {"x": 4.0, "y": 0.3, "rot": 0, "len": 0}, eb.name: {"x": 4.0, "y": 4.7, "rot": 0, "len": 7.0}}
laser = next((f for f in rig.fixtures if f.laser_params), None)
if laser is not None:
    items[laser.name] = {"x": 4.0, "y": 0.4, "rot": 0, "len": 0}
json.dump({"v": 1, "w": 8.0, "h": 5.0, "items": items}, open(rf, "w"))
t = 5000.0
for i in range(40):
    sh.update(t)
    t += 0.025
before = rig.render_all()
sh.cfg.set("radar_s", 4.0)
sh.cfg.set("radar_glow", 1.0)
sh.command({"radar": True})
check(sh.radar is not None and sh.snapshot()["radar"]["s"] == 4.0, "Radar an, Status meldet es")
sh.update(t)                                           # Strahl oben: der Spider oben leuchtet
fx = bars[0]
z = fx.zones()[0]
fr = rig.render_all()[rig.target]
g = fr[fx.address - 1 + fx.map[z["g"]] - 1]
rr = fr[fx.address - 1 + fx.map[z["r"]] - 1]
check(g > 200 and rr == 0, f"oben getroffen: gruen ({g}), kein Rot ({rr})")
if laser is not None:
    check(all(fr[laser.address - 1 + laser.map[p] - 1] == 0 for p in laser.laser_params), "Laser bleibt aus, obwohl im Plan")
sh.update(t + 2.0)                                     # halbe Runde spaeter: oben abgeglommen, Effektband unten hell
fr = rig.render_all()[rig.target]
g2 = fr[fx.address - 1 + fx.map[z["g"]] - 1]
check(g2 < g * 0.3, f"oben glimmt ab ({g} -> {g2})")
check(eb.values["dimmer"] > 200 and eb.values["preset"] in (34, 35, eb.extra.get("preset_blitz", 35)), f"Effektband unten: hell, Solid ({eb.values})")
others = [f for f in rig.fixtures if f.name not in items and f.zones() and not f.locked]
check(all(all(v == 0 for k, v in f.values.items() if k in ("r", "g", "b", "w")) for f in others[:5]), "Geraete ohne Platz im Plan: dunkel")

src = open(os.path.join(PI, "show.py"), encoding="utf-8").read()
check(src.count("and self.radar is None") >= 3 and "or self.sync_test or self.radar is not None" in src,
      "waehrend des Radars ruhen Einzel-Strobe, Blitz, Laser in AUTO und Center-Beam der Bewegung (Rueckmeldung: Washes reagierten nicht)")
check('fx.set("dimmer", 255 * (max(lv) ** self.gamma) * self.master)' in src, "Moving Head: Helligkeitskurve (Rueckmeldung: blieb lange hell)")

dr = radar.Radar({"w": 8.0, "h": 5.0, "items": {"api_anzeige": {"x": 0.1, "y": 2.5, "rot": 0.0, "len": 1.2}}}, t0=0.0)
xs = {round(x, 3) for x, _y, _a in dr.pts["api_anzeige"]}
check(xs == {0.1}, "Bildschirm: Punkte quer zur Blickrichtung, an der Wand entlang (Rueckmeldung: um 90 Grad verdreht)")
uvb = next((f for f in rig.fixtures if f.zones() and all(set(z) == {"uv"} for z in f.zones())), None)
if uvb is not None:
    json.dump({"v": 1, "w": 8.0, "h": 5.0, "items": {uvb.name: {"x": 4.0, "y": 0.3, "rot": 0, "len": 0}}}, open(rf, "w"))
    rig6, sh6 = build()
    sh6.update(9000.0)
    sh6.command({"radar": True})
    sh6.update(9000.025)
    u6 = rig6[uvb.name]
    check(min(u6.values[z["uv"]] for z in u6.zones()) > 200, "reine UV-Leiste leuchtet UV (Rueckmeldung: blieb dunkel)")
    json.dump({"v": 1, "w": 8.0, "h": 5.0, "items": items}, open(rf, "w"))

# Geraete mit LEDs und Laser (Eyes, Derby) und mit gesperrten Kanaelen (Barlicht): LEDs ja, Laser nie (Rueckmeldung 29.11.2026)
mixed = [f for f in rig.fixtures if f.zones() and (f.laser_params or f.locked_params) and not f.locked and not f.manual_ok][:3]
if mixed:
    json.dump({"v": 1, "w": 8.0, "h": 5.0, "items": {f.name: {"x": 4.0, "y": 0.3, "rot": 0, "len": 0} for f in mixed}}, open(rf, "w"))
    rig7, sh7 = build()
    sh7.update(9100.0)
    sh7.command({"radar": True})
    sh7.update(9100.025)
    fr7 = rig7.render_all()[rig7.target]
    lit = all(max(fr7[f.address - 1 + f.map[c] - 1] for z in rig7[f.name].zones() for c in z.values()) > 150 for f in mixed)
    las = all(fr7[f.address - 1 + f.map[p] - 1] == 0 for f in mixed for p in f.laser_params)
    check(lit and las, f"LEDs von {[f.name for f in mixed]} leuchten, ihre Laser bleiben 0")
    json.dump({"v": 1, "w": 8.0, "h": 5.0, "items": items}, open(rf, "w"))
r9 = radar.Radar({"w": 8.0, "h": 5.0, "items": {}}, period=4.0, glow=3.0, t0=0.0)
check(r9.level(0.0, 3.3) == 0.0, "langes Nachleuchten: spaetestens nach 80 % der Runde dunkel")

# Matrix und TV
seen = {}


class FakeMatrix:
    def tick(self, s, cfg):
        seen.clear()
        seen.update(s)


sh.matrix = FakeMatrix()
sh.update(t + 2.1)
check("radar" in seen and seen["radar"]["blips"] and 0 <= seen["radar"]["a"] < 2 * math.pi, "Matrix bekommt den Radarschirm")
import wled_matrix  # noqa: E402

f = wled_matrix.radar_frame(seen["radar"], 32, 32)
check(f.shape == (32, 32, 3) and f[..., 1].max() > 0.5 and f[..., 0].max() <= f[..., 1].max(), "Radarschirm: gruen")
d = sh.takt(1795500000.0)
check(isinstance(d.get("radar"), dict) and 0 <= d["radar"]["winkel"] < 360 and d["radar"]["umdrehungS"] == 4.0
      and "tvWinkel" in d["radar"] and 0 < d["radar"]["schnitt"] < 1, "TV-API meldet Winkel, Umdrehung, Winkel des Fernsehers und Schwelle")

# BLACKOUT, AUTO, aus
sh.command({"blackout": True})
sh.update(t + 2.2)
fr = rig.render_all()[rig.target]
check(fr[fx.address - 1 + fx.map[z["g"]] - 1] == 0 and "radar" not in sh.takt(1795500000.0), "BLACKOUT geht vor (Licht und TV-API)")
sh.command({"blackout": False})
sh.command({"auto": True})
check(sh.radar is None, "AUTO beendet das Radar")
sh.command({"radar": True})
sh.command({"radar": False})
check(sh.radar is None, "Radar aus")

# Ohne Radar wie frueher (Simulator, gleiche Bilder)
rig2, sh2 = build()
rig3, sh3 = build()
same = True
for i in range(200):
    sh2.update(6000.0 + i * 0.025)
    sh3.update(6000.0 + i * 0.025)
    same = same and rig2.render_all() == rig3.render_all()
check(same and sh2.radar is None, "ohne Radar: Licht unveraendert")

# ---- Effektband Pixel fuer Pixel per DDP (Wunsch von Markus 29.11.2026) ----
calls = []


def fake_get(url):
    calls.append(url)
    if url.endswith("/json/info"):
        return {"leds": {"count": 20}}
    return {"seg": [{"start": 10, "stop": 20}, {"start": 0, "stop": 10}]}


rd = radar.Radar({"w": 8.0, "h": 4.0, "items": {}}, period=4.0, glow=0.3, t0=0.0)
band_items = {"eb": {"x": 4.0, "y": 3.9, "rot": 0, "len": 8.0}, "eb#2": {"x": 4.0, "y": 0.1, "rot": 0, "len": 8.0}}
px = radar.PixelStrip("eb", "1.2.3.4", band_items, rd, get=fake_get)
px.fetch()
check(px.ready and px.count == 20 and px.segs == [(0, 10), (10, 20)] and calls[0] == "http://1.2.3.4/json/info",
      "Pixelzahl und Segmente vom WLED (nur lesend)")
fr0 = px.frame(2.0)                                     # Strahl unten in der Mitte: Segment 1 (unten) Mitte hell
g = [fr0[3 * i + 1] for i in range(20)]
check(max(g[3:7]) > 140 and max(g[10:20]) < 30 and all(fr0[3 * i] == 0 for i in range(20)), f"Strahl unten: Pixel in der Mitte von Segment 1 gruen ({g})")
fr1 = px.frame(1.5)                                     # kurz davor: rechts unten (Strahl dreht im Uhrzeigersinn: rechts -> unten -> links)
g1 = [fr1[3 * i + 1] for i in range(10)]
check(g1[9] > g1[0], f"Uhrzeigersinn: unten rechts vor unten links ({g1})")
band_items["eb"]["rev"] = True
px2 = radar.PixelStrip("eb", "1.2.3.4", band_items, rd, get=fake_get)
px2.fetch()
g2 = [px2.frame(1.5)[3 * i + 1] for i in range(10)]
check(g2[0] > g2[9], "Richtung umdrehen: Pixel 1 am anderen Ende")
from showman import room as rm  # noqa: E402

cl = rm.clean({"w": 8, "h": 4, "items": {"effektband": {"x": 1, "y": 1, "rot": 0, "len": 3, "rev": True}}}, {"effektband"})
check(cl["items"]["effektband"].get("rev") is True, "Raumplan merkt die Richtung")
bad = radar.PixelStrip("eb", "1.2.3.4", band_items, rd, get=lambda u: (_ for _ in ()).throw(OSError("nicht erreichbar")))
bad.fetch()
check(not bad.ready and "erreichbar" in bad.err, "WLED nicht erreichbar: bleibt bei Art-Net")

# Show: Art-Net fuer das Band pausiert, DDP kommt, Trockenlauf sendet nie
json.dump({"v": 1, "w": 8.0, "h": 5.0, "items": {eb.name: {"x": 4.0, "y": 4.7, "rot": 0, "len": 7.0}}}, open(rf, "w"))
rig5, sh5 = build()
eb5 = next(f for f in rig5.fixtures if "preset" in f.map)
sent = []


class FakeDdp:
    def __init__(self, host, port=4048):
        self.host = host

    def send(self, data):
        sent.append((self.host, len(data)))

    def close(self):
        pass


import wled_matrix  # noqa: E402

real_ddp = wled_matrix.DdpSender
wled_matrix.DdpSender = FakeDdp
enabled = {}


class Out:
    delay_frames = delay_now = hard = 0
    target_delay, debug, senders = {}, None, {}

    def set_enabled(self, t, on, blackout=True):
        enabled[t] = on

    def notify(self):
        pass


sh5.output = Out()
sh5.command({"radar": True})
check(eb5.name in sh5.radar_px and not sh5.radar_px[eb5.name][0].ready, "Radar: Effektband vorgemerkt (Trockenlauf liest nichts)")
sh5.update(7000.0)
check(not sent and enabled.get(eb5.target) is True, "noch nicht gelesen: Art-Net wie bisher, kein DDP")
pxs = sh5.radar_px[eb5.name][0]
pxs.get = fake_get
pxs.fetch()
sh5.update(7000.025)
check(not sent, "Trockenlauf: nie per DDP senden")
sh5.pixel_dry = False
sh5.update(7000.05)
check(sent and sent[-1] == (eb5.target, 60) and enabled.get(eb5.target) is False, f"DDP an das Effektband, Art-Net dorthin pausiert ({sent[-1:]})")
sh5.command({"radar": False})
sh5.update(7000.075)
check(enabled.get(eb5.target) is True and not sh5.radar_px, "Radar aus: Art-Net wieder an, WLED kehrt zu seinem Preset zurueck")
wled_matrix.DdpSender = real_ddp

js = open(os.path.join(PI, "static", "sm", "room.js"), encoding="utf-8").read()
check("Richtung umdrehen" in js and "it.rev" in js, "Raumplan: Richtung umdrehen, Pixel 1 markiert")
check("function ping()" in js and "createDelay" in js and "pingAngle()" in js and 'id="rping"' in open(os.path.join(PI, "static", "sm", "room.html"), encoding="utf-8").read(),
      "Sonar-Ping mit Echo, wenn der Strahl ueber das Nanoleaf faehrt (abschaltbar)")
check("radarToggle" in js and "{ radar: !radar }" in js and 'id="bradar"' in open(os.path.join(PI, "static", "sm", "room.html"), encoding="utf-8").read(),
      "Raumplan: Knopf Radar mit Strahl im Plan")
finish("test_radar")
