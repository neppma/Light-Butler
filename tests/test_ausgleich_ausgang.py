"""Ausgleich je Ausgang (29.11.2026, Wunsch von Markus): WLED, Nanoleaf und Pixel-Matrix ueber WLAN kommen spaeter als DMX ueber
Kabel. Je vorhandenem Ausgang ein Regler 0..300 ms (alle WLEDs gemeinsam, einzeln aufklappbar) (levels.json out_delays, Befehl out_delay), der die Bilder dieses Ausgangs zurueckhaelt;
der Testpuls kann nur auf einem Ausgang blitzen (sync_only). Ohne Eintrag bleibt das Licht gleich, BLACKOUT sowie Laser- und
Nebel-Kanaele gehen sofort aus. Ausgaenge mit "Nicht vorhanden" bekommen keinen Regler."""
import collections
import json
import os
import tempfile

from _common import build, check, finish

import dmx
import webpanel

rig, sh = build()
L = sh.out_list()
names = {o["name"] for o in L}
dmx_t = rig.target
grp = next(o for o in L if o["t"] == "wled")
wled = [x["t"] for x in grp["subs"]]
check([o["t"] for o in L] == [dmx_t, "wled"] and grp["name"] == "WLED (alle)" and len(wled) == 3,
      f"Liste: DMX-Kette und ein Regler fuer alle WLEDs ({sorted(names)})")
check(all(o["ms"] == 0 for o in L) and all(x["ms"] is None for x in grp["subs"]), "Start: alle 0 ms, einzeln = wie alle")
sh.cfg.set("wled_have", 0)
check(all(o["t"] != "wled" for o in sh.out_list()), "WLED nicht vorhanden: kein WLED-Regler")
check(len(sh.out_list()) != 1, "nur ein Ausgang: keine Liste (dann reicht der Ton-Licht-Versatz)")
sh.cfg.set("wled_have", 1)

# Befehl
w = wled[0]
sh.command({"out_delay": {"t": "wled", "ms": 87}})
check(sh.out_delays == {"wled": 90}, "auf 10 ms gerundet und gemerkt")
check(sh._target_delays() == {t: 4 for t in wled}, "gemeinsamer Wert gilt fuer jedes WLED, DMX bleibt 0")
sh.command({"out_delay": {"t": w, "ms": 0}})
check(sh._target_delays() == {t: 4 for t in wled[1:]}, "einzeln 0: nur dieses WLED weicht ab")
sh.command({"out_delay": {"t": w, "ms": None}})
check(sh._target_delays() == {t: 4 for t in wled}, "wie alle: wieder der gemeinsame Wert")
sh.command({"out_delay": {"t": "wled", "ms": 900}})
check(sh.out_delays["wled"] == 300, "hoechstens 300 ms")
sh.command({"out_delay": {"t": w, "ms": 50}})
try:
    sh.command({"out_delay": {"t": "1.2.3.4", "ms": 50}})
    bad = False
except ValueError:
    bad = True
check(bad or "1.2.3.4" not in sh.out_delays, "unbekannter Ausgang abgelehnt")
sh.command({"out_delay": {"t": w, "ms": None}})
sh.command({"out_delay": {"t": "wled", "ms": 0}})
check(sh.out_delays == {}, "0 beim gemeinsamen = Eintrag weg")
snap = sh.snapshot()
check(snap["out_list"] and snap["sync_only"] == "", "Status zeigt Liste und Testpuls-Ziel")

# Ausgabe: Bilder je Ziel zurueckhalten
out = dmx.Output.__new__(dmx.Output)
out.rig, out.delay_now, out._tdq, out._instant, out.target_delay = rig, False, collections.deque(), None, {}


def frame(n):
    return {t: bytes([n % 256]) * 512 for t in rig.targets()}


same = all(out._per_target(frame(i)) == frame(i) for i in range(10))
check(same, "ohne Ausgleich: jedes Bild unveraendert (Licht gleich)")
out.target_delay = {w: 3}
res = [out._per_target(frame(i)) for i in range(10)]
check(res[9][w][100] == 6 and res[9][dmx_t][100] == 9, "WLED 3 Bilder spaeter, DMX sofort")
out.delay_now = True
check(out._per_target(frame(20))[w][100] == 20, "BLACKOUT: sofort, ohne Ausgleich")
out.delay_now = False
out._tdq.clear()
out.target_delay = {dmx_t: 4}
inst = out.instant_channels().get(dmx_t, [])
check(inst, "es gibt sofortige Kanaele (Laser, Nebel)")
for i in range(6):
    out._per_target({t: bytes([200]) * 512 for t in rig.targets()})
