-- Car Cost Pilot – SQLite-Schema Version 1 (12 Tabellen)
-- Konventionen:
--   * Geld in Cent (INTEGER). Mengen in ml bzw. Wh (INTEGER) = exakt 3 Nachkommastellen in L bzw. kWh.
--   * Stückpreise/Kurse/Zinssätze als Dezimal-Text. Datum 'YYYY-MM-DD', Zeitpunkt ISO 8601 mit Zeitzone, IDs UUID4.
--   * Kleine Listen ohne eigene Auswertungslogik (Tags, Merker, Positionen, Staffelstufen, Betragshistorie)
--     als JSON-Spalten; Inhalt prüft der Code.
--   * Metaspalten: erstellt_am/-von, geaendert_am/-von, quelle, geloescht_am (Papierkorb).
--   * Berechnete Werte werden nie gespeichert.
-- Verbindung: PRAGMA foreign_keys = ON; PRAGMA journal_mode = WAL. Schemaversion: PRAGMA user_version.

PRAGMA foreign_keys = ON;

-- ------------------------------------------------------------------ Stammdaten
CREATE TABLE fahrzeug (
    id                          TEXT PRIMARY KEY,
    typ                         TEXT NOT NULL DEFAULT 'real' CHECK (typ IN ('real','szenario')),
    name                        TEXT NOT NULL,
    hersteller                  TEXT NOT NULL,
    modell                      TEXT NOT NULL,
    -- verbrenner (inkl. Mild-Hybrid), hev (Vollhybrid ohne Stecker), phev (Plug-in-Hybrid), elektro
    antrieb                     TEXT NOT NULL CHECK (antrieb IN ('verbrenner','hev','phev','elektro')),
    -- Kraftstoffart: bei Elektro 'strom'; bei PHEV der Kraftstoff des Verbrennungsmotors (Strom ergibt sich aus dem Antrieb)
    kraftstoffart               TEXT NOT NULL CHECK (kraftstoffart IN ('benzin','diesel','lpg','cng','strom')),
    kennzeichen                 TEXT,
    fin                         TEXT,
    baujahr                     INTEGER,
    tankvolumen_ml              INTEGER CHECK (tankvolumen_ml > 0),
    kraftstoffsorte_standard    TEXT,                               -- z. B. Super E10, Super Plus (Vorbelegung Tankung)
    akku_netto_wh               INTEGER CHECK (akku_netto_wh > 0),
    -- Energie-Datenquelle je Energieart: {"typ": "manuell"} oder {"typ": "integration", "domain": "...", "fahrzeug_id": "..."}
    quelle_kraftstoff           TEXT CHECK (quelle_kraftstoff IS NULL OR json_valid(quelle_kraftstoff)),
    quelle_strom                TEXT CHECK (quelle_strom IS NULL OR json_valid(quelle_strom)),
    pflichtfelder               TEXT NOT NULL DEFAULT '{}' CHECK (json_valid(pflichtfelder)),
    anzeige_bezug               TEXT NOT NULL DEFAULT 'tankung' CHECK (anzeige_bezug IN ('tankung','reset')),
    min_strecke_extremwerte_km  INTEGER NOT NULL DEFAULT 100,
    mindest_km_verlauf          INTEGER NOT NULL DEFAULT 2000,
    notiz                       TEXT,
    erstellt_am TEXT NOT NULL, erstellt_von TEXT, geaendert_am TEXT, geaendert_von TEXT,
    quelle TEXT NOT NULL DEFAULT 'manuell', geloescht_am TEXT,
    CHECK (antrieb NOT IN ('elektro','phev') OR akku_netto_wh IS NOT NULL OR typ = 'szenario'),
    CHECK ((antrieb = 'elektro') = (kraftstoffart = 'strom'))
) STRICT;

