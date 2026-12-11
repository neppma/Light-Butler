"""Strobe im Drop (11.12.2026, Wunsch Freund): Einstellung drop_strobe gibt waehrend der ganzen Drop-Phase einen Strobo-Burst
je Takt (oder 2./4. Takt). Nur mit Strobe-Erlaubnis; aus (Standard) = wie bisher ein Burst am Drop-Anfang."""
from _common import Clock, build, check, finish


def run(ds, strobe=True, secs=150):
    rig, sh = build(seed=4, strobe=strobe)
    sh.command({"set": {"drop_strobe": ds}})
    clk = Clock(sh)
    starts, drop_t, prev = [], 0.0, 0.0
    def cb(t):
        nonlocal drop_t, prev
        if sh.state == "drop":
            drop_t += 0.025
        if sh.burst_start != prev:
            starts.append((t, sh.state))
            prev = sh.burst_start
    clk.run(secs, cb)
    return starts, drop_t


s0, d0 = run(0)
s1, d1 = run(1)
s3, _ = run(3)
sn, _ = run(1, strobe=False)
check(d0 > 5, f"Simulator hat Drops ({d0:.0f} s)")
in0 = [x for x in s0 if x[1] == "drop"]
in1 = [x for x in s1 if x[1] == "drop"]
in3 = [x for x in s3 if x[1] == "drop"]
check(len(in1) > len(in0), f"jeder Takt: mehr Bursts im Drop ({len(in0)} -> {len(in1)})")
check(len(in0) <= len(in3) <= len(in1), f"jeder 4. Takt: weniger als jeder Takt ({len(in3)})")
check(not sn, "ohne Strobe-Erlaubnis: nie ein Burst")
finish("test_strobe_im_drop")
