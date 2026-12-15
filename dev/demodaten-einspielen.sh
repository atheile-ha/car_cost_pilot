#!/usr/bin/env bash
# Spielt den synthetischen Demodatensatz in eine Testinstanz ein: hochladen,
# Prüfbericht ansehen, nach Rückfrage ausführen.
#
# Aufruf:  bash dev/demodaten-einspielen.sh [Datei]
#          Standard: demodaten/demodaten.json
# Token:   Umgebungsvariable HA_TOKEN oder Datei ~/ha-test/token (Admin)
# Adresse: Umgebungsvariable HA_URL, sonst http://localhost:8123; nur der eigene
#          Rechner (localhost, 127.0.0.1, [::1]), damit der Token ihn nie verlässt.

set -euo pipefail

ADRESSE="${HA_URL:-http://localhost:8123}"
ADRESSE="${ADRESSE%/}"
TOKENDATEI="$HOME/ha-test/token"

abbruch() {
    echo "$1" >&2
    exit 1
}

if [ $# -gt 1 ]; then
    abbruch "Aufruf: bash dev/demodaten-einspielen.sh [Datei]"
fi
if [ $# -eq 1 ]; then
    DATEI="$1"
else
    DATEI="$(cd "$(dirname "$0")/.." && pwd)/demodaten/demodaten.json"
fi

[[ "$ADRESSE" =~ ^https?://(localhost|127\.0\.0\.1|\[::1\])(:[0-9]{1,5})?$ ]] ||
    abbruch "HA_URL muss auf den eigenen Rechner zeigen (localhost, 127.0.0.1 oder [::1])."

command -v curl >/dev/null || abbruch "curl fehlt."
command -v python3 >/dev/null || abbruch "python3 fehlt."
[ -f "$DATEI" ] || abbruch "Datei nicht gefunden: $DATEI"

TOKEN="${HA_TOKEN:-}"
if [ -z "$TOKEN" ] && [ -f "$TOKENDATEI" ]; then
    TOKEN="$(tr -d '[:space:]' <"$TOKENDATEI")"
fi
[ -n "$TOKEN" ] || abbruch "Kein Token: HA_TOKEN setzen oder $TOKENDATEI anlegen."

ANTWORT="$(mktemp)"
trap 'rm -f "$ANTWORT"' EXIT

# Der Token geht über die Standardeingabe an curl und steht so in keiner Prozessliste.
# Parameter: Pfad, weitere curl-Argumente
senden() {
    local pfad="$1"
    shift
    local status
    status="$(printf 'Authorization: Bearer %s\n' "$TOKEN" |
        curl -q -sS --noproxy '*' -X POST -H @- -o "$ANTWORT" -w '%{http_code}' "$@" "$ADRESSE/$pfad")" ||
        abbruch "Keine Verbindung zu $ADRESSE."
    if [ "$status" != "200" ]; then
        cat "$ANTWORT" >&2
        echo >&2
        abbruch "Abgelehnt mit HTTP $status."
    fi
}

senden "api/car_cost_pilot/import" \
    -H "Content-Type: application/json" --data-binary "@$DATEI"

# Prüfbericht ausgeben; letzte Zeile: Import-ID, gültig (0/1), neue Zeilen
AUSWERTUNG="$(python3 - "$ANTWORT" <<'PYTHON'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as datei:
    antwort = json.load(datei)
bericht = antwort["pruefbericht"]
print(f"gueltig: {str(bericht['gueltig']).lower()}")
print(f"synthetisch: {str(bericht['synthetisch']).lower()}")
for tabelle, zahlen in bericht["tabellen"].items():
    print(f"  {tabelle:14}" + "  ".join(f"{k}={v}" for k, v in zahlen.items()))
for meldung in bericht["meldungen"]:
    print("  Meldung:", json.dumps(meldung, ensure_ascii=False))
neu = sum(zahlen["neu"] for zahlen in bericht["tabellen"].values())
print(antwort["import_id"], int(bericht["gueltig"]), neu)
PYTHON
)"
printf '%s\n' "$AUSWERTUNG" | head -n -1
read -r IMPORT_ID GUELTIG NEU <<<"$(printf '%s\n' "$AUSWERTUNG" | tail -n 1)"

[ "$GUELTIG" = "1" ] || abbruch "Die Datei lässt sich nicht einspielen."
if [ "$NEU" = "0" ]; then
    echo "Alle Zeilen sind unverändert, nichts einzuspielen."
    exit 0
fi

read -r -p "$NEU neue Zeilen einspielen? (j/n) " WAHL
if [ "$WAHL" != "j" ]; then
    echo "Nichts eingespielt."
    exit 0
fi

senden "api/services/car_cost_pilot/import_ausfuehren?return_response" \
    -H "Content-Type: application/json" --data "{\"import_id\": \"$IMPORT_ID\"}"

echo "Eingespielt:"
python3 - "$ANTWORT" <<'PYTHON'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as datei:
    antwort = json.load(datei)
for tabelle, zahlen in antwort["service_response"].items():
    print(f"  {tabelle:14}" + "  ".join(f"{k}={v}" for k, v in zahlen.items()))
PYTHON
