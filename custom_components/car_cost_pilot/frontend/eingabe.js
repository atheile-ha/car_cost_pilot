// Eingabe-Umwandlungen: reine Funktionen ohne Gleitkomma-Rechnung. Fehler ergeben immer null.

const ZIFFERN = "[0-9]";
const MAX_STELLEN = 15;

/** Zerlegt "12,34" oder "12.34" in ganzen Teil und Nachkommateil (höchstens `stellen`). */
function zerlege(text, stellen) {
  if (typeof text !== "string") return null;
  const m = new RegExp(`^(${ZIFFERN}+)(?:[.,](${ZIFFERN}{1,${stellen}}))?$`).exec(text);
  if (!m || m[1].length > MAX_STELLEN) return null;
  return { ganz: m[1], bruch: m[2] || "" };
}

function festkomma(text, stellen) {
  const z = zerlege(text, stellen);
  if (!z) return null;
  return Number(z.ganz + z.bruch.padEnd(stellen, "0"));
}

/** Betrag in Euro (zwei Nachkommastellen) in Cent. */
export function betragZuCent(text) {
  return festkomma(text, 2);
}

/** Menge in Litern (drei Nachkommastellen) in Millilitern. */
export function mengeZuMl(text) {
  return festkomma(text, 3);
}

/** Dezimalzahl als Text mit Punkt, höchstens `stellen` Nachkommastellen. */
export function dezimalText(text, stellen) {
  const z = zerlege(text, stellen);
  if (!z) return null;
  return z.bruch ? `${z.ganz}.${z.bruch}` : z.ganz;
}

/** Kilometerstand: nur Ziffern, 0 bis 9999999. */
export function kilometer(text) {
  if (typeof text !== "string" || !new RegExp(`^${ZIFFERN}{1,8}$`).test(text)) return null;
  const n = Number(text);
  return n <= 9999999 ? n : null;
}

/** Originalbetrag (Cent) mal Kurs (Text mit Punkt) in Cent, kaufmännisch gerundet. */
export function fremdwaehrungZuCent(cent, kurs) {
  if (typeof cent !== "number" || !Number.isInteger(cent) || cent < 0) return null;
  if (typeof kurs !== "string") return null;
  const m = new RegExp(`^(${ZIFFERN}+)(?:\\.(${ZIFFERN}+))?$`).exec(kurs);
  if (!m) return null;
  const bruch = m[2] || "";
  const zaehler = BigInt(cent) * BigInt(m[1] + bruch);
  const nenner = 10n ** BigInt(bruch.length);
  return Number((2n * zaehler + nenner) / (2n * nenner));
}

// ---------------------------------------------------------------- Zeit
const formate = new Map();

function format(zone) {
  if (!formate.has(zone)) {
    formate.set(
      zone,
      new Intl.DateTimeFormat("en-US", {
        timeZone: zone,
        hourCycle: "h23",
        year: "numeric",
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
      }),
    );
  }
  return formate.get(zone);
}

/** Ortszeit einer Zone zu einem Zeitpunkt (ms) als Felder. */
function ortsfelder(ms, zone) {
  const f = {};
  for (const p of format(zone).formatToParts(new Date(ms))) f[p.type] = Number(p.value);
  return f;
}

function alsUtc(f) {
  return Date.UTC(f.year, f.month - 1, f.day, f.hour, f.minute, f.second);
}

const zwei = (n) => String(n).padStart(2, "0");

/** Datum und Uhrzeit in der Zone von Home Assistant als Zeitpunkt mit Versatz. */
export function zeitpunktAus(datum, uhrzeit, zone) {
  if (typeof datum !== "string" || typeof uhrzeit !== "string" || typeof zone !== "string") return null;
  const d = /^(\d{4})-(\d{2})-(\d{2})$/.exec(datum);
  const u = /^(\d{2}):(\d{2})$/.exec(uhrzeit);
  if (!d || !u) return null;
  const [jahr, monat, tag, std, min] = [d[1], d[2], d[3], u[1], u[2]].map(Number);
  if (std > 23 || min > 59) return null;
  const ort = Date.UTC(jahr, monat - 1, tag, std, min);
  const pruef = new Date(ort);
  if (pruef.getUTCFullYear() !== jahr || pruef.getUTCMonth() !== monat - 1 || pruef.getUTCDate() !== tag) {
    return null;
  }
  try {
    const tagMs = 86400000;
    const versaetze = new Set();
    for (const probe of [ort - tagMs, ort + tagMs]) {
      versaetze.add(alsUtc(ortsfelder(probe, zone)) - probe);
    }
    const treffer = [];
    for (const versatz of versaetze) {
      const kandidat = ort - versatz;
      if (alsUtc(ortsfelder(kandidat, zone)) === ort) treffer.push(versatz);
    }
    if (!treffer.length) return null;
    // Doppelte Ortszeit: der größere Versatz ist der frühere Zeitpunkt.
    const versatz = Math.max(...treffer);
    const minuten = Math.round(Math.abs(versatz) / 60000);
    const vorzeichen = versatz < 0 ? "-" : "+";
    const offset = `${vorzeichen}${zwei(Math.floor(minuten / 60))}:${zwei(minuten % 60)}`;
    return `${datum}T${uhrzeit}:00${offset}`;
  } catch {
    return null;
  }
}

/** Zeitpunkt (ISO) als Datum und Uhrzeit in der Zone von Home Assistant. */
export function datumUhrzeitAus(zeitpunkt, zone) {
  if (typeof zeitpunkt !== "string" || typeof zone !== "string") return null;
  const ms = Date.parse(zeitpunkt);
  if (Number.isNaN(ms)) return null;
  try {
    const f = ortsfelder(ms, zone);
    return {
      datum: `${String(f.year).padStart(4, "0")}-${zwei(f.month)}-${zwei(f.day)}`,
      uhrzeit: `${zwei(f.hour)}:${zwei(f.minute)}`,
    };
  } catch {
    return null;
  }
}
