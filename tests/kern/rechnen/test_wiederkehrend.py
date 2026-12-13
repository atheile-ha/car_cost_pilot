"""AP2 `wiederkehrend.py` (R10): Fälligkeiten, Betragshistorie, Leistungszeitraum, Status."""

from __future__ import annotations

import pytest

from custom_components.car_cost_pilot.kern.rechnen import typen, wiederkehrend

from .bausteine import d


def regel(
    start="2030-01-31",
    tag=31,
    intervall=1,
    betraege=(("2030-01-01", 5000),),
    ende=None,
    modus="automatisch",
    leistungszeitraum=False,
):
    return typen.Regel(
        id="rg-0001",
        betraege=tuple((d(ab), betrag) for ab, betrag in betraege),
        intervall_monate=intervall,
        faelligkeitstag=tag,
        start=d(start),
        ende=None if ende is None else d(ende),
        modus=modus,
        leistungszeitraum=leistungszeitraum,
    )


def termine(r, bis):
    return [f.datum for f in wiederkehrend.faelligkeiten(r, d(bis))]


def tage(*texte):
    return [d(t) for t in texte]


def test_beispiel_monatsende():
    """Start 31.01.2030, Tag 31, monatlich → 31.01., 28.02., 31.03.2030."""
    assert termine(regel(), "2030-03-31") == tage(
        "2030-01-31", "2030-02-28", "2030-03-31"
    )


def test_tag_kommt_nach_kurzem_monat_zurueck():
    assert termine(regel(), "2030-07-31") == tage(
        "2030-01-31",
        "2030-02-28",
        "2030-03-31",
        "2030-04-30",
        "2030-05-31",
        "2030-06-30",
        "2030-07-31",
    )


def test_quartal_mit_tag_31():
    r = regel(intervall=3)
    assert termine(r, "2030-12-31") == tage(
        "2030-01-31", "2030-04-30", "2030-07-31", "2030-10-31"
    )


@pytest.mark.parametrize(
    ("start", "tag", "erwartet"),
    [
        ("2030-01-15", 1, ["2030-02-01", "2030-03-01", "2030-04-01"]),
        ("2030-01-01", 1, ["2030-01-01", "2030-02-01", "2030-03-01", "2030-04-01"]),
        ("2030-02-10", 5, ["2030-03-05", "2030-04-05"]),
        # Februar ohne 30.: Monatsletzter
        ("2030-02-28", 30, ["2030-02-28", "2030-03-30", "2030-04-30"]),
        ("2030-02-27", 31, ["2030-02-28", "2030-03-31", "2030-04-30"]),
        ("2030-03-31", 30, ["2030-04-30"]),  # 30.03. liegt vor dem Start
        ("2030-03-31", 31, ["2030-03-31", "2030-04-30"]),
    ],
)
def test_erster_termin_ab_start(start, tag, erwartet):
    assert termine(regel(start=start, tag=tag), "2030-04-30") == tage(*erwartet)


@pytest.mark.parametrize(
    ("jahr", "februar"), [("2030", "2030-02-28"), ("2032", "2032-02-29")]
)
def test_tag_29_im_februar(jahr, februar):
    r = regel(start=f"{jahr}-01-29", tag=29)
    erwartet = tage(f"{jahr}-01-29", februar, f"{jahr}-03-29")
    assert termine(r, f"{jahr}-03-31") == erwartet


def test_jaehrlich():
    r = regel(start="2030-01-01", tag=1, intervall=12)
    assert termine(r, "2032-06-30") == tage("2030-01-01", "2031-01-01", "2032-01-01")


def test_jaehrlich_schalttag():
    r = regel(start="2032-02-29", tag=29, intervall=12)
    assert termine(r, "2034-12-31") == tage("2032-02-29", "2033-02-28", "2034-02-28")


def test_bis_einschliesslich():
    assert termine(regel(), "2030-02-28") == tage("2030-01-31", "2030-02-28")
    assert termine(regel(), "2030-02-27") == tage("2030-01-31")


def test_bis_vor_erstem_termin():
    assert wiederkehrend.faelligkeiten(regel(), d("2030-01-30")) == []


