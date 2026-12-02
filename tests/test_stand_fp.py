"""Schon getesteten Stand nicht noch einmal testen (29.11.2026, Wunsch von Markus: deploy.sh testete dieselbe Fassung ein zweites
Mal). tests/stand_fp.py rechnet den Fingerabdruck aus dem Dateiinhalt (unabhaengig davon, ob committet), run_all.sh merkt ihn bei
gruen, deploy.sh prueft ihn und laesst die Tests dann weg."""
import os
import subprocess
import sys

from _common import ROOT, check, finish

sys.path.insert(0, os.path.join(ROOT, "tests"))
import stand_fp  # noqa: E402

a = stand_fp.fingerprint()
check(len(a) == 40 and a == stand_fp.fingerprint(), "Fingerabdruck: 40 Zeichen, gleich bei gleichem Inhalt")
p = os.path.join(ROOT, "tests", "_fp_probe_neu.txt")
open(p, "w").write("x")
try:
    b = stand_fp.fingerprint()
finally:
    os.remove(p)
check(b != a and stand_fp.fingerprint() == a, "eine neue oder geaenderte Datei aendert ihn, danach wieder gleich")
run_all = open(os.path.join(ROOT, "tests", "run_all.sh"), encoding="utf-8").read()
dep = open(os.path.join(ROOT, "deploy.sh"), encoding="utf-8").read()
check("stand_fp.py --merken" in run_all and 'fp0" = "$(python3 tests/stand_fp.py' in run_all, "run_all.sh merkt nur, wenn sich waehrend der Tests nichts geaendert hat")
check("stand_fp.py --pruefen" in dep and "schon gruen, kein zweiter Lauf" in dep, "deploy.sh laesst schon gepruefte Staende aus")
check(subprocess.run([sys.executable, os.path.join(ROOT, "tests", "stand_fp.py"), "--pruefen", "0" * 40], cwd=ROOT).returncode == 1,
      "unbekannter Stand: nicht als geprueft")
finish("test_stand_fp")
