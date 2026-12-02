#!/usr/bin/env python3
"""Fingerabdruck des Programmstands fuer "schon getestet" (29.11.2026, Wunsch von Markus: deploy.sh testete dieselbe Fassung ein
zweites Mal). Aus dem Inhalt aller Dateien in pi/, mac/, tests/, docs/ (im Git oder neu, ohne ignorierte wie pi/VERSION und die
Zustandsdateien). Gleicher Inhalt = gleicher Abdruck, egal ob schon committet und in welchem Arbeitsordner.
python3 tests/stand_fp.py -> Abdruck; mit --merken: als gruen merken; mit --pruefen: Rueckgabe 0, wenn schon gruen."""
import hashlib
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEEP = 30


def fingerprint(root=ROOT):
    r = subprocess.run(["git", "ls-files", "-c", "-o", "--exclude-standard", "-z", "--", "pi", "mac", "tests", "docs"],
                       cwd=root, capture_output=True, timeout=60)
    if r.returncode != 0:
        return ""
    h = hashlib.sha1()
    for f in sorted(set(x for x in r.stdout.decode("utf-8", "replace").split("\0") if x)):
        p = os.path.join(root, f)
        if os.path.isfile(p):
            with open(p, "rb") as fh:
                h.update(f.encode("utf-8") + b"\0" + hashlib.sha1(fh.read()).digest())
    return h.hexdigest()


def store(root=ROOT):
    r = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=root, capture_output=True, text=True, timeout=20)
    d = r.stdout.strip()
    return os.path.join(root if not os.path.isabs(d) else "", d, "lb-tests-ok") if r.returncode == 0 and d else ""


def main(argv):
    fp = argv[2] if len(argv) > 2 else fingerprint()
    if not fp:
        return 1
    st = store()
    if len(argv) > 1 and argv[1] == "--merken" and st:
        try:
            old = [x for x in open(st).read().split() if x != fp]
        except OSError:
            old = []
        with open(st + ".neu", "w") as f:
            f.write("\n".join([fp] + old[:KEEP - 1]) + "\n")
        os.replace(st + ".neu", st)
        return 0
    if len(argv) > 1 and argv[1] == "--pruefen":
        try:
            return 0 if st and fp in open(st).read().split() else 1
        except OSError:
            return 1
    print(fp)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
