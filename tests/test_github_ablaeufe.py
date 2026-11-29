"""GitHub baut bei jedem git push auf main von selbst (29.11.2026, Wunsch von Markus: das Pi-ZIP musste von Hand ins Release,
den Windows-Installer musste er von Hand anstossen): Pakete (pi/pakete.py) und Windows-Installer und Mac-App haengen sich an
das Release v1.0, ein neuer Push bricht den laufenden Bau ab."""
import os

import yaml

from _common import ROOT, check, finish

W = os.path.join(ROOT, ".github", "workflows")


def load(n):
    d = yaml.safe_load(open(os.path.join(W, n), encoding="utf-8"))
    return d, d.get(True, d.get("on"))


for n in ("pakete.yml", "windows-setup.yml", "mac-dmg.yml"):
    d, on = load(n)
    check("push" in on and on["push"]["branches"] == ["main"] and "workflow_dispatch" in on, f"{n}: bei jedem Push auf main und von Hand")
    check(d.get("concurrency", {}).get("cancel-in-progress") is True, f"{n}: neuer Push bricht den alten Bau ab")
    src = open(os.path.join(W, n), encoding="utf-8").read()
    check("v1.0" in src and "--clobber" in src, f"{n}: ersetzt die Dateien im Release v1.0")
src = open(os.path.join(W, "pakete.yml"), encoding="utf-8").read()
check("for k in pi mac musik-mac pegelkurven" in src and "pi/pakete.py" in src, "Pakete: Pi, Mac, Musik-Mac, Pegelkurven")
import pakete  # noqa: E402

check(all(k in pakete.CLI for k in ("pi", "mac", "musik-mac", "pegelkurven")), "die Paketnamen gibt es in pakete.py")
finish("test_github_ablaeufe")
