// Erklärung zu einem Feld: ⓘ-Knopf neben dem Feld, der Text klappt darunter auf (Antippen und Tastatur).
import { html } from "../vendor/lit/lit-all.min.js";

export function mitErklaerung({ feld, id, label, text, offen, bei, klasse = "" }) {
  return html`<div class=${klasse}>
    <div class="mit-info">
      ${feld}
      <button
        type="button"
        class="symbolknopf"
        aria-label=${label}
        aria-expanded=${offen ? "true" : "false"}
        aria-controls=${id}
        @click=${bei}
      >
        ⓘ
      </button>
    </div>
    <p class="hinweis" id=${id} ?hidden=${!offen}>${text}</p>
  </div>`;
}
