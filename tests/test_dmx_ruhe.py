"""DMX-Ruhe (02.12.2026): die 4in1-Washes nehmen neue Werte nur an, wenn das ganze DMX-Bild kurz stillsteht. Einstellung
dmx_rest_ms (Standard 0 = wie frueher): die DMX-Kette aendert sich nur alle n Bilder; BLACKOUT, Blitze sofort, Laser/Nebel sofort aus."""
from _common import build, check, finish

import dmx

rig, sh = build()
check(sh.cfg["dmx_rest_ms"] == 0.0, "Standard aus")
class Snd:
    def send(self, data):
        pass

    def close(self):
        pass


out = dmx.Output(rig, lambda t: Snd())
T = rig.target
inst = out.instant_channels()[T]
free = next(i for i in range(512) if i not in inst)
las = inst[0]


def fr(v, l=0):
    b = bytearray(512)
    b[free], b[las] = v, l
    return {T: bytes(b), "1.2.3.4": bytes([v] * 8)}


x = fr(7)
check(out._dmx_rest(x) is x, "aus: genau dasselbe Bild")
out.rest_frames = 4
seq = [out._dmx_rest(fr(k + 1)) for k in range(12)]
check([s[T][free] for s in seq] == [1] * 4 + [5] * 4 + [9] * 4, "alle 4 Bilder neue Werte, dazwischen still")
check([s["1.2.3.4"][0] for s in seq] == list(range(1, 13)), "andere Ziele unveraendert")
out._rest = None
a = out._dmx_rest(fr(50, 200))
b = out._dmx_rest(fr(60, 0))
c = out._dmx_rest(fr(70, 200))
check(a[T][las] == 200 and b[T][las] == 0 and b[T][free] == 50 and c[T][las] == 0, "Laser/Nebel-Kanal sofort aus, nicht verfrueht wieder an")
out.delay_now = True
check(out._dmx_rest(fr(0))[T][free] == 0, "BLACKOUT sofort")
out.delay_now, out.rest_skip = False, True
check([out._dmx_rest(fr(k))[T][free] for k in (9, 8, 7)] == [9, 8, 7], "Blitz: jedes Bild")


sh.output = out
out.notify = lambda: None
sh.cfg.set("dmx_rest_ms", 75.0)
sh.update(5000.0)
check(out.rest_frames == 3 and not out.rest_skip, "Einstellung 75 ms = 3 Bilder")
sh.command({"blackout": True})
sh.update(5000.025)
check(out.delay_now, "BLACKOUT umgeht die Ruhe")
sh.command({"blackout": False})
sh.cfg.set("dmx_rest_ms", 0.0)
sh.update(5000.05)
check(out.rest_frames == 1, "0 = jedes Bild")
finish("test_dmx_ruhe")
