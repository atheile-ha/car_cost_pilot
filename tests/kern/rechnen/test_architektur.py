"""AP2 Architektur, Determinismus, Ergebnistypen, Hinweis-Codes und Lasttest."""

from __future__ import annotations

import ast
import dataclasses
import random
import time
from datetime import date, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest

from custom_components.car_cost_pilot.kern.rechnen import kennzahlen as kz
from custom_components.car_cost_pilot.kern.rechnen import typen

from .bausteine import (
    UTC,
    besitz,
    codes,
    d,
    daten,
    fahrzeug,
    kauf,
    posten,
    restwert,
    tankung,
)
from .test_ansichten import fall_jahre, fall_verlauf, haushalt_daten
from .test_kosten import fall_k
from .test_verbrauch import tankungen_v

RECHNEN = (
    Path(__file__).resolve().parents[3]
    / "custom_components"
    / "car_cost_pilot"
    / "kern"
    / "rechnen"
)
MODULE = [
    "typen",
    "eingabe",
    "zahlen",
    "zeit",
    "km",
    "kosten",
    "wiederkehrend",
    "wertverlust",
    "verbrauch",
    "leasing",
    "kennzahlen",
]
VERBOTENE_IMPORTE = {
    "homeassistant",
    "sqlite3",
    "time",
    "random",
    "secrets",
    "logging",
    "os",
    "io",
    "pathlib",
    "socket",
    "urllib",
    "http",
    "aiohttp",
    "requests",
    "subprocess",
    "shutil",
    "tempfile",
    "uuid",
    "asyncio",
    "threading",
}
VERBOTENE_AUFRUFE = {"float", "print", "open", "input", "breakpoint", "exec", "eval"}
VERBOTENE_ATTRIBUTE = {"now", "today", "utcnow", "fromtimestamp", "time_ns"}


# ------------------------------------------------------------------ Quelltext
def _quellen():
    dateien = sorted(RECHNEN.glob("*.py"))
    assert dateien, "kern/rechnen fehlt"
    return dateien


def test_alle_module_vorhanden():
    vorhanden = {p.stem for p in RECHNEN.glob("*.py")}
    assert set(MODULE) <= vorhanden
    assert "phev" not in vorhanden  # folgt in Phase 7b


def _quelltext_pruefen(text: str, name: str) -> None:
    baum = ast.parse(text, filename=name)
    for knoten in ast.walk(baum):
        if isinstance(knoten, ast.Import):
            for alias in knoten.names:
                assert alias.name.split(".")[0] not in VERBOTENE_IMPORTE, alias.name
        elif isinstance(knoten, ast.ImportFrom):
            if knoten.level == 0 and knoten.module:
                assert knoten.module.split(".")[0] not in VERBOTENE_IMPORTE, (
                    knoten.module
                )
        elif isinstance(knoten, ast.Constant):
            assert not isinstance(knoten.value, float), f"float-Literal in {name}"
            assert not isinstance(knoten.value, complex), f"complex-Literal in {name}"
        elif isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Name):
            assert knoten.func.id not in VERBOTENE_AUFRUFE, knoten.func.id
        elif isinstance(knoten, ast.Attribute):
            assert knoten.attr not in VERBOTENE_ATTRIBUTE, knoten.attr


@pytest.mark.parametrize("modul", MODULE)
def test_quelltext_ohne_verbotene_importe_und_aufrufe(modul):
    pfad = RECHNEN / f"{modul}.py"
    _quelltext_pruefen(pfad.read_text(encoding="utf-8"), pfad.name)


def test_quelltext_alle_dateien_geprueft():
    """Auch zusätzliche Module unter `kern/rechnen/` unterliegen denselben Regeln."""
    for pfad in _quellen():
        _quelltext_pruefen(pfad.read_text(encoding="utf-8"), pfad.name)


@pytest.mark.parametrize(
    "quelltext",
    [
        "import sqlite3",
        "import homeassistant.core",
        "from homeassistant.core import HomeAssistant",
        "from time import monotonic",
        "x = 1.5",
        "x = 2j",
        "x = float('1')",
        "print('x')",
        "from datetime import date\nx = date.today()",
        "from datetime import datetime\nx = datetime.now()",
    ],
)
def test_quelltextpruefung_erkennt_verstoesse(quelltext):
    with pytest.raises(AssertionError):
        _quelltext_pruefen(quelltext, "beispiel.py")


