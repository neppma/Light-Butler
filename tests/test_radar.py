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
w11 = next((f for f in rig.fixtures if f.hold and f.zones()), None)    # ein Wash, fuer den Test mit defektem Gruen/Blau
if w11 is not None:
    w11.dead = {"g", "b"}
if w11 is not None:
    items[w11.name] = {"x": 4.05, "y": 0.3, "rot": 0, "len": 0}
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
if w11 is not None:                                    # 30.11.2026: blieb dunkel (Weiss passt nicht zu nur Rot), jetzt rot
    sh.update(t + 0.12)
    fr11 = rig.render_all()[rig.target]
    z11 = w11.zones()[0]
    r11 = fr11[w11.address - 1 + w11.map[z11["r"]] - 1]
    check(r11 > 150, f"Geraet mit defektem Gruen leuchtet rot ({r11})")
    frs = []
    for k in range(40):                                # Versuch 02.12.2026: die ganze DMX-Kette aendert sich nur alle 0,1 s
        sh.update(t + 0.13 + k * 0.025)
        frs.append(bytes(rig.render_all()[rig.target]))
    nch = sum(1 for a, b in zip(frs, frs[1:]) if a != b)
    check(0 < nch <= 10, f"ganzes DMX-Bild steht dazwischen still ({nch} Wechsel in 1 s)")
    w11.dead = set()
    zg = w11.zones()[0]["g"]
    seq = []
    for k in range(12):                                # Haltezeit-Geraet: Stufen zu 0,1 s, selbst gerechnet (30.11.2026)
        sh.update(t + 0.2 + k * 0.025)
        seq.append(rig.render_all()[rig.target][w11.address - 1 + w11.map[zg] - 1])
    for k in range(80):
        sh.update(t + 0.5 + k * 0.025)
        seq.append(rig.render_all()[rig.target][w11.address - 1 + w11.map[zg] - 1])
    check(w11.hold_skip and seq[0] == 255 and set(seq) == {0, 255} and seq[-1] == 0,
          f"Wash im Radar: hart an und aus wie Muster A, kein Abklingen (Werte {sorted(set(seq))})")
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
_rig, _sh = build()
e = _sh._radar_tv_edges(dr)
check(e["tvLinks"] < 270 < e["tvRechts"], f"Fernseher an der linken Wand: der Strahl streicht von links nach rechts ({e})")
dr.items["api_anzeige"]["rev"] = True
e2 = _sh._radar_tv_edges(dr)
check(e2["tvLinks"] == e["tvRechts"] and e2["tvRechts"] == e["tvLinks"], "Richtung umdrehen tauscht die Seiten")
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
sh.update(t + 9.0)
check(sh.radar is None and not any(f.hold_skip for f in rig.fixtures), "Radar aus, Haltezeit wieder an")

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
sent, datas = [], []


class FakeDdp:
    def __init__(self, host, port=4048):
        self.host = host

    def send(self, data):
        sent.append((self.host, len(data)))
        datas.append(bytes(data))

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

    def __getattr__(self, k):                          # alles andere (Status): unauffaellig
        return lambda *a, **kw: True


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
# ---- Einmessen (29.11.2026): LED an Ende A und B je Stueck, Punkt per DDP ----
cl2 = rm.clean({"w": 8, "h": 5, "items": {"effektband": {"x": 4, "y": 4.9, "rot": 0, "len": 8, "px0": 236, "px1": 0},
                                          "effektband#2": {"x": 4, "y": 4.9, "rot": 0, "len": 8, "px0": "x", "px1": -3}}}, {"effektband"})
check(cl2["items"]["effektband"].get("px0") == 236 and cl2["items"]["effektband"].get("px1") == 0
      and "px0" not in cl2["items"]["effektband#2"], "Raumplan merkt LED an Ende A und B (nur gueltige Zahlen)")
rdc = radar.Radar({"w": 8.0, "h": 5.0, "items": {}}, period=4.0, glow=0.5, t0=0.0)
cal_items = {"eb": {"x": 2.0, "y": 4.9, "rot": 0, "len": 4.0, "px0": 9, "px1": 0},      # linke Haelfte: von der Mitte (LED 0) nach links
             "eb#2": {"x": 6.0, "y": 4.9, "rot": 0, "len": 4.0, "px0": 10, "px1": 19}}   # rechte Haelfte: von der Mitte (LED 10) nach rechts
pc = radar.PixelStrip("eb", "1.2.3.4", cal_items, rdc, get=fake_get)
pc.fetch()
xs_led = {}
for p in range(20):
    a = pc.ang[p]
    xs_led[p] = a
