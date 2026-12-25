-- Fahrzeugfoto (AP7c): ein Foto je Fahrzeug, in zwei Größen; liegt in der Datenbank (Sicherung, Export, Papierkorb).
CREATE TABLE fahrzeugbild (
    fahrzeug_id   TEXT PRIMARY KEY REFERENCES fahrzeug(id) ON DELETE CASCADE,
    klein         BLOB NOT NULL CHECK (length(klein) BETWEEN 1 AND 61440),
    gross         BLOB NOT NULL CHECK (length(gross) BETWEEN 1 AND 409600),
    geaendert_am  TEXT NOT NULL,
    geaendert_von TEXT
) STRICT;
