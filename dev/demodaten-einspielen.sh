#!/usr/bin/env bash
# Spielt den synthetischen Demodatensatz in eine Testinstanz ein: hochladen,
# Prüfbericht ansehen, nach Rückfrage ausführen.
#
# Aufruf:  bash dev/demodaten-einspielen.sh [--ja] [Datei]
#          Standard: demodaten/demodaten.json
#          --ja: ohne Rückfrage einspielen (sonst Terminal nötig, Frist 60 Sekunden)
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

AUFRUF="Aufruf: bash dev/demodaten-einspielen.sh [--ja] [Datei]"
JA=0
DATEI=""
for ARGUMENT in "$@"; do
    case "$ARGUMENT" in
    --ja) JA=1 ;;
    -*) abbruch "$AUFRUF" ;;
    *)
        [ -z "$DATEI" ] || abbruch "$AUFRUF"
        DATEI="$ARGUMENT"
        ;;
    esac
done
if [ -z "$DATEI" ]; then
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

if [ "$JA" != "1" ] && [ ! -t 0 ]; then
    abbruch "Keine Eingabe möglich. Im Ubuntu-Terminal starten oder --ja verwenden."
fi

ANTWORT="$(mktemp)"
trap 'rm -f "$ANTWORT"' EXIT

# Der Token geht über die Standardeingabe an curl und steht so in keiner Prozessliste.
# Parameter: Pfad, weitere curl-Argumente
senden() {
    local pfad="$1"
    shift
    local status
    local ende=0
    status="$(printf 'Authorization: Bearer %s\n' "$TOKEN" |
        curl -q -sS --connect-timeout 5 --max-time 60 --noproxy '*' -X POST -H @- -o "$ANTWORT" -w '%{http_code}' "$@" "$ADRESSE/$pfad")" ||
        ende=$?
    if [ "$ende" = "28" ]; then
        abbruch "Keine Antwort von $ADRESSE innerhalb von 60 Sekunden."
    elif [ "$ende" != "0" ]; then
        abbruch "Keine Verbindung zu $ADRESSE."
    fi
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

if [ "$JA" != "1" ]; then
    WAHL=""
    read -r -t 60 -p "$NEU neue Zeilen einspielen? (j/n) " WAHL || true
    if [ "$WAHL" != "j" ]; then
        echo "Nichts eingespielt."
        exit 0
    fi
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
