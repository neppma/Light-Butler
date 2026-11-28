"""Mitgelieferte Geraetetypen kommen mit jedem Update (28.11.2026, Bericht von Markus: Windows-Version von GitHub ueber eine
aeltere Installation, die drei neuen Typen fehlten). Die eigene fixtures.yaml bleibt bei einer Aktualisierung stehen, deshalb
liegt in jedem Paket geraetetypen.yaml mit allen mitgelieferten Typen; Rig ergaenzt daraus, was in fixtures.yaml fehlt."""
import io
import os
import shutil
import tempfile
import zipfile

import yaml

from _common import PI, check, finish

import dmx
import fixture_edit as fe
import pakete

src = open(os.path.join(PI, "fixtures.yaml"), encoding="utf-8").read()
allt = yaml.safe_load(src)["types"]
tf = yaml.safe_load(pakete.types_file(src))["types"]
check(tf == allt, "geraetetypen.yaml enthaelt alle Typen aus fixtures.yaml, unveraendert")

# alte Installation: fixtures.yaml ohne die neuen Typen, aber mit eigenem Geraet und eigenem, abgeaendertem Hazer
tmp = tempfile.mkdtemp(prefix="s2l_typen_")
try:
    old = yaml.safe_load(pakete.neutral_fixtures(src))
    for t in ("kingkong_6arm", "eurolite_smd48", "fog_fm1500"):
        del old["types"][t]
    old["types"]["hazer"]["burst"]["pump"] = 99
    old["fixtures"] = [{"name": "par1", "type": "par_rgbw_8ch", "address": 1, "group": "wash"}]
    yml = os.path.join(tmp, "fixtures.yaml")
    yaml.safe_dump(old, open(yml, "w", encoding="utf-8"), allow_unicode=True)
    r0 = dmx.Rig(yml)
    check("kingkong_6arm" not in r0.cfg["types"], "ohne geraetetypen.yaml: alte Typenliste (wie bisher)")
    with open(os.path.join(tmp, "geraetetypen.yaml"), "w", encoding="utf-8") as f:
        f.write(pakete.types_file(src))
    r1 = dmx.Rig(yml)
    names = {t["name"] for t in fe.type_summary(r1.base_cfg)}
    check({"kingkong_6arm", "eurolite_smd48", "fog_fm1500"} <= names, "nach dem Update: neue Typen im Fixture-Editor waehlbar")
    check(r1.cfg["types"]["hazer"]["burst"]["pump"] == 99, "eigene fixtures.yaml (ohne Paket-Kopfzeile): eigene Typen gehen vor")
    check([f.name for f in r1.fixtures] == ["par1"] and r1.check() == [], "eigene Geraete bleiben, Pruefung in Ordnung")
    check(open(yml, encoding="utf-8").read() == yaml.safe_dump(old, allow_unicode=True), "fixtures.yaml wird nie geaendert")
    # fixtures.yaml aus einem Paket (28.11.2026, Freund: alte gesperrte FM-1500 aus der gemailten Datei): neue Typen gehen vor
    pk = yaml.safe_load(pakete.neutral_fixtures(src))
    pk["types"]["fog_fm1500"]["locked"] = True
    pk["fixtures"] = old["fixtures"]
    with open(yml, "w", encoding="utf-8") as f:
        f.write(pakete.neutral_fixtures(src).split("\n", 1)[0] + "\n" + yaml.safe_dump(pk, allow_unicode=True))
    r2 = dmx.Rig(yml)
    check(not r2.cfg["types"]["fog_fm1500"].get("locked") and r2.cfg["types"]["fog_fm1500"] == allt["fog_fm1500"],
          "fixtures.yaml aus dem Paket: alte Kopie eines Typs wird durch den mitgelieferten ersetzt")
    with open(os.path.join(tmp, "geraetetypen.yaml"), "w", encoding="utf-8") as f:
        f.write("types: [kaputt")
    check(dmx.Rig(yml).fixtures[0].name == "par1", "defekte geraetetypen.yaml verhindert den Start nicht")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# in jedem Paket, und die Installationen kopieren sie jedes Mal (nur fixtures.yaml bleibt stehen)
for name, data in (("Pi", pakete.pi_zip(PI)), ("Windows", pakete.windows_zip(PI)), ("Mac", pakete.mac_full_zip(PI))):
    z = zipfile.ZipFile(io.BytesIO(data))
    hits = [n for n in z.namelist() if n.endswith("lichtshow/geraetetypen.yaml")]
    check(len(hits) == 1 and yaml.safe_load(z.read(hits[0]))["types"] == allt, f"{name}-Paket: geraetetypen.yaml mit allen Typen")
for f in ("install_pi.sh", "install_lightbutler_mac.sh", "install_windows.ps1"):
    t = open(os.path.join(PI, f), encoding="utf-8").read()
    check("geraetetypen" not in t, f"{f}: geraetetypen.yaml wird nicht ausgenommen, kommt bei jedem Update neu")

finish("test_geraetetypen_update")
