"""Eingang "Wiedergabe dieses PCs" (Windows, 28.11.2026, Bericht von Markus vom PC eines Freundes: nur Mikrofone in der Liste,
kein Stereomix). WASAPI-Loopback ueber das Paket soundcard (hier nachgebaut), Bloecke wie von der Soundkarte, folgt einem
neuen Standard-Wiedergabegeraet. Dazu: WASAPI-Eingaenge mit 48000/16000 Hz rechnet Windows um (auto_convert), und der
Hinweis fuer MP3-Aufnahmen passt zum Betriebssystem."""
import os
import sys
import time
import types

import numpy as np

from _common import PI, ROOT, check, finish

import audio
import loopback_win as lw
import webpanel


class Spk:
    def __init__(self, i, name):
        self.id, self.name = i, name


class Rec:
    def __init__(self, owner, sr, ch, bs):
        self.o, self.sr, self.ch, self.bs = owner, sr, ch, bs
        self.ph = 0

    def __enter__(self):
        self.o.opened.append((self.o.cur.id, self.sr, self.ch))
        return self

    def __exit__(self, *a):
        self.o.closed += 1

    def record(self, numframes):
        time.sleep(numframes / self.sr / 4)
        t = (np.arange(numframes) + self.ph) / self.sr
        self.ph += numframes
        x = (0.3 * np.sin(2 * np.pi * 220 * t)).astype(np.float32)
        return np.stack([x, x], axis=1)


class FakeSC:
    def __init__(self):
        self.cur, self.opened, self.closed, self.loopback_asked = Spk("{a}", "Lautsprecher (Realtek)"), [], 0, []

    def default_speaker(self):
        return self.cur

    def get_microphone(self, id, include_loopback=False):
        self.loopback_asked.append(include_loopback)
        owner = self

        class Mic:
            def recorder(self, samplerate, channels=None, blocksize=None):
                return Rec(owner, samplerate, channels, blocksize)
        return Mic()


check(lw.available() is (sys.platform == "win32" and lw.available()), "ohne Windows wird der Eingang nicht angeboten")
if sys.platform != "win32":
    check(lw.available() is False, "Mac/Pi: kein Eingang 'Wiedergabe dieses PCs'")

# ---- LoopbackIn allein: Bloecke wie von der Soundkarte, folgt dem Standardgeraet ----
fake = FakeSC()
got = []
lw.CHECK_S = 0.2
li = lw.LoopbackIn(lambda b: got.append(b), 44100, 512, mod=fake)
li.start()
time.sleep(0.6)
check(got and all(b.shape == (512, 2) and b.dtype == np.float32 for b in got), "Bloecke zu 512 Frames, 2 Kanaele, float32")
check(fake.opened[0] == ("{a}", 44100, 2) and all(fake.loopback_asked), "Loopback des Standard-Wiedergabegeraets mit 44100 Hz")
st = li.status()
check(st["alive"] and st["speaker"] == "Lautsprecher (Realtek)" and st["error"] == "", "Status: laeuft, zeigt das Wiedergabegeraet")
fake.cur = Spk("{b}", "Kopfhoerer")
time.sleep(1.6)
check(any(o[0] == "{b}" for o in fake.opened) and fake.closed >= 1 and li.status()["speaker"] == "Kopfhoerer",
      "anderes Standard-Wiedergabegeraet: Eingang folgt")
li.stop()
n = len(got)
time.sleep(0.3)
check(len(got) == n, "nach dem Stoppen kommt nichts mehr")


class Broken(FakeSC):
    def get_microphone(self, id, include_loopback=False):
        raise RuntimeError("Kein Wiedergabegeraet")


import threading  # noqa: E402


class FirstThreadBroken(FakeSC):
    """Wie beim Windows-Start (28.11.2026, Error 0x10000001): im ersten Faden geht es nie, in einem frischen schon."""
    first = None

    def get_microphone(self, id, include_loopback=False):
        if FirstThreadBroken.first is None:
            FirstThreadBroken.first = threading.get_ident()
        if threading.get_ident() == FirstThreadBroken.first:
            raise RuntimeError("Error 0x10000001")
        return FakeSC.get_microphone(self, id, include_loopback)


got2 = []
lf = lw.LoopbackIn(lambda b: got2.append(b), 44100, 512, mod=FirstThreadBroken())
lf.start()
time.sleep(1.8)
check(got2 and lf.restarts >= 1 and lf.status()["alive"], "nach einem Fehler beim Start: von selbst neu in frischem Faden, Ton kommt")
lf.stop()
lb = lw.LoopbackIn(lambda b: None, 44100, 512, mod=Broken())
lb.start()
time.sleep(0.3)
check("Kein Wiedergabegeraet" in lb.status()["error"], "Fehler wird gemeldet, der Eingang laeuft weiter (neuer Versuch je Sekunde)")
lb.stop()

