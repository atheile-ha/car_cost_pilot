// Hinweis für Benutzer ohne jedes Recht.
import { LitElement, html } from "../vendor/lit/lit-all.min.js";
import { grundstile } from "../stile.js";
import { texte } from "../texte.js";

export class KeinZugriff extends LitElement {
  static properties = { sprache: {} };

  static styles = grundstile;

  render() {
    return html`<p>${texte(this.sprache).kein_zugriff}</p>`;
  }
}

if (!customElements.get("ccp-kein-zugriff")) {
  customElements.define("ccp-kein-zugriff", KeinZugriff);
}