def test_quelltextpruefung_laesst_erlaubtes_zu():
    _quelltext_pruefen(
        "from __future__ import annotations\n"
        "from .typen import Hinweis\n"
        "from fractions import Fraction\n"
        "x = Fraction(1, 3).limit_denominator(10)\n",
        "beispiel.py",
    )


# --------------------------------------------------------------- Ergebnistypen
def _zahlen_pruefen(wert, pfad="ergebnis"):
    if wert is None or isinstance(wert, (str, date, datetime, bool)):
        return
    if isinstance(wert, float | Fraction | complex):
        raise AssertionError(f"{pfad}: {type(wert).__name__}")
    if isinstance(wert, int | Decimal):
        return
    if dataclasses.is_dataclass(wert) and not isinstance(wert, type):
        for feld in dataclasses.fields(wert):
            _zahlen_pruefen(getattr(wert, feld.name), f"{pfad}.{feld.name}")
        return
    if isinstance(wert, dict):
        for schluessel, inhalt in wert.items():
            _zahlen_pruefen(schluessel, f"{pfad}[{schluessel!r}]")
            _zahlen_pruefen(inhalt, f"{pfad}[{schluessel!r}]")
        return
    if isinstance(wert, list | tuple | frozenset | set):
        for i, inhalt in enumerate(wert):
            _zahlen_pruefen(inhalt, f"{pfad}[{i}]")
        return
    raise AssertionError(f"{pfad}: unerwarteter Typ {type(wert).__name__}")


def _alle_ergebnisse():
    heute = d("2032-03-01")
    ergebnisse = [
        kz.kennzahlen(fall_k(), d("2030-03-31")),
        kz.kennzahlen(fall_jahre(), heute),
        kz.tankungsliste(fall_jahre(), heute),
        kz.verlauf(fall_verlauf(mindest_km=0), d("2030-04-10")),
        kz.kalenderjahre(fall_jahre(), heute),
        kz.vergleich([fall_k(), fall_jahre()], heute),
        kz.haushalt(haushalt_daten(), d("2031-01-01"), mit_vergangenen=True),
        kz.haushalt(haushalt_daten(), d("2031-01-01")),
        kz.kennzahlen(
            daten([besitz(beginn="2030-01-01")], tankungen_v()), d("2030-03-31")
        ),
    ]
    return ergebnisse


def test_ergebnisse_nur_int_decimal_oder_none():
    for ergebnis in _alle_ergebnisse():
        _zahlen_pruefen(ergebnis)


def test_typpruefung_erkennt_gleitkomma():
    with pytest.raises(AssertionError):
        _zahlen_pruefen({"wert": 1.5})
    with pytest.raises(AssertionError):
        _zahlen_pruefen([Fraction(1, 3)])
    with pytest.raises(AssertionError):
        _zahlen_pruefen(object())


@pytest.mark.parametrize(
    "typ",
    [
        typen.Fahrzeug,
        typen.Besitz,
        typen.Tankung,
        typen.Kostenposten,
        typen.Restwert,
        typen.Regel,
        typen.Fahrzeugdaten,
    ],
)
def test_eingabetypen_frozen_mit_slots(typ):
    assert dataclasses.is_dataclass(typ)
    assert typ.__dataclass_params__.frozen is True
    assert hasattr(typ, "__slots__")


def test_ungueltige_eingabe_ist_rechenfehler():
    assert issubclass(typen.UngueltigeEingabe, typen.RechenFehler)


# ---------------------------------------------------------------- Determinismus
def _gemischt(data: typen.Fahrzeugdaten, seed: int) -> typen.Fahrzeugdaten:
    zufall = random.Random(seed)

    def mischen(werte):
        liste = list(werte)
        zufall.shuffle(liste)
        return tuple(liste)

    return typen.Fahrzeugdaten(
        fahrzeug=data.fahrzeug,
        besitze=mischen(data.besitze),
        tankungen=mischen(data.tankungen),
        kostenposten=mischen(data.kostenposten),
        restwerte=mischen(data.restwerte),
    )


def _rueckkauf():
    b1 = kauf(beginn="2030-01-01", kaufpreis_cent=2_000_000, ende="2030-12-31")
    b2 = besitz(beginn="2031-06-01", km_beginn=30_000)
    tk = [
        *tankungen_v(),
        tankung("2031-06-15", 30_400, 30_000, 5100),
        tankung("2031-07-15", 30_900, 35_000, 6000, voll=False),
        tankung("2031-07-25", 31_300, 25_000, 4300),
    ]
    kp = [
        *fall_k().kostenposten,
        posten("2031-02-01", "versicherung", -4_000),
        posten(
            "2031-07-01", "versicherung", 50_000, von="2031-07-01", bis="2032-06-30"
        ),
    ]
    rw = [
        restwert("2030-07-01", 1_800_000),
        restwert(
            "2030-07-01", 1_750_000, erstellt_am=datetime(2030, 7, 3, 8, 0, tzinfo=UTC)
        ),
    ]
    return daten([b1, b2], tk, kp, rw)