cur = {t: bytes([200]) * 512 for t in rig.targets()}
b = bytearray(cur[dmx_t])
for i in inst:
    b[i] = 0
cur[dmx_t] = bytes(b)
got = out._per_target(cur)[dmx_t]
check(all(got[i] == 0 for i in inst), "Laser/Nebel aus: sofort aus, auch mit Ausgleich")

# Show gibt den Ausgleich an die Ausgabe
class FakeOut:
    def __init__(self):
        self.delay_frames, self.delay_now, self.target_delay, self.debug, self.senders = 0, False, {}, None, {}

    def set_enabled(self, *a, **kw):
        pass

    def notify(self):
        pass

    def __getattr__(self, k):
        return lambda *a, **kw: None


sh.output = FakeOut()
sh.command({"out_delay": {"t": "wled", "ms": 100}})
sh.update(1000.0)
check(sh.output.target_delay == {t: 4 for t in wled}, f"100 ms = 4 Bilder fuer jedes WLED ({sh.output.target_delay})")
sh.output = None

# Testpuls nur auf einem Ausgang
sh._render_blackout()
dark = rig.render_all()
sh.command({"sync_only": w, "sync_test": True})
sh.sync_t = 0.0
sh._render_sync_test(0.01)
frames = rig.render_all()
check(frames[w] != dark[w] and frames[dmx_t] == dark[dmx_t], "Testpuls 'nur dieser': nur das WLED blitzt")
sh.command({"sync_only": "wled"})
sh._render_sync_test(0.01)
fr = rig.render_all()
check(all(fr[t] != dark[t] for t in wled) and fr[dmx_t] == dark[dmx_t], "nur WLED (alle): alle WLEDs blitzen, DMX dunkel")
for t in wled:                                      # jedes WLED, auch Ambiente (Theke, Couchtisch), wenn genau es gewaehlt ist
    sh.command({"sync_only": t})
    sh._render_sync_test(0.01)
    fr = rig.render_all()
    check(fr[t] != dark[t] and fr[dmx_t] == dark[dmx_t], f"nur {t}: blitzt, DMX bleibt dunkel")
sh.command({"sync_only": ""})
sh._render_sync_test(0.02)
frames = rig.render_all()
check(all(frames[t] != dark[t] for t in wled) and frames[dmx_t] != dark[dmx_t],
      "Testpuls alle: DMX und jedes WLED blitzen, auch Theke und Couchtisch (Fehlerbericht Markus)")
par = rig["par"]
check(all(frames[dmx_t][par.address - 1 + i] == dark[dmx_t][par.address - 1 + i] for i in range(par.n)),
      "Barlicht (Arbeitslicht an der Bar) bleibt beim Testpuls ruhig")
sh.command({"sync_test": False})

# levels.json merkt es
with tempfile.TemporaryDirectory() as d:
    sh.levels_path = os.path.join(d, "levels.json")
    sh._levels_save()
    saved = json.load(open(sh.levels_path))
    check(saved.get("out_delays") == {"wled": 100}, "levels.json: out_delays")
    rig2, sh2 = build()
    sh2.levels_path = sh.levels_path
    sh2._levels_load()
    check(sh2.out_delays == {"wled": 100}, "nach dem Neustart wieder da")

# Testpuls hart und 100 % (Wunsch von Markus): Gruppen-Regler zaehlen nicht, das Nanoleaf schaltet ohne Ueberblendung sofort
rig3, sh3 = build()
for k in sh3.glevel:
    sh3.glevel[k] = 0.3
sh3.master = 0.4
sh3.command({"sync_test": True})
sh3.update(2000.0)
sh3.sync_t = sh3._t_now
sh3.update(2000.025)
bar = next(fx for fx in rig3.fixtures if fx.group == "bars")
z = bar.zones()[0]
val = rig3.render_all()[rig3.target][bar.address - 1 + bar.map[z["r"]] - 1]
check(val == 255, f"Testpuls: 100 %, auch mit Gruppen-Regler 30 % und Master 40 % ({val})")
sh3.command({"sync_test": False})
sh3.update(2000.05)
val = rig3.render_all()[rig3.target][bar.address - 1 + bar.map[z["r"]] - 1]
check(val < 255, "ohne Testpuls zaehlen die Gruppen-Regler wieder")

import nanoleaf  # noqa: E402


class Sock:
    def __init__(self):
        self.sent = []

    def sendto(self, data, dest):
        self.sent.append(data)