# ---- im Analyzer: Eintrag in der Liste, Wechsel hin und zurueck ----
a = audio.Analyzer(audio_file=None)
a.loop_mod = FakeSC()
names = [d["name"] for d in a.list_devices()]
check(names[0] == lw.LOOP_NAME, "Liste: 'Wiedergabe dieses PCs' ganz oben")
a._switch(lw.LOOP_NAME)
time.sleep(0.6)
info = a.audio_info()
check(a.dev_name == lw.LOOP_NAME and info["running"] and info["loop"]["alive"], "gewaehlt: laeuft, Status im Audio-Eingang")
check(a.level()["alive"] and a.level()["rms_db"] > -40, "Pegel kommt an")
check(a._clip_level() > 1.0, "Wiedergabe dieses PCs: volle Aussteuerung (gemasterte Musik) gilt nicht als uebersteuert")
from audio_net import NET_NAME  # noqa: E402
a.net_port = 0
a._switch(NET_NAME)
check(a._loop_in is None and a.dev_name == NET_NAME, "zurueck auf einen anderen Eingang: Loopback geschlossen")
check(a._clip_level() == 0.985, "andere Eingaenge: Uebersteuerung wie bisher ab 98,5 %")
a.stop()
a._close_stream()

# ---- Watchdog (29.11.2026, Surface eines Freundes): haengt das Oeffnen nach dem Start, baut der Analyzer neu auf ----
class Hangs(FakeSC):
    """Erster Versuch haengt (wirft nichts, kommt nie zurueck), danach geht es: wie nach dem Start beim Freund."""
    calls = 0
    gate = threading.Event()

    def default_speaker(self):
        Hangs.calls += 1
        if Hangs.calls == 1:
            Hangs.gate.wait(30)
        return self.cur


lw.Watchdog.FIRST_S = 0.4
a2 = audio.Analyzer(audio_file=None)
a2.loop_mod = Hangs()
a2._switch(lw.LOOP_NAME)
first = a2._loop_in
time.sleep(0.3)
check(not first.status()["alive"] and first.status()["speaker"] == "", "erster Versuch haengt: kein Ton, kein Fehler (alte Wiederholung griff nicht)")
time.sleep(1.5)
st = a2.audio_info()["loop"]
check(a2._loop_in is not first and st["alive"] and st["rebuilds"] >= 1 and a2.level()["alive"],
      f"Watchdog: Eingang von selbst neu aufgebaut, Ton kommt ({st})")
Hangs.gate.set()
a2._close_stream()

lw.Watchdog.FIRST_S = 6.0
T = [0.0]
wd = lw.Watchdog(now=lambda: T[0])
check(not wd.due({"alive": False, "speaker": "Lautsprecher", "error": "", "blocks": 0}), "Stille (Geraet offen, nichts spielt): kein Neubau")
T[0] = 100.0
check(not wd.due({"alive": False, "speaker": "Lautsprecher", "error": "", "blocks": 0}), "auch nach langer Stille nicht")
check(wd.due({"alive": False, "speaker": "", "error": "Error 0x10000001", "blocks": 0}), "Fehler: Neubau")
T[0] = 100.5
check(not wd.due({"alive": False, "speaker": "", "error": "x"}), "nicht gleich wieder")
T[0] = 120.0
check(wd.due({"alive": False, "speaker": "", "error": "x"}) and wd.wait == 24.0, "Abstand verdoppelt sich")
check(not wd.due({"alive": True}) and wd.wait == lw.Watchdog.FIRST_S, "laeuft wieder: naechstes Mal wieder schnell")

# ---- WASAPI: andere Abtastraten rechnet Windows um, sonst alles wie bisher ----


class SD:
    class WasapiSettings:
        def __init__(self, auto_convert=False):
            self.auto_convert = auto_convert

    def query_devices(self, i=None, kind=None):
        return [{"name": "Mic (MME)", "hostapi": 0}, {"name": "Mic (WASAPI)", "hostapi": 1}][i]

    def query_hostapis(self, i):
        return [{"name": "MME"}, {"name": "Windows WASAPI"}][i]


real = sys.platform
try:
    check(audio.wasapi_kw(SD(), 1) == {}, "Pi/Mac: Aufruf unveraendert (keine WASAPI-Einstellung)")
    sys.platform = "win32"
    kw = audio.wasapi_kw(SD(), 1)
    check(kw and kw["extra_settings"].auto_convert is True, "Windows, WASAPI-Eingang: auto_convert (48000/16000 Hz gehen)")
    check(audio.wasapi_kw(SD(), 0) == {}, "Windows, MME-Eingang: wie bisher")
finally:
    sys.platform = real

# ---- Hinweis fuer MP3 nach Betriebssystem, Paket in Installation und Bau ----
p = webpanel.make_page()
js = p.split("<script>")[-1].split("</script>")[0]
check("const PLAT=" + __import__("json").dumps(sys.platform) + ";" in js, "Panel kennt das Betriebssystem des Licht-Rechners")
check("PLAT==='win32'?'Für MP3 fehlt am Licht-Rechner ffmpeg" in js and "winget install --id Gyan.FFmpeg -e" in js and "brew install lame" in js,
      "MP3-Hinweis: Windows und Mac ohne ssh/apt-get")
for f, what in ((os.path.join(PI, "install_windows.ps1"), "pip install -q soundcard"),
                (os.path.join(ROOT, ".github", "workflows", "windows-setup.yml"), "soundcard"),
                (os.path.join(ROOT, "windows", "build_exe.py"), '"soundcard",')):
    check(what in open(f, encoding="utf-8").read(), "soundcard dabei: " + os.path.basename(f))
check("soundcard" not in open(os.path.join(ROOT, ".github", "workflows", "mac-dmg.yml"), encoding="utf-8").read(), "Mac-App braucht es nicht")

finish("test_wiedergabe_pc")
