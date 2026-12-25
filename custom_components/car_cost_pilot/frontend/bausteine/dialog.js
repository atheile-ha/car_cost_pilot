// Baustein ccp-dialog: modales Dialogfeld mit Titel, Inhalt und Fußzeile (Einschub „fuss“).
import { LitElement, html } from "../vendor/lit/lit-all.min.js";
import { dialog, grundstile, knoepfe } from "../stile.js";
import { symbol } from "../symbole.js";
import { uebersetzer } from "../texte.js";

/** Das tiefste fokussierte Element, auch innerhalb von Shadow-Wurzeln. */
function tiefsterFokus() {
  let aktiv = document.activeElement;
  while (aktiv.shadowRoot?.activeElement) aktiv = aktiv.shadowRoot.activeElement;
  return aktiv;
}

class CcpDialog extends LitElement {
  static properties = {
    titel: { type: String },
    sprache: { type: String },
    schmal: { type: Boolean, reflect: true },
    breit: { type: Boolean, reflect: true },
    klein: { type: Boolean, reflect: true },
  };

  static styles = [grundstile, knoepfe, dialog];

  constructor() {
    super();
    this.titel = "";
    this.sprache = "de";
    this.schmal = false;
    this._ausloeser = null;
  }

  connectedCallback() {
    // Der Fokus liegt noch beim Auslöser, bevor showModal ihn verschiebt.
    this._ausloeser = tiefsterFokus();
    super.connectedCallback();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    this._ausloeser.focus();
  }

  firstUpdated() {
    this.renderRoot.querySelector("dialog").showModal();
  }

  /** Schließen entscheidet der Besitzer. */
  _melden() {
    this.dispatchEvent(new CustomEvent("ccp-schliessen", { bubbles: true, composed: true }));
  }

  _abbruch(ereignis) {
    ereignis.preventDefault();
    this._melden();
  }

  render() {
    const t = uebersetzer(this.sprache);
    return html`<dialog aria-labelledby="titel" @cancel=${(e) => this._abbruch(e)}>
      <div class="dialogkopf">
        <h2 id="titel">${this.titel}</h2>
        <slot name="kopf"></slot>
        <button
          type="button"
          class="symbolknopf"
          aria-label=${t("schliessen")}
          title=${t("schliessen")}
          @click=${() => this._melden()}
        >
          ${symbol("zu")}
        </button>
      </div>
      <div class="dialogkoerper"><slot></slot></div>
      <div class="dialogfuss"><slot name="fuss"></slot></div>
    </dialog>`;
  }
}

if (!customElements.get("ccp-dialog")) {
  customElements.define("ccp-dialog", CcpDialog);
}
