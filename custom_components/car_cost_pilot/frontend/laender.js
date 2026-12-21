// Länder und Währungen für Auswahlfelder: feste Codeliste, Namen aus Intl.

/** Länder nach ISO 3166-1, fest (nicht aus Intl, damit die Liste überall gleich ist). */
export const LAENDER_CODES = (
  "AD AE AF AG AI AL AM AO AQ AR AS AT AU AW AX AZ BA BB BD BE BF BG BH BI BJ BL BM BN BO BQ BR BS BT BV BW BY BZ " +
  "CA CC CD CF CG CH CI CK CL CM CN CO CR CU CV CW CX CY CZ DE DJ DK DM DO DZ EC EE EG EH ER ES ET FI FJ FK FM FO FR " +
  "GA GB GD GE GF GG GH GI GL GM GN GP GQ GR GS GT GU GW GY HK HM HN HR HT HU ID IE IL IM IN IO IQ IR IS IT JE JM JO JP " +
  "KE KG KH KI KM KN KP KR KW KY KZ LA LB LC LI LK LR LS LT LU LV LY MA MC MD ME MF MG MH MK ML MM MN MO MP MQ MR MS MT " +
  "MU MV MW MX MY MZ NA NC NE NF NG NI NL NO NP NR NU NZ OM PA PE PF PG PH PK PL PM PN PR PS PT PW PY QA RE RO RS RU RW " +
  "SA SB SC SD SE SG SH SI SJ SK SL SM SN SO SR SS ST SV SX SY SZ TC TD TF TG TH TJ TK TL TM TN TO TR TT TV TW TZ UA UG " +
  "UM US UY UZ VA VC VE VG VI VN VU WF WS YE YT ZA ZM ZW"
).split(" ");

/** Währungen, falls `Intl.supportedValuesOf` fehlt. */
const WAEHRUNGEN_FEST = [
  "AUD", "BGN", "BRL", "CAD", "CHF", "CNY", "CZK", "DKK", "EUR", "GBP", "HKD", "HRK", "HUF", "ILS", "INR", "ISK",
  "JPY", "KRW", "MXN", "NOK", "NZD", "PLN", "RON", "RSD", "SEK", "SGD", "TRY", "UAH", "USD", "ZAR",
];

function eintraege(sprache, art, codes, { oben = [], zusaetzlich = [] }) {
  const namen = new Intl.DisplayNames(sprache, { type: art, fallback: "none" });
  const alle = [...new Set([...oben, ...codes, ...zusaetzlich])].map((code) => {
    const name = namen.of(code);
    return { schluessel: code, text: name ? `${name} (${code})` : code, code };
  });
  const sortierer = new Intl.Collator(sprache);
  const rest = alle.filter((e) => !oben.includes(e.code)).sort((a, b) => sortierer.compare(a.text, b.text));
  return [...oben.map((code) => alle.find((e) => e.code === code)), ...rest].filter((e, i, l) => l.indexOf(e) === i);
}

/** `[{schluessel, text, code}]`; `oben` zuerst, `zusaetzlich` sind Codes außerhalb der Liste. */
export function laenderEintraege(sprache, optionen = {}) {
  return eintraege(sprache, "region", LAENDER_CODES, optionen);
}

export function waehrungsEintraege(sprache, optionen = {}) {
  const codes = typeof Intl.supportedValuesOf === "function" ? Intl.supportedValuesOf("currency") : WAEHRUNGEN_FEST;
  return eintraege(sprache, "currency", codes, optionen);
}
