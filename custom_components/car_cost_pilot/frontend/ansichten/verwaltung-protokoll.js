// Verwaltungsbereich Protokoll: Änderungen seitenweise, Einzelansicht mit Vorher und Nachher.
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { schluesselfeld } from "../formular.js";
import { betrag, zeitpunktAnzeige } from "../format.js";
import { VerwaltungBasis } from "./verwaltung-basis.js";

const JE_SEITE = 50;

export class VerwaltungProtokoll extends VerwaltungBasis {
  static styles = [
    ...VerwaltungBasis.styles,
    css`
      .geaendert td {
        background: var(--ccp-akzent-ton);
      }
      td {
        overflow-wrap: anywhere;
      }
    `,
  ];

  constructor() {
    super();
    this._tabelle = "";
    this._seite = 1;
  }

  async laden() {
    const daten = { seite: this._seite, je_seite: JE_SEITE };
    if (this._tabelle) daten.tabelle = this._tabelle;
    const [protokoll, rechte] = await Promise.all([
      this.api.befehl("protokoll", daten),
      this.api.befehl("berechtigungen"),
    ]);
    const namen = new Map(rechte.benutzer.map((b) => [b.id, b.name]));
    return { eintraege: protokoll.eintraege, gesamt: protokoll.gesamt, namen };
  }

  _blaettern(seite) {
    this._seite = seite;
    return this.lade();
  }

  _name(e) {
    if (e.benutzer == null) return "–";
    return this._daten.namen.get(e.benutzer) ?? this.t.vw.unbekannt;
  }

  _eintragsname(e) {
    const werte = { ...e.vorher, ...e.nachher };
    return werte.name ?? werte.bezeichnung ?? String(e.eintrag_id ?? "").slice(0, 8);
  }

  _wert(feld, wert) {
    if (wert == null) return "–";
    if (feld.endsWith("_cent") && Number.isInteger(wert)) return betrag(wert, this.sprache);
    return typeof wert === "object" ? JSON.stringify(wert) : String(wert);
  }

  dialogTitel() {
    return this.t.vw.aenderung;
  }

  detailKoerper(e) {
    const t = this.t;
    if (!e.vorher && !e.nachher) {
      return html`<p>${e.aktion === "anlegen" || e.aktion === "aendern" || e.aktion === "loeschen" ? t.vw.inhalt_entfernt : "–"}</p>`;
    }
    const felder = Object.keys({ ...e.vorher, ...e.nachher });
    const anders = (k) => JSON.stringify(e.vorher?.[k]) !== JSON.stringify(e.nachher?.[k]);
    const tabelle = (titel, werte) =>
      werte
        ? html`<h3>${titel}</h3>
            <table class="tabelle">
              <thead>
                <tr>
                  <th>${t.vw.feld_name}</th>
                  <th>${t.vw.wert}</th>
                </tr>
              </thead>
              <tbody>
                ${felder.map(
                  (k) => html`<tr class=${e.vorher && e.nachher && anders(k) ? "geaendert" : ""}>
                    <td>${k}</td>
                    <td>${this._wert(k, werte[k])}</td>
                  </tr>`,
                )}
              </tbody>
            </table>`
        : nothing;
    return html`${tabelle(t.vw.vorher, e.vorher)} ${tabelle(t.vw.nachher, e.nachher)}`;
  }

  _fuss() {
    return nothing;
  }

  inhalt() {
    const t = this.t;
    const { eintraege, gesamt } = this._daten;
    return html`${this.meldungHtml()}
      <div class="formular">
        ${schluesselfeld({
          id: "tabelle",
          label: t.vw.tabelle,
          wert: this._tabelle,
          optionen: Object.entries(t.vw.tabellen).map(([wert, text]) => ({ wert, text })),
          bei: (v) => {
            this._tabelle = v;
            this._blaettern(1);
          },
        })}
      </div>
      ${this.schmal
        ? html`<div class="eintraege">
            ${eintraege.map(
              (e) => html`<button type="button" class="eintrag" @click=${() => this.oeffne("details", e)}>
                <b>${zeitpunktAnzeige(e.zeitpunkt, this.zeitzone)}</b>
                <span class="r">${this._name(e)}</span>
                <span class="ganz">${t.vw.aktionen[e.aktion.replace(/^import$/, "einfuhr")]} · ${t.vw.tabellen[e.tabelle]}</span>
                <span class="ganz">${this._eintragsname(e)}</span>
              </button>`,
            )}
          </div>`
        : html`<table class="tabelle">
        <thead>
          <tr>
            <th>${t.vw.zeitpunkt}</th>
            <th>${t.vw.benutzer}</th>
            <th>${t.vw.aktion}</th>
            <th>${t.vw.tabelle}</th>
            <th>${t.vw.eintrag}</th>
          </tr>
        </thead>
        <tbody>
          ${eintraege.map(
            (e) => html`<tr @click=${() => this.oeffne("details", e)}>
              <td><button type="button" class="zeilenknopf">${zeitpunktAnzeige(e.zeitpunkt, this.zeitzone)}</button></td>
              <td>${this._name(e)}</td>
              <td>${t.vw.aktionen[e.aktion.replace(/^import$/, "einfuhr")]}</td>
              <td>${t.vw.tabellen[e.tabelle]}</td>
              <td>${this._eintragsname(e)}</td>
            </tr>`,
          )}
        </tbody>
      </table>`}
      <div class="werkzeuge">
        <button type="button" class="knopf" ?disabled=${this._seite <= 1} @click=${() => this._blaettern(this._seite - 1)}>
          ${t.zurueck}
        </button>
        <button
          type="button"
          class="knopf"
          ?disabled=${this._seite * JE_SEITE >= gesamt}
          @click=${() => this._blaettern(this._seite + 1)}
        >
          ${t.vw.weiter}
        </button>
      </div>
      ${this.dialogHtml()}`;
  }
}

if (!customElements.get("ccp-verwaltung-protokoll")) {
  customElements.define("ccp-verwaltung-protokoll", VerwaltungProtokoll);
}
