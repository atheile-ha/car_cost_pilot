"""AP6 Teil C: Sicherheitsregeln und Aufbau der Dateien unter `frontend/` (Pflichtprüfung 5)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

WURZEL = Path(__file__).resolve().parents[2]
FRONTEND = WURZEL / "custom_components" / "car_cost_pilot" / "frontend"
ERWARTET = {
    "panel.js",
    "api.js",
    "bruecke.js",
    "ansichten.js",
    "format.js",
    "texte.js",
    "stile.js",
    "ansichten/fahrzeuge.js",
    "ansichten/verwaltung.js",
    "ansichten/kein-zugriff.js",
}
DATEIEN = sorted(
    p for p in FRONTEND.rglob("*.js") if "vendor" not in p.relative_to(FRONTEND).parts
)

VERBOTEN_WOERTER = (
    "innerHTML",
    "outerHTML",
    "insertAdjacentHTML",
    "unsafeHTML",
    "unsafeSVG",
    "unsafeStatic",
    "unsafeCSS",
    "eval",
    "fetch",
    "XMLHttpRequest",
    "localStorage",
    "indexedDB",
    "console",
)
VERBOTEN_MUSTER = {
    **{wort: re.compile(rf"\b{wort}\b") for wort in VERBOTEN_WOERTER},
    "document.write": re.compile(r"\bdocument\s*\.\s*write\s*(ln)?\b"),
    "document.cookie": re.compile(r"\bdocument\s*\.\s*cookie\b"),
    "new Function": re.compile(r"\bnew\s+Function\b"),
}
NUR_IN = {
    # Einzige Ausnahme vom Verbot des Browserspeichers: höchstens einmal neu laden.
    "sessionStorage": ("bruecke.js", re.compile(r"\bsessionStorage\b")),
    "callWS": ("api.js", re.compile(r"\bcallWS\b")),
    "window": ("bruecke.js", re.compile(r"\bwindow\b")),
    "history": ("bruecke.js", re.compile(r"\bhistory\b")),
    "location-changed": ("bruecke.js", re.compile(r"location-changed")),
    "hass-toggle-menu": ("bruecke.js", re.compile(r"hass-toggle-menu")),
}


def zerlegen(quelle: str) -> tuple[str, list[str]]:
    """Code ohne Kommentare und die Inhalte aller Zeichenketten."""
    code: list[str] = []
    zeichenketten: list[str] = []
    i, n = 0, len(quelle)
    while i < n:
        zeichen = quelle[i]
        if quelle.startswith("//", i):
            i = quelle.find("\n", i)
            i = n if i < 0 else i
        elif quelle.startswith("/*", i):
            ende = quelle.find("*/", i + 2)
            i = n if ende < 0 else ende + 2
        elif zeichen in "'\"`":
            j = i + 1
            while j < n and quelle[j] != zeichen:
                j += 2 if quelle[j] == "\\" else 1
            zeichenketten.append(quelle[i + 1 : j])
            code.append(zeichen + zeichen)
            i = j + 1
        else:
            code.append(zeichen)
            i += 1
    return "".join(code), zeichenketten


def verstoesse(name: str, quelle: str) -> list[str]:
    """Verstöße gegen die Sicherheitsregeln einer Datei."""
    code, zeichenketten = zerlegen(quelle)
    alles = code + "\n" + "\n".join(zeichenketten)
    gefunden = [
        regel for regel, muster in VERBOTEN_MUSTER.items() if muster.search(alles)
    ]
    gefunden += [
        f"absolute Adresse: {text[:40]}"
        for text in zeichenketten
        if re.match(r"\s*(http:|https:|//)", text)
    ]
    # Das Wort „history“ darf in Anzeigetexten stehen („Value history“); verboten ist
    # der Zugriff, auch als Name in einer Zeichenkette (window["history"]).
    nur_namen = (
        code + "\n" + "\n".join(z for z in zeichenketten if re.fullmatch(r"\w+", z))
    )
    for regel, (erlaubt, muster) in NUR_IN.items():
        suchtext = nur_namen if regel == "history" else alles
        if name != erlaubt and muster.search(suchtext):
            gefunden.append(f"{regel} nur in {erlaubt}")
    return gefunden


# ---------------------------------------------------------------- Dateibestand
def test_alle_erwarteten_dateien_vorhanden():
    vorhanden = {p.relative_to(FRONTEND).as_posix() for p in DATEIEN}
    assert ERWARTET <= vorhanden


def test_erwartete_dateien_sind_nicht_leer():
    for name in ERWARTET:
        assert (FRONTEND / name).is_file(), name
        assert (FRONTEND / name).read_text(encoding="utf-8").strip(), name


@pytest.mark.parametrize(
    "pfad", DATEIEN, ids=lambda p: p.relative_to(FRONTEND).as_posix()
)
def test_datei_haelt_sicherheitsregeln_ein(pfad):
    assert verstoesse(pfad.name, pfad.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize(
    "pfad", DATEIEN, ids=lambda p: p.relative_to(FRONTEND).as_posix()
)
def test_importe_nur_relativ_und_lit_nur_aus_vendor(pfad):
    quelle = pfad.read_text(encoding="utf-8")
    code, zeichenketten = zerlegen(quelle)
    ziele = re.findall(
        r"""\bfrom\s*(['"])(.*?)\1|\bimport\s*\(?\s*(['"])(.*?)\3""", quelle
    )
    adressen = [a[1] or a[3] for a in ziele]
    for adresse in adressen:
        assert adresse.startswith(("./", "../")), adresse
        if "lit" in adresse.lower():
            assert adresse.endswith("vendor/lit/lit-all.min.js"), adresse
    assert import_verstoesse(pfad.relative_to(FRONTEND).as_posix(), quelle) == []


# import() ist allein im Sprachlader erlaubt: Kürzelprüfung davor, Pfad mit „./“.
SPRACHLADER = "sprachen/index.js"
SPRACHIMPORT = re.compile(
    r"\bimport\s*\(\s*(?:/\*.*?\*/\s*)?new\s+URL\(\s*`\./\$\{(\w+)\}\.js`"
    r"\s*,\s*import\.meta\.url\s*\)\.href\s*\)"
)


def _prueft_kuerzel(quelle: str, variable: str, davor: str) -> bool:
    pruefung = re.search(rf"if \(!(\w+)\.test\({variable}\)\) return", davor)
    muster = dict(re.findall(r"const (\w+) = /(.+)/;", quelle))
    if not pruefung or pruefung[1] not in muster:
        return False
    kuerzel = re.compile(muster[pruefung[1]])
    boese = ["", "../de", "a/b", "de.js", "//x", "de?x", "%2e%2e"]
    return all(map(kuerzel.search, ["de", "en-gb"])) and not any(
        map(kuerzel.search, boese)
    )


def import_verstoesse(name: str, quelle: str) -> list[str]:
    code, _ = zerlegen(quelle)
    anzahl = len(re.findall(r"\bimport\s*\(", code))
    if not anzahl:
        return []
    if name != SPRACHLADER:
        return ["import() nur im Sprachlader"]
    treffer = list(SPRACHIMPORT.finditer(quelle))
    if len(treffer) != anzahl:
        return ["import() ohne relativen Pfad „./“"]
    if not all(_prueft_kuerzel(quelle, t[1], quelle[: t.start()]) for t in treffer):
        return ["Kürzelprüfung fehlt"]
    return []


LADER = """const CODE = /^[a-z]{2}(-[a-z]{2})?$/;
if (!CODE.test(code)) return null;
await import(new URL(`./${code}.js`, import.meta.url).href);
"""


@pytest.mark.parametrize(
    ("name", "quelle", "erlaubt"),
    [
        (SPRACHLADER, LADER, True),
        ("sprachen/de.js", LADER, False),
        ("index.js", LADER, False),
        (SPRACHLADER, LADER.replace("if (!CODE.test(code)) return null;", ""), False),
        (SPRACHLADER, LADER.replace("/^", "/"), False),
        (SPRACHLADER, LADER.replace("`./", "`../"), False),
        (SPRACHLADER, LADER + "await import(adresse);", False),
    ],
)
def test_selbsttest_import_ausnahme(name, quelle, erlaubt):
    assert (import_verstoesse(name, quelle) == []) is erlaubt


def test_eigene_elemente_mit_praefix_und_schutz_vor_doppelter_anmeldung():
    anmeldungen = 0
    for pfad in DATEIEN:
        code, zeichenketten = zerlegen(pfad.read_text(encoding="utf-8"))
        quelle = pfad.read_text(encoding="utf-8")
        for treffer in re.finditer(
            r"customElements\.define\(\s*(['\"])([^'\"]+)\1", quelle
        ):
            anmeldungen += 1
            name = treffer.group(2)
            assert name.startswith("ccp-") or name == "car-cost-pilot-panel", name
        if "customElements.define" in code:
            assert "customElements.get" in code, pfad.name
    assert anmeldungen >= 4


def test_stile_nutzen_themavariablen_und_mindesthoehe():
    stile = (FRONTEND / "stile.js").read_text(encoding="utf-8")
    assert "var(--" in stile
    assert re.search(r"min-height:\s*44px", stile)
    alles = "\n".join(p.read_text(encoding="utf-8") for p in DATEIEN)
    assert "handle_safe_area" not in alles
    assert not re.search(r"<ha-|\bha-[a-z]+", alles)


SEITENFARBE = re.compile(
    r"background(?:-color)?\s*:[^;}]*--(?:ccp-grund|primary-background-color)"
)
HOST_HINTERGRUND = re.compile(
    r":host(?:\([^)]*\)+)?\s*\{[^}]*(?<![-\w])background(?:-color)?\s*:\s*"
    r"(?!transparent|none)"
)


@pytest.mark.parametrize(
    "pfad",
    [p for p in DATEIEN if p.name != "panel.js" and "vendor" not in p.parts],
    ids=lambda p: p.name,
)
def test_p5_nur_das_panel_setzt_den_seitenhintergrund(pfad):
    quelle = pfad.read_text(encoding="utf-8")
    assert not SEITENFARBE.search(quelle), pfad.name
    assert not HOST_HINTERGRUND.search(quelle), pfad.name


def test_p5_panel_setzt_den_seitenhintergrund():
    quelle = (FRONTEND / "panel.js").read_text(encoding="utf-8")
    assert SEITENFARBE.search(quelle)


def _helligkeit(rgb: tuple[float, ...]) -> float:
    teile = [
        k / 255 / 12.92 if k / 255 <= 0.04045 else ((k / 255 + 0.055) / 1.055) ** 2.4
        for k in rgb
    ]
    return 0.2126 * teile[0] + 0.7152 * teile[1] + 0.0722 * teile[2]


def _rgb(farbe: str) -> tuple[float, ...]:
    wert = farbe.strip().lstrip("#")
    if len(wert) == 3:
        wert = "".join(z * 2 for z in wert)
    return tuple(float(int(wert[i : i + 2], 16)) for i in (0, 2, 4))


@pytest.mark.parametrize("darstellung", ["hell", "dunkel"])
def test_p5_kontrast_der_gefahr_schaltflaeche(darstellung):
    stile = (FRONTEND / "stile.js").read_text(encoding="utf-8")
    regel = re.search(r"\.knopf\.haupt\.gefahr\s*\{([^}]*)\}", stile)
    assert regel
    eigenschaften = dict(
        (name.strip(), wert.strip())
        for name, _, wert in (
            teil.partition(":") for teil in regel.group(1).split(";") if ":" in teil
        )
    )
    # Fehlerfarbe der Darstellung, sonst die Vorgabe.
    basis = re.findall(
        r"--ccp-fehler:\s*var\(--error-color,\s*(#[0-9a-fA-F]+)\)", stile
    )
    assert basis
    eigen = re.search(
        rf':host\(\[eigen="{darstellung}"\]\)\s*\{{[^}}]*--ccp-fehler:\s*(#\w+)', stile
    )
    fehler = _rgb(eigen.group(1) if eigen else basis[0])

    def aufgeloest(wert: str) -> str:
        """Ersetzt eine eigene Variable durch ihre Vereinbarung (je Darstellung)."""
        name = re.fullmatch(r"var\((--ccp-[\w-]+)\)", wert)
        if not name or name.group(1) == "--ccp-fehler":
            return wert
        vereinbarung = rf"{name.group(1)}:\s*([^;}}]+)"
        eigener = re.search(
            rf':host\(\[eigen="{darstellung}"\]\)\s*\{{[^}}]*{vereinbarung}', stile
        )
        treffer = eigener or re.search(vereinbarung, stile)
        assert treffer, name.group(1)
        return aufgeloest(treffer.group(1).strip())

    flaeche = aufgeloest(eigenschaften["background"])
    mischung = re.fullmatch(
        r"color-mix\(in srgb,\s*var\(--ccp-fehler\)\s+(\d+)%,\s*(#\w+)\)", flaeche
    )
    if mischung:
        anteil = int(mischung.group(1)) / 100
        flaeche_rgb = tuple(
            a * anteil + b * (1 - anteil)
            for a, b in zip(fehler, _rgb(mischung.group(2)), strict=True)
        )
    else:
        assert flaeche == "var(--ccp-fehler)", flaeche
        flaeche_rgb = fehler
    hell, dunkel = sorted(
        (
            _helligkeit(_rgb(aufgeloest(eigenschaften["color"]))),
            _helligkeit(flaeche_rgb),
        ),
        reverse=True,
    )
    assert (hell + 0.05) / (dunkel + 0.05) >= 4.5


# ---------------------------------------------------------------- Selbsttest
VERSTOESSE = {
    "innerHTML": "el.innerHTML = x;",
    "outerHTML": "el.outerHTML = x;",
    "insertAdjacentHTML": "el.insertAdjacentHTML('beforeend', x);",
    "document.write": "document.write(x);",
    "unsafeHTML": "html`${unsafeHTML(x)}`;",
    "unsafeSVG": "unsafeSVG(x);",
    "unsafeStatic": "unsafeStatic(x);",
    "unsafeCSS": "unsafeCSS(x);",
    "eval": "eval(x);",
    "new Function": "const f = new Function('return 1');",
    "fetch": "fetch('/x');",
    "XMLHttpRequest": "new XMLHttpRequest();",
    "localStorage": "localStorage.setItem('a', 'b');",
    "indexedDB": "indexedDB.open('a');",
    "document.cookie": "const c = document.cookie;",
    "console": "console.log(x);",
}


@pytest.mark.parametrize("regel", VERSTOESSE)
def test_selbsttest_erkennt_verbotene_aufrufe(regel):
    assert regel in verstoesse("panel.js", VERSTOESSE[regel])


@pytest.mark.parametrize(
    "text",
    ["'http://example.org/a'", '"https://example.org"', "`//cdn.example.org/x.js`"],
)
def test_selbsttest_erkennt_absolute_adressen(text):
    gefunden = verstoesse("panel.js", f"const a = {text};")
    assert any(g.startswith("absolute Adresse") for g in gefunden)


@pytest.mark.parametrize(
    ("name", "quelle"),
    [
        ("panel.js", "hass.callWS({});"),
        ("panel.js", "sessionStorage.getItem('a');"),
        ("ansichten.js", "const w = window.innerWidth;"),
        ("panel.js", "history.pushState(null, '', '/x');"),
        ("panel.js", "window.dispatchEvent(new Event('location-changed'));"),
        ("panel.js", "this.dispatchEvent(new CustomEvent('hass-toggle-menu'));"),
    ],
)
def test_selbsttest_erkennt_falschen_ort(name, quelle):
    assert verstoesse(name, quelle) != []


@pytest.mark.parametrize(
    ("name", "quelle"),
    [
        ("api.js", "hass.callWS({});"),
        ("bruecke.js", "window.sessionStorage.setItem('a', 'b');"),
        ("bruecke.js", "window.history.pushState(null, '', '/x');"),
        ("bruecke.js", "window.dispatchEvent(new CustomEvent('location-changed'));"),
        (
            "panel.js",
            "// innerHTML, fetch und console sind hier verboten\nconst a = 1;",
        ),
        ("panel.js", "/* eval(x); http://example.org */ const a = 1;"),
        ("panel.js", "const a = 'a / b'; const b = a / 2; // fetch"),
        ("panel.js", "const a = 'https'; const b = `x ${1} //y`;"),
    ],
)
def test_selbsttest_laesst_erlaubtes_zu(name, quelle):
    assert verstoesse(name, quelle) == []
