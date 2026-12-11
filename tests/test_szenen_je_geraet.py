"""Szenen je Geraet (29.11.2026, Wunsch von Markus fuer den King Kong eines Freundes): im Szenen-Editor einzelne Geraete waehlen
und je Geraet Farbe (wie die Szene, wie im Panel oder fest), Helligkeit, Bewegung und Tempo, feste Kanalwerte und Laser
einstellen. Sicherheit: Strobe-Kanaele nur mit Strobe-Erlaubnis, Nebel und gesperrte Kanaele nie, Laser nur mit der
Haken "Laser freigegeben" am Geraet (Regel 2 vereinfacht 29.11.2026, frueher zusaetzlich Einstellung, Musik und Puls)
(ohne Erlaubnis hoechstens 2 Pulse/s) und sofort aus bei BLACKOUT, Freeze, Stille, Ziel und Szenenwechsel."""
import os
import tempfile

import yaml

from _common import PI, Clock, build, check, finish

import dmx
import scenes
import show as sw
import webpanel
from audio import Simulator

cfg = yaml.safe_load(open(os.path.join(PI, "fixtures.yaml"), encoding="utf-8"))
cfg["nanoleaf_file"] = ""
cfg["fixtures"] = [{"name": "king_kong", "nr": 1, "label": "King Kong", "type": "kingkong_6arm", "address": 1, "group": "bars"},
                   {"name": "mini_strobe", "nr": 3, "label": "Strobe", "type": "eurolite_smd48", "address": 41, "group": "fx"},
                   {"name": "nebel", "nr": 4, "label": "FM", "type": "fog_fm1500", "address": 51, "group": "fx"}]
path = os.path.join(tempfile.mkdtemp(prefix="s2l_sjg_"), "fixtures.yaml")
with open(path, "w", encoding="utf-8") as f:
    yaml.safe_dump(cfg, f, allow_unicode=True)
rig = dmx.Rig(path)
sh = sw.Show(rig, Simulator(), aim_file=os.devnull, strobe=False, settings_file=None, scenes_file=None, mixxx=None,
             texts_file=None, genre_file=None)
sh._rng.seed(5)
sh.pilot = False
kk, smd, fm = rig["king_kong"], rig["mini_strobe"], rig["nebel"]
clk = Clock(sh)
clk.run(6)


def g(fx, p):
    return rig.render_all()[rig.target][fx.address - 1 + fx.map[p] - 1]


# ---- Daten: Pruefung ----
s = scenes.scene_from_dict({"name": "x", "fx": {"king_kong": {"color": "lila?", "level": 3, "ch": {"axis_z": 999}, "move": "circle"}}})
check(s.fx == {"king_kong": {"move": "circle", "ch": {"axis_z": 255}}}, "unbekannte Farbe weg, Helligkeit 100 % = Standard, Werte begrenzt")
check("fx" not in scenes.scene_to_dict(scenes.Scene()), "Szenen ohne Einstellungen je Geraet: scenes.json wie bisher")
clean = sh._scene_fx_clean({"king_kong": {"ch": {"laser_red": 255, "axis_z": 50}, "laser": {"laser_red": 80}},
                            "nebel": {"ch": {"pump": 255, "r": 10}}, "gibtsnicht": {"level": 0.5}})
check(clean == {"king_kong": {"ch": {"axis_z": 50}}, "nebel": {"ch": {"r": 10}}},
      "Laser nie als Kanal, Laser ohne Haken weg, Nebel-Pumpe nie, unbekannte Geraete weg")
devs = {d["name"]: d for d in sh.scene_devices()}
check(set(devs) == {"king_kong", "mini_strobe", "nebel"} and devs["king_kong"]["moves"] and devs["king_kong"]["laser_hint"],
      "Editor: Geraete der Anlage, King Kong mit eigener Bewegung, Laser-Hinweis ohne Haken")
chs = {c["p"]: c for c in devs["king_kong"]["chans"]}
check("laser_red" not in chs and chs["strobe"]["strobe"] and chs["strobe_a"]["strobe"] and not chs["axis_z"]["strobe"] and chs["axis_x"]["desc"],
      "Kanaele mit Beschreibung, Strobe-Kanaele gekennzeichnet, Laser nicht dabei")
