"""Nicht lesbare MP3s sichtbar machen (29.11.2026, Fehlerbericht von Markus: eine ".mp3" eines Freundes kam auch ueber den Import
nicht in die Musik-Datenbank; vermutlich ein YouTube-Download, in Wahrheit M4A oder WebM. Die Liste liess sie ohne Hinweis weg).
- folder_lib.sniff erkennt das echte Format an den ersten Bytes, die Seite Beschaedigte Dateien zeigt Format und Hex-Werte.
- Die Suche nach dem ersten Tonbild geht bis 1 MB weit (vorher 64 KB), liest dafuer stueckweise (normale Dateien: 64 KB).
- Import: eine falsche ".mp3" kommt mit der echten Endung nach "nicht MP3" (dort umwandeln), auch aus den Reitern.
- Musik-Rechner: GET /unlesbar (Liste), POST /unlesbar (zum Umwandeln in den Import, Papierkorb) nur fuer Dateien der Liste."""
import json
import os
import sys
import tempfile
import time
import urllib.error
import urllib.request

from _common import ROOT, check, finish

tmp = os.path.realpath(tempfile.mkdtemp())
os.environ["S2L_DATA"] = os.path.join(tmp, "daten")
sys.path.insert(0, os.path.join(ROOT, "mac", "mixxx_bridge"))
import folder_lib as fl  # noqa: E402
import import_assist as ia  # noqa: E402
import music_serve as ms  # noqa: E402

REAL = open(os.path.join(ROOT, "pi", "static", "testbeat.mp3"), "rb").read()
tag = 10 + fl.it._syncsafe(REAL[6:10]) if REAL[:3] == b"ID3" else 0
music = os.path.join(tmp, "musik")
os.makedirs(os.path.join(music, "U-MUSIK"))
FILES = {
    "echt.mp3": REAL,
    "muell davor.mp3": REAL[:tag] + bytes(200 * 1024) + REAL[tag:],
    "Hypnotic Progr House u Melodic Techno 2026-MELODIC RESONANCE-Ethereal Mix.mp3": b"\x00\x00\x00\x20ftypM4A \x00\x00\x02\x00" + bytes(9000),
    "webm.mp3": b"\x1aE\xdf\xa3" + bytes(9000),
    "ogg.mp3": b"OggS" + bytes(9000),
    "wav.mp3": b"RIFF\x00\x00\x00\x00WAVEfmt " + bytes(9000),
    "html.mp3": b"<!DOCTYPE html><html><body>Fehler</body></html>",
    "kaputt.mp3": bytes(300000),
}
for n, data in FILES.items():
    open(os.path.join(music, "U-MUSIK", n), "wb").write(data)
P = {n: os.path.join(music, "U-MUSIK", n) for n in FILES}
M4A = "Hypnotic Progr House u Melodic Techno 2026-MELODIC RESONANCE-Ethereal Mix.mp3"

# ---- Format erkennen ----
kinds = {n: fl.sniff(p)["kind"] for n, p in P.items()}
check(kinds == {"echt.mp3": "mp3", "muell davor.mp3": "mp3", M4A: "m4a", "webm.mp3": "webm", "ogg.mp3": "ogg", "wav.mp3": "wav",
                "html.mp3": "html", "kaputt.mp3": "unknown"}, f"echtes Format erkannt ({kinds})")
s = fl.sniff(P[M4A])
check(s["hex"].startswith("00 00 00 20 66 74 79 70") and "ftyp" in s["text"] and "M4A" in s["label"] and "umwandeln" in s["why"],
      f"M4A: Hex-Werte, Text und Grund ({s['hex']} | {s['text']} | {s['why']})")
check(fl.sniff(P["echt.mp3"])["why"] == "", "echte MP3: kein Grund")
check("nach 204800 Bytes" in fl.sniff(P["muell davor.mp3"]).get("note", ""), "Muell davor: Hinweis mit Abstand")

# ---- Laenge: Muell vor dem Ton, stueckweise lesen ----
d0, d1 = fl.read_mp3(P["echt.mp3"])["duration"], fl.read_mp3(P["muell davor.mp3"])["duration"]
check(d0 > 200 and abs(d1 - d0) < 0.01, f"200 KB Muell vor dem Ton: trotzdem gelesen, gleiche Laenge ({d0} / {d1})")


