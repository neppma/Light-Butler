#!/usr/bin/env python3
"""Testbeat zum Abgleich von Ton und Licht (29.11.2026, Wunsch von Markus fuer die Anlage eines Freundes): gleichmaessig 100 BPM,
auf jedem Schlag eine harte Kick mit kurzem Klick obendrauf, darunter ein leiser durchgehender Klangteppich und eine Hi-Hat auf den
Achteln (ohne sie war zwischen den Kicks Stille und die Erkennung sah eine Pause). 100 BPM liegt unter der Blitzgrenze ohne
Strobe-Erlaubnis (2 pro Sekunde). Man spielt ihn ueber die Anlage, schaltet in den Einstellungen den Testpuls ein und stellt
den Ton-Licht-Versatz, bis Kick und Blitz fuer das Ohr zusammenfallen.

Neu bauen: python3 pi/testbeat.py  (-> static/testbeat.mp3, braucht lame oder ffmpeg). Nur Ton, aufs Licht wirkt nichts."""
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np

import eichstueck as es

BPM = 100
DURATION = 240                  # s
LEAD_IN = 2.0                   # s Stille am Anfang


PAD = 0.18                      # leiser Klangteppich: durchgehend Musik, nie digitale Stille (29.11.2026, am Pi: zwischen den
HAT = 0.12                      # Kicks -120 dB, die Erkennung hielt das fuer Pause und fand keinen Takt), Hi-Hat auf den Achteln


def build():
    n = int(DURATION * es.RATE)
    buf = np.zeros(n, np.float32)
    k = es.kick(1.0)
    rng = np.random.default_rng(3)
    click = rng.normal(0, 0.5, int(0.006 * es.RATE)) * np.linspace(1, 0, int(0.006 * es.RATE))   # 6 ms Klick: genauer Einsatz
    t, per = LEAD_IN, 60.0 / BPM
    es.pad(buf, LEAD_IN, DURATION - 1.0, PAD, rng, bar_s=4 * per)
    while t < DURATION - 1.0:
        es.mix(buf, t, k * 0.9)
        es.mix(buf, t, click)
        es.mix(buf, t + per / 2, es.hat(rng, HAT))
        t += per
    peak = float(np.max(np.abs(buf))) or 1.0
    return buf / peak * 0.9


def write_mp3(path, x):
    with tempfile.TemporaryDirectory() as d:
        wav = os.path.join(d, "t.wav")
        es.write_wav(wav, x)
        if shutil.which("lame"):
            cmd = ["lame", "--quiet", "-b", "128", "--tt", "Light-Butler Testbeat 100 BPM", "--ta", "Light-Butler", wav, path]
        elif shutil.which("ffmpeg"):
            cmd = ["ffmpeg", "-loglevel", "error", "-y", "-i", wav, "-b:a", "128k", "-metadata", "title=Light-Butler Testbeat 100 BPM", path]
        else:
            raise RuntimeError("lame oder ffmpeg fehlt")
        subprocess.run(cmd, check=True)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "testbeat.mp3")
    write_mp3(out, build())
    print(f"{out}: {DURATION} s, {BPM} BPM")
