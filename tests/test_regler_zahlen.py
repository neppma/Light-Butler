"""Zahlenfeld neben den Reglern (11.12.2026, Wunsch): Ziel-Position und feste Kanalwerte in der Szene lassen sich auch
als Zahl eingeben; die Ziel-Regler stehen nur im Bearbeiten-Bereich."""
from _common import check, finish

import webpanel

js = webpanel.make_page()
check("function numPairs(root)" in js, "Hilfsfunktion fuer das Zahlenfeld vorhanden")
check("numPairs(as)" in js and "numPairs(am)" in js, "Ziel: Position und Arme bekommen Zahlenfelder")
check("numPairs(p)})}" in js, "Szene: Kanaele je Geraet bekommen Zahlenfelder")
check("S.aim&&AIMEDIT?'block':'none'" in js, "Ziel-Regler nur beim Bearbeiten")
check("rg.dispatchEvent(new Event('input'" in js, "Zahl schiebt den Regler und loest dasselbe aus wie Ziehen")
check("'✓ Gespeichert'" in js and "b.disabled=!ch" in js, "Szene: Speichern nur aktiv bei Aenderung, sonst grau mit Gespeichert")
finish("test_regler_zahlen")
