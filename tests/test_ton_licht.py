"""Ton und Licht abgleichen (29.11.2026, Wunsch von Markus fuer die Anlage eines Freundes): Testbeat (100 BPM), Testpuls (alles
dunkel, kurzer weisser Blitz auf jedem Schlag) und Ton-Licht-Versatz -300..+300 ms. Minus: der Schlag wird aus der Takt-Uhr
vorausgerechnet (nur bei gleichmaessigem Takt), plus: die Ausgabe kommt spaeter (zur Licht-Verzoegerung dazu). Der Wert wird je
Audio-Eingang gemerkt (Bluetooth, LAN, Line-In haben verschiedene Verzoegerungen). Bei 0 bleibt das Licht Bild fuer Bild gleich."""
import os
import statistics

from _common import PI, build, Clock, check, finish

import eichstueck as E
import settings
import testbeat as TB
import webpanel
from audio import Analyzer

p = next(x for x in settings.DEFS if x.key == "av_offset_ms")
check((p.default, p.lo, p.hi, p.step) == (0.0, -300.0, 300.0, 10.0), "Regler -300..+300 ms in 10er-Schritten, Standard 0")
check(os.path.getsize(os.path.join(PI, "static", "testbeat.mp3")) > 500_000 and TB.BPM == 100, "Testbeat liegt bei (100 BPM)")

# ---- echte Erkennung mit dem Testbeat ----
X = TB.build()
import numpy as np  # noqa: E402
quiet = min(float(np.sqrt(np.mean(X[int(t * E.RATE):int((t + 0.05) * E.RATE)] ** 2))) for t in np.arange(5.0, 60.0, 0.05))
check(20 * np.log10(max(quiet, 1e-9)) > -40, f"Testbeat nie still (leisester Moment {20 * np.log10(max(quiet, 1e-9)):.0f} dB; am Pi: "
      "nur Kicks mit -120 dB dazwischen galten als Pause)")


def run(off, secs=45):
    an = Analyzer(rate=E.RATE)
    rig, sh = build(source=an)
    sh.cfg.set("av_offset_ms", off)
    sh.command({"sync_test": True})
    t0, pos, fl, last = 1795500000.0, 0, [], -9.0
    for i in range(int(secs / 0.025)):
        end = int((i + 1) * 0.025 * E.RATE)
        while pos + 512 <= end:
            an.process(X[pos:pos + 512])
            pos += 512
        sh.update(t0 + i * 0.025)
        if sh.sync_t != last:
            last = sh.sync_t
            fl.append(sh.sync_t - t0)
    per = 60.0 / TB.BPM
    d = [min((f - (TB.LEAD_IN + k * per) for k in range(int(secs / per) + 2)), key=abs) for f in fl if f > 20]
    return sh, fl, 1000 * statistics.mean(d)


sh0, fl0, m0 = run(0)
sh1, fl1, m1 = run(-100)
check(abs(sh0.bpm - 100) < 1, f"Testbeat erkannt: {sh0.bpm:.1f} BPM")
check(-15 < m0 < 40 and not sh0.av_lead_on, f"Versatz 0: Blitz mit oder kurz nach dem Kick ({m0:.0f} ms)")
check(sh1.av_lead_on and -125 < m1 < -75, f"Versatz -100: Blitz etwa 100 ms vor dem Kick ({m1:.0f} ms)")
check(abs(len(fl1) - len(fl0)) <= 1, f"Vorhersage: kein Schlag doppelt oder ausgelassen ({len(fl0)} / {len(fl1)})")
gaps = [b - a for a, b in zip(fl1, fl1[1:])]
check(min(gaps) >= 0.5, "Testpuls ohne Strobe-Erlaubnis hoechstens 2 Blitze pro Sekunde")

# ---- Testpuls: dunkel, Blitz nur kurz, BLACKOUT geht vor, nach 10 min aus ----
rig, sh = build()
clk = Clock(sh)
clk.run(20)
sh.command({"sync_test": True})
DC = rig["docooler_1"]


def col():
    return max(DC.values[k] for k in ("r1", "g1", "b1", "w1", "r2", "g2", "b2", "w2"))


lit = []
clk.run(6, lambda t: lit.append(col()))
check(lit.count(0) > len(lit) * 0.7 and max(lit) > 200, "Testpuls: meist dunkel, auf dem Schlag kurz hell")
check(sh.snapshot()["sync_test"] is True, "Status zeigt den Testpuls")
sh.command({"blackout": True})
lit = []
clk.run(2, lambda t: lit.append(col()))
check(max(lit) == 0, "BLACKOUT geht vor dem Testpuls")
sh.command({"blackout": False})
sh.sync_until = clk.t + 0.1
clk.run(0.5)
check(sh.sync_test is False, "Testpuls geht nach der Zeit von selbst aus")

# ---- plus: Ausgabe spaeter (zur Licht-Verzoegerung dazu) ----
sh.cfg.set("light_delay_ms", 50)
sh.cfg.set("av_offset_ms", 100)
check(sh._delay_frames() == 6, "plus 100 ms und 50 ms Licht-Verzoegerung: 6 Licht-Bilder spaeter")
sh.cfg.set("av_offset_ms", -100)
check(sh._delay_frames() == 2, "minus verzoegert die Ausgabe nicht")
sh.cfg.set("light_delay_ms", 0)
show_src = open(os.path.join(PI, "show.py"), encoding="utf-8").read()
check("self.output.delay_frames = self._delay_frames()" in show_src, "Ausgabe nutzt diese Rechnung")

# ---- je Audio-Eingang gemerkt ----
sh.src.dev_name = "Line-In"
sh.cfg.set("av_offset_ms", -60)
clk.run(0.1)
check(sh.av_offsets.get("Line-In") == -60 and sh.snapshot()["av_input"] == "Line-In", "Wert gilt fuer den aktuellen Eingang")
sh.src.dev_name = "Bluetooth"
clk.run(0.1)
check(round(sh.cfg["av_offset_ms"]) == 0, "neuer Eingang: beginnt bei 0 zum Einpegeln")
sh.cfg.set("av_offset_ms", 200)
clk.run(0.1)
sh.src.dev_name = "Line-In"
clk.run(0.1)
check(round(sh.cfg["av_offset_ms"]) == -60, "zurueck auf Line-In: dessen Wert gilt wieder")
sh.src.dev_name = "Bluetooth"
clk.run(0.1)
check(round(sh.cfg["av_offset_ms"]) == 200 and sh.av_offsets == {"Line-In": -60, "Bluetooth": 200}, "Bluetooth: gemerkte 200 ms")
sh._levels_save() if sh.levels_path else None

# ---- Panel ----
page = webpanel.make_page()
check('id="syncbox"' in page and 'src="/eichen/testbeat.mp3"' in page and "c({sync_test:true})" in page and "avStep(-10)" in page,
      "Einstellungen: Testbeat, Testpuls, Regler mit Plus/Minus")
check("av_offset_ms:'ton'" in page, "Regler in Ton und Musik")
check('id="avin"' in page and "Ton kommt gerade über" in page and "← jetzt" in page,
      "Panel zeigt den Audio-Eingang, fuer den der Versatz gilt, und die gemerkten Werte (Wunsch von Markus 29.11.2026)")
check("+v<0?" not in page, "Fehler behoben: der Hinweis zum Eingang erschien wegen einer Klammer nie")
api = open(os.path.join(PI, "showman", "api.py"), encoding="utf-8").read()
check('if path == "/eichen/testbeat.mp3":' in api, "Testbeat wird ausgeliefert")

finish("test_ton_licht")
