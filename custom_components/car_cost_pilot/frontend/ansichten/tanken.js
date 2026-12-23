// Ansicht „Erfassen“: Fahrzeug wählen und eine Tankung erfassen, ohne Dialog.
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { zustand } from "../format.js";
import { auswahl as auswahlstile, knoepfe } from "../stile.js";
import { AnsichtBasis } from "./basis.js";
import "../bausteine/tankung-formular.js";

/** Arten der Erfassung eines Fahrzeugs; ohne Wahl gilt die Tankung. */
export function energiearten(f) {
  if (f?.kraftstoffart === "strom") return ["strom"];
  const arten = ["kraftstoff"];
  if (f?.antrieb === "phev") arten.push("strom");
  if (f?.kraftstoffart === "diesel") arten.push("adblue");
  return arten;
}

export class Tanken extends AnsichtBasis {
  static properties = {
    ...AnsichtBasis.properties,
    rechte: { attribute: false },
    benutzer: {},
    zeitzone: {},
    _wahl: { state: true },
    _art: { state: true },
    _liste: { state: true },
    _ladungen: { state: true },
  };

  static styles = [
    AnsichtBasis.styles,
    knoepfe,
    auswahlstile,
    css`
      .erfassen {
        max-width: 640px;
      }
      .erfassen .gruppe {
        margin-bottom: 16px;
      }
      ccp-tankung-formular {
        display: block;
      }
    `,
  ];

  constructor() {
    super();
    this._wahl = null;
    this._art = "kraftstoff";
    this._liste = [];
    this._ladungen = [];
    this._lnr = 0;
    this._verworfen = false;
  }

  async laden() {
    const [fahrzeuge, auswahl] = await Promise.all([this.api.fahrzeuge(false), this.api.auswahllisten()]);
    const eintraege = fahrzeuge.eintraege.filter(
      (f) =>
        f.typ === "real" &&
        f.besitz !== null &&
        f.besitz !== undefined &&
        zustand(f.besitz, this.heute) === "zustand_aktiv",
    );
    if (this._wahl === null && eintraege.length === 1) this._waehle(eintraege[0].id);
    else if (this._wahl !== null && !eintraege.some((f) => f.id === this._wahl)) {
      this._wahl = null;
      this._verworfen = true;
    }
    return { fahrzeuge: eintraege, auswahl };
  }

  /** Wählt das Fahrzeug und lädt Tankungen und Ladungen für die Hinweise; Fehler bleiben ohne Folgen. */
  async _waehle(id) {
    this._wahl = id;
    this._verworfen = false;
    this._liste = [];
    this._ladungen = [];
    this._lnr += 1;
    const nr = this._lnr;
    const hole = async (lesen, ziel) => {
      try {
        const antwort = await lesen();
        if (nr === this._lnr) this[ziel] = antwort.eintraege ?? [];
      } catch {
        // Die Hinweise entfallen.
      }
    };
    await Promise.all([hole(() => this.api.tankungen(id), "_liste"), hole(() => this.api.ladungen(id), "_ladungen")]);
  }

  /** Nach dem Speichern folgt „Energie“ mit diesem Fahrzeug. */
  _gespeichert() {
    const id = this._wahl;
    const melde = (name, detail) => this.dispatchEvent(new CustomEvent(name, { detail, bubbles: true, composed: true }));
    melde("ccp-fahrzeug-gewaehlt", { id });
    melde("ccp-navigieren", { adresse: `/car_cost_pilot/tankungen/${id}`, gespeichert: true });
  }

  /** Eine eigene Zeile zur Wahl der Art, nur wenn es mehr als eine gibt. */
  _artWahl(arten, art) {
    if (arten.length < 2) return nothing;
    const texte = { kraftstoff: this.t.art_tankung, strom: this.t.art_ladevorgang, adblue: this.t.art_adblue };
    return html`<div class="gruppe">
      ${arten.map(
        (a) => html`<button type="button" aria-pressed=${a === art ? "true" : "false"} @click=${() => (this._art = a)}>
          ${texte[a]}
        </button>`,
      )}
    </div>`;
  }

  inhalt() {
    const { fahrzeuge, auswahl } = this._daten;
    if (fahrzeuge.length === 0) return html`<p>${this.t.kein_fahrzeug_tanken}</p>`;
    const gewaehlt = fahrzeuge.find((f) => f.id === this._wahl);
    const arten = energiearten(gewaehlt);
    const art = arten.includes(this._art) ? this._art : arten[0];
    return html`<div class="erfassen">
      <div class="gruppe fahrzeuge">
        ${fahrzeuge.map(
          (f) => html`<button
            type="button"
            aria-pressed=${f.id === this._wahl ? "true" : "false"}
            @click=${() => this._waehle(f.id)}
          >
            ${f.name}
          </button>`,
        )}
      </div>
      ${this._artWahl(arten, art)}
      ${this._verworfen
        ? nothing
        : html`<ccp-tankung-formular
            .api=${this.api}
            .sprache=${this.sprache}
            .energieart=${art}
            .fahrzeug=${gewaehlt}
            .auswahl=${auswahl}
            .tankungen=${this._liste}
            .ladungen=${this._ladungen}
            .zeitzone=${this.zeitzone}
            .rechte=${this.rechte}
            .benutzer=${this.benutzer}
            ?schmal=${this.schmal}
            @ccp-gespeichert=${() => this._gespeichert()}
          ></ccp-tankung-formular>`}
    </div>`;
  }
}

if (!customElements.get("ccp-tanken")) customElements.define("ccp-tanken", Tanken);
