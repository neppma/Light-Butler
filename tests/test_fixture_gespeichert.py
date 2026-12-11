"""Fixture-Editor (11.12.2026, Freund: Gruppe der Nebelmaschine sprang nach dem Speichern zurueck): die Liste zeigt die
gespeicherte Gruppe und Adresse sofort, mit Hinweis 'gilt nach Neustart'; das Licht wechselt erst nach dem Neustart."""
import os
import tempfile

import yaml

from _common import PI, build, check, finish

import webpanel

cfg = yaml.safe_load(open(os.path.join(PI, "fixtures.yaml"), encoding="utf-8"))
cfg["nanoleaf_file"] = ""
cfg["fixtures"].append({"name": "fm", "nr": 32, "label": "FM-1500", "type": "fog_fm1500", "address": 491, "group": "ambient"})
path = os.path.join(tempfile.mkdtemp(prefix="s2l_fxg_"), "fixtures.yaml")
yaml.safe_dump(cfg, open(path, "w", encoding="utf-8"), allow_unicode=True)
rig, sh = build(config=path)
row = lambda: next(x for x in webpanel.fixtures_info(rig) if x["name"] == "fm")  # noqa: E731
check(row()["group"] == "ambient" and not row()["pending"], "vorher: Ambiente, nichts offen")
sh.command({"fx_save": {"name": "fm", "label": "FM-1500", "nr": 32, "address": 491, "group": "wash"}})
check(row()["group"] == "wash" and row()["pending"], "nach dem Speichern: Liste zeigt Wash, Hinweis gilt nach Neustart")
check(rig["fm"].group == "ambient", "Licht bleibt bis zum Neustart wie es war")
check("gilt nach Neustart" in webpanel.make_page(), "Panel zeigt den Hinweis")
pg = webpanel.make_page()
check("const fdirty=()=>{const ch=fk()!==F0;sv.disabled=!ch" in pg and "sv.textContent=ch?'Speichern':'✓ Gespeichert'" in pg,
      "Fixture-Speichern nur gruen bei Aenderung, sonst grau mit ✓ Gespeichert")
finish("test_fixture_gespeichert")
