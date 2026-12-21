#!/usr/bin/env bash
# Ausgelieferte Migrationen sind unveränderlich. Prüfsummen in .github/scripts/migrationen.sha256.
#   bash .github/scripts/migrationen-pruefen.sh pruefen            vergleicht (CI und Tester)
#   bash .github/scripts/migrationen-pruefen.sh erzeugen [Tag]     schreibt die Datei neu (nur Auftraggeber, nach einer Abnahme);
#                                                                   mit Tag aus dem Stand dieses Tags (git show), sonst Arbeitsordner
set -eu
cd "$(dirname "$0")/../.."
DIR="custom_components/car_cost_pilot/kern/daten/schema"
LISTE=".github/scripts/migrationen.sha256"
summe() { if command -v sha256sum >/dev/null; then sha256sum; else shasum -a 256; fi | cut -d' ' -f1; }
case "${1:-pruefen}" in
  erzeugen)
    : > "$LISTE.neu"
    for f in "$DIR"/[0-9][0-9][0-9][0-9]_*.sql; do
      n=$(basename "$f")
      if [ -n "${2:-}" ]; then h=$(git show "$2:$f" | tr -d '\r' | summe); else h=$(tr -d '\r' < "$f" | summe); fi
      echo "$h  $n" >> "$LISTE.neu"
    done
    mv "$LISTE.neu" "$LISTE"; echo "Geschrieben: $LISTE"; cat "$LISTE" ;;
  pruefen)
    [ -f "$LISTE" ] || { echo "Keine $LISTE vorhanden."; exit 1; }
    rc=0
    while read -r h n; do
      [ -f "$DIR/$n" ] || { echo "FEHLT: $n"; rc=1; continue; }
      aktuell=$(tr -d '\r' < "$DIR/$n" | summe)
      [ "$aktuell" = "$h" ] || { echo "GEÄNDERT: $n (ausgelieferte Migrationen dürfen sich nicht ändern; Änderungen nur als neue Migration)"; rc=1; }
    done < "$LISTE"
    [ $rc -eq 0 ] && echo "OK: ausgelieferte Migrationen unverändert"
    exit $rc ;;
  *) echo "Aufruf: pruefen | erzeugen [Tag]"; exit 2 ;;
esac
