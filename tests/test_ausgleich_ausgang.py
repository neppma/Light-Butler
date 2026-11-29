"""Ausgleich je Ausgang (29.11.2026, Wunsch von Markus): WLED und Nanoleaf ueber WLAN kommen spaeter als DMX ueber Kabel. Je
vorhandenem Ausgang ein Regler 0..300 ms (levels.json out_delays, Befehl out_delay), der die Bilder dieses Ausgangs zurueckhaelt;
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
wled = [o["t"] for o in L if o["t"] != dmx_t and not str(o["t"]).startswith("nanoleaf:")]
check(any(o["t"] == dmx_t and o["name"] == "DMX-Kette" for o in L) and wled, f"Liste: DMX-Kette und WLEDs ({sorted(names)})")
check(all(o["ms"] == 0 for o in L), "Start: alle 0 ms")
sh.cfg.set("wled_have", 0)
check(all(o["t"] == dmx_t or str(o["t"]).startswith("nanoleaf:") for o in sh.out_list()), "WLED nicht vorhanden: keine WLED-Regler")
check(len(sh.out_list()) != 1, "nur ein Ausgang: keine Liste (dann reicht der Ton-Licht-Versatz)")
sh.cfg.set("wled_have", 1)

# Befehl
w = wled[0]
sh.command({"out_delay": {"t": w, "ms": 87}})
check(sh.out_delays == {w: 90}, "auf 10 ms gerundet und gemerkt")
sh.command({"out_delay": {"t": w, "ms": 900}})
check(sh.out_delays[w] == 300, "hoechstens 300 ms")
try:
    sh.command({"out_delay": {"t": "1.2.3.4", "ms": 50}})
    bad = False
except ValueError:
    bad = True
check(bad or "1.2.3.4" not in sh.out_delays, "unbekannter Ausgang abgelehnt")
sh.command({"out_delay": {"t": w, "ms": 0}})
check(w not in sh.out_delays, "0 = Eintrag weg")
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
sh.command({"out_delay": {"t": w, "ms": 100}})
sh.update(1000.0)
check(sh.output.target_delay == {w: 4}, f"100 ms = 4 Bilder fuer diesen Ausgang ({sh.output.target_delay})")
sh.output = None

# Testpuls nur auf einem Ausgang
sh._render_blackout()
dark = rig.render_all()
sh.command({"sync_only": w, "sync_test": True})
sh.sync_t = 0.0
sh._render_sync_test(0.01)
frames = rig.render_all()
check(frames[w] != dark[w] and frames[dmx_t] == dark[dmx_t], "Testpuls 'nur dieser': nur das WLED blitzt")
for t in wled:                                      # jedes WLED, auch Ambiente (Theke, Couchtisch), wenn genau es gewaehlt ist
    sh.command({"sync_only": t})
    sh._render_sync_test(0.01)
    fr = rig.render_all()
    check(fr[t] != dark[t] and fr[dmx_t] == dark[dmx_t], f"nur {t}: blitzt, DMX bleibt dunkel")
sh.command({"sync_only": ""})
sh._render_sync_test(0.02)
frames = rig.render_all()
check(frames[w] != dark[w] and frames[dmx_t] != dark[dmx_t], "Testpuls alle: DMX und WLED blitzen")
sh.command({"sync_test": False})

# levels.json merkt es
with tempfile.TemporaryDirectory() as d:
    sh.levels_path = os.path.join(d, "levels.json")
    sh._levels_save()
    saved = json.load(open(sh.levels_path))
    check(saved.get("out_delays") == {w: 100}, "levels.json: out_delays")
    rig2, sh2 = build()
    sh2.levels_path = sh.levels_path
    sh2._levels_load()
    check(sh2.out_delays == {w: 100}, "nach dem Neustart wieder da")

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

page = webpanel.make_page()
check('id="odbox"' in page and "function drawOd" in page and "out_delay:{t:t,ms:v}" in page and "nur dieser" in page,
      "Panel: Ausgleich je Ausgang im Bereich Ton und Licht abgleichen")
finish("test_ausgleich_ausgang")