check("pump" not in {c["p"] for c in devs["nebel"]["chans"]}, "Nebel-Pumpe nicht einstellbar")
check("dimmer" not in chs, "Dimmer kein fester Kanal (macht der Regler Helligkeit)")
check(chs["tilt1"]["move"] and chs["axis_x"]["move"] and chs["axis_x_speed"]["move"] and not chs["strobe"]["move"],
      "Arm-, Karussell- und Tempo-Kanaele als Bewegung gekennzeichnet (Hinweis: fest = steht still)")

# ---- Farbe, Helligkeit, feste Kanaele je Geraet ----
sh.command({"scene_save": {"orig": None, "scene": {"name": "T", "mix": "static", "color": "blau", "move": "home",
                                                  "fx": {"king_kong": {"color": "rot", "ch": {"axis_z": 200, "strobe": 150, "dimmer": 255}},
                                                         "mini_strobe": {"level": 0.5}}}}})
sh.command({"scene": "T"})
clk.run(1.5)
check((g(kk, "r"), g(kk, "g"), g(kk, "b")) == (255, 0, 0), "King Kong rot, obwohl die Szene blau ist")
check(g(kk, "axis_z") == 200, "fester Kanalwert (Drehung Center-Beam)")
check(g(kk, "strobe") == 0, "Strobe-Kanal ohne Strobe-Erlaubnis: aus")
check(g(fm, "pump") == 0, "Nebel nie")
sh.master = 0.5
clk.run(0.3)
check(100 <= g(kk, "r") <= 140, f"General Dimmer wirkt weiter (Rot {g(kk, 'r')})")
check("dimmer" not in next(x for x in sh.scene_defs if x.name == "T").fx["king_kong"]["ch"], "fester Dimmer wird beim Speichern verworfen")
sh.master = 1.0
sh.strobe = True
clk.run(0.3)
check(g(kk, "strobe") == 150, "mit Strobe-Erlaubnis: fester Strobe-Wert")
sh.strobe = False
sh.command({"blackout": True})
clk.run(0.2)
check(g(kk, "axis_z") == 0 and g(kk, "r") == 0, "BLACKOUT geht vor")
sh.command({"blackout": False})

# ---- Bewegung und Tempo je Geraet ----
sh.command({"scene_save": {"orig": "T", "scene": {"fx": {"king_kong": {"move": "circle", "mspeed": "fast"}}}}})
r = []
clk.run(8, lambda t: r.append(g(kk, "tilt1")))
check(max(r) - min(r) > 60, "Szene Mitte, King Kong mit eigener Bewegung Kreis: die Arme bewegen sich")
check(sh._fx_mspeed(kk) == 2.0 and sh._fx_mspeed(smd) == 1.0, "Tempo je Geraet (schnell), sonst das der Szene")

# ---- Laser in eigenen Szenen ----
sh.command({"scene_save": {"orig": "T", "scene": {"fx": {"king_kong": {"laser": {"laser_green": 60}}}}}})
check(sh.scene_defs[[x.name for x in sh.scene_defs].index("T")].fx == {}, "Laser ohne Haken wird nicht gespeichert")
kk.extra["laser_auto"] = True
sh.command({"scene_save": {"orig": "T", "scene": {"fx": {"king_kong": {"laser": {"laser_green": 60}}}}}})
lz = []
clk.run(0.1)
clk.run(3, lambda t: lz.append(g(kk, "laser_green")))
check(set(lz) == {153} and g(kk, "laser_red") == 0, "Haken gesetzt: nur der gewaehlte gruene Laser, dauerhaft 60 % (keine Einstellung, kein Puls)")
for what, on, off in (("BLACKOUT", {"blackout": True}, {"blackout": False}), ("FREEZE", {"hold": {"name": "freeze", "on": True}},
                                                                            {"hold": {"name": "freeze", "on": False}})):
    sh.command(on)
    lz = []
    clk.run(1.5, lambda t: lz.append(g(kk, "laser_green")))
    check(max(lz) == 0, what + ": Laser sofort aus")
    sh.command(off)
