#!/bin/bash
# Alle Tests ohne Hardware. Aufruf im Projektordner:  bash tests/run_all.sh
# Parallel auf allen Kernen (29.11.2026, Wunsch von Markus: der Lauf dauerte am M1 viele Minuten). Die Ausgabe kommt in der
# gewohnten Reihenfolge. Faellt ein Test parallel durch, laeuft er noch einmal allein (zwei Tests koennten sich einen Port oder
# eine Datei teilen); erst wenn er auch allein scheitert, gilt er als Fehler. S2L_JOBS=1 = einer nach dem anderen wie frueher.
cd "$(dirname "$0")/.." || exit 1
fail=0
fp0="$(python3 tests/stand_fp.py 2>/dev/null)"             # Stand zu Beginn (aendert sich waehrenddessen etwas, wird nichts gemerkt)
echo "== Dateipruefung (YAML, Adressen, Kanaele)"
(cd pi && python3 phase2_test.py --check) || fail=1
jobs="${S2L_JOBS:-$(sysctl -n hw.ncpu 2>/dev/null || nproc 2>/dev/null || echo 4)}"
out="$(mktemp -d "${TMPDIR:-/tmp}/s2l_tests.XXXXXX")"
ls tests/test_*.py | xargs -P "$jobs" -I{} sh -c 'n=$(basename "$1"); python3 "$1" > "$2/$n.log" 2>&1; echo $? > "$2/$n.rc"' _ {} "$out"
again=""
for t in tests/test_*.py; do
  n="$(basename "$t")"
  echo; echo "== $t"
  cat "$out/$n.log"
  if [ "$(cat "$out/$n.rc" 2>/dev/null)" != "0" ]; then
    echo "(parallel fehlgeschlagen: noch einmal allein)"
    if python3 "$t"; then again="$again $n"; else fail=1; fi
  fi
done
rm -rf "$out"
[ -n "$again" ] && echo && echo "Hinweis: nur parallel fehlgeschlagen, allein in Ordnung:$again"
if [ $fail -eq 0 ]; then                                   # gruen: Stand merken, deploy.sh testet ihn nicht noch einmal (29.11.2026)
  [ -n "$fp0" ] && [ "$fp0" = "$(python3 tests/stand_fp.py 2>/dev/null)" ] && python3 tests/stand_fp.py --merken "$fp0"
fi
echo; [ $fail -eq 0 ] && echo "ALLES IN ORDNUNG" || { echo "FEHLER, siehe oben"; exit 1; }
