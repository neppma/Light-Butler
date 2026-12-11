"""Laser in AUTO (vom Nutzer ausdruecklich freigegebene Ausnahme zu Regel 2, 28.11.2026: King Kong an der Decke beim Freund).
Nur mit Einstellung laser_auto UND Haken je Geraet; nur mit Musik ab Stufe Party und beim Drop; BLACKOUT, Freeze, Szene und
Stille schalten sofort ab; ohne Strobe-Erlaubnis hoechstens 2 Pulse/s. Geraetemodi (Kanal 26) beim Drop nur mit
laser_auto_macro und Strobe-Erlaubnis, Reset nie. Ohne Einstellung bleibt alles wie bisher."""
import os
import tempfile

import yaml

from _common import PI, Clock, build, check, finish

import fixture_edit as fe

with open(os.path.join(PI, "fixtures.yaml"), encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
cfg["nanoleaf_file"] = ""
cfg["fixtures"].append({"name": "kk", "nr": 30, "label": "King Kong", "type": "kingkong_6arm", "address": 451, "group": "bars"})
tmp = tempfile.mkdtemp(prefix="s2l_lauto_")
path = os.path.join(tmp, "fixtures.yaml")
yaml.safe_dump(cfg, open(path, "w", encoding="utf-8"), allow_unicode=True)


def run(setting=1, haken=True, strobe=True, macro=0, secs=120, seed=4, share=100):
    rig, sh = build(seed=seed, config=path, strobe=strobe, pilot=True)
    kk = rig["kk"]
    kk.extra["laser_auto"] = haken
    sh.cfg.set("laser_auto", setting)
    sh.cfg.set("laser_auto_macro", macro)
    sh.cfg.set("laser_auto_share", share)
    g = lambda p: rig.render_all()[rig.target][kk.address - 1 + kk.map[p] - 1]
    out = []
    clk = Clock(sh)
    clk.run(secs, lambda t: out.append((t, g("laser_red"), g("laser_green"), g("mode"), sh.state, sh.eff_tier())))
    return rig, sh, clk, g, out


_, _, _, _, o = run(setting=0)
check(max(max(x[1], x[2]) for x in o) == 0, "Einstellung aus (Standard): nie Laser in AUTO")
_, _, _, _, o = run(haken=False)
check(max(max(x[1], x[2]) for x in o) == 0, "ohne Haken am Geraet: nie Laser in AUTO")
rig, sh, clk, g, o = run()
on = [x for x in o if x[1] or x[2]]
check(on, "Einstellung und Haken: Laser in AUTO")
check(all(x[4] not in ("idle", "gap") for x in on), "nur mit Musik (King Kong lebhaft: ab Chillen eine Stufe hoeher)")
check(all(x[3] <= 50 for x in o), "ohne laser_auto_macro: Kanal 26 bleibt auf DMX")
# Anteil (11.12.2026): 100 % = wie bisher, weniger = weniger Laser-Takte, 0 = aus
cnt = lambda o2: sum(1 for x in o2 if x[1] or x[2])  # noqa: E731
n100 = cnt(o)
n50 = cnt(run(share=50)[4])
n25 = cnt(run(share=25)[4])
n0 = cnt(run(share=0)[4])
check(n100 > n50 > n25 > 0 and n0 == 0, f"Anteil: 100 % {n100}, 50 % {n50}, 25 % {n25}, 0 % {n0} Laser-Bilder")
fr = rig.render_all()[rig.target]
dark_ok = True
rig2_, sh2_, clk2_, g2_, _o = run(secs=1)
lit, cbm = [], []


def w2(t):
    frm = rig2_.render_all()[rig2_.target]
    k = rig2_["kk"]
    las = frm[k.address - 1 + k.map["laser_red"] - 1] or frm[k.address - 1 + k.map["laser_green"] - 1]
    others = max([frm[f.address - 1 + f.map[p] - 1] for f in rig2_.fixtures if not f.locked and f is not k
                  and (f.target or rig2_.target) == rig2_.target
                  for p in ([q for z in f.zones() for q in z.values()] or (["dimmer"] if "dimmer" in f.map else []))] or [0])
    own = max(frm[k.address - 1 + k.map[p] - 1] for p in ("r", "g", "b", "w"))
    if las:
        cbm.append(max(frm[k.address - 1 + k.map[p] - 1] for p in ("center_beam", "motif", "strip1", "strip2")))
    if las:
        lit.append((others, own))


clk2_.run(100, w2)
check(cbm and max(cbm) == 0, "Laser an: Center-Beam, Bodenpunkte und LED-Ringe aus")
check(lit and all(o == 0 for o, w in lit), "Laser an: alle anderen Geraete dunkel")
check(any(w == 0 for o, w in lit) and any(w > 0 for o, w in lit), "gemischt: mal ganz dunkel, mal mit den aeusseren Lichtern des King Kong")
sh.command({"blackout": True})
clk.run(0.1)
check(g("laser_red") == 0 and g("laser_green") == 0, "BLACKOUT: Laser sofort aus")
sh.command({"blackout": False})
sh.command({"freeze": True})
clk.run(0.1)
check(g("laser_red") == 0 and g("laser_green") == 0, "Freeze: Laser aus")

# ohne Strobe-Erlaubnis hoechstens 2 Pulse pro Sekunde
_, _, _, _, o = run(strobe=False, secs=120)
ups = [o[i][0] for i in range(1, len(o)) if (o[i][1] or o[i][2]) and not (o[i - 1][1] or o[i - 1][2])]
worst = max((sum(1 for u in ups if t <= u < t + 1.0) for t in ups), default=0)
check(worst <= 2, f"ohne Strobe-Erlaubnis hoechstens 2 Pulse pro Sekunde (gemessen {worst})")

# Geraetemodi beim Drop: nur mit laser_auto_macro und Strobe-Erlaubnis, Reset nie
_, _, _, _, o = run(macro=1, secs=150)
check(any(x[3] == 51 and x[4] == "drop" for x in o) and all(x[3] in (0, 51) for x in o), "Drop mit Geraetemodi: Kanal 26 auf 51, sonst 0, nie Reset")
_, _, _, _, o = run(macro=1, strobe=False, secs=150)
check(all(x[3] == 0 for x in o), "ohne Strobe-Erlaubnis keine Geraetemodi")

# Haken im Fixture-Editor: gespeichert, nur bei Geraeten mit Laser
import dmx  # noqa: E402
r = dmx.Rig(path)
check(fe.cmd_laser_auto(r, "kk", True) is True and r["kk"].extra["laser_auto"], "Haken setzen wirkt sofort")
check(dmx.Rig(path)["kk"].extra.get("laser_auto") is True, "Haken bleibt nach dem Neustart (fixtures_user.json)")
try:
    fe.cmd_laser_auto(r, "par", True)
    check(False, "Geraet ohne Laser abgelehnt")
except ValueError:
    check(True, "Geraet ohne Laser abgelehnt")
fe.cmd_laser_auto(r, "kk", False)
check(not dmx.Rig(path)["kk"].extra.get("laser_auto"), "Haken entfernen")
finish("test_laser_auto")
