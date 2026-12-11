"""USB-Adapter: Bilder pro Sekunde einstellbar (11.12.2026, Eurolite-Strobe beim Freund erkannte kein Signal). Standard
= jedes Show-Bild (wie frueher), sonst hoechstens so viele Bilder pro Sekunde, immer das neueste Bild."""
import time

from _common import check, finish

import settings
import show
from dmx_usb import DmxRouter, OpenDmxSender


class FakeSerial:
    def __init__(self, port, baud, **kw):
        self.data = []

    break_condition = False

    def write(self, b):
        self.data.append(bytes(b))

    def flush(self):
        pass

    def close(self):
        pass


class FakeMod:
    Serial = FakeSerial
    fake_ports = []


def run(fps, secs=1.0):
    s = OpenDmxSender(port="/dev/fake", channels=24, serial_mod=FakeMod)
    s.max_fps = fps
    t0 = time.monotonic()
    i = 0
    while time.monotonic() - t0 < secs:
        s.send(bytes([i % 256]) * 24)
        i += 1
        time.sleep(0.025)
    ser = s.ser
    s.close()
    return ser.data if ser else [], i


d = {p.key: p for p in settings.DEFS}
check(d["dmx_usb_fps"].default == 0.0, "Standard: wie die Show")
check(show.USB_FPS[0] == 0 and show.USB_FPS[3] == 20, "Stufen: wie die Show, 30, 25, 20, 15, 10")

data, n = run(0)
check(len(data) >= n * 0.8, "wie die Show: jedes Bild geht hinaus (%d von %d)" % (len(data), n))
data, n = run(20)
check(15 <= len(data) <= 23, "20 Bilder pro Sekunde: rund 20 in 1 s (%d)" % len(data))
check(data and data[-1][1] == (n - 1) % 256, "das neueste Bild geht zuletzt hinaus")
data, n = run(10)
check(7 <= len(data) <= 13, "10 Bilder pro Sekunde (%d)" % len(data))

r = DmxRouter(None, lambda: OpenDmxSender(port="/dev/fake", channels=24, serial_mod=FakeMod))
r.set_fps(25)
u = r._path("usb")
check(u.max_fps == 25, "Router gibt die Bildrate an einen neuen USB-Adapter weiter")
r.set_fps(0)
check(u.max_fps == 0, "und an den laufenden")
u.close()

finish("test_dmx_usb_bildrate")