@pytest.mark.parametrize("seed", [1, 2, 3, 4, 5])
@pytest.mark.parametrize(
    ("fall", "heute"),
    [
        (fall_k, "2030-03-31"),
        (fall_jahre, "2032-03-01"),
        (fall_verlauf, "2030-04-10"),
        (_rueckkauf, "2031-08-01"),
        (_rueckkauf, "2031-03-01"),
    ],
)
def test_reihenfolge_der_eingabe_ohne_einfluss(fall, heute, seed):
    original = fall()
    gemischt = _gemischt(original, seed)
    tag = d(heute)
    assert kz.kennzahlen(gemischt, tag) == kz.kennzahlen(original, tag)
    assert kz.tankungsliste(gemischt, tag) == kz.tankungsliste(original, tag)
    assert kz.verlauf(gemischt, tag) == kz.verlauf(original, tag)
    assert kz.kalenderjahre(gemischt, tag) == kz.kalenderjahre(original, tag)


def test_gleiche_eingabe_gleiches_ergebnis():
    eingabe = _rueckkauf()
    tag = d("2031-08-01")
    assert kz.kennzahlen(eingabe, tag) == kz.kennzahlen(eingabe, tag)
    assert kz.verlauf(eingabe, tag) == kz.verlauf(eingabe, tag)
    assert kz.kalenderjahre(eingabe, tag) == kz.kalenderjahre(eingabe, tag)


# ------------------------------------------------------------------ Hinweise
def _alle_codes_ausloesen():
    """Je Hinweis-Code ein Fall, der ihn auslöst."""
    heute = d("2031-03-31")
    faelle = {
        "km_nicht_monoton": daten(
            [besitz()],
            [
                tankung("2030-02-01", 11_000, 1000, 100),
                tankung("2030-03-01", 10_900, 1000, 100),
            ],
        ),
        "restwert_fehlt": daten([kauf()]),
        "restwert_veraltet": daten(
            [kauf()], restwerte=[restwert("2030-02-01", 2_900_000)]
        ),
        "restwert_ignoriert": daten(
            [kauf()], restwerte=[restwert("2029-02-01", 2_900_000)]
        ),
        "restwert_doppelt": daten(
            [kauf()],
            restwerte=[
                restwert("2031-02-01", 2_000_000),
                restwert("2031-02-01", 2_100_000),
            ],
        ),
        "verkaufspreis_fehlt": daten([kauf(ende="2031-01-31")]),
        "einnahme_positiv": daten(
            [besitz()], kostenposten=[posten("2030-05-01", "einnahme", 1)]
        ),
        "fremdwaehrung_abweichung": daten(
            [besitz()],
            [
                tankung(
                    "2030-02-01",
                    11_000,
                    1000,
                    500,
                    waehrung="CHF",
                    original_betrag_cent=100,
                    kurs_eur="1",
                )
            ],
        ),
        "segment_km_ungueltig": daten(
            [besitz()],
            [
                tankung("2030-02-01", 11_000, 1000, 100),
                tankung("2030-02-02", 11_000, 1000, 100),
            ],
        ),
        "tankung_vor_referenz": daten(
            [besitz()],
            [
                tankung("2030-02-01", 11_000, 1000, 100, voll=False),
                tankung("2030-02-05", 11_200, 1000, 100),
            ],
        ),
        "anzeige_bezug_reset": daten(
            [besitz()], tankungen_v(), fz=fahrzeug(anzeige_bezug="reset")
        ),
        "nachzahlung_nicht_berechnet": daten([besitz(km_modell="staffel")]),
        "stromverbrauch_nicht_berechnet": daten(
            [besitz()], fz=fahrzeug(antrieb="elektro", kraftstoffart="strom")
        ),
        "tankvolumen_fehlt": daten(
            [besitz()],
            [tankung("2030-02-01", 11_000, 1000, 100, voll=False, fuellstand=60)],
            fz=fahrzeug(tankvolumen_ml=None),
        ),
    }
    return heute, faelle


def test_jeder_hinweis_code_ausgeloest():
    heute, faelle = _alle_codes_ausloesen()
    assert set(faelle) == set(typen.HINWEIS_CODES)
    for code, fall in faelle.items():
        assert code in codes(kz.kennzahlen(fall, heute).hinweise), code


