"""Stil aus dem Genre auch ohne Liedanalyse (11.12.2026, Freund im Auto-DJ: Genre 'Progressive, Melodic House' -> Club,
aber kein Stil, weil das Lied noch nicht analysiert war)."""
from _common import build, check, finish

from mixxx_link import MixxxLink

rig, sh = build()
sh.gstyles.set("Progressive, Melodic House", "club")
link = MixxxLink(0)
now = 1000.0
DECK = {"d": 11, "tl": 1, "pl": 1, "pp": 0.3, "du": 200.0, "rr": 1.0, "vo": 1.0, "bp": 124.0, "bd": 0.0, "fb": 124.0, "fk": 0}
link.feed_autodj([{"type": "plan", "d": 11, "key": "", "info": "Keine Analyse am Musik-Rechner", "genre": "Progressive, Melodic House"}, DECK], now)
st = link.status(now, sh.cfg)
check(not st["plan"] and st.get("genre") == "Progressive, Melodic House", f"ohne Analyse: Genre kommt an ({st.get('genre')})")
sh.mx = st
check(sh._style_key() == "club", f"Stil Club ohne Analyse: {sh._style_key()}")
link.feed_autodj([{"type": "plan", "d": 11, "key": "", "info": "Keine Analyse am Musik-Rechner"}, DECK], now)
sh.mx = link.status(now, sh.cfg)
check(sh._style_key() is None, "ohne Genre: kein Stil")
sh.mx = None
check(sh._style_key() is None, "ohne Mixxx/Auto-DJ: wie bisher")
finish("test_stil_ohne_analyse")