sh.command({"aim": "tisch"})
lz = []
clk.run(1.5, lambda t: lz.append(g(kk, "laser_green")))
check(max(lz) == 0, "Ziel aktiv: Laser aus")
sh.command({"aim": "tisch"})
sh.command({"scene": "Back And Forth Slow"})
lz = []
clk.run(2, lambda t: lz.append(g(kk, "laser_green")))
check(max(lz) == 0, "andere Szene: Laser sofort aus")
sh.command({"scene": "T"})
sh.state = "idle"
sh.update(clk.t)
check(g(kk, "laser_green") == 153, "Stille: Laser bleibt (nur BLACKOUT, Freeze, Ziel und Szenenende schalten aus)")
kk.extra["laser_auto"] = False
clk.run(2)
lz = []
clk.run(1.5, lambda t: lz.append(g(kk, "laser_green")))
check(max(lz) == 0, "Haken wieder weg: Laser aus, auch wenn die Szene sie noch hat")

# ---- eigene Anlage: Szenen ohne Einstellungen je Geraet wie bisher ----
rig2, sh2 = build()
check(all(not x.fx for x in sh2.scene_defs), "mitgelieferte Szenen ohne Einstellungen je Geraet")
check(any(d["name"] == "vega" and d["kind"] == "spot" for d in sh2.scene_devices()), "Moving Head in der Geraeteliste")

# ---- Kanal 26 (Geraete-Programme) in eigenen Szenen (29.11.2026, vom Nutzer freigegeben) ----
check(chs["mode"]["hi"] == 250 and chs["mode"]["lo"] == 0, "Kanal 26: Regler bis 250 (Zufall und Ton), Reset nie")
if sh.override == "blackout":
    sh.command({"blackout": True})
sh.command({"scene_save": {"orig": None, "scene": {"name": "Prog", "mix": "static", "color": "rot", "move": "home",
                                                  "fx": {"king_kong": {"ch": {"mode": 120}}}}}})
sh.command({"scene": "Prog"})
clk.run(0.5)
check(g(kk, "mode") == 120, f"Szene: Zufallsprogramm des Geraets (120, ist {g(kk, 'mode')})")
sh.command({"scene_save": {"orig": "Prog", "scene": {"name": "Prog", "fx": {"king_kong": {"ch": {"mode": 255}}}}}})
clk.run(0.3)
check(g(kk, "mode") == 250, "255 (Reset) wird nie gesendet, hoechstens 250")
sh.command({"blackout": True})
clk.run(0.2)
check(g(kk, "mode") <= 50, "BLACKOUT: zurueck auf DMX")
sh.command({"blackout": True})
clk.run(0.3)
sh.sc = None                                         # Szene vorbei (anderer Weg als der Knopf: gilt je Bild)
clk.run(0.3)
check(g(kk, "mode") <= 50, "Szene vorbei: wieder hoechstens 50")
check(not smd.allowed_modes and smd.name not in {f.name for f in sh.prog_fx}, "Geraete ohne eigene Programme: unveraendert")

# ---- alte Szene mit festem Dimmer 0 (vor dem 29.11.2026 gespeichert) macht das Geraet nicht mehr dunkel ----
rig3, sh3 = build()
sh3.pilot = False
sh3.command({"scene_save": {"orig": None, "scene": {"name": "Alt", "mix": "static", "color": "rot", "move": "home"}}})
sc_alt = next(x for x in sh3.scene_defs if x.name == "Alt")
k3 = next(f for f in rig3.fixtures if "dimmer" in f.map and f.zones())
sc_alt.fx = {k3.name: {"ch": {"dimmer": 0}}}
sh3.command({"scene": "Alt"})
Clock(sh3).run(1.0)
check(k3.values["dimmer"] > 0, f"alte Szene: fester Dimmer 0 wirkt nicht mehr ({k3.name} {k3.values['dimmer']})")

page = webpanel.make_page()
check("f_mvw" in page and "f_mvc" in page and "fest = steht still" in page, "Editor: Hinweis bei festen Bewegungs-Kanaelen")
check("let SCKEEP=true" in page and "dirty();SCKEEP=false;SEL=S.scene_last||s.name;loadScenes()" in page and "keep.open.indexOf(p.dataset.n)" in page,
      "Editor: geoeffnete Geraete bleiben nach Testen offen, nach Speichern zu")

check("ev.target.id==='e_name'||!(S.mode==='scene'&&S.scene===s.name)" in page and "d.addEventListener('input',live)" in page
      and "LT=setTimeout(()=>{const v=collect();c({scene_save:{orig:s.name,scene:v}})" in page, "Editor: laeuft die Szene, wirken Regler sofort (Name ausgenommen)")

finish("test_szenen_je_geraet")
