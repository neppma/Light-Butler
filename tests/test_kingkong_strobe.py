"""Eigene Strobe-LED des Six-armed King Kong (28.11.2026, Markus: "die Strobe-LED wird nicht angesprochen"): laeuft bei
STROBE (Taster blitz) und beim Strobo-Burst mit, Tempo nach Blitzen/s; nur mit Strobe-Erlaubnis; danach sofort 0; ohne
King Kong (eigene Anlage) bleibt das Licht gleich."""
import os
import tempfile

import yaml

from _common import PI, Clock, build, check, finish

with open(os.path.join(PI, "fixtures.yaml"), encoding="utf-8") as f:
    cfg = yaml.safe_load(f)
cfg["nanoleaf_file"] = ""
cfg["fixtures"].append({"name": "kk", "nr": 30, "label": "King Kong", "type": "kingkong_6arm", "address": 451, "group": "bars"})
path = os.path.join(tempfile.mkdtemp(prefix="s2l_kks_"), "fixtures.yaml")
yaml.safe_dump(cfg, open(path, "w", encoding="utf-8"), allow_unicode=True)


def run(strobe):
    rig, sh = build(seed=3, config=path, strobe=strobe)
    kk = rig["kk"]
    g = lambda p: rig.render_all()[rig.target][kk.address - 1 + kk.map[p] - 1]
    clk = Clock(sh)
    before = []
    clk.run(10, lambda t: before.append((g("strobe_a"), g("strobe_b"))))
    during = []
    sh.command({"hold": {"name": "blitz", "on": True}})
    clk.run(2, lambda t: during.append((g("strobe_a"), g("strobe_b"), g("strobe"))))
    sh.command({"hold": {"name": "blitz", "on": False}})
    after = []
    clk.run(1, lambda t: after.append((g("strobe_a"), g("strobe_b"))))
    return before, during, after


b, d, a = run(True)
check(set(b) == {(0, 0)}, "ohne STROBE: Strobe-LED aus")
check(all(x[0] >= 40 and x[0] == x[1] for x in d[2:]) and {x[2] for x in d} == {0}, "STROBE mit Erlaubnis: Strobe-LED (Kanal 20/21) laeuft, Kanal 11 nicht")
check(set(a[1:]) == {(0, 0)}, "Loslassen: sofort wieder aus")
b, d, a = run(False)
check({x[:2] for x in d} == {(0, 0)}, "ohne Strobe-Erlaubnis: Strobe-LED bleibt aus (Regel 4)")
finish("test_kingkong_strobe")
