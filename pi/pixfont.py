"""
pixfont.py - kleine Pixelschrift 5 x 7 fuer die Pixel-Matrix (Laufschrift, 21.11.2026). Ohne Zusatzpakete.

Jedes Zeichen: 7 Zeilen zu 5 Punkten. Die Schrift ist proportional (leere Spalten links und rechts fallen weg),
damit auf 32 Pixel Breite mehr passt. Umlaute und ss sind dabei; andere Zeichen mit Akzent werden auf den Grundbuchstaben
gebracht (e statt e mit Akzent), Unbekanntes wird zu "?".
"""
import unicodedata

import numpy as np

H = 7
_RAW = """
 :00000,00000,00000,00000,00000,00000,00000
!:00100,00100,00100,00100,00100,00000,00100
":01010,01010,01010,00000,00000,00000,00000
#:01010,01010,11111,01010,11111,01010,01010
&:01100,10010,10100,01000,10101,10010,01101
':00100,00100,01000,00000,00000,00000,00000
(:00010,00100,01000,01000,01000,00100,00010
):01000,00100,00010,00010,00010,00100,01000
*:00000,00100,10101,01110,10101,00100,00000
+:00000,00100,00100,11111,00100,00100,00000
,:00000,00000,00000,00000,01100,00100,01000
-:00000,00000,00000,11111,00000,00000,00000
.:00000,00000,00000,00000,00000,01100,01100
/:00000,00001,00010,00100,01000,10000,00000
0:01110,10001,10011,10101,11001,10001,01110
1:00100,01100,00100,00100,00100,00100,01110
2:01110,10001,00001,00010,00100,01000,11111
3:11111,00010,00100,00010,00001,10001,01110
4:00010,00110,01010,10010,11111,00010,00010
5:11111,10000,11110,00001,00001,10001,01110
6:00110,01000,10000,11110,10001,10001,01110
7:11111,00001,00010,00100,01000,01000,01000
8:01110,10001,10001,01110,10001,10001,01110
9:01110,10001,10001,01111,00001,00010,01100
;:00000,01100,01100,00000,01100,00100,01000
::00000,01100,01100,00000,01100,01100,00000
=:00000,00000,11111,00000,11111,00000,00000
?:01110,10001,00001,00010,00100,00000,00100
@:01110,10001,00001,01101,10101,10101,01110
[:01110,01000,01000,01000,01000,01000,01110
]:01110,00010,00010,00010,00010,00010,01110
_:00000,00000,00000,00000,00000,00000,11111
·:00000,00000,00000,00100,00000,00000,00000
A:01110,10001,10001,10001,11111,10001,10001
B:11110,10001,10001,11110,10001,10001,11110
C:01110,10001,10000,10000,10000,10001,01110
D:11100,10010,10001,10001,10001,10010,11100
E:11111,10000,10000,11110,10000,10000,11111
F:11111,10000,10000,11110,10000,10000,10000
G:01110,10001,10000,10111,10001,10001,01111
H:10001,10001,10001,11111,10001,10001,10001
I:01110,00100,00100,00100,00100,00100,01110
J:00111,00010,00010,00010,00010,10010,01100
K:10001,10010,10100,11000,10100,10010,10001
L:10000,10000,10000,10000,10000,10000,11111
M:10001,11011,10101,10101,10001,10001,10001
N:10001,10001,11001,10101,10011,10001,10001
O:01110,10001,10001,10001,10001,10001,01110
P:11110,10001,10001,11110,10000,10000,10000
Q:01110,10001,10001,10001,10101,10010,01101
R:11110,10001,10001,11110,10100,10010,10001
S:01111,10000,10000,01110,00001,00001,11110
T:11111,00100,00100,00100,00100,00100,00100
U:10001,10001,10001,10001,10001,10001,01110
V:10001,10001,10001,10001,10001,01010,00100
W:10001,10001,10001,10101,10101,10101,01010
X:10001,10001,01010,00100,01010,10001,10001
Y:10001,10001,10001,01010,00100,00100,00100
Z:11111,00001,00010,00100,01000,10000,11111
a:00000,00000,01110,00001,01111,10001,01111
b:10000,10000,10110,11001,10001,10001,11110
c:00000,00000,01110,10000,10000,10001,01110
d:00001,00001,01101,10011,10001,10001,01111
e:00000,00000,01110,10001,11111,10000,01110
f:00110,01001,01000,11100,01000,01000,01000
g:00000,01111,10001,10001,01111,00001,01110
h:10000,10000,10110,11001,10001,10001,10001
i:00100,00000,01100,00100,00100,00100,01110
j:00010,00000,00110,00010,00010,10010,01100
k:10000,10000,10010,10100,11000,10100,10010
l:01100,00100,00100,00100,00100,00100,01110
m:00000,00000,11010,10101,10101,10001,10001
n:00000,00000,10110,11001,10001,10001,10001
o:00000,00000,01110,10001,10001,10001,01110
p:00000,00000,11110,10001,11110,10000,10000
q:00000,00000,01101,10011,01111,00001,00001
r:00000,00000,10110,11001,10000,10000,10000
s:00000,00000,01110,10000,01110,00001,11110
t:01000,01000,11100,01000,01000,01001,00110
u:00000,00000,10001,10001,10001,10011,01101
v:00000,00000,10001,10001,10001,01010,00100
w:00000,00000,10001,10001,10101,10101,01010
x:00000,00000,10001,01010,00100,01010,10001
y:00000,00000,10001,10001,01111,00001,01110
z:00000,00000,11111,00010,00100,01000,11111
Ä:01010,00000,01110,10001,11111,10001,10001
Ö:01010,00000,01110,10001,10001,10001,01110
Ü:01010,00000,10001,10001,10001,10001,01110
ä:01010,00000,01110,00001,01111,10001,01111
ö:01010,00000,01110,10001,10001,10001,01110
ü:01010,00000,10001,10001,10001,10011,01101
ß:01110,10001,10001,10110,10001,10001,10110
"""
SAME = {"–": "-", "—": "-", "‐": "-", "’": "'", "‘": "'", "´": "'", "`": "'", "“": '"', "”": '"', "„": '"', "«": '"', "»": '"',
        "•": "·", "…": ".", "×": "x"}


