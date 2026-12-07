"""Pixel-Matrix: Text bei Stille (07.12.2026, Wunsch Markus). Steht in der Einstellung ein Text, zeigt die Matrix ihn bei
Stille statt dunkel zu bleiben: eigene Farbe, eigener Hintergrund, Helligkeit, Groesse, Schriftart. Laenger als die Matrix =
Laufschrift im eingestellten Tempo. Leer = wie bisher dunkel. Nicht bei BLACKOUT, FREEZE, Pause im Lied, Musik."""
import os

import numpy as np

from _common import check, finish

import pixfont
import settings
import wled_matrix as wm

DT = 0.025

# Einstellungen: Text und Farbe werden geprueft gespeichert
cfg = settings.Settings(os.devnull)
check(cfg["pm_idle_text"] == "", "Standard: kein Text (Matrix bei Stille dunkel wie bisher)")
cfg.set("pm_idle_text", "  Hallo\x07 Welt  ")
check(cfg["pm_idle_text"] == "Hallo Welt", "Text ohne Steuerzeichen und Leerraum am Rand")
cfg.set("pm_idle_text", "x" * 500)
check(len(cfg["pm_idle_text"]) == 120, "Text hoechstens 120 Zeichen")
cfg.set("pm_idle_color", "#FF8000")
check(cfg["pm_idle_color"] == "#ff8000", "Farbe als #rrggbb gespeichert")
cfg.set("pm_idle_color", "rot; <b>")
check(cfg["pm_idle_color"] == "#ffffff", "ungueltige Farbe = Standard weiss")
info = {it["key"]: it for g in cfg.info() for it in g["items"]}
check(info["pm_idle_text"]["unit"] == "text:120" and info["pm_idle_bg"]["unit"] == "color", "Panel bekommt Text- und Farbfeld")
tmp = os.path.join(os.environ.get("TMPDIR", "/tmp"), "s2l_stilletext_%d.json" % os.getpid())
c2 = settings.Settings(tmp)
c2.set("pm_idle_text", "Bar offen")
c2.set("pm_idle_bg", "#000040")
c3 = settings.Settings(tmp)
check(c3["pm_idle_text"] == "Bar offen" and c3["pm_idle_bg"] == "#000040", "Text und Farbe bleiben nach dem Neustart")
os.remove(tmp)

# Schriftarten: verschieden, kursiv und fett breiter, eng schmaler
ms = [pixfont.styled("Light", f) for f in range(4)]
check(ms[1].shape[1] > ms[0].shape[1] and ms[2].shape[1] > ms[0].shape[1] and ms[3].shape[1] < ms[0].shape[1],
      "Schriftarten: fett/kursiv breiter, eng schmaler (%s)" % [m.shape[1] for m in ms])
check(pixfont.styled("A", 0, 2).shape == (14, 10), "Groesse 2 = 14 px hoch")


def matrix(text, **kw):
    c = settings.Settings(os.devnull)
    c.set("pm_pics", 0)
    c.set("pm_text", 0)
    c.set("pm_bright", 1.0)
    c.set("pm_gamma", 1.0)
    c.set("pm_idle_text", text)
    for k, v in kw.items():
        c.set(k, v)
    m = wm.Matrix(None, dry=True)
    m.preview_until = 1e9
    return m, c


q = {"dt": DT, "bpm": 120, "tier": 1, "hue": 0.3, "level": 0.5}


def run(m, c, a, b, **s):
    for i in range(a, b):
        m.tick(dict(q, t=i * DT, beat=i % 20 == 0, **dict({"state": "idle"}, **s)), c)
    return m.last.astype(int)


# leer: wie bisher dunkel
m, c = matrix("")
run(m, c, 0, 40, state="normal")
check(int(run(m, c, 40, 200).max()) <= 2, "ohne Text: Stille bleibt dunkel")