CREATE TABLE staffel (
    id          TEXT PRIMARY KEY,
    name        TEXT NOT NULL,
    gueltig_ab  TEXT NOT NULL CHECK (date(gueltig_ab) IS gueltig_ab),
    basis_tage  INTEGER NOT NULL DEFAULT 365,
    -- [{"ab_km": 10000, "aufschlag_cent": 1000}, {"ab_km": 20000, "aufschlag_cent": 3000,
    --   "schritt_ueber_km": 19999, "schritt_cent": 500, "schritt_km": 1000}, ...]
    stufen      TEXT NOT NULL CHECK (json_valid(stufen) AND json_type(stufen) = 'array'),
    erstellt_am TEXT NOT NULL, erstellt_von TEXT, geaendert_am TEXT, geaendert_von TEXT,
    quelle TEXT NOT NULL DEFAULT 'manuell', geloescht_am TEXT
) STRICT;

CREATE TABLE besitz (
    id                          TEXT PRIMARY KEY,
    fahrzeug_id                 TEXT NOT NULL REFERENCES fahrzeug(id) ON DELETE CASCADE,
    art                         TEXT NOT NULL CHECK (art IN ('kauf','leasing_miete','dienstwagen')),
    bezugsweg                   TEXT NOT NULL CHECK (bezugsweg IN ('firmenangehoerige','freier_markt')),
    finanzierung                TEXT NOT NULL DEFAULT 'netto' CHECK (finanzierung IN ('netto','gehaltsumwandlung','sonstige')),
    beginn                      TEXT NOT NULL CHECK (date(beginn) IS beginn),
    anmeldedatum                TEXT CHECK (anmeldedatum IS NULL OR date(anmeldedatum) IS anmeldedatum),
    km_beginn                   INTEGER NOT NULL CHECK (km_beginn >= 0),
    ende                        TEXT CHECK (ende IS NULL OR date(ende) IS ende),
    ende_geplant                INTEGER NOT NULL DEFAULT 0 CHECK (ende_geplant IN (0, 1)),
    kaufpreis_cent              INTEGER,
    verkaufspreis_cent          INTEGER,
    rate_cent                   INTEGER,
    sonderzahlung_cent          INTEGER,
    versicherung_inklusive      INTEGER CHECK (versicherung_inklusive IN (0, 1)),
    vereinbarte_laufleistung_km INTEGER,
    -- Bezug der vereinbarten Laufleistung: je Vertragsjahr oder für die gesamte Laufzeit
    laufleistung_bezug          TEXT CHECK (laufleistung_bezug IN ('jahr','laufzeit')),
    km_modell                   TEXT CHECK (km_modell IN ('staffel','satz')),
    staffel_id                  TEXT REFERENCES staffel(id),
    satz_mehr_eur_km            TEXT,
    satz_minder_eur_km          TEXT,
    bruttolistenpreis_cent      INTEGER,
    zinssatz                    TEXT,
    erstellt_am TEXT NOT NULL, erstellt_von TEXT, geaendert_am TEXT, geaendert_von TEXT,
    quelle TEXT NOT NULL DEFAULT 'manuell', geloescht_am TEXT,
    CHECK (ende IS NULL OR ende >= beginn),
    CHECK (art <> 'kauf' OR kaufpreis_cent IS NOT NULL),
    CHECK (art <> 'leasing_miete' OR rate_cent IS NOT NULL),
    CHECK (km_modell <> 'staffel' OR staffel_id IS NOT NULL),
    CHECK ((vereinbarte_laufleistung_km IS NULL) = (laufleistung_bezug IS NULL))
) STRICT;

-- Besitzverhältnisse eines Fahrzeugs dürfen sich zeitlich nicht überlappen.
CREATE TRIGGER besitz_keine_ueberlappung BEFORE INSERT ON besitz
WHEN NEW.geloescht_am IS NULL AND EXISTS (
    SELECT 1 FROM besitz b WHERE b.fahrzeug_id = NEW.fahrzeug_id AND b.geloescht_am IS NULL
      AND NEW.beginn <= COALESCE(b.ende, '9999-12-31') AND b.beginn <= COALESCE(NEW.ende, '9999-12-31'))
