// Hinweis für Benutzer ohne jedes Recht.
import { LitElement, html } from "../vendor/lit/lit-all.min.js";
import { grundstile } from "../stile.js";
import { uebersetzer } from "../texte.js";

export class KeinZugriff extends LitElement {
  static properties = { sprache: {} };

  static styles = grundstile;

  render() {
    const t = uebersetzer(this.sprache);
    return html`<p>${t("kein_zugriff")}</p>`;
  }
}

if (!customElements.get("ccp-kein-zugriff")) {
  customElements.define("ccp-kein-zugriff", KeinZugriff);
}
