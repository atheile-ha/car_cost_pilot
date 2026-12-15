// Verwaltung (nur lesend): Version und Einstellungen.
import { css, html } from "../vendor/lit/lit-all.min.js";
import { zahl } from "../format.js";
import { AnsichtBasis } from "./basis.js";

export class Verwaltung extends AnsichtBasis {
  static styles = [
    AnsichtBasis.styles,
    css`
      dl {
        display: grid;
        grid-template-columns: max-content 1fr;
        gap: 8px 16px;
        margin: 0;
      }
      dt {
        color: var(--secondary-text-color, #727272);
      }
      dd {
        margin: 0;
      }
    `,
  ];

  laden() {
    return this.api.einstellungen();
  }

  inhalt() {
    const t = this.t;
    return html`<dl>
      <dt>${t.version}</dt>
      <dd>${this.version}</dd>
      <dt>${t.papierkorb_tage}</dt>
      <dd>${zahl(this._daten.papierkorb_tage, this.sprache)}</dd>
      <dt>${t.protokoll_monate}</dt>
      <dd>${zahl(this._daten.protokoll_monate, this.sprache)}</dd>
    </dl>`;
  }
}

if (!customElements.get("ccp-verwaltung")) {
  customElements.define("ccp-verwaltung", Verwaltung);
}
