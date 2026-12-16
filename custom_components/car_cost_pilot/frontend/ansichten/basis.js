// Gemeinsame Grundlage der Ansichten: Laden, Fehler, Erneut versuchen, späte Antworten verwerfen.
import { LitElement, html, nothing } from "../vendor/lit/lit-all.min.js";
import { grundstile } from "../stile.js";
import { texte } from "../texte.js";

export class AnsichtBasis extends LitElement {
  static properties = {
    api: { attribute: false },
    sprache: {},
    heute: {},
    schmal: { type: Boolean, reflect: true },
    version: {},
    _daten: { state: true },
    _fehler: { state: true },
  };

  static styles = grundstile;

  constructor() {
    super();
    this._daten = null;
    this._fehler = null;
    this._nr = 0;
  }

  get t() {
    return texte(this.sprache);
  }

  connectedCallback() {
    super.connectedCallback();
    this.lade();
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    // Antworten, die nach dem Entfernen eintreffen, werden verworfen.
    this._nr += 1;
  }

  /** Lädt die Daten neu; jede ältere Anfrage wird dadurch verworfen. */
  async lade() {
    this._nr += 1;
    const nr = this._nr;
    this._fehler = null;
    try {
      const daten = await this.laden();
      if (nr === this._nr) this._daten = daten;
    } catch (fehler) {
      if (nr !== this._nr) return;
      this._fehler = fehler;
      this._daten = null;
      if (fehler.code === "unauthorized") {
        this.dispatchEvent(new CustomEvent("ccp-unauthorized", { bubbles: true, composed: true }));
      }
    }
  }

  /** Kopfbereich über dem Inhalt, immer sichtbar. */
  kopf() {
    return nothing;
  }

  render() {
    return html`${this.kopf()}${this._inhalt()}`;
  }

  _inhalt() {
    if (this._fehler) {
      return html`<div class="fehler" role="alert">
        <p>${this._fehler.text}</p>
        <button type="button" @click=${this.lade}>${this.t.erneut}</button>
      </div>`;
    }
    if (this._daten === null) return html`<p class="leise">${this.t.laedt}</p>`;
    return this.inhalt();
  }
}