ns = nanoleaf.NanoleafSender.__new__(nanoleaf.NanoleafSender)
ns.paused, ns.want_effect, ns.dest, ns.ids, ns.version = False, None, ("x", 1), [5], "v1"
ns.fps, ns.trans, ns.hard, ns.last_sent, ns.last_t, ns.sock = 10.0, 1, False, None, 0.0, Sock()
ns.send(bytes([255] * 3) + bytes(509))
ns.send(bytes(512))                                   # 0 ms spaeter: normal wartet es auf das naechste Paket (10/s)
check(len(ns.sock.sent) == 1 and ns.sock.sent[0][-1] == 1, "normal: 10 Pakete/s mit Ueberblendung (wie bisher)")
ns.hard, ns.last_t = True, 0.0
ns.sock.sent.clear()
ns.send(bytes([255] * 3) + bytes(509))
ns.last_t -= 0.03
ns.send(bytes(512))
check(len(ns.sock.sent) == 2 and all(p[-1] == 0 for p in ns.sock.sent) and ns.sock.sent[0][-5:-2] == bytes([255] * 3),
      "Testpuls: Nanoleaf ein und aus sofort, ohne Ueberblendung, voll hell")

# Ganzer Bildablauf mit Musik (Fehlerbericht Markus 29.11.2026: das Effektband leuchtete beim Testpuls dauernd, weil danach die
# Effektband-Automatik ihr Preset und volle Helligkeit setzte): Preset bleibt Solid weiss, die Helligkeit nur im Blitz
rig5, sh5 = build()
eb = next(fx for fx in rig5.fixtures if "preset" in fx.map)
t = 5000.0
for i in range(400):                                  # 10 s Musik im Simulator, AUTO laeuft
    sh5.update(t)
    t += 0.025
sh5.command({"sync_test": True})
dims, pres, flashes = [], set(), 0
for i in range(400):
    sh5.update(t)
    t += 0.025
    if i < 4:
        continue
    fl = t - 0.025 - sh5.sync_t < sh5.SYNC_FLASH_S
    flashes += fl
    dims.append((fl, eb.values["dimmer"]))
    pres.add(eb.values["preset"])
check(flashes > 5, f"Testpuls blitzt im Simulator ({flashes} Blitz-Bilder)")
check(pres == {35}, f"Effektband: immer Solid weiss ({pres})")
check(all(d == 255 for f, d in dims if f) and all(d == 0 for f, d in dims if not f),
      "Effektband: hell nur im Blitz, sonst dunkel (scharfe Kanten)")

# King Kong (Fehlerbericht Markus 29.11.2026: blieb beim Freund schwarz): Farbe, Dimmer, Center-Beam, Bodenpunkte voll
import yaml  # noqa: E402

with open(os.path.join(os.path.dirname(dmx.__file__), "fixtures.yaml"), encoding="utf-8") as fh:
    kcfg = yaml.safe_load(fh)
kcfg["nanoleaf_file"] = ""
kcfg["fixtures"].append({"name": "kk", "nr": 30, "label": "King Kong", "type": "kingkong_6arm", "address": 451, "group": "bars"})
kpath = os.path.join(tempfile.mkdtemp(), "fixtures.yaml")
yaml.safe_dump(kcfg, open(kpath, "w", encoding="utf-8"), allow_unicode=True)
rig6, sh6 = build(config=kpath)
sh6.glevel["bar"] = 0.0                               # Regler Bars ganz unten: der Testpuls blitzt trotzdem
sh6.command({"sync_test": True})
sh6.update(7000.0)
sh6.sync_t = sh6._t_now
sh6.update(7000.025)
kk = rig6["kk"]
fr = rig6.render_all()[rig6.target]
got = {p: fr[kk.address - 1 + kk.map[p] - 1] for p in ("r", "g", "b", "w", "dimmer", "center_beam", "motif")}
check(all(v == 255 for v in got.values()), f"King Kong blitzt voll, auch mit Regler Bars auf 0 ({got})")
check(all(fr[kk.address - 1 + kk.map[p] - 1] == 0 for p in ("laser_red", "laser_green")), "Laser bleiben aus")

# TV (API): Regler erst, wenn /api/takt abgefragt wird; minus = frueher; Testpuls-Feld fuer das Dashboard
rig7, sh7 = build()
check(all(o["t"] != "tv" for o in sh7.out_list()), "ohne Abfrage: kein TV-Regler")
t = 8000.0
for i in range(600):                                   # 15 s Musik: Takt-Uhr stabil
    sh7.update(t)
    t += 0.025