def test_jeder_hinweis_code_nicht_ausgeloest():
    """Ein sauberer Fall mit Kauf, aktuellem Restwert und gültigen Tankungen."""
    k = kz.kennzahlen(fall_verlauf(), d("2030-04-10"))
    assert k.hinweise == []
    k = kz.kennzahlen(fall_k(), d("2030-03-31"))
    assert k.hinweise == []


def test_hinweise_sind_liste():
    k = kz.kennzahlen(fall_k(), d("2030-03-31"))
    assert isinstance(k.hinweise, list)


# -------------------------------------------------------------------- Lasttest
def _grosses_fahrzeug():
    """10 Jahre, 600 Tankungen, 400 Kostenposten, 10 Restwerte (erfunden, deterministisch)."""
    zufall = random.Random(4711)
    beginn = date(2030, 1, 1)
    b = kauf(beginn=beginn.isoformat(), kaufpreis_cent=4_500_000, km_beginn=5_000)
    tk = []
    km = 5_000
    for i in range(600):
        tag = beginn + timedelta(days=1 + i * 6)
        km += zufall.randint(350, 650)
        voll = i % 5 != 2
        merker = ("km_geschaetzt",) if i % 97 == 0 else ()
        zehntel = zufall.randint(50, 90)
        tk.append(
            tankung(
                tag.isoformat(),
                km,
                zufall.randint(20_000, 60_000),
                zufall.randint(3_000, 11_000),
                voll=voll,
                anzeige=f"{zehntel // 10}.{zehntel % 10}" if voll else None,
                merker=merker,
            )
        )
    kategorien = [
        "behoerde",
        "versicherung",
        "pflege",
        "wartung",
        "sonstiges",
        "einnahme",
    ]
    kp = []
    for i in range(400):
        tag = beginn + timedelta(days=3 + i * 9)
        kategorie = kategorien[i % len(kategorien)]
        betrag = zufall.randint(500, 90_000)
        if kategorie == "einnahme":
            betrag = -betrag
        if i % 3 == 0:
            ende = (tag + timedelta(days=364)).isoformat()
            kp.append(
                posten(
                    tag.isoformat(), kategorie, betrag, von=tag.isoformat(), bis=ende
                )
            )
        else:
            kp.append(posten(tag.isoformat(), kategorie, betrag))
    rw = [
        restwert(
            (beginn + timedelta(days=365 * (j + 1))).isoformat(),
            4_000_000 - 300_000 * j,
        )
        for j in range(10)
    ]
    return daten([b], tk, kp, rw, fz=fahrzeug(mindest_km_verlauf=2000))


def test_lasttest_verlauf_und_kalenderjahre_unter_fuenf_sekunden():
    data = _grosses_fahrzeug()
    heute = date(2039, 12, 31)
    start = time.perf_counter()
    punkte = kz.verlauf(data, heute)
    jahre = kz.kalenderjahre(data, heute)
    dauer = time.perf_counter() - start
    assert len(data.tankungen) == 600
    assert len(data.kostenposten) == 400
    assert len(punkte) >= 110
    assert len(jahre) == 10
    assert dauer < 5, f"{dauer:.2f} s"


def test_lasttest_ergebnisse_wie_einzelaufrufe():
    """Optimierte Berechnung über Präfixsummen muss den Einzelaufrufen entsprechen."""
    data = _grosses_fahrzeug()
    heute = date(2039, 12, 31)
    punkte = kz.verlauf(data, heute)
    for p in punkte[::17] + punkte[-1:]:
        einzeln = kz.kennzahlen(data, heute, p.datum)
        assert (p.gefahren, p.gesamt_cent, p.gesamt_ohne_wertverlust_cent) == (
            einzeln.km.gefahren,
            einzeln.kosten.gesamt_cent,
            einzeln.kosten.gesamt_ohne_wertverlust_cent,
        )
        assert p.je_km == einzeln.kosten.je_km["gesamt"]
        assert (
            p.je_km_ohne_wertverlust == einzeln.kosten.je_km["gesamt_ohne_wertverlust"]
        )
    jahre = kz.kalenderjahre(data, heute)
    gesamt = kz.kennzahlen(data, heute)
    assert sum(j.gesamt_cent for j in jahre) == gesamt.kosten.gesamt_cent
    assert sum(j.km for j in jahre) == gesamt.km.gefahren
    assert (
        sum(j.wertverlust_cent for j in jahre)
        == gesamt.kosten.wertverlust.wertverlust_cent
    )
