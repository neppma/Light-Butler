"""Neuer Pi ohne Soundkarte (05.12.2026, Pi eines Freundes): ohne Audio-Eingang endete der Dienst nach 60 s, das Panel war nie
erreichbar. Jetzt startet der Light-Butler mit dem Netzwerk-Eingang (still), der Eingang wird im Panel gewaehlt."""
from _common import check, finish

import show
from audio_net import NET_NAME


class Src:
    def __init__(self, ok_after=None):
        self.device, self.ok_after, self.calls = None, ok_after, 0

    def start(self):
        self.calls += 1
        if self.device == NET_NAME:
            return
        if self.ok_after is None or self.calls <= self.ok_after:
            raise RuntimeError("Error querying device -1")


naps = []
s = Src()
check(show.start_audio(s, tries=4, wait=3.0, sleep=naps.append) is False and s.device == NET_NAME and s.calls == 5 and naps == [3.0] * 4,
      "kein Eingang: nach den Versuchen Netzwerk-Eingang statt Ende")
s = Src(ok_after=2)
check(show.start_audio(s, tries=4, sleep=naps.append) is True and s.device is None and s.calls == 3, "USB-Karte kommt spaet: wird genommen")
src = open(show.__file__, encoding="utf-8").read()
check('sys.exit("Audiogeraet nicht verfuegbar.")' not in src, "Dienst endet nicht mehr ohne Audio-Eingang")
finish("test_ohne_audio_eingang")
