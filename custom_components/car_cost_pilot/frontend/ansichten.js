// Feste Liste der Ansichten: Kennung (Teil der Adresse), Recht, Titel, Symbol und Element.
import "./ansichten/fahrzeuge.js";
import "./ansichten/kosten.js";
import "./ansichten/mehr.js";
import "./ansichten/offen.js";
import "./ansichten/tanken.js";
import "./ansichten/tankungen.js";
import "./ansichten/verwaltung.js";

const offenRecht = (rechte) => rechte.erfassen && rechte.finanzdetails;

export const ANSICHTEN = [
  {
    kennung: "fahrzeuge",
    titel: "ansicht_fahrzeuge",
    symbol: "auto",
    element: "ccp-fahrzeuge",
    recht: (rechte) => rechte.erfassen || rechte.finanzdetails,
  },
  {
    kennung: "tanken",
    titel: "ansicht_tanken",
    symbol: "tanken",
    element: "ccp-tanken",
    recht: (rechte) => rechte.erfassen,
  },
  {
    kennung: "tankungen",
    titel: "ansicht_tankungen",
    symbol: "energie",
    element: "ccp-tankungen",
    recht: (rechte) => rechte.erfassen || rechte.finanzdetails,
  },
  {
    kennung: "kosten",
    titel: "ansicht_kosten",
    symbol: "euro",
    element: "ccp-kosten",
    recht: (rechte) => rechte.erfassen || rechte.finanzdetails,
  },
  {
    kennung: "mehr",
    titel: "ansicht_mehr",
    symbol: "mehr",
    element: "ccp-mehr",
    recht: (rechte) => offenRecht(rechte) && rechte.verwalten,
  },
  {
    kennung: "offen",
    titel: "ansicht_offen",
    symbol: "liste",
    element: "ccp-offen",
    recht: offenRecht,
  },
  {
    kennung: "verwaltung",
    titel: "ansicht_verwaltung",
    symbol: "stift",
    element: "ccp-verwaltung",
    recht: (rechte) => rechte.verwalten,
  },
];

/** Einträge der Navigation: die ersten vier Ansichten plus Mehr bzw. die einzige erlaubte Ansicht dahinter. */
export function navigationsEintraege(rechte) {
  const erlaubt = ANSICHTEN.filter((a) => a.recht(rechte));
  const haupt = erlaubt.filter((a) => ["fahrzeuge", "tanken", "tankungen", "kosten"].includes(a.kennung));
  const rest = erlaubt.find((a) => ["mehr", "offen", "verwaltung"].includes(a.kennung));
  return rest ? [...haupt, rest] : haupt;
}
