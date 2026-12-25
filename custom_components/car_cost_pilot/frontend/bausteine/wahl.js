// Reine Vorlagenfunktionen für Auswahl: Umschaltgruppen und Chips. Die Stile liefert der Besitzer (auswahl).
import { html, nothing } from "../vendor/lit/lit-all.min.js";
import { heute as heutigerTag, zustand } from "../format.js";

/** Inaktiv ist ein Fahrzeug, dessen Besitz bereits beendet ist; ein Ende in der Zukunft zählt als aktiv. */
export const istInaktiv = (fahrzeug, heute) =>
  fahrzeug.besitz != null && zustand(fahrzeug.besitz, typeof heute === "string" ? heute : heutigerTag()) === "zustand_beendet";

/** Fahrzeuge für die Auswahl: ohne Elektroantrieb, wenn `tank`; inaktive nur angezeigt oder gewählt. */
export function waehlbareFahrzeuge(fahrzeuge, { tank = false, inaktivAnzeigen = false, gewaehlt = null, heute } = {}) {
  const inaktiv = (f) => istInaktiv(f, heute);
  // Inaktive stehen am Ende
  return fahrzeuge
    .filter((f) => (!tank || f.antrieb !== "elektro") && (inaktivAnzeigen || f.id === gewaehlt || !inaktiv(f)))
    .sort((a, b) => inaktiv(a) - inaktiv(b));
}

/** Umschaltgruppe: `eintraege` sind { wert, text }, `bei(wert)` meldet die Wahl. */
export function umschaltgruppe({ eintraege, gewaehlt, bei, klasse = "", beschriftung = "" }) {
  return html`<div class="gruppe ${klasse}" role="group" aria-label=${beschriftung || nothing}>
    ${eintraege.map(
      (e) => html`<button type="button" aria-pressed=${e.wert === gewaehlt ? "true" : "false"} @click=${() => bei(e.wert)}>
        ${e.text}
      </button>`,
    )}
  </div>`;
}

/** Fahrzeugwahl; bei `schmal` stellt das Stylesheet zwei Spalten ein (Klasse `fahrzeuge`). */
export function fahrzeugwahl({ fahrzeuge, gewaehlt, bei, t, heute }) {
  const eintraege = fahrzeuge.map((f) => ({
    wert: f.id,
    text: istInaktiv(f, heute) ? `${f.name} ${t.inaktiv}` : f.name,
  }));
  return umschaltgruppe({ eintraege, gewaehlt, bei, klasse: "fahrzeuge", beschriftung: t.fahrzeug });
}

/** Chips mit Mehrfachauswahl; `bei(wert)` schaltet einen Eintrag um. */
export function chips({ eintraege, gewaehlt, bei, beschriftung = "" }) {
  return html`<div class="chips" role="group" aria-label=${beschriftung || nothing}>
    ${eintraege.map(
      (e) => html`<button
        type="button"
        class="chip"
        aria-pressed=${gewaehlt.includes(e.wert) ? "true" : "false"}
        @click=${() => bei(e.wert)}
      >
        ${e.text}
      </button>`,
    )}
  </div>`;
}
