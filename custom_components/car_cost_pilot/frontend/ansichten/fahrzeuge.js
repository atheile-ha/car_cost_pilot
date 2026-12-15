// Fahrzeugliste (nur lesend).
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { betrag, datum, zahl, zustand } from "../format.js";
import { AnsichtBasis } from "./basis.js";

export class Fahrzeuge extends AnsichtBasis {
  static properties = { ...AnsichtBasis.properties, _mitBeendeten: { state: true } };

  static styles = [
    AnsichtBasis.styles,
    css`
      .liste {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(18rem, 1fr));
        gap: 16px;
        margin-top: 16px;
      }
      .liste.schmal {
        grid-template-columns: 1fr;
      }
      article {
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color, #e0e0e0);
        border-radius: 12px;
        padding: 16px;
      }
      article p {
        margin: 4px 0;
      }
      dl {
        display: grid;
        grid-template-columns: max-content 1fr;
        gap: 4px 12px;
        margin: 8px 0 0;
      }
      dt {
        color: var(--secondary-text-color, #727272);
      }
      dd {
        margin: 0;
      }
    `,
  ];

  constructor() {
    super();
    this._mitBeendeten = false;
  }

  laden() {
    return this.api.fahrzeuge(this._mitBeendeten);
  }

  _umschalten(ereignis) {
    this._mitBeendeten = ereignis.target.checked;
    this.lade();
  }

  kopf() {
    return html`<label class="schalter">
      <input type="checkbox" .checked=${this._mitBeendeten} @change=${(e) => this._umschalten(e)} />
      ${this.t.beendete_anzeigen}
    </label>`;
  }

  inhalt() {
    const eintraege = this._daten.eintraege;
    if (eintraege.length === 0) return html`<p>${this.t.keine_fahrzeuge}</p>`;
    return html`<div class=${this.narrow ? "liste schmal" : "liste"}>
      ${eintraege.map((f) => this._karte(f))}
    </div>`;
  }

  _karte(f) {
    const t = this.t;
    const hersteller = [f.hersteller, f.modell].filter(Boolean).join(" ");
    const technik = [t.antrieb[f.antrieb], t.kraftstoff[f.kraftstoffart]].filter(Boolean).join(" · ");
    return html`<article>
      <h2>${f.name}</h2>
      ${hersteller ? html`<p>${hersteller}</p>` : nothing}
      ${technik ? html`<p>${technik}</p>` : nothing}
      <dl>
        ${f.kennzeichen ? html`<dt>${t.kennzeichen}</dt><dd>${f.kennzeichen}</dd>` : nothing}
        ${f.baujahr ? html`<dt>${t.baujahr}</dt><dd>${String(f.baujahr)}</dd>` : nothing}
        <dt>${t.zustand}</dt>
        <dd>${t[zustand(f.besitz, this.heute)]}</dd>
        ${f.besitz ? this._besitz(f.besitz) : nothing}
      </dl>
    </article>`;
  }

  _besitz(b) {
    const t = this.t;
    const km = b.km_beginn == null ? null : `${zahl(b.km_beginn, this.sprache)} km`;
    const uebernahme = [datum(b.beginn, this.sprache), km].filter(Boolean).join(", ");
    return html`<dt>${t.uebernahme}</dt>
      <dd>${uebernahme}</dd>
      ${b.kaufpreis_cent != null
        ? html`<dt>${t.kaufpreis}</dt><dd>${betrag(b.kaufpreis_cent, this.sprache)}</dd>`
        : nothing}`;
  }
}

if (!customElements.get("ccp-fahrzeuge")) {
  customElements.define("ccp-fahrzeuge", Fahrzeuge);
}
