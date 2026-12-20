-- Füllstand nach einer Teilbetankung (AP7b): reine Angabe, geht in keine Berechnung ein.
ALTER TABLE tankung ADD COLUMN fuellstand_prozent INTEGER
    CHECK (fuellstand_prozent IS NULL OR (voll = 0 AND fuellstand_prozent BETWEEN 1 AND 100));

-- Kraftstoffsorten nach Kraftstoffart getrennt: die alte Liste kommt in jede Gruppe.
UPDATE einstellung
   SET wert = json_object('benzin', json(wert), 'diesel', json(wert), 'lpg', json(wert), 'cng', json(wert))
 WHERE schluessel = 'auswahl_kraftstoffsorten' AND json_type(wert) = 'array';
