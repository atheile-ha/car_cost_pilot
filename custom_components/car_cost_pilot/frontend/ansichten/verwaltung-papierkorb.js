// Verwaltungsbereich Papierkorb: wiederherstellen und endgültig löschen.
import { html } from "../vendor/lit/lit-all.min.js";
import { schluesselfeld } from "../formular.js";
import { datum, zeitpunktAnzeige } from "../format.js";
import { VerwaltungBasis } from "./verwaltung-basis.js";

const TABELLEN = ["fahrzeug", "besitz", "restwert", "regel", "tankung", "ladung", "kostenposten"];
const TAG_MS = 86400000;

export class VerwaltungPapierkorb extends VerwaltungBasis {
  static properties = {
    ...VerwaltungBasis.properties,
    _tabelle: { state: true },
  };

  constructor() {
    super();
    this._tabelle = "";
  }

  async laden() {
    const [korb, einstellungen] = await Promise.all([
      this.api.befehl("papierkorb"),
      this.api.befehl("einstellungen"),
    ]);
    return { eintraege: korb.eintraege, tage: einstellungen.papierkorb_tage };
  }

  async _wiederherstellen(e) {
    if (this._beschaeftigt) return;
    this._beschaeftigt = true;
    this._meldung = null;
    try {
      await this.api.befehl("papierkorb_wiederherstellen", { tabelle: e.tabelle, eintrag_id: e.id });
      this._meldung = { text: this.t.vw.wiederhergestellt, fehler: false };
      await this.lade();
    } catch (err) {
      const fahrzeugFehlt =
        e.tabelle !== "fahrzeug" &&
        this._daten.eintraege.some((x) => x.tabelle === "fahrzeug" && x.bezeichnung === e.fahrzeug);
      const text = fahrzeugFehlt ? this.t.vw.grund.fahrzeug_geloescht : this.grundText(err);
      this._meldeFehler(text ? { ...err, text } : err);
    } finally {
      this._beschaeftigt = false;
    }
  }

  dialogTitel() {
    return this.t.vw.endgueltig;
  }

  formularKoerper() {
    const e = this._dialog.eintrag;
    return html`<p>${this.t.vw.endgueltig_text.replace("{name}", this._name(e))}</p>`;
  }

  formularFuss() {
    const t = this.t;
    const e = this._dialog.eintrag;
    return html`<div slot="fuss" class="dialogfuss-inhalt">
      <button type="button" class="knopf" @click=${() => this.schliesse()}>${t.abbrechen}</button>
      <button
        type="button"
        class="knopf haupt gefahr"
        ?disabled=${this._formLaeuft}
        @click=${() =>
          this.senden(async () => {
            const daten = { tabelle: e.tabelle, eintrag_id: e.id, bestaetigt: true };
            await this.api.befehl("papierkorb_endgueltig_loeschen", daten);
            this.schliesse();
            await this.lade();
          })}
      >
        ${t.vw.ja_endgueltig}
      </button>
    </div>`;
  }

  _name(e) {
    const text = String(e.bezeichnung ?? "");
    return /^\d{4}-\d{2}-\d{2}/.test(text) ? datum(text.slice(0, 10), this.sprache) : text;
  }

  _rest(e) {
    const ende = Date.parse(e.geloescht_am) + this._daten.tage * TAG_MS;
    return Math.max(0, Math.ceil((ende - Date.now()) / TAG_MS));
  }

  inhalt() {
    const t = this.t;
    const eintraege = this._daten.eintraege.filter((e) => !this._tabelle || e.tabelle === this._tabelle);
    return html`${this.meldungHtml()}
      <div class="formular">
        ${schluesselfeld({
          id: "tabelle",
          label: t.vw.tabelle,
          wert: this._tabelle,
          optionen: TABELLEN.map((wert) => ({ wert, text: t.vw.tabellen[wert] })),
          bei: (v) => (this._tabelle = v),
        })}
      </div>
      ${eintraege.length === 0 ? html`<p class="leer">${t.vw.korb_leer}</p>` : ""}
      ${this.schmal ? this._liste(eintraege) : this._tabellenform(eintraege)}
      ${this.dialogHtml()}`;
  }
  _knoepfe(e) {
    return html`<button type="button" class="knopf" @click=${() => this._wiederherstellen(e)}>
        ${this.t.vw.wiederherstellen}
      </button>
      <button type="button" class="knopf" @click=${() => this.formularOeffnen("endgueltig", e, {})}>
        ${this.t.vw.endgueltig}
      </button>`;
  }

  _liste(eintraege) {
    const t = this.t;
    return html`<div class="eintraege">
      ${eintraege.map(
        (e) => html`<div class="eintrag">
          <b>${this._name(e)}</b>
          <span class="r">${t.vw.tabellen[e.tabelle]}</span>
          <span>${e.fahrzeug}</span>
          <span class="r">${t.vw.tage_rest}: ${this._rest(e)}</span>
          <small class="ganz">${t.vw.geloescht_am} ${zeitpunktAnzeige(e.geloescht_am, this.zeitzone)}</small>
          <div class="ganz werkzeuge">${this._knoepfe(e)}</div>
        </div>`,
      )}
    </div>`;
  }

  _tabellenform(eintraege) {
    const t = this.t;
    return html`<table class="tabelle">
      <thead>
        <tr>
          <th>${t.vw.tabelle}</th>
          <th>${t.vw.eintrag}</th>
          <th>${t.fahrzeug}</th>
          <th>${t.vw.geloescht_am}</th>
          <th class="r">${t.vw.tage_rest}</th>
          <th></th>
        </tr>
      </thead>
      <tbody>
        ${eintraege.map(
          (e) => html`<tr>
            <td>${t.vw.tabellen[e.tabelle]}</td>
            <td>${this._name(e)}</td>
            <td>${e.fahrzeug}</td>
            <td>${zeitpunktAnzeige(e.geloescht_am, this.zeitzone)}</td>
            <td class="r">${this._rest(e)}</td>
            <td class="aktionen">${this._knoepfe(e)}</td>
          </tr>`,
        )}
      </tbody>
    </table>`;
  }
}

if (!customElements.get("ccp-verwaltung-papierkorb")) {
  customElements.define("ccp-verwaltung-papierkorb", VerwaltungPapierkorb);
}