BEGIN SELECT RAISE(ABORT, 'Besitzverhältnisse überlappen'); END;

CREATE TRIGGER besitz_keine_ueberlappung_upd BEFORE UPDATE ON besitz
WHEN NEW.geloescht_am IS NULL AND EXISTS (
    SELECT 1 FROM besitz b WHERE b.fahrzeug_id = NEW.fahrzeug_id AND b.id <> NEW.id AND b.geloescht_am IS NULL
      AND NEW.beginn <= COALESCE(b.ende, '9999-12-31') AND b.beginn <= COALESCE(NEW.ende, '9999-12-31'))
BEGIN SELECT RAISE(ABORT, 'Besitzverhältnisse überlappen'); END;

CREATE TABLE regel (
    id                  TEXT PRIMARY KEY,
    fahrzeug_id         TEXT NOT NULL REFERENCES fahrzeug(id) ON DELETE CASCADE,
    kategorie           TEXT NOT NULL CHECK (kategorie IN ('behoerde','versicherung','leasing_miete','pflege','wartung','sonstiges','dienstwagen','einnahme','einnahme_energie')),
    unterart            TEXT,
    bezeichnung         TEXT NOT NULL,
    -- Betragshistorie: [{"ab": "2030-01-01", "betrag_cent": 50000}, ...]
    betraege            TEXT NOT NULL CHECK (json_valid(betraege) AND json_type(betraege) = 'array'),
    intervall_monate    INTEGER NOT NULL CHECK (intervall_monate > 0),
    faelligkeitstag     INTEGER NOT NULL CHECK (faelligkeitstag BETWEEN 1 AND 31),
    start               TEXT NOT NULL CHECK (date(start) IS start),
    ende                TEXT CHECK (ende IS NULL OR date(ende) IS ende),
    modus               TEXT NOT NULL CHECK (modus IN ('automatisch','bestaetigung')),
    leistungszeitraum   INTEGER NOT NULL DEFAULT 1 CHECK (leistungszeitraum IN (0, 1)),
    -- Datum des spätesten gebuchten Termins; frühere Termine werden nicht erneut angelegt
    erzeugt_bis         TEXT CHECK (erzeugt_bis IS NULL OR date(erzeugt_bis) IS erzeugt_bis),
    erstellt_am TEXT NOT NULL, erstellt_von TEXT, geaendert_am TEXT, geaendert_von TEXT,
    quelle TEXT NOT NULL DEFAULT 'manuell', geloescht_am TEXT
) STRICT;

-- ------------------------------------------------------------------ Bewegungsdaten
CREATE TABLE tankung (
    id                  TEXT PRIMARY KEY,
    fahrzeug_id         TEXT NOT NULL REFERENCES fahrzeug(id) ON DELETE CASCADE,
    zeitpunkt           TEXT NOT NULL,
    km                  INTEGER NOT NULL CHECK (km >= 0),
    menge_ml            INTEGER NOT NULL CHECK (menge_ml > 0),          -- 45,123 L = 45123
    betrag_cent         INTEGER NOT NULL CHECK (betrag_cent >= 0),      -- in EUR
    original_betrag_cent INTEGER,
    waehrung            TEXT NOT NULL DEFAULT 'EUR',
    kurs_eur            TEXT,
    voll                INTEGER NOT NULL DEFAULT 1 CHECK (voll IN (0, 1)),
    kraftstoffsorte     TEXT,
    land               TEXT NOT NULL DEFAULT 'DE',
    anzeige_verbrauch   TEXT,
    tags                TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(tags) AND json_type(tags) = 'array'),
    merker              TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(merker) AND json_type(merker) = 'array'),
    kommentar           TEXT,
    erstellt_am TEXT NOT NULL, erstellt_von TEXT, geaendert_am TEXT, geaendert_von TEXT,
    quelle TEXT NOT NULL DEFAULT 'manuell', geloescht_am TEXT,
    CHECK (waehrung = 'EUR' OR (original_betrag_cent IS NOT NULL AND kurs_eur IS NOT NULL))
) STRICT;
CREATE INDEX tankung_fz ON tankung(fahrzeug_id, zeitpunkt, km);

