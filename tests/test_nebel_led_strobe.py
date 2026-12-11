"""Nebelmaschine mit LEDs als Ambiente blitzt beim STROBE mit (11.12.2026, Wunsch Freund); andere Ambiente-Lichter gehen
beim Strobe weiter ruhig aus. Der Nebel selbst bleibt gesperrt."""
import os
import tempfile

import yaml

from _common import PI, Clock, build, check, finish

cfg = yaml.safe_load(open(os.path.join(PI, "fixtures.yaml"), encoding="utf-8"))
cfg["nanoleaf_file"] = ""
cfg["fixtures"] += [{"name": "fm", "nr": 32, "label": "FM-1500", "type": "fog_fm1500", "address": 491, "group": "ambient"}]
path = os.path.join(tempfile.mkdtemp(prefix="s2l_fmst_"), "fixtures.yaml")
with open(path, "w", encoding="utf-8") as f:
    yaml.safe_dump(cfg, f, allow_unicode=True)
rig, sh = build(seed=4, strobe=True, config=path)
fm = rig["fm"]
check(fm in sh.rgb_amb and fm.fog, "FM-1500 in der Gruppe Ambiente")
clk = Clock(sh)
clk.run(2)
sh.command({"blitz": True})
mx = {"fm": 0, "theke_on": 0, "pump": 0}
for _ in range(80):
    clk.run(0.025)
    mx["fm"] = max(mx["fm"], fm.get("r") + fm.get("g") + fm.get("b"))
    mx["pump"] = max(mx["pump"], fm.get("pump"))
    th = rig["theke"] if "theke" in [f.name for f in rig.fixtures] else None
    if th is not None:
        mx["theke_on"] = max(mx["theke_on"], sum(th.get(k) for k in ("r", "g", "b") if k in th.map))
check(mx["fm"] > 600, "beim Strobe: LEDs der Nebelmaschine blitzen weiss mit (%d)" % mx["fm"])
check(mx["pump"] == 0, "Nebel bleibt aus")
check(mx["theke_on"] == 0, "anderes Ambiente (Theke) beim Strobe weiter aus")

# lange Show mit FM-1500 als Ambiente: nirgends ein Absturz (11.12.2026: Ambiente setzte einen Dimmer, den es nicht gibt)
sh.command({"blitz": False})
sh.command({"set": {"amb_scenes": 1, "amb_idle": 0.3}})
ok = True
try:
    clk.run(60)
    sh.pilot = False
    for cmd in ({"aim": "bank"}, {"aim": "bank"}, {"scene": "rot"}, {"scene": "All off"}, {"blackout": True}, {"blackout": False},
                {"wow": True}, {"wow": False}, {"allbright": True}, {"allbright": False}, {"scene": "rot"}, {"auto": True}):
        try:
            sh.command(cmd)
        except ValueError:
            pass
        clk.run(3)
except Exception as e:                                  # noqa: BLE001
    ok = False
    import traceback; traceback.print_exc()
check(ok, "60 s Show, Ziel, Szenen, Blackout, WOW, Alles hell: kein Absturz")

# Nebel-Knopf (11.12.2026, Freund: kein Nebel auf DMX): dunkle Lichtbilder (Ziel, Ruhe, Laser-Abschnitt) beendeten den Schub
import time as _t
for grp in ("fx", "ambient"):
    c3 = yaml.safe_load(open(path, encoding="utf-8"))
    c3["fixtures"][-1]["group"] = grp
    p3 = os.path.join(tempfile.mkdtemp(prefix="s2l_fmn_"), "fixtures.yaml")
    with open(p3, "w", encoding="utf-8") as f:
        yaml.safe_dump(c3, f, allow_unicode=True)
    r3, s3 = build(seed=6, strobe=False, config=p3)
    f3 = r3["fm"]
    k3 = Clock(s3)
    k3.run(2)
    s3.pilot = False
    s3.command({"aim": "bank"})                             # Ziel: alles ausser Spider und Moving Head per blackout() dunkel
    s3.cfg.set("fog_via", 0)
    T0 = [9000.0]
    s3._fog_clock = lambda: T0[0]
    s3.command({"hold": {"name": "fog", "on": True}})
    _t.sleep(0.02)
    k3.run(0.5)
    pump = r3.render_all()[r3.target][f3.address - 1 + f3.map["pump"] - 1]
    check(pump == 255, "Gruppe %s, Ziel aktiv: Nebel-Knopf gibt Nebel auf DMX aus (%d)" % (grp, pump))
    s3.command({"blackout": True})
    k3.run(0.1)
    check(r3.render_all()[r3.target][f3.address - 1 + f3.map["pump"] - 1] == 0, "BLACKOUT: Nebel sofort aus")
    s3.command({"blackout": False})

for grp in ("fx", "bars", "wash", "uv"):
    c2 = yaml.safe_load(open(path, encoding="utf-8"))
    c2["fixtures"][-1]["group"] = grp
    p2 = os.path.join(tempfile.mkdtemp(prefix="s2l_fmg_"), "fixtures.yaml")
    with open(p2, "w", encoding="utf-8") as f:
        yaml.safe_dump(c2, f, allow_unicode=True)
    ok2 = True
    try:
        r2, s2 = build(seed=5, strobe=True, config=p2)
        k2 = Clock(s2)
        k2.run(40)
        s2.command({"blitz": True})
        k2.run(3)
        s2.command({"blitz": False})
        s2.pilot = False
        s2.command({"scene": "rot"})
        k2.run(3)
    except Exception as e:                              # noqa: BLE001
        ok2 = False
        print(grp, repr(e))
    check(ok2, "FM-1500 in Gruppe %s: kein Absturz" % grp)
finish("test_nebel_led_strobe")
