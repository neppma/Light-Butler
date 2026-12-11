"""Show-Assistent mit King Kong (11.12.2026, Freund: der King Kong blieb in der erzeugten Show dunkel). Geraete mit mehreren
Lichtern (Typ-Schluessel parts) bekommen die Dimmer-Clips ihrer Gruppe auch auf Center-Beam, Bodenpunkte und LED-Ringe.
Anlage ohne solche Geraete: Vorschlag unveraendert."""
import os
import tempfile

import yaml

from _common import PI, build, check, finish

from showman import assistant as a
from showman import timeline as tl
from showman.api import ShowManager

DOC = {"name": "Lied", "bpm": 120.0, "beats_per_bar": 4, "beat_offset": 0.0, "duration": 160.0, "tracks": [], "groups": [], "scenes": [], "scene_clips": []}
OPTS = {"laser": True, "fog": False, "strobe": False, "move": True, "ambient": False, "style": "club", "wild": 0.6, "seed": 1}

rig0, sh0 = build()
meta0 = ShowManager(sh0, tempfile.mkdtemp(prefix="s2l_akk0_")).meta()
plain, _, _ = a.suggest(DOC, meta0, OPTS)
check(a.multi_parts(plain["tracks"], meta0) == [], "eigene Anlage ohne King Kong: keine zusaetzlichen Spuren")

for grp in ("bars", "fx"):
    cfg = yaml.safe_load(open(os.path.join(PI, "fixtures.yaml"), encoding="utf-8"))
    cfg["nanoleaf_file"] = ""
    cfg["fixtures"].append({"name": "kk", "nr": 30, "label": "King Kong", "type": "kingkong_6arm", "address": 451, "group": grp})
    path = os.path.join(tempfile.mkdtemp(prefix="s2l_akk_"), "fixtures.yaml")
    yaml.safe_dump(cfg, open(path, "w", encoding="utf-8"), allow_unicode=True)
    rig, sh = build(config=path)
    meta = ShowManager(sh, tempfile.mkdtemp(prefix="s2l_akk1_")).meta()
    new, plan, _ = a.suggest(DOC, meta, OPTS)
    own = [t for t in new["tracks"] if t["target"].get("fixture") == "kk"]
    check({"center_beam", "motif", "strip1", "strip2"} <= {t["attr"] for t in own}, f"Gruppe {grp}: King Kong bekommt Center-Beam, Bodenpunkte, LED-Ringe")
    comp = tl.compile_show(dict(new, name="K"), rig)
    check(comp is not None and not comp.warnings, f"Gruppe {grp}: Show laesst sich uebersetzen ({getattr(comp, 'warnings', None)})")
    lit = 0
    for t in [c["t"] + 0.1 for tr in own if tr["attr"] == "center_beam" for c in tr["clips"]][:20]:
        st = comp.evaluate(t).get("kk") or {}
        lit = max(lit, float(st.get("center_beam") or 0))
    check(lit > 0, f"Gruppe {grp}: Center-Beam leuchtet in der Show ({lit})")
finish("test_assistent_kingkong")
