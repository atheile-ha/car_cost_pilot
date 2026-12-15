// Texte der Oberfläche, Deutsch und Englisch mit gleichen Schlüsseln.

export const de = {
  titel: "Car Cost Pilot",
  menue: "Menü",
  navigation: "Ansichten",
  laedt: "Lädt …",
  erneut: "Erneut versuchen",
  kein_zugriff: "Kein Zugriff. Ein Administrator kann dich freischalten.",
  ansicht_fahrzeuge: "Fahrzeuge",
  ansicht_verwaltung: "Verwaltung",
  beendete_anzeigen: "Beendete anzeigen",
  keine_fahrzeuge: "Noch keine Fahrzeuge erfasst.",
  zustand: "Zustand",
  uebernahme: "Übernahme",
  kaufpreis: "Kaufpreis",
  kennzeichen: "Kennzeichen",
  baujahr: "Baujahr",
  zustand_kein_besitz: "kein Besitz erfasst",
  zustand_geplant: "geplant",
  zustand_beendet: "beendet",
  zustand_aktiv: "aktiv",
  version: "Version",
  papierkorb_tage: "Papierkorb (Tage)",
  protokoll_monate: "Protokoll-Aufbewahrung (Monate)",
  fehler_unauthorized: "Keine Berechtigung.",
  fehler_nicht_bereit: "Car Cost Pilot ist nicht geladen.",
  fehler_sicherung_laeuft: "Eine Sicherung läuft. Bitte in einigen Minuten erneut versuchen.",
  fehler_not_found: "Nicht gefunden.",
  fehler_intern: "Interner Fehler. Details im Protokoll von Home Assistant.",
  keine_verbindung: "Keine Verbindung zu Home Assistant.",
  antrieb: {
    verbrenner: "Verbrenner",
    hev: "Hybrid",
    phev: "Plug-in-Hybrid",
    elektro: "Elektro",
  },
  kraftstoff: {
    benzin: "Benzin",
    diesel: "Diesel",
    lpg: "Autogas (LPG)",
    cng: "Erdgas (CNG)",
    strom: "Strom",
  },
};

export const en = {
  titel: "Car Cost Pilot",
  menue: "Menu",
  navigation: "Views",
  laedt: "Loading …",
  erneut: "Retry",
  kein_zugriff: "No access. An administrator can grant you access.",
  ansicht_fahrzeuge: "Vehicles",
  ansicht_verwaltung: "Administration",
  beendete_anzeigen: "Show ended",
  keine_fahrzeuge: "No vehicles recorded yet.",
  zustand: "Status",
  uebernahme: "Acquired",
  kaufpreis: "Purchase price",
  kennzeichen: "License plate",
  baujahr: "Year of manufacture",
  zustand_kein_besitz: "no ownership recorded",
  zustand_geplant: "planned",
  zustand_beendet: "ended",
  zustand_aktiv: "active",
  version: "Version",
  papierkorb_tage: "Trash (days)",
  protokoll_monate: "Log retention (months)",
  fehler_unauthorized: "No permission.",
  fehler_nicht_bereit: "Car Cost Pilot is not loaded.",
  fehler_sicherung_laeuft: "A backup is running. Please try again in a few minutes.",
  fehler_not_found: "Not found.",
  fehler_intern: "Internal error. See the Home Assistant log for details.",
  keine_verbindung: "No connection to Home Assistant.",
  antrieb: {
    verbrenner: "Combustion",
    hev: "Hybrid",
    phev: "Plug-in hybrid",
    elektro: "Electric",
  },
  kraftstoff: {
    benzin: "Petrol",
    diesel: "Diesel",
    lpg: "Autogas (LPG)",
    cng: "Natural gas (CNG)",
    strom: "Electricity",
  },
};

/** Sprachcode für Texte und Formate: `de…` ergibt Deutsch, alles andere Englisch. */
export function sprachcode(language) {
  return String(language).startsWith("de") ? "de" : "en";
}

export function texte(sprache) {
  return sprache === "de" ? de : en;
}

const BEKANNT = ["unauthorized", "nicht_bereit", "sicherung_laeuft", "not_found"];
const DURCHGEREICHT = ["invalid_format", "ungueltige_daten"];

/** Wandelt einen Fehler von `callWS` in `{code, text}`. */
export function fehlerAnzeige(code, nachricht, sprache) {
  const t = texte(sprache);
  if (typeof code !== "string") return { code: "verbindung", text: t.keine_verbindung };
  if (BEKANNT.includes(code)) return { code, text: t[`fehler_${code}`] };
  if (DURCHGEREICHT.includes(code)) return { code, text: nachricht };
  return { code, text: t.fehler_intern };
}
