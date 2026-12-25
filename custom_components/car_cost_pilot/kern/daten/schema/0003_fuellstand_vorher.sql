-- Füllstand vor einer Teilbetankung (AP7c): Messpunkt für den Verbrauch des Zwischenstücks (R5a).
ALTER TABLE tankung ADD COLUMN fuellstand_vorher_prozent INTEGER
    CHECK (fuellstand_vorher_prozent IS NULL OR (voll = 0 AND fuellstand_vorher_prozent BETWEEN 0 AND 99));

-- Eigene Einstellungen je Benutzer (A3): Darstellung heller/dunkler Modus.
CREATE TABLE benutzer_einstellung (
    benutzer_id  TEXT NOT NULL,
    schluessel   TEXT NOT NULL,
    wert         TEXT NOT NULL CHECK (json_valid(wert)),
    geaendert_am TEXT NOT NULL,
    PRIMARY KEY (benutzer_id, schluessel)
) STRICT;
