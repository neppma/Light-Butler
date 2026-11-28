"""BLACKOUT 5 s gehalten bleibt an (28.11.2026, Wunsch von Markus): kurz gedrueckt wie bisher nur solange gehalten, nach
5 s Halten bleibt er nach dem Loslassen an, nochmal tippen = aus. Auch wenn die Verbindung beim Halten abreisst, bleibt
das Licht aus (sichere Richtung)."""
from _common import build, check, finish

rig, sh = build()


def press(secs):
    sh.command({"hold": {"name": "blackout", "on": True}})
    sh.hold_t0["blackout"] -= secs                 # so tun, als waere er secs Sekunden gehalten worden
    sh.command({"hold": {"name": "blackout", "on": False}})


press(1.0)
check(sh.override is None, "kurz gedrueckt: nach dem Loslassen wieder Licht (wie bisher)")
sh.command({"hold": {"name": "blackout", "on": True}})
check(sh.override == "blackout", "waehrend des Haltens BLACKOUT")
sh.hold_t0["blackout"] -= 5.2
sh.command({"hold": {"name": "blackout", "on": False}})
check(sh.override == "blackout" and sh.bo_latched and "bleibt" in sh.note, "5 s gehalten: bleibt nach dem Loslassen an")
sh.command({"hold": {"name": "blackout", "on": True}})
check(sh.override == "blackout", "nochmal druecken: zunaechst weiter dunkel")
sh.command({"hold": {"name": "blackout", "on": False}})
check(sh.override is None and not sh.bo_latched, "nochmal tippen: BLACKOUT aus")
press(0.5)
check(sh.override is None, "danach wieder wie ein normaler Taster")
# Verbindung weg nach langem Halten: der Waechter laesst los, das Licht bleibt aus
sh.command({"hold": {"name": "blackout", "on": True}})
sh.hold_t0["blackout"] -= 6.0
sh.held["blackout"] -= 10.0
sh._hold_check(__import__("time").time())
check(sh.override == "blackout" and sh.bo_latched, "Verbindung weg nach 5 s: bleibt dunkel")
sh.command({"blackout": False})
check(sh.override is None, "Befehl BLACKOUT aus hebt ihn auf")
press(1.0)
check(sh.override is None, "alter Einrast-Zustand stoert nicht: kurz gedrueckt wie ein Taster")

finish("test_blackout_halten")