@pytest.mark.parametrize(
    ("ende", "erwartet"),
    [
        ("2030-02-28", ["2030-01-31", "2030-02-28"]),
        ("2030-02-27", ["2030-01-31"]),
        ("2030-01-30", []),
        ("2031-01-01", ["2030-01-31", "2030-02-28", "2030-03-31"]),
    ],
)
def test_ende_der_regel(ende, erwartet):
    assert termine(regel(ende=ende), "2030-03-31") == tage(*erwartet)


def test_betragshistorie():
    r = regel(betraege=(("2030-01-01", 5000), ("2030-03-01", 5500)))
    ergebnis = wiederkehrend.faelligkeiten(r, d("2030-04-30"))
    assert [f.betrag_cent for f in ergebnis] == [5000, 5000, 5500, 5500]


def test_betragsaenderung_am_termin_gilt_ab_termin():
    r = regel(betraege=(("2030-01-01", 5000), ("2030-02-28", 6100)))
    ergebnis = wiederkehrend.faelligkeiten(r, d("2030-03-31"))
    assert [f.betrag_cent for f in ergebnis] == [5000, 6100, 6100]


def test_betragsaenderung_einen_tag_nach_termin():
    r = regel(betraege=(("2030-01-01", 5000), ("2030-03-01", 6100)))
    ergebnis = wiederkehrend.faelligkeiten(r, d("2030-02-28"))
    assert [f.betrag_cent for f in ergebnis] == [5000, 5000]


def test_vor_erstem_eintrag_gilt_der_erste():
    r = regel(betraege=(("2030-03-15", 6000), ("2030-06-01", 6500)))
    ergebnis = wiederkehrend.faelligkeiten(r, d("2030-06-30"))
    assert [f.betrag_cent for f in ergebnis] == [6000, 6000, 6000, 6000, 6000, 6500]


def test_drei_betraege():
    r = regel(
        start="2030-01-01",
        tag=1,
        intervall=12,
        betraege=(("2030-01-01", 30000), ("2031-01-01", 32000), ("2032-06-01", 35000)),
    )
    ergebnis = wiederkehrend.faelligkeiten(r, d("2034-01-01"))
    assert [f.betrag_cent for f in ergebnis] == [30000, 32000, 32000, 35000, 35000]


def test_leistungszeitraum_bis_vortag_des_naechsten_termins():
    r = regel(leistungszeitraum=True)
    ergebnis = wiederkehrend.faelligkeiten(r, d("2030-03-31"))
    assert [(f.leistung_von, f.leistung_bis) for f in ergebnis] == [
        (d("2030-01-31"), d("2030-02-27")),
        (d("2030-02-28"), d("2030-03-30")),
        (d("2030-03-31"), d("2030-04-29")),
    ]


def test_leistungszeitraum_jaehrlich():
    r = regel(start="2030-01-01", tag=1, intervall=12, leistungszeitraum=True)
    (erste,) = wiederkehrend.faelligkeiten(r, d("2030-12-31"))
    assert erste.leistung_von == d("2030-01-01")
    assert erste.leistung_bis == d("2030-12-31")


def test_leistungszeitraum_letzter_termin_vor_regelende():
    r = regel(leistungszeitraum=True, ende="2030-02-28")
    letzte = wiederkehrend.faelligkeiten(r, d("2030-12-31"))[-1]
    assert letzte.datum == d("2030-02-28")
    assert (letzte.leistung_von, letzte.leistung_bis) == (
        d("2030-02-28"),
        d("2030-03-30"),
    )


def test_ohne_leistungszeitraum_leer():
    for f in wiederkehrend.faelligkeiten(regel(), d("2030-03-31")):
        assert f.leistung_von is None
        assert f.leistung_bis is None


@pytest.mark.parametrize(
    ("modus", "status"), [("automatisch", "gebucht"), ("bestaetigung", "offen")]
)
def test_status_aus_modus(modus, status):
    ergebnis = wiederkehrend.faelligkeiten(regel(modus=modus), d("2030-03-31"))
    assert [f.status for f in ergebnis] == [status] * 3


