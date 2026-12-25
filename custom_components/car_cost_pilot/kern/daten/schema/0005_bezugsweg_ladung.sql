-- Bezugsweg um Händler- und Privatkauf erweitert (AP7c-K2). Eine Prüfregel lässt sich nur mit einer neuen
-- Tabelle ändern; Spalten, Werte und Reihenfolge bleiben, `freier_markt` bleibt gültig.
CREATE TABLE besitz_neu (
    id                          TEXT PRIMARY KEY,
    fahrzeug_id                 TEXT NOT NULL REFERENCES fahrzeug(id) ON DELETE CASCADE,
    art                         TEXT NOT NULL CHECK (art IN ('kauf','leasing_miete','dienstwagen')),
    bezugsweg                   TEXT NOT NULL CHECK (bezugsweg IN ('firmenangehoerige','freier_markt','haendlerkauf','privatkauf')),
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
    CHECK ((vereinbarte_laufleistung_km IS NULL) = (laufleistung_bezug IS NULL)),
    CHECK (art = 'kauf' OR bezugsweg NOT IN ('haendlerkauf','privatkauf'))
) STRICT;
INSERT INTO besitz_neu SELECT * FROM besitz;
DROP TABLE besitz;
ALTER TABLE besitz_neu RENAME TO besitz;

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

-- Ladevorgang mit denselben Angaben wie eine Tankung.
ALTER TABLE ladung ADD COLUMN original_betrag_cent INTEGER CHECK (original_betrag_cent IS NULL OR original_betrag_cent >= 0);
ALTER TABLE ladung ADD COLUMN kurs_eur TEXT;
ALTER TABLE ladung ADD COLUMN land TEXT;
ALTER TABLE ladung ADD COLUMN anzeige_verbrauch TEXT;
