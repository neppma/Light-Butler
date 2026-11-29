"""Eingang "Wiedergabe dieses PCs" (Windows, 28.11.2026, Wunsch von Markus): nimmt mit, was der Licht-Rechner selbst abspielt
(WASAPI-Loopback des Standard-Wiedergabegeraets), ohne Stereomix und ohne virtuelles Kabel. Braucht das Paket soundcard
(nur unter Windows, vom Nutzer erlaubt 28.11.2026). Liefert Bloecke wie die Soundkarte an den Analyzer (hop Frames, 2 Kanaele,
float32). Wechselt das Standard-Wiedergabegeraet (Kopfhoerer eingesteckt), folgt der Eingang nach wenigen Sekunden.
Nur lesen: der Light-Butler spielt hier nichts ab und stellt am PC nichts um."""
import sys
import threading
import time

import numpy as np

LOOP_NAME = "Wiedergabe dieses PCs"
CHECK_S = 3.0                                    # so oft nachsehen, ob ein anderes Wiedergabegeraet Standard ist


def available(mod=None):
    """Gibt es den Eingang hier? Nur unter Windows mit dem Paket soundcard."""
    if mod is not None:
        return True
    if sys.platform != "win32":
        return False
    try:
        import soundcard  # noqa: F401
        return True
    except Exception:                            # noqa: BLE001  (Paket fehlt oder laedt nicht: Eingang nicht anbieten)
        return False


def _com_init():
    """COM im Lesefaden einschalten (WASAPI braucht das je Faden); Fehler stoeren nicht, soundcard tut es auch selbst."""
    try:
        import ctypes
        ctypes.windll.ole32.CoInitializeEx(None, 0)
    except Exception:                            # noqa: BLE001
        pass


class LoopbackIn:
    def __init__(self, deliver, rate=44100, hop=512, mod=None):
        self.deliver, self.rate, self.hop = deliver, rate, hop
        self.mod = mod                           # Tests: nachgebautes soundcard
        self.buf = None
        self.speaker, self.error = "", ""
        self.t, self.blocks, self.restarts = None, 0, 0
        self._run = False
        self._thread = None

    def start(self):
        self._run = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._run = False
        for _ in range(3):                       # auch ein gerade neu gestarteter Faden endet
            t = self._thread
            if t is None:
                break
            t.join(timeout=2.0)
            if self._thread is t:
                self._thread = None
        self.buf = None

    def _sc(self):
        if self.mod is not None:
            return self.mod
        _com_init()
        import warnings

        import soundcard as sc
        try:
            warnings.filterwarnings("ignore", category=sc.SoundcardRuntimeWarning)   # Luecken melden wir nicht ins Log
        except AttributeError:
            pass
        return sc

    def _loop(self):
        sc = None
        while self._run:
            try:
                sc = sc or self._sc()
                self.once(sc)
            except Exception as e:               # noqa: BLE001  ein Fehler haelt den Eingang nie an
                self.error = str(e)[:120]
                self.restarts += 1
                for _ in range(10):              # 1 s warten, dann in einem frischen Faden neu (28.11.2026: nach "Error 0x10000001"
                    if not self._run:            # beim Windows-Start blieb der alte Faden haengen, Umstellen des Eingangs half)
                        return
                    time.sleep(0.1)
                if self._run:
                    self._thread = threading.Thread(target=self._loop, daemon=True)
                    self._thread.start()
                return
            for _ in range(10):                  # 1 s warten, dann neu versuchen
                if not self._run:
                    return
                time.sleep(0.1)

    def once(self, sc):
        """Das Standard-Wiedergabegeraet mitschneiden, bis es wechselt oder der Eingang aus ist."""
        sp = sc.default_speaker()
        mic = sc.get_microphone(sp.id, include_loopback=True)
        self.speaker, self.error = sp.name, ""
        next_check = time.time() + CHECK_S
        with mic.recorder(samplerate=self.rate, channels=2, blocksize=self.hop) as rec:
            while self._run:
                x = rec.record(numframes=self.hop)
                self.push(np.asarray(x, dtype=np.float32))
                if time.time() >= next_check:
                    next_check = time.time() + CHECK_S
                    if sc.default_speaker().id != sp.id:
                        return True              # anderes Wiedergabegeraet: neu oeffnen
        return True

    def push(self, x):
        if x.ndim == 1:
            x = x[:, None]
        if x.shape[1] == 1:
            x = np.repeat(x, 2, axis=1)
        elif x.shape[1] > 2:
            x = x[:, :2]
        if not len(x):
            return
        self.t = time.time()
        if self.buf is None:
            self.buf = x[:0]
        self.buf = np.concatenate([self.buf, x])
        while len(self.buf) >= self.hop:         # in Bloecke wie von der Soundkarte zerlegen
            self.deliver(self.buf[:self.hop].copy())
            self.blocks += 1
            self.buf = self.buf[self.hop:]
        if len(self.buf) > self.hop * 8:
            self.buf = self.buf[-self.hop:]

    def status(self):
        alive = self.t is not None and time.time() - self.t < 2.0
        return {"speaker": self.speaker, "alive": alive, "blocks": self.blocks, "error": self.error, "rebuilds": self.rebuilds}

    rebuilds = 0                                 # so oft hat der Analyzer den Eingang ganz neu aufgebaut (Watchdog)


class Watchdog:
    """Baut "Wiedergabe dieses PCs" ganz neu auf (wie Umschalten im Panel), wenn er nach dem Start nicht in Gang kommt
    (29.11.2026, Surface eines Freundes: nach dem Start stand eine Fehlermeldung da, erst Umstellen auf einen anderen Eingang und
    zurueck half; ein haengender Oeffnungsversuch wirft keinen Fehler, den die Wiederholung in LoopbackIn sehen koennte).
    Grund zum Neubau: ein Fehler, oder FIRST_S nach dem Start noch kein Wiedergabegeraet geoeffnet. Stille allein (Geraet offen,
    nichts spielt) ist kein Grund. Abstand verdoppelt sich bis MAX_S."""
    FIRST_S = 6.0
    MAX_S = 60.0

    def __init__(self, now=time.time):
        self.now = now
        self.t0 = now()
        self.wait = self.FIRST_S

    def due(self, st):
        if st is None or st.get("alive") or (st.get("speaker") and not st.get("error")):
            if st is not None and st.get("alive"):
                self.wait = self.FIRST_S              # laeuft: beim naechsten Problem wieder schnell
            return False
        if self.now() - self.t0 < self.wait:
            return False
        self.t0 = self.now()
        self.wait = min(self.MAX_S, self.wait * 2)
        return True
