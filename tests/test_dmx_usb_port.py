"""USB-DMX-Adapter am Windows-PC eines Freundes nicht gefunden (28.11.2026): jeder FTDI-Chip zaehlt (zuerst FT232R 0403:6001),
und der Anschluss laesst sich im Panel von Hand waehlen (fixtures_user.json dmx_port, wirkt sofort, leer = automatisch).
--dmx-port beim Start geht vor."""
import json
import os
import shutil
import tempfile
import types

from _common import PI, build, check, finish

import dmx
import dmx_usb
import fixture_edit as fe
import webpanel


def P(dev, vid, pid, desc="USB Serial Port"):
    return types.SimpleNamespace(device=dev, vid=vid, pid=pid, description=desc)


mod = types.SimpleNamespace(fake_ports=[P("COM4", 0x1A86, 0x7523, "USB-SERIAL CH340"), P("COM10", 0x0403, 0x6015)])
real = dmx_usb._comports
dmx_usb._comports = lambda m: m.fake_ports if m is not None else mod.fake_ports
try:
    check(dmx_usb.find_port(mod) == "COM10", "FTDI mit anderer Kennung (FT230X 0403:6015) wird gefunden")
    mod.fake_ports.append(P("COM3", 0x0403, 0x6001))
    check(dmx_usb.find_port(mod) == "COM3", "FT232R (0403:6001) geht vor")
    mod.fake_ports[:] = [P("COM4", 0x1A86, 0x7523, "USB-SERIAL CH340")]
    check(dmx_usb.find_port(mod) is None, "kein FTDI: nicht automatisch an einen fremden Anschluss senden")
    mod.fake_ports.append(types.SimpleNamespace(device="COM10", vid=None, pid=None, description="USB Serial Port",
                                                hwid="FTDIBUS\\VID_0403+PID_6001+BH00ZTJ9A\\0000", manufacturer="FTDI"))
    check(dmx_usb.find_port(mod) == "COM10", "FTDI-Treiber ohne erkannte Kennung: VID_0403 im Text (FTDIBUS) zaehlt auch")
    mod.fake_ports.pop()
    L = dmx_usb.list_ports(mod)
    check(L == [{"device": "COM4", "desc": "USB-SERIAL CH340", "id": "1A86:7523", "ftdi": False}], "Liste fuers Panel mit Kennung")
finally:
    dmx_usb._comports = real

tmp = tempfile.mkdtemp(prefix="s2l_usbport_")
try:
    shutil.copy(os.path.join(PI, "fixtures.yaml"), tmp)
    yml = os.path.join(tmp, "fixtures.yaml")
    rig = dmx.Rig(yml)
    check(rig.dmx_port is None, "Standard: automatisch")
    for bad in ("COM", "C:\\x", "/etc/passwd", "COM10; del"):
        try:
            fe.cmd_dmx_port(rig, bad)
            check(False, "abgelehnt: " + bad)
        except ValueError:
            check(True, "abgelehnt: " + bad)
    check(fe.cmd_dmx_port(rig, "COM10") == "COM10" and rig.dmx_port == "COM10", "COM10 gewaehlt, gilt sofort")
    check(json.load(open(os.path.join(tmp, "fixtures_user.json")))["dmx_port"] == "COM10" and dmx.Rig(yml).dmx_port == "COM10",
          "gemerkt, auch nach dem Neustart")
    check(not fe.pending_restart(dmx.Rig(yml)), "kein Neustart noetig")
    fe.cmd_dmx_port(dmx.Rig(yml), "")
    check(dmx.Rig(yml).dmx_port is None, "leer = wieder automatisch")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

# im laufenden Betrieb: der offene Sender nimmt den neuen Anschluss
rig, sh = build(seed=2)
snd = dmx_usb.OpenDmxSender(None, 64, serial_mod=types.SimpleNamespace(), threaded=False)
router = types.SimpleNamespace(usb=snd, set_via=lambda v: None, status=lambda: {"usb": snd.status()})
sh._dmx_router = lambda: router
saved = fe.cmd_dmx_port
fe.cmd_dmx_port = lambda r, p: (setattr(r, "dmx_port", p or None), p)[1]
try:
    sh.command({"dmx_port": "COM10"})
    check(snd.port_cfg == "COM10" and snd.next_try == 0.0 and "COM10" in sh.note, "Panel: Sender nimmt COM10 sofort")
finally:
    fe.cmd_dmx_port = saved

p = webpanel.make_page()
check('id="usbrow"' in p and "c({dmx_port:this.value})" in p and "fetch('/api/dmx_ports')" in p, "Panel: Auswahl unter dem DMX-Weg")
src = open(os.path.join(PI, "show.py"), encoding="utf-8").read()
check("    if a.dmx_port:" in src, "--dmx-port beim Start geht vor, sonst die Wahl im Panel")
finish("test_dmx_usb_port")
