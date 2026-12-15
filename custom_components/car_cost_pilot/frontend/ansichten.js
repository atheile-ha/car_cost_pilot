// Feste Liste der Ansichten: Kennung (Teil der Adresse), Recht, Titel und Element.
import "./ansichten/fahrzeuge.js";
import "./ansichten/verwaltung.js";

export const ANSICHTEN = [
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