class Counting:
    def __init__(self, f):
        self.f, self.n = f, 0

    def seek(self, *a):
        return self.f.seek(*a)

    def read(self, k=-1):
        b = self.f.read(k)
        self.n += len(b)
        return b


with open(P["echt.mp3"], "rb") as fh:
    c = Counting(fh)
    fl.first_frame(c, tag)
check(c.n <= 64 * 1024, f"normale MP3: nur das erste Stueck gelesen ({c.n} Bytes)")
with open(P["kaputt.mp3"], "rb") as fh:
    c = Counting(fh)
    check(fl.first_frame(c, 0) is None and c.n <= fl.SEARCH_MAX + 128 * 1024, f"ohne Tonbild: Suche endet bei etwa 1 MB ({c.n} Bytes)")

# ---- Ordner-Liste merkt die nicht lesbaren ----
lib = fl.FolderLib(base=os.path.join(tmp, "fl"))
lib.start(music, wait=True)
bad = sorted(os.path.basename(p) for p in lib.bad_files)
check(bad == sorted(n for n in FILES if n not in ("echt.mp3", "muell davor.mp3")), f"Liste der nicht lesbaren ({bad})")
check(sorted(os.path.basename(r["path"]) for r in lib.songs) == ["echt.mp3", "muell davor.mp3"], "lesbare in der Liste")
rep = fl.unreadable_report(lib.bad_files)
m = next(x for x in rep if os.path.basename(x["path"]) == M4A)
check(m["real_ext"] == ".m4a" and next(x for x in rep if x["kind"] == "html")["real_ext"] == "", "Bericht: echte Endung nur bei Musik")

# ---- Import ----
imp = ia.import_dir(music)
os.makedirs(imp)
for n in (M4A, "echt.mp3"):
    open(os.path.join(imp, n), "wb").write(FILES[n])
old = time.time() - 60
for n in os.listdir(imp):
    os.utime(os.path.join(imp, n), (old, old))
res = ia.sort_loose(music, songs=[])
other = os.path.join(imp, ia.CAT_OTHER)
check(res.get("fake") == 1 and os.path.isfile(os.path.join(other, os.path.splitext(M4A)[0] + ".m4a")),
      f"Einsortieren: falsche MP3 mit Endung .m4a nach 'nicht MP3' ({res})")
check(os.path.isfile(os.path.join(imp, ia.CAT_NEW, "echt.mp3")), "echte MP3 wie bisher nach 'neu'")
open(os.path.join(imp, ia.CAT_NEW, "webm.mp3"), "wb").write(FILES["webm.mp3"])   # lag schon im Reiter (wie beim Freund)
sc = ia.scan(music, songs=[])
check([x["file"] for x in sc.get("fake", [])] == ["webm.mp3"] and os.path.isfile(os.path.join(other, "webm.webm")),
      "Reiter: falsche MP3 beim Oeffnen der Seite zum Umwandeln verschoben")
names = [x["file"] for f in sc["folders"] for x in f["songs"]]
check(names == ["echt.mp3"], f"Reiter zeigen nur noch echte ({names})")
check(any(x["name"] == "webm.webm" and x["can"] for x in ia.other_files(music)), "WebM laesst sich umwandeln")
open(os.path.join(imp, ia.CAT_NEW, "kaputt.mp3"), "wb").write(FILES["kaputt.mp3"])
sc = ia.scan(music, songs=[])
k = next(x for f in sc["folders"] for x in f["songs"] if x["file"] == "kaputt.mp3")
check(k["unread"] and "kein MP3-Tonbild" in k["unread"], "kaputte MP3 bleibt, mit Hinweis 'nicht lesbar'")
check(next(x for f in sc["folders"] for x in f["songs"] if x["file"] == "echt.mp3")["unread"] == "", "echte ohne Hinweis")
check(k.get("head", {}).get("hex", "").startswith("00 00 00") and k["head"]["label"], "nicht lesbare: Kopf (Format, Hex) gleich dabei")
h = ia.file_head(music, os.path.join(imp, ia.CAT_NEW, "echt.mp3"))
check(h["kind"] == "mp3" and h["hex"].startswith("49 44 33") and h["text"].startswith("ID3"), f"Knopf Kopf: echte MP3 ({h['hex'][:8]} {h['text'][:3]})")
try:
    ia.file_head(music, os.path.join(ROOT, "README.md"))
    outside = False
