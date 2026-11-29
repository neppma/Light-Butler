"""Karge Stellen (nur Kick, Stille dazwischen) bleiben Musik (29.11.2026, Testbeat am Pi: galten als Dauer-Pause vor dem
Drop, und aubio fand dort nur jeden dritten Schlag). Einstellung sparse_kick, Standard an (Wunsch von Markus 29.11.2026), aus = wie frueher: an, gilt ein
Pegelabfall bei gleichmaessigem Takt erst als Pause, wenn der naechste Kick nicht kommt, und ein Kick auf dem erwarteten
Schlag zaehlt als Schlag. Gemessen mit aubio: 24 von 73 Schlaegen aus, 73 von 73 an; Eichstueck unveraendert."""
import numpy as np

from _common import build, check, finish

import eichstueck as E
import settings
from audio import Analyzer

p = next(x for x in settings.DEFS if x.key == "sparse_kick")
check(p.default == 1.0, "Standard an (Wunsch von Markus 29.11.2026)")

BPM, LEAD, DUR = 100, 2.0, 40


def kicks_only():
    buf = np.zeros(int(DUR * E.RATE), np.float32)
    k = E.kick(1.0)
    t = LEAD
    while t < DUR - 1:
        E.mix(buf, t, k * 0.9)
        t += 60 / BPM
    return buf / np.max(np.abs(buf)) * 0.18           # leise wie am Pi gemessen (Spitze etwa -15 dB)


X = kicks_only()


class LikeAubio(Analyzer):
    """Meldet nur jeden dritten Schlag, wie aubio am Pi bei nur Kicks."""
    def poll(self, now=None):
        f = super().poll(now)
        return f._replace(beat_count=f.beat_count // 3)


def run(wait, cls=Analyzer):
    an = cls(rate=E.RATE)
    rig, sh = build(source=an)
    sh.cfg.set("sparse_kick", wait)
    t0, pos, states, st0 = 1795500000.0, 0, {}, None
    for i in range(int(DUR / 0.025)):
        end = int((i + 1) * 0.025 * E.RATE)
        while pos + 512 <= end:
            an.process(X[pos:pos + 512])
            pos += 512
        sh.update(t0 + i * 0.025)
        if i * 0.025 > 12:
            st0 = sh.step if st0 is None else st0
            states[sh.state] = states.get(sh.state, 0) + 1
    n = sum(states.values())
    return states.get("gap", 0) / n, states.get("normal", 0) / n, sh.step - st0


g0, _n0, _s0 = run(0)
g1, n1, _s1 = run(1)
want = int((DUR - 1 - 12) * BPM / 60)
_g, _n, a0 = run(0, LikeAubio)
_g, n2, a1 = run(1, LikeAubio)
check(a0 < 0.5 * want, f"aus: verpasste Schlaege bleiben verpasst ({a0} von {want}, wie frueher)")
check(abs(a1 - want) <= 2, f"an: Kick auf dem erwarteten Schlag zaehlt ({a1} von {want})")
check(n2 > 0.85, f"an, wie aubio: trotzdem Musik ({n2:.0%})")
check(g0 > 0.5, f"aus: nur Kicks gelten meist als Pause ({g0:.0%}, wie frueher)")
check(g1 < 0.1 and n1 > 0.85, f"an: nur Kicks sind Musik (Pause {g1:.0%}, normal {n1:.0%})")
finish("test_pause_im_takt")
