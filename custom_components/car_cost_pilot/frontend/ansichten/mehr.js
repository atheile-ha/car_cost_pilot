// Ansicht „Mehr“: Liste mit Offenen Posten (mit Anzahl) und Einstellungen.
import { css, html } from "../vendor/lit/lit-all.min.js";
import { tabellen } from "../stile.js";
import { symbol } from "../symbole.js";
import { AnsichtBasis } from "./basis.js";

export class Mehr extends AnsichtBasis {
  static properties = {
    ...AnsichtBasis.properties,
    rechte: { attribute: false },
  };

  static styles = [
    AnsichtBasis.styles,
    tabellen,
    css`
      a.eintrag {
        display: flex;
        align-items: center;
        gap: 12px;
        min-height: var(--ccp-hoehe);
        text-decoration: none;
      }
      a.eintrag .zahl {
        margin-left: auto;
      }
    `,
  ];

  get _offenErlaubt() {
    return Boolean(this.rechte.erfassen && this.rechte.finanzdetails);
  }

  /** Zählt die offenen Posten über alle Fahrzeuge. */
  async laden() {
    if (!this._offenErlaubt) return { offen: 0 };
    let offen = 0;
    for (const f of (await this.api.fahrzeuge(true)).eintraege) {
      offen += (await this.api.kostenposten(f.id, "offen")).eintraege.length;
    }
    return { offen };
  }

  _gehe(ereignis, adresse) {
    ereignis.preventDefault();
    this.dispatchEvent(new CustomEvent("ccp-navigieren", { bubbles: true, composed: true, detail: { adresse } }));
  }

  _eintrag(kennung, symbolname, text, zahl) {
    const adresse = `/car_cost_pilot/${kennung}`;
    return html`<a class="eintrag" href=${adresse} @click=${(e) => this._gehe(e, adresse)}>
      ${symbol(symbolname)}<span>${text}</span>${zahl === undefined
        ? ""
        : html`<span class="zahl">(${zahl})</span>`}
    </a>`;
  }

  inhalt() {
    const t = this.t;
    return html`<div class="eintraege">
      ${this._offenErlaubt ? this._eintrag("offen", "liste", t.ansicht_offen, this._daten.offen) : ""}
      ${this.rechte.verwalten ? this._eintrag("verwaltung", "stift", t.ansicht_verwaltung) : ""}
    </div>`;
  }
}

if (!customElements.get("ccp-mehr")) customElements.define("ccp-mehr", Mehr);
