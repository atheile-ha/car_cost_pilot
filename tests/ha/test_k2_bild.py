"""Ein Bild aus einem echten Browser nach dem Entfernen der Metadaten (Pflichtprüfung 11)."""

import base64
from pathlib import Path

import pytest

from custom_components.car_cost_pilot.kern.daten import bild as bildparser
from custom_components.car_cost_pilot.kern.daten.fehler import UngueltigeDaten

CHROME = (
    (Path(__file__).parents[1] / "daten" / "chrome-foto.b64").read_text("ascii").strip()
)


def _ohne_metadaten(text: str) -> str:
    roh = base64.b64decode(text)
    teile = [roh[:2]]
    i = 2
    while roh[i + 1] != 0xDA:
        ende = i + 2 + int.from_bytes(roh[i + 2 : i + 4], "big")
        if not (0xE1 <= roh[i + 1] <= 0xEF or roh[i + 1] == 0xFE):
            teile.append(roh[i:ende])
        i = ende
    teile.append(roh[i:])
    return base64.b64encode(b"".join(teile)).decode("ascii")


@pytest.mark.parametrize("teil", ["klein", "gross"])
def test_p11_bereinigtes_chrome_bild_wird_angenommen(teil):
    _daten, breite, hoehe = bildparser.pruefen(_ohne_metadaten(CHROME), teil)
    assert (breite, hoehe) == (16, 16)


def test_p11_unbereinigtes_chrome_bild_wird_abgelehnt():
    with pytest.raises(UngueltigeDaten, match="metadaten"):
        bildparser.pruefen(CHROME, "klein")
