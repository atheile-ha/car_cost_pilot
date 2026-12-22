// Ansicht „Erfassen“: Fahrzeug wählen und eine Tankung erfassen, ohne Dialog.
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { zustand } from "../format.js";
import { auswahl as auswahlstile, knoepfe } from "../stile.js";
import { AnsichtBasis } from "./basis.js";
import "../bausteine/tankung-formular.js";
import "../bausteine/ladung-formular.js";

export class Tanken extends AnsichtBasis {
  static properties = {
    ...AnsichtBasis.properties,
    rechte: { attribute: false },
    benutzer: {},
    zeitzone: {},
    _wahl: { state: true },
    _modus: { state: true },
    _liste: { state: true },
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
      ccp-tankung-formular,
      ccp-ladung-formular {
        display: block;
      }
    `,
  ];

  constructor() {
    super();
    this._wahl = null;
    this._modus = "tanken";
    this._liste = [];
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

  /** Wählt das Fahrzeug und lädt seine Tankungen für die Hinweise; Fehler bleiben ohne Folgen. */
  async _waehle(id) {
    this._wahl = id;
    this._verworfen = false;
    this._liste = [];
    this._lnr += 1;
    const nr = this._lnr;
    try {
      const antwort = await this.api.tankungen(id);
      if (nr === this._lnr) this._liste = antwort.eintraege ?? [];
    } catch {
      // Die Hinweise entfallen.
    }
  }

  /** Nach dem Speichern folgt „Energie“ mit diesem Fahrzeug. */
  _gespeichert() {
    const id = this._wahl;
    const melde = (name, detail) => this.dispatchEvent(new CustomEvent(name, { detail, bubbles: true, composed: true }));
    melde("ccp-fahrzeug-gewaehlt", { id });
    melde("ccp-navigieren", { adresse: `/car_cost_pilot/tankungen/${id}`, gespeichert: true });
  }

  /** Nur Plug-in-Hybride wählen zwischen Tankung und Ladevorgang; Hybride ohne Stecker tanken nur. */
  _artWahl(fahrzeug) {
    if (fahrzeug?.antrieb !== "phev") return nothing;
    const knopf = (art, text) =>
      html`<button type="button" aria-pressed=${this._modus === art ? "true" : "false"} @click=${() => (this._modus = art)}>${text}</button>`;
    return html`<div class="gruppe">${knopf("tanken", this.t.art_tankung)}${knopf("laden", this.t.art_ladevorgang)}</div>`;
  }

  inhalt() {
    const { fahrzeuge, auswahl } = this._daten;
    if (fahrzeuge.length === 0) return html`<p>${this.t.kein_fahrzeug_tanken}</p>`;
    const gewaehlt = fahrzeuge.find((f) => f.id === this._wahl);
    const laden = gewaehlt?.antrieb === "elektro" || (gewaehlt?.antrieb === "phev" && this._modus === "laden");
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
      ${this._artWahl(gewaehlt)}
      ${this._verworfen
        ? nothing
        : laden
          ? html`<ccp-ladung-formular
              .api=${this.api}
              .sprache=${this.sprache}
              .fahrzeug=${gewaehlt}
              .zeitzone=${this.zeitzone}
            ></ccp-ladung-formular>`
          : html`<ccp-tankung-formular
        .api=${this.api}
        .sprache=${this.sprache}
        .fahrzeug=${gewaehlt}
        .auswahl=${auswahl}
        .tankungen=${this._liste}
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
