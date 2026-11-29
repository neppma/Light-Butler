"""AUTO-Knopf nach Ampel-Logik (29.11.2026, Hinweis eines Freundes von Markus: aus war er gruen, an orange, das las sich
verkehrt herum): an = gruen mit hellem Rand und "● laeuft", aus = grau mit "aus · von Hand", waehrend einer Show blau mit
"● Show laeuft". Der gruene Speichern-Knopf der Ziele (gleiche Klasse auto) bleibt wie er ist. Aufs Licht wirkt das nie."""
import re

from _common import check, finish

import texts
import webpanel

page = webpanel.make_page()
css = "".join(re.findall(r"<style>(.*?)</style>", page, re.S))
check("#b_auto{background:#2a2d38" in css and "#b_auto.on{background:#1f9d48!important" in css, "aus grau, an gruen")
check("#b_auto.on.smshow{background:#1f5fae!important" in css, "Show: blau")
check("#b_auto.on{background:#e8710a" not in css and "#b_auto,#beam button{" not in css, "nicht mehr orange, kein gruener Verlauf im Aus-Zustand")
check(".auto{background:#1c7a3a}" in css and 'class="big auto" onclick="c({aim_save:true})"' in page, "Speichern der Ziele bleibt gruen")
check("b.classList.toggle('smshow',!!S.sm_show)" in page and "tr(S.sm_show?'auto_show_sub':on?'auto_on_sub':'auto_off_sub')" in page,
      "zweite Zeile je Zustand (nicht nur die Farbe)")
src = open(texts.__file__, encoding="utf-8").read()
check('"auto_on_sub": ("● läuft", "● running")' in src and '"auto_off_sub": ("aus · von Hand", "off · manual")' in src
      and '"auto_show_sub": ("● Show läuft", "● show running")' in src, "Texte deutsch und englisch")

check("line-height:1.15;flex:1 1 92px;overflow:hidden" in css, "feste Grundbreite: der Knopf springt nicht, wenn der Text wechselt")

finish("test_auto_knopf")
