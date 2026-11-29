"""Szenen-Automatik je Szene (29.11.2026, Wunsch von Markus): im Szenen-Editor anhaken, bei welchen Stufen eine Szene kommt
(Chillen, Groove, Party, Vollgas/Aufbau, Drop) oder "Nie automatisch". Angehakte Szenen gehen fuer ihre Stufe vor, die Stelle in
der Liste zaehlt fuer sie nicht mehr; Szenen ohne Haken laufen wie bisher nach ihrer Stelle. Sicherungen bleiben (nie Laser,
Ziele; Strobe nur mit Erlaubnis). Ohne Haken: Licht gleich, scenes.json gleich."""
import json
import os
import tempfile

from _common import build, Clock, check, finish

import webpanel
from scenes import AUTO_STAGES, Scene, auto_from_list, load_scenes, save_scenes, scene_from_dict, scene_to_dict

# ---- Daten ----
check([k for k, _ in AUTO_STAGES] == ["0", "1", "2", "3", "drop", "never"], "Stufen: Chillen, Groove, Party, Vollgas, Drop, Nie")
check(auto_from_list(["drop", "2", "x", 3]) == ("2", "3", "drop"), "nur bekannte Stufen, feste Reihenfolge")
check(auto_from_list(["2", "never"]) == ("never",), "Nie automatisch geht vor")
check(auto_from_list("2") == () and auto_from_list(None) == (), "falsche Werte: keine Haken")
check("auto" not in scene_to_dict(Scene("A")), "ohne Haken: scenes.json wie bisher")
s = scene_from_dict({"auto": ["3", "drop"]}, Scene("A"))
check(s.auto == ("3", "drop") and scene_to_dict(s)["auto"] == ["3", "drop"], "Haken werden gespeichert")
check(scene_from_dict({"name": "B"}, s).auto == ("3", "drop"), "andere Aenderung behaelt die Haken")
check(scene_from_dict({"auto": []}, s).auto == (), "alle Haken weg = wieder nach der Liste")
tmp = os.path.join(tempfile.mkdtemp(), "scenes.json")
save_scenes(tmp, [s, Scene("C")])
back = load_scenes(tmp)
check(back[0].auto == ("3", "drop") and back[1].auto == (), "nach dem Neustart gleich")
saved = json.load(open(tmp))["scenes"]
check("auto" in saved[0] and "auto" not in saved[1], "Datei: nur die Szene mit Haken hat einen Eintrag")


# ---- Automatik ----
def run(setup, secs=200, strobe=True):
    rig, sh = build(strobe=strobe, seed=3, pilot=True)
    sh.cfg.set("sa_on", 1)
    sh.cfg.set("sa_prob", 100)
    sh.cfg.set("sa_eb_share", 0)
    setup(sh)
    log, prev = [], None

    def step(t):
        nonlocal prev
        cur = sh.sa["name"] if sh.sa else None
        if cur and cur != prev:
            key = "drop" if sh.sa["drop"] else str(3 if sh.state in ("build", "drop") else max(0, min(3, int(sh._base_tier()))))
            log.append((cur, key))
        prev = cur
    Clock(sh).run(secs, step)
    return sh, log


def tag(names_keys):
    def setup(sh):
        for sc in sh.scene_defs:
            if sc.name in names_keys:
                sc.auto = auto_from_list(names_keys[sc.name])
    return setup


rig, sh0 = build(seed=3, pilot=True)
normal = [sc.name for sc in sh0.scene_defs if not sc.special and sc.name != "QUIZ" and sc.mix not in ("strobe", "lightning")
          and sc.preset not in (8, 32)]
first, last = normal[0], normal[-1]

sh, log = run(tag({first: ["drop"]}))
drops = [n for n, k in log if k == "drop"]
check(drops and all(n == first for n in drops), f"vorderste Szene mit Haken Drop kommt beim Drop ({drops[:4]})")
check(all(n != first for n, k in log if k != "drop"), "nur beim Drop, nicht bei anderen Stufen")

keys_seen = {k for _, k in run(lambda sh: None)[1]}
stage = next(k for k in ("2", "1", "3", "0") if k in keys_seen)
sh, log = run(tag({last: [stage]}))
at = [n for n, k in log if k == stage]
check(at and all(n == last for n in at), f"hinterste Szene mit Haken Stufe {stage} kommt dort ({at[:4]})")

sh, log = run(tag({n: ["never"] for n in normal[::2]}))
check(log and not ({n for n, _ in log} & set(normal[::2])), "Nie automatisch: diese Szenen kommen nie")

sh, log = run(tag({sc.name: ["3"] for sc in sh0.scene_defs if not sc.special}))
check(not [n for n, k in log if k in ("0", "1", "2")], "alle angehakt, keine fuer eine Stufe: dort keine Szene")

sh, log = run(lambda sh: [setattr(sc, "auto", ("0", "1", "2", "3", "drop")) for sc in sh.scene_defs])
specials = {s.name for s in sh.scene_defs if s.special} | {"QUIZ"}
check(log and not ({n for n, _ in log} & specials), "Haken bei Laser- und Ziel-Szenen wirken nicht")
strobe_sc = [s.name for s in sh0.scene_defs if s.mix in ("strobe", "lightning") and not s.special]
if strobe_sc:
    sh, log = run(tag({strobe_sc[0]: ["0", "1", "2", "3", "drop"]}), strobe=False)
    check(strobe_sc[0] not in {n for n, _ in log}, "Strobe-Szene mit Haken: ohne Strobe-Erlaubnis nie")

# ---- Panel ----
sh.pilot = False
sh.command({"scene_save": {"orig": first, "scene": {"name": first, "auto": ["1", "drop"]}}})
info = sh.scenes_info()
check(next(x for x in info["scenes"] if x["name"] == first)["auto"] == ["1", "drop"], "Speichern aus dem Panel")
check(info["options"]["stages"] == AUTO_STAGES, "Panel bekommt die Stufen")
page = webpanel.make_page()
check("id=\"e_auto\"" in page and "class=\"e_au\"" in page and "v.auto=" in page, "Editor: Haken je Stufe")
check("Kuerzel der Stufen\n  b.dataset.scene=s.name;" in page, "Szenenknoepfe behalten ihre Kennung")
check("AUTO_SHORT" in page and "className='sab'" in page, "Szenenliste: Kuerzel beim Bearbeiten")

check("h+=SCHELP;" in page and "So funktioniert eine Szene" in page and "Nie automatisch" in page,
      "Editor: aufklappbare Kurzanleitung")

finish("test_szenen_stufen")
