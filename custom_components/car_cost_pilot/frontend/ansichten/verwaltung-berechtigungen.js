// Verwaltungsbereich Berechtigungen: Rechte der Home-Assistant-Benutzer.
import { html } from "../vendor/lit/lit-all.min.js";
import { schalterfeld } from "../formular.js";
import { VerwaltungBasis } from "./verwaltung-basis.js";

export class VerwaltungBerechtigungen extends VerwaltungBasis {
  async laden() {
    const antwort = await this.api.befehl("berechtigungen");
    const rechte = new Map(antwort.eintraege.map((e) => [e.benutzer_id, e]));
    return { benutzer: antwort.benutzer, rechte };
  }

  _rechte(id) {
    return this._w[id] ?? this._daten.rechte.get(id) ?? { erfassen: false, finanzdetails: false };
  }

  _schalte(id, k, an) {
    const { erfassen, finanzdetails } = this._rechte(id);
    this._w = { ...this._w, [id]: { erfassen, finanzdetails, [k]: an } };
  }

  async _speichern(id) {
    if (this._beschaeftigt) return;
    this._beschaeftigt = true;
    this._meldung = null;
    const { erfassen, finanzdetails } = this._rechte(id);
    try {
      if (erfassen || finanzdetails) {
        await this.api.befehl("berechtigung_speichern", { benutzer_id: id, erfassen: !!erfassen, finanzdetails: !!finanzdetails });
      } else if (this._daten.rechte.has(id)) {
        await this.api.befehl("berechtigung_entfernen", { benutzer_id: id });
      }
      this._meldung = { text: this.t.gespeichert, fehler: false };
      this._w = {};
      await this.lade();
    } catch (err) {
      this._meldeFehler(err);
    } finally {
      this._beschaeftigt = false;
    }
  }

  inhalt() {
    const t = this.t;
    const schalter = (id, k, label) =>
      schalterfeld({ label, an: !!this._rechte(id)[k], bei: (an) => this._schalte(id, k, an) });
    return html`${this.meldungHtml()}
      <p>${t.vw.rechte_erklaerung}</p>
      ${this.schmal
        ? html`<div class="eintraege">
            ${this._daten.benutzer.map(
              (b) => html`<div class="eintrag">
                <b class="ganz">${b.name} ${this._marken(b)}</b>
                ${b.admin
                  ? html`<span class="ganz">${t.vw.alle_rechte}</span>`
                  : html`<div class="ganz">${schalter(b.id, "erfassen", t.vw.erfassen)}</div>
                      <div class="ganz">${schalter(b.id, "finanzdetails", t.vw.finanzdetails)}</div>
                      <div class="ganz werkzeuge">${this._speicherknopf(b)}</div>`}
              </div>`,
            )}
          </div>`
        : html`<table class="tabelle">
            <tbody>
              ${this._daten.benutzer.map(
                (b) => html`<tr>
                  <td>${b.name} ${this._marken(b)}</td>
                  ${b.admin
                    ? html`<td colspan="3">${t.vw.alle_rechte}</td>`
                    : html`<td>${schalter(b.id, "erfassen", t.vw.erfassen)}</td>
                        <td>${schalter(b.id, "finanzdetails", t.vw.finanzdetails)}</td>
                        <td class="aktionen">${this._speicherknopf(b)}</td>`}
                </tr>`,
              )}
            </tbody>
          </table>`}`;
  }

  _marken(b) {
    return html`${b.admin ? html`<span class="marke">${this.t.vw.admin}</span>` : ""}
    ${b.aktiv === false ? html`<span class="marke">${this.t.inaktiv}</span>` : ""}`;
  }

  _speicherknopf(b) {
    return html`<button type="button" class="knopf" @click=${() => this._speichern(b.id)}>${this.t.speichern}</button>`;
  }
}

if (!customElements.get("ccp-verwaltung-berechtigungen")) {
  customElements.define("ccp-verwaltung-berechtigungen", VerwaltungBerechtigungen);
}
