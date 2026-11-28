"""King Kong in Szenen (28.11.2026, Bericht vom Freund mit nur einem King Kong): der Licht-Mix wandert bei hoechstens drei
Geraeten ueber die Teile des Geraets (Center-Beam, LED-Ringe, aeussere Lichter, Bodenpunkte), Ruhig bewegt Arme und
Karussell sichtbar, Ziele stellen jeden Arm und den Winkel des Karussells einzeln, eine Szene mit Bewegung gibt ein Ziel frei,
der Szenen-Editor zeigt allgemeine Gruppen nur der eigenen Anlage. Laser und Strobe-LEDs sind nie Teile."""
import os
import tempfile

import yaml

from _common import PI, Clock, build, check, finish

import dmx
import scenes
import show as sw
from audio import Simulator

cfg = yaml.safe_load(open(os.path.join(PI, "fixtures.yaml"), encoding="utf-8"))
cfg["nanoleaf_file"] = ""
cfg["fixtures"] = [{"name": "king_kong", "nr": 1, "label": "King Kong", "type": "kingkong_6arm", "address": 1, "group": "bars"},
                   {"name": "mini_strobe", "nr": 3, "label": "Strobe", "type": "eurolite_smd48", "address": 41, "group": "fx"}]
path = os.path.join(tempfile.mkdtemp(prefix="s2l_kks_"), "fixtures.yaml")
with open(path, "w", encoding="utf-8") as f:
    yaml.safe_dump(cfg, f, allow_unicode=True)
aim_file = os.path.join(os.path.dirname(path), "aim.json")
rig = dmx.Rig(path)
sh = sw.Show(rig, Simulator(), aim_file=aim_file, strobe=False, settings_file=None, scenes_file=None, mixxx=None,
             texts_file=None, genre_file=None)
sh._rng.seed(4)
sh.pilot = False
kk = rig["king_kong"]
clk = Clock(sh)
clk.run(5)


def g(p):
    return rig.render_all()[rig.target][kk.address - 1 + kk.map[p] - 1]


# ---- Licht-Mix ueber die Teile ----
check(sh.scenes.part_fx == {"king_kong"}, "nur zwei Geraete: der King Kong bekommt Teile im Lauflicht")
order = sorted(sh.scenes.scan_idx, key=sh.scenes.scan_idx.get)
check(order[:5] == ["king_kong#center_beam", "king_kong#strip1", "king_kong#strip2", "king_kong", "king_kong#motif"],
      "Reihenfolge von innen nach aussen: Center-Beam, Ringe, aeussere Lichter, Bodenpunkte")
check(not any(p in scenes.PART_PARAMS for p in kk.laser_params | {"strobe_a", "strobe_b", "mode"}), "Laser, Strobe-LEDs, Makro nie Teile")
sh.command({"scene": "Back And Forth Slow"})
lit = {"center_beam": 0, "strip1": 0, "strip2": 0, "motif": 0}
both = [0]


def watch(t):
    for p in lit:
        if g(p) > 0:
            lit[p] += 1
    if g("center_beam") > 200 and g("motif") > 200:
        both[0] += 1


clk.run(16, watch)
check(all(v > 0 for v in lit.values()), "Back And Forth: jedes Teil leuchtet einmal")
check(both[0] == 0, "Back And Forth: Center-Beam und Bodenpunkte nie gleichzeitig hell (das Licht wandert)")
check(g("laser_red") == 0 and g("laser_green") == 0 and g("strobe_a") == 0, "Laser und Strobe-LEDs bleiben aus")

# ---- Ruhig: sichtbare Bewegung ----
sh.command({"scene_save": {"orig": None, "scene": {"name": "AW", "move": "calm", "mix": "static", "color": "auto", "mspeed": "slow"}}})
sh.command({"scene": "AW"})
r = []
clk.run(40, lambda t: r.append((g("tilt1"), g("axis_x"))))
check(max(x[0] for x in r) - min(x[0] for x in r) > 80, "Ruhig: Arme schwingen weit (nicht nur +-3)")
check(max(x[1] for x in r) - min(x[1] for x in r) > 100, "Ruhig: Karussell faehrt langsam hin und her")

# ---- Ziele: jeder Arm, Karussell ----
sh.command({"scene": "AW"})                     # Szene aus
sh.command({"aim": "tisch"})
check(sh.aim == "tisch", "Ziel Tisch gewaehlt")
av = sh._aim_vals()
check(len(av["arms"]["king_kong"]) == 6 and "king_kong" in av["heads"], "Ziel-Editor: 6 Arme und Karussell fuer den King Kong")
for k, v in enumerate((20, 60, 100, 140, 180, 220), 1):
    sh.command({"aim_set": {"bar": "king_kong", "arm": k, "arm_v": v}})
sh.command({"aim_set": {"bar": "king_kong", "head_v": 40}})
sh.command({"aim_set": {"vega_u": 0.3, "vega_v": 0.4}})          # Panel ohne Tilt-Werte: Arme bleiben
clk.run(6)
check([g(f"tilt{k}") for k in range(1, 7)] == [20, 60, 100, 140, 180, 220], "Ziel: jeder Arm an seiner Stelle")
check(g("axis_x") == 40, "Ziel: Karussell auf dem eigenen Winkel")
sh.command({"aim_save": True})
again = sh._load_aim(rig)
check(again["tisch"]["bars_per"]["king_kong"] == [20, 60, 100, 140, 180, 220] and again["tisch"]["heads"]["king_kong"] == 40,
      "Ziel gespeichert und wieder geladen")
sh.command({"scene": "AW"})
check(sh.aim is None and "Ziel freigegeben" in sh.note, "Szene mit Bewegung gibt das Ziel frei")

# ---- Szenen-Editor: allgemeine Gruppen der eigenen Anlage ----
ks = sh._scene_kinds()
check([k[0] for k in ks] == ["bar", "fx"] and ks[0][2] == "King Kong", "Editor: nur vorhandene Gruppen, mit den eigenen Geraeten")
check(all("Docooler" not in k[1] and "Vega" not in k[1] for k in scenes.KIND_LABELS), "Gruppennamen ohne Geraete einer Anlage")

# ---- eigene Anlage (viele Geraete): keine Teile ----
rig2, sh2 = build()
check(sh2.scenes.part_fx == set() and "docooler_1" in sh2.scenes.scan_idx, "viele Geraete: Lauflicht wie bisher von Geraet zu Geraet")
check(sh2._scene_kinds()[0][2] == "4× Docooler 90W RGBW", "gleiche Geraete zusammengefasst")

# ---- Beam und Moving Head: Regler nur, wenn ein Geraet sie kann (28.11.2026) ----
check(sh._beam_has() == {"gobo": False, "zoom": False, "roll": False, "prism": False}, "ohne Moving Head: keine Beam-Regler")
check(sh._aim_vals()["spot"] is False if sh.aim else True, "ohne Moving Head: Ziel ohne Moving-Head-Regler")
sh.command({"aim": "tisch"})
check(sh._aim_vals()["spot"] is False, "Ziel-Editor: Moving-Head-Regler ausgeblendet")
bh = sh2._beam_has()
check(bh["gobo"] and bh["zoom"] and bh["roll"] and bh["prism"], "eigene Anlage mit Vega: alle Beam-Regler")
st = sh.snapshot() if hasattr(sh, "snapshot") else {}
check(st.get("beam", {}).get("has") == sh._beam_has(), "Status meldet die vorhandenen Beam-Regler")

finish("test_kingkong_szenen")