except ValueError:
    outside = True
check(outside, "Kopf nur fuer Dateien im Wartebereich oder Musikordner")
of = {x["name"]: x for x in ia.other_files(music)}
check(of["webm.webm"]["label"].startswith("WebM") and of["webm.webm"]["hex"].startswith("1A 45 DF A3"), "nicht MP3: Format und Hex je Datei")

# ---- Ziel ohne Oberordner (29.11.2026: beim Freund legte der Import "U-MUSIK" an, den Ordner von Markus) ----
check(ia.tops(music) == [] and sc["top"] == "", "ohne Oberordner mit Artists: kein fester Ordnername")
check(next(x for f in sc["folders"] for x in f["songs"] if x["file"] == "echt.mp3")["target"].count("/") == 1
      and "U-MUSIK" not in json.dumps(sc), "Ziel direkt im Musikordner: <Interpret>/<Datei>")
os.makedirs(os.path.join(music, "POP", "Artists"))
check(ia.scan(music, songs=[])["top"] == "POP", "mit Oberordner: der vorhandene")

# ---- Musik-Rechner: /unlesbar ----
srv = ms.MusicServer([], port=0)
srv.loc.root = music
dropped = []
srv.unreadable = lambda: [p for p in lib.bad_files if p not in dropped]
srv.unreadable_drop = dropped.append
trashed = []
srv.trash = lambda p: (trashed.append(p), os.remove(p))
check(srv.start(), "Server startet")
url = f"http://127.0.0.1:{srv.port}/unlesbar"
with urllib.request.urlopen(url, timeout=5) as r:
    g = json.loads(r.read())
check(g["state"] == "ok" and g["n"] == 6 and any(x["kind"] == "m4a" and x["hex"] for x in g["items"]), "GET: Liste mit Format und Hex")


def post(body):
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


code, d = post({"op": "import", "path": P[M4A]})
check(code == 200 and d["path"].endswith(".m4a") and os.path.dirname(d["path"]) == other and not os.path.exists(P[M4A]),
      f"Zum Umwandeln: mit .m4a in den Import-Ordner 'nicht MP3' ({code} {d})")
check(P[M4A] in dropped, "gleich aus der Liste")
code, d = post({"op": "import", "path": P["html.mp3"]})
check(code == 400 and os.path.exists(P["html.mp3"]), "Webseite: nicht umwandelbar, bleibt liegen")
code, d = post({"op": "trash", "path": P["kaputt.mp3"]})
check(code == 200 and trashed == [P["kaputt.mp3"]], "Papierkorb")
code, d = post({"op": "trash", "path": P["echt.mp3"]})
check(code == 400 and os.path.exists(P["echt.mp3"]), "nur Dateien aus der Liste (keine fremden Pfade)")

# ---- Seiten ----
js = open(os.path.join(ROOT, "pi", "static", "sm", "defekt.js"), encoding="utf-8").read()
html = open(os.path.join(ROOT, "pi", "static", "sm", "defekt.html"), encoding="utf-8").read()
check("/unlesbar" in js and "x.hex" in js and "Zum Umwandeln" in js and 'id="ulist"' in html, "Seite Beschaedigte Dateien zeigt sie mit Hex-Werten")
check("/unlesbar" in open(os.path.join(ROOT, "pi", "static", "sm", "care.js"), encoding="utf-8").read(), "Datenpflege zaehlt sie mit")
ij = open(os.path.join(ROOT, "pi", "static", "sm", "import.js"), encoding="utf-8").read()
check("data.fake" in ij and "/import?kopf=" in ij and "function headBox" in ij, "Import-Seite meldet sie und zeigt den Kopf je Datei")
finish("test_unlesbare_mp3")
