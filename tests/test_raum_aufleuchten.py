"""Raumplan: Geraet antippen = es leuchtet am echten Licht 3 s hell weiss auf (30.11.2026, Wunsch von Markus: welcher Wash ist
welcher?). Ueber Fixture.set (Sicherheitsgrenzen), Laser und Nebel nie, BLACKOUT geht vor, schnelles Tippen ohne Strobe-Erlaubnis
blitzt nicht."""
import os

from _common import PI, build, check, finish

rig, sh = build(strobe=False)
wash = next(f for f in rig.fixtures if f.group == "wash")
z = wash.zones()[0]
ch = lambda f, p: rig.render_all()[f.target or rig.target][f.address - 1 + f.map[p] - 1]  # noqa: E731
t = 4000.0
sh.update(t)
sh.command({"identify": wash.name})
sh.update(t + 0.2)
check(ch(wash, z["r"]) == 255 and ch(wash, z["g"]) == 255 and ch(wash, z["b"]) == 255, "angetippter Wash leuchtet weiss")
sh.update(t + 3.3)
check(sh.ident is None, "nach 3 s vorbei")
hz = [f for f in rig.fixtures if f.locked or f.manual_ok]
for f in hz:
    sh.command({"identify": f.name})
check(sh.ident is None, "Hazer, Nebel: nie")
sh.command({"identify": wash.name + "#2"})
check(sh.ident is not None and sh.ident["names"] == [wash.name], "Stueck NAME#2 zaehlt zum Geraet")
t0 = sh.ident["t0"]
other = next(f for f in rig.fixtures if f.group == "wash" and f is not wash)
sh.command({"identify": other.name})
check(sh.ident["names"] == [wash.name] and sh.ident["t0"] == t0, "schnell hintereinander ohne Strobe-Erlaubnis: kein Blitzen")
sh.command({"blackout": True})
sh.update(t + 3.5)
check(sh.ident is None and ch(wash, z["g"]) == 0, "BLACKOUT geht vor")
js = open(os.path.join(PI, "static", "sm", "room.js"), encoding="utf-8").read()
check("identify(drag.k)" in js and "!drag.moved" in js and 'id="rident"' in open(os.path.join(PI, "static", "sm", "room.html"), encoding="utf-8").read(),
      "Raumplan: nur Antippen (nicht Ziehen) leuchtet, abschaltbar")
finish("test_raum_aufleuchten")
