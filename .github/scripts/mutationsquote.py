#!/usr/bin/env python3
"""Berechnet die Mutationsquote aus der Ausgabe von `mutmut results --all true`.

Aufruf: mutmut results --all true | python .github/scripts/mutationsquote.py --min 95

Erwartet Zeilen der Form `<Mutant>: <Status>`. Erkannt (gut): killed, timeout, segfault.
Nicht erkannt (schlecht): survived, suspicious, no tests, not checked. `skipped` zählt nicht.
Die Zeilenform hängt von der festgelegten mutmut-Version ab und wird in AP0 gegen diese
Version geprüft (Tests liegen im Tester-Bereich).
"""

from __future__ import annotations

import argparse
import re
import sys

ZEILE = re.compile(
    r":\s*(killed|survived|timeout|suspicious|no tests|skipped|segfault|not checked)\s*$",
    re.IGNORECASE,
)
ERKANNT = {"killed", "timeout", "segfault"}
NICHT_ERKANNT = {"survived", "suspicious", "no tests", "not checked"}


def berechne(zeilen: list[str]) -> tuple[int, int]:
    erkannt = 0
    nicht_erkannt = 0
    for zeile in zeilen:
        treffer = ZEILE.search(zeile)
        if not treffer:
            continue
        status = treffer.group(1).lower()
        if status in ERKANNT:
            erkannt += 1
        elif status in NICHT_ERKANNT:
            nicht_erkannt += 1
    return erkannt, nicht_erkannt


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--min", type=float, default=95.0, help="Mindestquote in Prozent"
    )
    args = parser.parse_args()
    erkannt, nicht_erkannt = berechne(sys.stdin.read().splitlines())
    gesamt = erkannt + nicht_erkannt
    if gesamt == 0:
        print("Keine Mutanten ausgewertet (Ausgabeformat prüfen).", file=sys.stderr)
        return 2
    quote = 100.0 * erkannt / gesamt
    print(
        f"Mutationsquote: {quote:.2f} % ({erkannt} von {gesamt} erkannt, Ziel {args.min:.0f} %)"
    )
    return 0 if quote >= args.min else 1


if __name__ == "__main__":
    sys.exit(main())