# kurzer Text: steht in der Mitte, in seiner Farbe, auf dem Hintergrund, mit der Helligkeit
m, c = matrix("Hi", pm_idle_color="#ff0000", pm_idle_bg="#0000ff", pm_idle_bright=1.0, pm_idle_size=0)
run(m, c, 0, 40, state="normal")
img = run(m, c, 40, 300)
red = (img[:, :, 0] > 240) & (img[:, :, 1] < 15) & (img[:, :, 2] < 15)
blue = (img[:, :, 2] > 240) & (img[:, :, 0] < 15)
check(red.sum() > 10 and blue.sum() > 600, "Text rot auf blauem Grund (%d rot, %d blau)" % (red.sum(), blue.sum()))
cols = np.where(red.any(axis=0))[0]
check(abs((cols[0] + cols[-1]) / 2 - 15.5) <= 1.5, "kurzer Text steht in der Mitte")
img2 = run(m, c, 300, 340)
check(np.array_equal(img, img2), "kurzer Text steht still")
c.set("pm_idle_bright", 0.5)
img = run(m, c, 340, 350)
check(120 <= int(img[:, :, 2].max()) <= 135, "Helligkeit 50 %% (%d)" % int(img[:, :, 2].max()))

# General Dimmer wirkt mit
img = run(m, c, 350, 360, master_raw=0.5, master=0.5)
check(60 <= int(img[:, :, 2].max()) <= 68, "General Dimmer halbiert (%d)" % int(img[:, :, 2].max()))

# langer Text: Laufschrift im eingestellten Tempo
m, c = matrix("Willkommen auf der Party", pm_idle_size=1, pm_idle_speed=20, pm_idle_bright=1.0)
run(m, c, 0, 40, state="normal")
run(m, c, 40, 120)                          # eingeblendet


def left_edge(img):
    on = np.where((img.max(axis=2) > 128).any(axis=0))[0]
    return int(on[0]) if len(on) else None


a = run(m, c, 120, 121)
b = run(m, c, 121, 141)                     # 20 Bilder = 0,5 s = 10 Pixel
check(not np.array_equal(a, b), "langer Text laeuft")
rows = np.where((b.max(axis=2) > 128).any(axis=1))[0]
check(rows[-1] - rows[0] + 1 >= 12, "Groesse mittel: rund 14 px hoch (%d)" % (rows[-1] - rows[0] + 1))
col_a, col_b = a.max(axis=(0, 2)) > 128, b.max(axis=(0, 2)) > 128
shift = [k for k in range(0, 20) if np.array_equal(col_a[k:], col_b[:32 - k])]
check(9 in shift or 10 in shift or 11 in shift, "Tempo 20 px/s: in 0,5 s um 10 Pixel weiter (%s)" % shift[:3])

# zu gross fuer die Matrix: kleiner
m, c = matrix("A", pm_idle_size=3, pm_w=16, pm_h=16, pm_idle_bright=1.0)
img = run(m, c, 0, 100)
rows = np.where((img.max(axis=2) > 128).any(axis=1))[0]
check(len(rows) and rows[-1] - rows[0] + 1 <= 16, "sehr gross auf 16 px hoher Matrix: passt hinein")

# nicht bei BLACKOUT, FREEZE, Pause im Lied und Musik
m, c = matrix("Hallo", pm_idle_bright=1.0)
run(m, c, 0, 100)
check(int(m.last.max()) > 200, "Stille: Text sichtbar")
check(int(run(m, c, 100, 101, override="blackout").max()) == 0, "BLACKOUT: sofort schwarz")
run(m, c, 101, 200)
check(int(run(m, c, 200, 360, state="gap").max()) <= 2, "Pause im Lied: kein Text, dunkel wie bisher")
run(m, c, 360, 460)
img = run(m, c, 460, 520, state="normal")
check(m.idle_k < 0.01, "Musik zurueck: Text blendet schnell aus")
c.set("pm_idle_text", "")
run(m, c, 520, 540)
check(m.idle_k == 0.0, "Text geloescht: sofort weg")

# Probe von der Seite Pixel-Matrix: Text auch mit Musik fuer die angefragte Zeit, Stopp beendet
m, c = matrix("Probe", pm_idle_bright=1.0)
run(m, c, 0, 60, state="normal")
m.idle_demo_req = 2.0
img = run(m, c, 60, 120, state="normal")
check(m.idle_k > 0.8, "Probe: Text auch mit Musik sichtbar")
run(m, c, 120, 200, state="normal")
check(m.idle_k < 0.05, "Probe: nach 2 s wieder das Muster")
html = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pi", "static", "sm", "matrix.html"), encoding="utf-8").read()
check('id="itx"' in html and "Text bei Stille" in html, "Seite Pixel-Matrix hat die Eingabezeile Text bei Stille")
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pi", "show.py"), encoding="utf-8").read()
check('"matrix_idle_demo" in d' in src, "Befehl fuer die Probe")

finish("test_matrix_stilletext")