check(all(pc.ang[p] is not None for p in range(20)), "eingemessen: alle LEDs liegen auf ihrem Stueck")
check(pc.ang[0] < pc.ang[9] and pc.ang[10] > pc.ang[19], "Einspeisung in der Mitte: LED 0 und 10 an der Mitte, nach aussen laufend")
fr_c = pc.frame(2.0)                                    # Strahl genau unten in der Mitte: LEDs 0 und 10 (an der Mitte) am hellsten
gc = [fr_c[3 * i + 1] for i in range(20)]
check(gc[0] > 150 and gc[10] > 150 and gc[9] < 60 and gc[19] < gc[11], f"Strahl unten Mitte: LEDs an der Einspeisung hell, links noch dunkel, rechts glimmt nach ({gc})")

sh5.command({"eb_cal": {"name": eb5.name, "px": 3}})
check(sh5.eb_cal["px"] == 3 and sh5._snapshot()["eb_cal"]["name"] == eb5.name, "Einmessen: Status meldet Geraet und LED")
sh5.eb_cal["count"] = 20
sent.clear()
sh5.pixel_dry = True
sh5.update(7001.0)
check(not sent, "Einmessen im Trockenlauf: nichts gesendet")
sh5.pixel_dry = False
sh5.update(7001.025)
check(sent and sent[-1] == (eb5.target, 60) and enabled.get(eb5.target) is False, "Einmessen: Punkt per DDP, Art-Net dorthin pausiert")
lit = [i // 3 for i, b in enumerate(datas[-1]) if b]
check(sorted(set(lit)) == [3], f"Einmessen: genau eine LED leuchtet, LED 3 (Wunsch: genau platzieren; {sorted(set(lit))})")
sh5.eb_cal["shift"] = 2                                 # WLED verschiebt um 2: der Light-Butler sendet LED 3 als DDP-LED 1
sh5.update(7001.03)
lit2 = [i // 3 for i, b in enumerate(datas[-1]) if b]
check(sorted(set(lit2)) == [1] and len(datas[-1]) == 3 * 18, f"Einmessen: Verschiebung herausgerechnet ({sorted(set(lit2))})")
sh5.eb_cal["shift"] = 0
sh5.command({"eb_cal": {"name": eb5.name, "px": 7}})
sh5.update(7001.05)
sh5.update(7001.05 + sh5.EB_CAL_S + 1)
check(sh5.eb_cal is None, "60 s ohne Bedienung: Einmessen endet von selbst")
sh5.update(7001.05 + sh5.EB_CAL_S + 1.1)
check(enabled.get(eb5.target) is True, "danach Art-Net wieder an")
try:
    sh5.command({"eb_cal": {"name": "gibtsnicht", "px": 1}})
    bad_ok = False
except ValueError:
    bad_ok = True
check(bad_ok or sh5.eb_cal is None, "nur Geraete, die LED fuer LED koennen")
# ---- Streifenlaenge am Effektband in Metern (Rueckmeldung: leuchtete zu lange, das ganze Band wurde gruen) ----
import settings as _st  # noqa: E402

check(next(d for d in _st.DEFS if d.key == "radar_band_m").default == 2.0, "Einstellung: Streifen am Effektband, Standard 2 m")
rdb = radar.Radar({"w": 8.0, "h": 5.0, "items": {}}, period=4.0, glow=1.5, t0=0.0)
pb = radar.PixelStrip("eb", "x", {"eb": {"x": 4.0, "y": 4.95, "rot": 0, "len": 8.0, "px0": 0, "px1": 472}}, rdb,
                      get=lambda u: {"leds": {"count": 473}} if u.endswith("/json/info") else {"seg": [{"start": 0, "stop": 473}]})
pb.fetch()
lens = []
for t in (2.0, 2.4):
    frb = pb.frame(t, band_m=2.0)
    lens.append(len([i for i in range(473) if frb[3 * i + 1] > 12]) * 8.0 / 473)
check(all(1.2 < m < 2.8 for m in lens), f"Effektband: sichtbarer Streifen etwa 2 m ({[round(m, 2) for m in lens]})")
frw = pb.frame(2.0)
check(len([i for i in range(473) if frw[3 * i + 1] > 12]) * 8.0 / 473 > 3.5, "ohne Meter-Angabe wie die Geraete: viel laenger (so war es vorher)")

# ---- DMX-Startadresse im WLED verschiebt DDP (29.11.2026: Effektband mit 401, LED 0 sass 133 weiter) ----
cfg401 = {"if": {"live": {"dmx": {"addr": 401}}}}
off, warn = radar.ddp_shift("1.2.3.4", get=lambda u: cfg401)
check(off == 133 and "Startadresse" in warn and "auf 1" in warn, f"Startadresse 401: 133 LEDs Verschiebung und Hinweis ({off})")
check(radar.ddp_shift("1.2.3.4", get=lambda u: {"if": {"live": {"dmx": {"addr": 1}}}}) == (0, ""), "Startadresse 1: keine Verschiebung, kein Hinweis")
pxs2 = radar.PixelStrip("eb", "1.2.3.4", band_items, rd, get=lambda u: cfg401 if u.endswith("/json/cfg") else fake_get(u))
pxs2.fetch()
check(pxs2.shift == 133 and pxs2.frame(1.0) == b"" and "Startadresse" in pxs2.warn,
      "Radar: Daten vorne um die Verschiebung gekuerzt (hier bleibt bei 20 LEDs nichts), Hinweis gemerkt")

# ---- WLED-Segmente waehrend DDP schlicht, danach wie vorher (vier Punkte statt einem, 29.11.2026) ----
posts = []
st_seg = {"seg": [{"id": 0, "start": 0, "stop": 10, "mi": True, "rev": True, "grp": 1, "spc": 0, "of": 0},
                  {"id": 1, "start": 10, "stop": 20, "mi": True, "rev": True, "grp": 1, "spc": 0, "of": 0}]}
def _post(u, d):
    posts.append((u, d))
    for sg in st_seg["seg"]:                            # WLED uebernimmt es
        for e in d["seg"]:
            if e["id"] == sg["id"]:
                sg.update({k: v for k, v in e.items() if k != "id"})


saved_seg = json.loads(json.dumps(st_seg))
gd = radar.SegGuard("1.2.3.4", get=lambda u: st_seg, post=_post, sleep=lambda x: None)
gd.plain()
check(posts and posts[-1][0] == "http://1.2.3.4/json/state" and all(s["mi"] is False and s["rev"] is False for s in posts[-1][1]["seg"]),
      "Radar/Einmessen: gespiegelt und umgekehrt aus")
gd.restore()
check(posts[-1][1]["seg"] == [{"id": 0, "mi": True, "rev": True, "grp": 1, "spc": 0, "of": 0}, {"id": 1, "mi": True, "rev": True, "grp": 1, "spc": 0, "of": 0}],
      "danach genau die alten Werte zurueck")
n = len(posts)
gd2 = radar.SegGuard("1.2.3.4", get=lambda u: {"seg": [{"id": 0, **radar.PLAIN}]}, post=lambda u, d: posts.append((u, d)), sleep=lambda x: None)
gd2.plain()
check(len(posts) == n, "schon schlicht: nichts geschrieben")
stubborn = {"seg": [{"id": 0, "mi": True, "rev": True, "grp": 1, "spc": 0, "of": 0}]}
gd3 = radar.SegGuard("1.2.3.4", get=lambda u: stubborn, post=lambda u, d: posts.append((u, d)), sleep=lambda x: None)
try:
    gd3.plain()
    held = False
except ValueError:
    held = True
check(held, "haelt WLED die Spiegelung fest (Preset laedt nach): Fehler statt falscher Punkte (Rueckmeldung: Umstellen hielt nicht)")
src_sh = open(os.path.join(PI, "show.py"), encoding="utf-8").read()
check("self._radar_set(False)                         # AUTO" in src_sh and "_px.guard.restore" in src_sh and 'self.eb_cal["guard"].restore' in src_sh,
      "Radar aus, AUTO, Einmessen-Ende und Dienstende stellen die Segmente zurueck")
wled_matrix.DdpSender = real_ddp

js = open(os.path.join(PI, "static", "sm", "room.js"), encoding="utf-8").read()
check("Richtung umdrehen" in js and "it.rev" in js, "Raumplan: Richtung umdrehen, Pixel 1 markiert")
check("function calBox" in js and "eb_cal" in js and "Ende A = diese LED" in js and "it.px0 = cal.px" in js, "Raumplan: Einmessen mit Regler und Enden A/B")
check("function ping()" in js and "createDelay" in js and "pingAngle()" in js and 'id="rping"' in open(os.path.join(PI, "static", "sm", "room.html"), encoding="utf-8").read(),
      "Sonar-Ping mit Echo, wenn der Strahl ueber das Nanoleaf faehrt (abschaltbar)")
check("radarToggle" in js and "{ radar: !radar }" in js and 'id="bradar"' in open(os.path.join(PI, "static", "sm", "room.html"), encoding="utf-8").read(),
      "Raumplan: Knopf Radar mit Strahl im Plan")
finish("test_radar")