CREATE TABLE ladung (
    id                  TEXT PRIMARY KEY,
    fahrzeug_id         TEXT NOT NULL REFERENCES fahrzeug(id) ON DELETE CASCADE,
    herkunft            TEXT NOT NULL CHECK (herkunft IN ('manuell','integration')),
    quelle_domain       TEXT,
    session_id          TEXT,
    revision            INTEGER,
    start               TEXT NOT NULL,
    ende                TEXT,
    km                  INTEGER NOT NULL CHECK (km >= 0),
    wh_gemessen         INTEGER NOT NULL CHECK (wh_gemessen >= 0),      -- 30,125 kWh = 30125
    wh_abgerechnet      INTEGER,
    -- Energie laut SOC-Hub: Quellwert der Lade-Integration; bei manuellen Ladungen leer (Berechnung zur Laufzeit)
    wh_soc              INTEGER CHECK (wh_soc >= 0),
    akku_netto_wh       INTEGER CHECK (akku_netto_wh > 0),              -- für diese Ladung gültige Kapazität
    energie_quelle      TEXT CHECK (energie_quelle IN ('gemessen','manuell','berechnet')),  -- Herkunft von wh_gemessen
    soc_vor             REAL CHECK (soc_vor BETWEEN 0 AND 100),
    soc_nach            REAL CHECK (soc_nach BETWEEN 0 AND 100),
    betrag_cent         INTEGER NOT NULL CHECK (betrag_cent >= 0),
    waehrung            TEXT NOT NULL DEFAULT 'EUR',
    kosten_status       TEXT NOT NULL DEFAULT 'final' CHECK (kosten_status IN ('final','pending','estimated')),
    ladeart             TEXT CHECK (ladeart IN ('ac','dc')),
    -- Ladeort wie in der Lade-Integration: home_wallbox → zuhause_wallbox, home_other → zuhause_sonstige,
    -- external → extern (mit Adresse)
    ort_typ             TEXT CHECK (ort_typ IN ('zuhause_wallbox','zuhause_sonstige','extern')),
    ort_name            TEXT,                                           -- Adresse bei extern
    leistung_w          INTEGER,
    -- Ergänzungen im Kostensystem, vom Sync nie überschrieben:
    tags                TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(tags) AND json_type(tags) = 'array'),
    merker              TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(merker) AND json_type(merker) = 'array'),
    kommentar           TEXT,
    erstellt_am TEXT NOT NULL, erstellt_von TEXT, geaendert_am TEXT, geaendert_von TEXT,
    quelle TEXT NOT NULL DEFAULT 'manuell', geloescht_am TEXT,
    UNIQUE (quelle_domain, session_id),
    CHECK (herkunft = 'manuell' OR (quelle_domain IS NOT NULL AND session_id IS NOT NULL AND revision IS NOT NULL))
) STRICT;
CREATE INDEX ladung_fz ON ladung(fahrzeug_id, start, km);

