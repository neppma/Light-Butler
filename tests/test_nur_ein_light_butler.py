"""Nur ein Light-Butler je Rechner (29.11.2026, Surface eines Freundes: nach der Installation flackerten die Texte des Panels
deutsch/englisch). Unter Windows liess allow_reuse_address einen zweiten Light-Butler denselben Port belegen; das Panel bekam
abwechselnd Antworten von beiden, und beide schickten DMX an denselben USB-Adapter. Jetzt: exklusiver Port unter Windows, ein
zweiter Start endet vor dem ersten Licht (show.py), die Exe oeffnet dann nur das Panel. Ein Neustart wartet, bis der Port frei ist."""
import os
import socket
import sys
import threading

from _common import PI, ROOT, check, finish

import webpanel

sys.path.insert(0, os.path.join(ROOT, "windows"))
import light_butler_exe as lbe  # noqa: E402

check(webpanel.PanelServer.allow_reuse_address == (sys.platform != "win32"), "Windows: kein allow_reuse_address (sonst zwei auf einem Port)")
src = open(webpanel.__file__, encoding="utf-8").read()
check("SO_EXCLUSIVEADDRUSE" in src and 'srv = PanelServer(("0.0.0.0", port), H)' in src, "Windows: Port exklusiv")

s = socket.socket()
s.bind(("127.0.0.1", 0))
port = s.getsockname()[1]
s.close()
srv = webpanel.PanelServer(("0.0.0.0", port), webpanel.BaseHTTPRequestHandler)
threading.Thread(target=srv.serve_forever, daemon=True).start()
check(webpanel.port_busy(port), "laufender Light-Butler: Port belegt")
srv.shutdown()
srv.server_close()
check(not webpanel.port_busy(port), "beendet: Port frei (auch gleich danach)")

seq = [True, True, False]
slept = []
check(webpanel.wait_port_free(1, busy=lambda p: seq.pop(0), sleep=slept.append) and len(slept) == 2, "Neustart: wartet, bis der alte weg ist")
slept.clear()
check(not webpanel.wait_port_free(1, wait_s=2, busy=lambda p: True, sleep=slept.append) and len(slept) == 4, "zweiter Start: gibt nach der Wartezeit auf")
show_src = open(os.path.join(PI, "show.py"), encoding="utf-8").read()
i, j = show_src.index("if not _wp.wait_port_free(a.web):"), show_src.index("rig = Rig(a.config)")
check(i < j and "sys.exit(0)" in show_src[i:j], "show.py: zweiter Start endet, bevor Geraete und Ausgabe entstehen")

old_env = os.environ.pop("LB_RESTART_EXIT", None)
ran, opened = [], []
import webbrowser  # noqa: E402
real_open = webbrowser.open
webbrowser.open = lambda u: opened.append(u)
try:
    code = lbe.main(["--browser"], run=lambda p, run_name: ran.append(p), running=lambda: True)
    check(code == 0 and not ran and opened and opened[0].startswith("http://localhost:"), "Exe: laeuft schon, nur das Panel oeffnen, kein zweites Licht")
    os.environ["LB_RESTART_EXIT"] = "1"
    check("running" in lbe.main.__code__.co_varnames, "Exe: Pruefung abschaltbar fuer Tests")
finally:
    webbrowser.open = real_open
    if old_env is None:
        os.environ.pop("LB_RESTART_EXIT", None)
    else:
        os.environ["LB_RESTART_EXIT"] = old_env
exe = open(os.path.join(ROOT, "windows", "light_butler_exe.py"), encoding="utf-8").read()
check('if not os.environ.get("LB_RESTART_EXIT") and (running or local_light_butler)():' in exe, "Neustart aus dem Panel prueft nicht (der alte geht gerade)")

finish("test_nur_ein_light_butler")
