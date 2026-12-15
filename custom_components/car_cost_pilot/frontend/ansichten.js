// Feste Liste der Ansichten: Kennung (Teil der Adresse), Recht, Titel und Element.
import "./ansichten/fahrzeuge.js";
import "./ansichten/kosten.js";
import "./ansichten/offen.js";
import "./ansichten/tanken.js";
import "./ansichten/tankungen.js";
import "./ansichten/verwaltung.js";

export const ANSICHTEN = [
  {
    kennung: "tanken",
    titel: "ansicht_tanken",
    element: "ccp-tanken",
    recht: (rechte) => rechte.erfassen,
  },
  {
    kennung: "tankungen",
    titel: "ansicht_tankungen",
    element: "ccp-tankungen",
    recht: (rechte) => rechte.erfassen || rechte.finanzdetails,
  },
  {
    kennung: "kosten",
    titel: "ansicht_kosten",
    element: "ccp-kosten",
    recht: (rechte) => rechte.erfassen || rechte.finanzdetails,
  },
  {
    kennung: "offen",
    titel: "ansicht_offen",
    element: "ccp-offen",
    recht: (rechte) => rechte.erfassen && rechte.finanzdetails,
  },
  {
    kennung: "fahrzeuge",
    titel: "ansicht_fahrzeuge",
    element: "ccp-fahrzeuge",
    recht: (rechte) => rechte.erfassen || rechte.finanzdetails,
  },
  {
    kennung: "verwaltung",
    titel: "ansicht_verwaltung",
    element: "ccp-verwaltung",
    recht: (rechte) => rechte.verwalten,
  },
];