w0 = 1795500000.0
sh7.takt_clock.b0, sh7.takt_clock.t0, sh7.takt_clock.bpm = 100.0, w0, 120.0
a = sh7.takt(w0)
tvrow = next((o for o in sh7.out_list() if o["t"] == "tv"), None)
check(tvrow is not None and tvrow["lo"] == -300, "nach einer Abfrage: Regler TV (API), auch minus")
sh7.command({"out_delay": {"t": "tv", "ms": -150}})
check(sh7.out_delays["tv"] == -150, "minus wird gemerkt")
b = sh7.takt(w0)
check(abs((b["beat"] - a["beat"]) - 0.3) < 0.01 and b["zeit"] == a["zeit"],
      f"minus 150 ms bei 120 BPM: Schlag 0,3 frueher gemeldet ({a['beat']} -> {b['beat']})")
check(sh7._target_delays() == {} and sh7.output is None, "TV wirkt nicht auf Licht-Ausgaenge")
check(b["testpuls"] is False, "Testpuls aus: testpuls false")
sh7.command({"sync_test": True, "sync_only": "tv"})
check(sh7.takt(w0)["testpuls"] is True, "Testpuls nur TV: Dashboard blitzt")
sh7.command({"sync_only": ""})
check(sh7.takt(w0)["testpuls"] is True, "Testpuls alle: auch das Dashboard")
sh7.command({"sync_test": False})
sh7.command({"out_delay": {"t": "tv", "ms": -900}})
check(sh7.out_delays["tv"] == -300, "hoechstens 300 ms frueher")

# Pixel-Matrix: eigener Regler, Verzoegerung, Testpuls
import wled_matrix  # noqa: E402

rig4, sh4 = build()
sh4.matrix = wled_matrix.Matrix.__new__(wled_matrix.Matrix)
check(all(o["t"] != "matrix" for o in sh4.out_list()), "Matrix aus (pm_on): kein Regler")
sh4.cfg.set("pm_on", 1)
check(any(o["t"] == "matrix" and o["name"] == "Pixel-Matrix" for o in sh4.out_list()), "Matrix an: eigener Regler")
sh4.command({"out_delay": {"t": "matrix", "ms": 50}})
check(sh4._target_delays() == {}, "Matrix-Wert wirkt nicht auf die Art-Net-Ziele")


class MSend:
    def __init__(self):
        self.sent = []

    def send(self, d):
        self.sent.append(d)


m = wled_matrix.Matrix.__new__(wled_matrix.Matrix)
m._dq, m.sender = collections.deque(), MSend()
for i in range(5):
    m._send(bytes([i]), {"delay": 2})
check([d[0] for d in m.sender.sent] == [0, 0, 0, 1, 2], f"Matrix: 2 Bilder spaeter ({[d[0] for d in m.sender.sent]})")
m._send(bytes([9]), {"delay": 0})
check(m.sender.sent[-1][0] == 9, "Matrix: ohne Verzoegerung sofort (wie bisher)")
seen = {}


class FakeMatrix:
    def tick(self, s, cfg):
        seen.update(s)


sh4.matrix = FakeMatrix()
sh4.cfg.set("light_delay_ms", 50)
sh4.update(3000.0)
check(seen.get("delay") == 4 and "sync" not in seen, f"Matrix: Licht-Verzoegerung 50 ms plus Ausgleich 50 ms = 4 Bilder ({seen.get('delay')})")
sh4.command({"sync_test": True})
sh4.update(3000.025)
sh4.sync_t = sh4._t_now
sh4.update(3000.05)
check(seen.get("sync") is True, "Testpuls: Matrix blitzt mit")
sh4.command({"sync_only": "matrix"})
sh4.update(3000.075)
check("sync" in seen, "Testpuls nur Matrix")
sh4.command({"sync_only": wled[0]})
seen.clear()
sh4.update(3000.1)
check("sync" not in seen, "Testpuls nur ein WLED: Matrix normal")
sh4.override = "blackout"
sh4.update(3000.125)
check(seen.get("delay") == 0, "BLACKOUT: Matrix sofort")

page = webpanel.make_page()
check('id="odbox"' in page and "function drawOd" in page and "out_delay:{t:t,ms:v}" in page and "nur dieser" in page
      and "einzeln einstellen" in page and "wie alle" in page,
      "Panel: Ausgleich je Ausgang im Bereich Ton und Licht abgleichen")
finish("test_ausgleich_ausgang")