CREATE TABLE kostenposten (
    id                  TEXT PRIMARY KEY,
    fahrzeug_id         TEXT NOT NULL REFERENCES fahrzeug(id) ON DELETE CASCADE,
    datum               TEXT NOT NULL CHECK (date(datum) IS datum),
    kategorie           TEXT NOT NULL CHECK (kategorie IN ('behoerde','versicherung','leasing_miete','pflege','wartung','sonstiges','dienstwagen','einnahme','einnahme_energie')),
    unterart            TEXT,
    bezeichnung         TEXT NOT NULL,
    betrag_cent         INTEGER NOT NULL,                                -- negativ = Erstattung
    positionen          TEXT CHECK (positionen IS NULL OR (json_valid(positionen) AND json_type(positionen) = 'array')),
    km                  INTEGER,
    leistung_von        TEXT,
    leistung_bis        TEXT,
    durchgefuehrt_von   TEXT,
    material            TEXT,
    bemerkung           TEXT,
    tags                TEXT NOT NULL DEFAULT '[]' CHECK (json_valid(tags) AND json_type(tags) = 'array'),
    regel_id            TEXT REFERENCES regel(id),
    regel_faellig_am    TEXT,
    status              TEXT NOT NULL DEFAULT 'gebucht' CHECK (status IN ('gebucht','offen')),
    erstellt_am TEXT NOT NULL, erstellt_von TEXT, geaendert_am TEXT, geaendert_von TEXT,
    quelle TEXT NOT NULL DEFAULT 'manuell', geloescht_am TEXT,
    UNIQUE (regel_id, regel_faellig_am),
    CHECK ((leistung_von IS NULL) = (leistung_bis IS NULL) AND (leistung_bis IS NULL OR leistung_bis >= leistung_von))
) STRICT;
CREATE INDEX kostenposten_fz ON kostenposten(fahrzeug_id, datum);

CREATE TABLE restwert (
    id          TEXT PRIMARY KEY,
    fahrzeug_id TEXT NOT NULL REFERENCES fahrzeug(id) ON DELETE CASCADE,
    datum       TEXT NOT NULL CHECK (date(datum) IS datum),
    wert_cent   INTEGER NOT NULL CHECK (wert_cent >= 0),
    quelle_art  TEXT NOT NULL CHECK (quelle_art IN ('schaetzung','dat_schwacke','haendlerangebot','verkauf')),
    km          INTEGER,
    erstellt_am TEXT NOT NULL, erstellt_von TEXT, geaendert_am TEXT, geaendert_von TEXT,
    quelle TEXT NOT NULL DEFAULT 'manuell', geloescht_am TEXT
) STRICT;

-- Bordcomputer-Werte: Ablesungen "seit Reset" (Verbrauch in L oder kWh, bei PHEV auch elektrisch
-- gefahrene km) und Eco-Coach-Monatswerte (nur noch Historie, die App endet Ende 2026).
CREATE TABLE bordcomputer (
    id              TEXT PRIMARY KEY,
    fahrzeug_id     TEXT NOT NULL REFERENCES fahrzeug(id) ON DELETE CASCADE,
    art             TEXT NOT NULL CHECK (art IN ('ablesung','eco_coach')),
    datum           TEXT NOT NULL CHECK (date(datum) IS datum),   -- Eco Coach: Monatserster
    km              INTEGER,
    verbrauch       TEXT,
    einheit         TEXT CHECK (einheit IN ('l_100km','kwh_100km')),
    km_elektrisch   INTEGER CHECK (km_elektrisch >= 0),            -- PHEV: elektrisch gefahrene km seit Reset
    reset           INTEGER NOT NULL DEFAULT 0 CHECK (reset IN (0, 1)),
    drive_score     TEXT,
    erstellt_am TEXT NOT NULL, erstellt_von TEXT, geaendert_am TEXT, geaendert_von TEXT,
    quelle TEXT NOT NULL DEFAULT 'manuell', geloescht_am TEXT,
    CHECK (art = 'eco_coach' OR km IS NOT NULL),
    CHECK ((verbrauch IS NULL) = (einheit IS NULL)),
    CHECK (verbrauch IS NOT NULL OR km_elektrisch IS NOT NULL OR drive_score IS NOT NULL)
) STRICT;
CREATE INDEX bordcomputer_fz ON bordcomputer(fahrzeug_id, art, datum);