def _parse():
    out = {}
    for line in _RAW.strip("\n").split("\n"):
        ch, rows = line[0], line[2:].split(",")
        g = np.array([[c == "1" for c in r] for r in rows], dtype=bool)
        cols = np.where(g.any(axis=0))[0]
        out[ch] = g[:, cols[0]:cols[-1] + 1] if len(cols) else np.zeros((H, 3), dtype=bool)   # Leerzeichen 3 breit
    return out


GLYPHS = _parse()


def glyph(ch):
    if ch in GLYPHS:
        return GLYPHS[ch]
    ch = SAME.get(ch, ch)
    if ch in GLYPHS:
        return GLYPHS[ch]
    base = unicodedata.normalize("NFKD", ch)[:1]
    return GLYPHS.get(base, GLYPHS["?"])


def render(segments, scale=1, gap=1):
    """Text in Farben -> (Maske [7*scale, B], Farben [7*scale, B, 3]). segments: [(Text, (r, g, b)), ...] mit 0..1.
    gap: Punkte zwischen den Buchstaben (0 = eng, fuer Woerter, die sonst nicht in die Zeile passen)."""
    cols, rgb = [], []
    first = True
    for text, col in segments:
        for ch in unicodedata.normalize("NFC", str(text)):
            g = glyph(ch)
            if not first and (gap or ch == " "):
                cols.append(np.zeros((H, max(1, gap)), dtype=bool))   # Abstand zwischen den Buchstaben
                rgb.extend([col] * max(1, gap))
            first = False
            cols.append(g)
            rgb.extend([col] * g.shape[1])
    if not cols:
        return np.zeros((H * scale, 0), dtype=bool), np.zeros((H * scale, 0, 3))
    mask = np.concatenate(cols, axis=1)
    color = np.broadcast_to(np.array(rgb, dtype=float)[None, :, :], (H, mask.shape[1], 3))
    if scale > 1:
        mask = np.repeat(np.repeat(mask, scale, axis=0), scale, axis=1)
        color = np.repeat(np.repeat(color, scale, axis=0), scale, axis=1)
    return mask, np.array(color)


def width(text, scale=1, gap=1):
    return render([(text, (1, 1, 1))], scale, gap)[0].shape[1]


def blit(frame, mask, color, x, y, alpha=1.0):
    """Text in das Bild (h, w, 3) setzen, ab Spalte x (darf negativ sein oder ueber den Rand gehen), Zeile y."""
    h, w = frame.shape[:2]
    mh, mw = mask.shape
    x0, y0 = max(0, int(x)), max(0, int(y))
    x1, y1 = min(w, int(x) + mw), min(h, int(y) + mh)
    if x1 <= x0 or y1 <= y0:
        return frame
    m = mask[y0 - int(y):y1 - int(y), x0 - int(x):x1 - int(x)]
    c = color[y0 - int(y):y1 - int(y), x0 - int(x):x1 - int(x)]
    region = frame[y0:y1, x0:x1]
    region[m] = region[m] * (1 - alpha) + c[m] * alpha
    return frame


FONTS = ("normal", "fett", "kursiv", "eng")


def styled(text, font=0, scale=1):
    """Text in einer Schriftart (07.12.2026, Stille-Text der Matrix) -> Maske [7*scale, B].
    0 normal, 1 fett (jede Linie eine Spalte breiter), 2 kursiv (oben nach rechts geneigt), 3 eng (ohne Abstand)."""
    font = int(font) % len(FONTS)
    mask = render([(text, (1, 1, 1))], scale=1, gap=0 if font == 3 else (2 if font == 1 else 1))[0]
    if mask.shape[1] and font == 1:
        mask = mask | np.pad(mask, ((0, 0), (1, 0)))[:, :-1]
    if mask.shape[1] and font == 2:
        out = np.zeros((H, mask.shape[1] + 3), dtype=bool)
        for y in range(H):
            sh = (H - 1 - y) // 2                          # Zeilen 0..6: 3, 2, 2, 1, 1, 0, 0 nach rechts
            out[y, sh:sh + mask.shape[1]] = mask[y]
        mask = out
    if scale > 1:
        mask = np.repeat(np.repeat(mask, scale, axis=0), scale, axis=1)
    return mask