def test_faelligkeit_felder():
    r = regel(
        start="2030-01-01",
        tag=1,
        intervall=12,
        betraege=(("2030-01-01", 36500),),
        leistungszeitraum=True,
        modus="bestaetigung",
    )
    (f,) = wiederkehrend.faelligkeiten(r, d("2030-06-30"))
    assert f == typen.Faelligkeit(
        datum=d("2030-01-01"),
        betrag_cent=36500,
        leistung_von=d("2030-01-01"),
        leistung_bis=d("2030-12-31"),
        status="offen",
    )


#  AP4 Teil B (AP2 N2): Prüfung der Regel zu Beginn von `faelligkeiten`.
#  Ohne Prüfung liefe die Schleife bei einem Abstand ≤ 0 endlos; die Zeitgrenze
#  begrenzt das auf wenige Sekunden.
OHNE_ENDLOSSCHLEIFE = pytest.mark.timeout(5)


@OHNE_ENDLOSSCHLEIFE
@pytest.mark.parametrize(
    ("spalte", "aenderung"),
    [
        ("intervall_monate", {"intervall": 0}),
        ("intervall_monate", {"intervall": -1}),
        ("intervall_monate", {"intervall": True}),
        ("intervall_monate", {"intervall": False}),
        ("intervall_monate", {"intervall": 1.0}),
        ("intervall_monate", {"intervall": "1"}),
        ("intervall_monate", {"intervall": None}),
        ("faelligkeitstag", {"tag": 0}),
        ("faelligkeitstag", {"tag": 32}),
        ("faelligkeitstag", {"tag": -5}),
        ("faelligkeitstag", {"tag": True}),
        ("faelligkeitstag", {"tag": 15.0}),
        ("faelligkeitstag", {"tag": "15"}),
        ("betraege", {"betraege": ()}),
    ],
)
def test_ungueltige_regel_abgelehnt(spalte, aenderung):
    r = regel(**aenderung)
    with pytest.raises(typen.UngueltigeEingabe) as fehler:
        wiederkehrend.faelligkeiten(r, d("2030-12-31"))
    assert spalte in str(fehler.value)


@OHNE_ENDLOSSCHLEIFE
@pytest.mark.parametrize(
    ("parameter", "wert"),
    [("intervall", True), ("intervall", 1.0), ("intervall", -1), ("tag", 32)],
)
def test_ungueltige_regel_meldung_ohne_wert(parameter, wert):
    with pytest.raises(typen.UngueltigeEingabe) as fehler:
        wiederkehrend.faelligkeiten(regel(**{parameter: wert}), d("2030-12-31"))
    assert str(wert) not in str(fehler.value)


@OHNE_ENDLOSSCHLEIFE
def test_pruefung_zu_beginn_auch_ohne_termine():
    """Auch wenn `bis` vor dem Start liegt, wird die Regel geprüft."""
    with pytest.raises(typen.UngueltigeEingabe):
        wiederkehrend.faelligkeiten(regel(intervall=0), d("2029-01-01"))
    with pytest.raises(typen.UngueltigeEingabe):
        wiederkehrend.faelligkeiten(regel(betraege=()), d("2029-01-01"))


@pytest.mark.parametrize(("intervall", "tag"), [(1, 1), (1, 31), (12, 31), (1, 15)])
def test_grenzwerte_angenommen(intervall, tag):
    r = regel(start="2030-01-01", intervall=intervall, tag=tag)
    assert wiederkehrend.faelligkeiten(r, d("2030-03-31"))


@OHNE_ENDLOSSCHLEIFE
def test_ungueltige_eingabe_ist_rechenfehler():
    with pytest.raises(typen.RechenFehler):
        wiederkehrend.faelligkeiten(regel(tag=0), d("2030-12-31"))


def test_ergebnis_unveraendert_bei_wiederholtem_aufruf():
    r = regel(leistungszeitraum=True)
    assert wiederkehrend.faelligkeiten(r, d("2030-12-31")) == (
        wiederkehrend.faelligkeiten(r, d("2030-12-31"))
    )