-- ------------------------------------------------------------------ Betrieb
-- Auswahllisten (Tags, Unterarten je Kategorie, Kraftstoffsorten), Sync-Stand je Quelle, Einstellungen
CREATE TABLE einstellung (
    schluessel  TEXT PRIMARY KEY,
    wert        TEXT NOT NULL CHECK (json_valid(wert)),
    geaendert_am TEXT, geaendert_von TEXT
) STRICT;

-- Rechte je HA-Benutzer (Administratoren haben immer alle Rechte und brauchen keinen Eintrag)
CREATE TABLE berechtigung (
    benutzer_id     TEXT PRIMARY KEY,                       -- HA-Benutzer-ID
    erfassen        INTEGER NOT NULL DEFAULT 0 CHECK (erfassen IN (0, 1)),
    finanzdetails   INTEGER NOT NULL DEFAULT 0 CHECK (finanzdetails IN (0, 1)),
    geaendert_am    TEXT NOT NULL,
    geaendert_von   TEXT NOT NULL
) STRICT;

-- Änderungsprotokoll: nur für Admins lesbar; Aufbewahrung einstellbar (Standard 24 Monate);
-- beim endgültigen Löschen eines Datensatzes werden vorher/nachher dieses Datensatzes geleert.
CREATE TABLE protokoll (
    id          INTEGER PRIMARY KEY,
    zeitpunkt   TEXT NOT NULL,
    benutzer    TEXT,
    aktion      TEXT NOT NULL CHECK (aktion IN ('anlegen','aendern','loeschen','wiederherstellen','import','sync','migration')),
    tabelle     TEXT NOT NULL,
    eintrag_id  TEXT,
    vorher      TEXT CHECK (vorher IS NULL OR json_valid(vorher)),
    nachher     TEXT CHECK (nachher IS NULL OR json_valid(nachher))
) STRICT;
CREATE INDEX protokoll_eintrag ON protokoll(tabelle, eintrag_id);

-- Stand ap07b-k1 (Schemaversion 2): Füllstand nach einer Teilbetankung (Migration 0002)
ALTER TABLE tankung ADD COLUMN fuellstand_prozent INTEGER
    CHECK (fuellstand_prozent IS NULL OR (voll = 0 AND fuellstand_prozent BETWEEN 1 AND 100));

-- Stand Schemaversion 3 (AP7c Teil A): Füllstand vorher, Einstellungen je Benutzer (Migration 0003)
ALTER TABLE tankung ADD COLUMN fuellstand_vorher_prozent INTEGER
    CHECK (fuellstand_vorher_prozent IS NULL OR (voll = 0 AND fuellstand_vorher_prozent BETWEEN 0 AND 99));

CREATE TABLE benutzer_einstellung (
    benutzer_id  TEXT NOT NULL,
    schluessel   TEXT NOT NULL,
    wert         TEXT NOT NULL CHECK (json_valid(wert)),
    geaendert_am TEXT NOT NULL,
    PRIMARY KEY (benutzer_id, schluessel)
) STRICT;

PRAGMA user_version = 3;

-- Stand Schemaversion 4 (AP7c-K1): Fahrzeugfoto (Migration 0004)
-- Fahrzeugfoto (AP7c): ein Foto je Fahrzeug, in zwei Größen; liegt in der Datenbank (Sicherung, Export, Papierkorb).
CREATE TABLE fahrzeugbild (
    fahrzeug_id   TEXT PRIMARY KEY REFERENCES fahrzeug(id) ON DELETE CASCADE,
    klein         BLOB NOT NULL CHECK (length(klein) BETWEEN 1 AND 61440),
    gross         BLOB NOT NULL CHECK (length(gross) BETWEEN 1 AND 409600),
    geaendert_am  TEXT NOT NULL,
    geaendert_von TEXT
) STRICT;

PRAGMA user_version = 4;
