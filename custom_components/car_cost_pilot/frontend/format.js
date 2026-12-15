// Anzeigeformate: Beträge, Zahlen, Daten und der Zustand eines Besitzes.

export function betrag(cent, sprache) {
  return new Intl.NumberFormat(sprache, { style: "currency", currency: "EUR" }).format(cent / 100);
}

export function zahl(wert, sprache) {
  return new Intl.NumberFormat(sprache).format(wert);
}

/** Reines Datum `JJJJ-MM-TT`; die Zeitzone verschiebt es nie. */
export function datum(iso, sprache) {
  const [jahr, monat, tag] = iso.split("-").map(Number);
  return new Intl.DateTimeFormat(sprache, { dateStyle: "medium", timeZone: "UTC" }).format(
    new Date(Date.UTC(jahr, monat - 1, tag)),
  );
}

/** Heutiges Datum `JJJJ-MM-TT` in der Zeitzone von Home Assistant. */
export function heute(zeitzone) {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: zeitzone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date());
}

/** Schlüssel des Zustands, gleiche Regel wie der Server. */
export function zustand(besitz, heuteIso) {
  if (besitz === null) return "zustand_kein_besitz";
  if (besitz.beginn > heuteIso) return "zustand_geplant";
  if (besitz.ende && !besitz.ende_geplant && besitz.ende <= heuteIso) return "zustand_beendet";
  return "zustand_aktiv";
}
