// Ansicht „Tankungen“: Liste je Fahrzeug, Ändern und Löschen.
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { betrag, dezimal, zahl, zeitpunktAnzeige, zustand } from "../format.js";
import { AnsichtBasis } from "./basis.js";
import "../bausteine/tankung-formular.js";

const SEITE = 50;
const SPALTEN = [
  "nummer",
  "datum",
  "km",
  "gefahren",
  "liter",
  "betrag",
  "je_liter",
  "verbrauch",
  "anzeige",
  "abweichung",
  "teil",
  "sorte",
  "land",
  "fremd",
  "tags",
  "merker",
  "kommentar",
];

export class Tankungen extends AnsichtBasis {
  static properties = {
    ...AnsichtBasis.properties,
    rechte: { attribute: false },
    benutzer: {},
    zeitzone: {},
    _wahl: { state: true },
    _liste: { state: true },
    _zeilen: { state: true },
    _anzahl: { state: true },
    _bearbeite: { state: true },
    _loesche: { state: true },
    _meldung: { state: true },
  };

  static styles = [
    AnsichtBasis.styles,
    css`
      .wahl,
      .aktionen {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 16px;
        align-items: center;
      }
      button[aria-pressed="true"] {
        font-weight: 600;
        outline: 2px solid var(--primary-color, #03a9f4);
      }
      table {
        width: 100%;
        border-collapse: collapse;
      }
      th,
      td {
        text-align: left;
        padding: 6px 8px;
        border-bottom: 1px solid var(--divider-color, #e0e0e0);
        vertical-align: top;
      }
      article {
        background: var(--card-background-color, #fff);
        border: 1px solid var(--divider-color, #e0e0e0);
        border-radius: 12px;
        padding: 12px;
        margin-bottom: 12px;
      }
      article p {
        margin: 2px 0;
      }
    `,
  ];

  constructor() {
    super();
    this._wahl = null;
    this._liste = null;
    this._zeilen = new Map();
    this._anzahl = SEITE;
    this._bearbeite = null;
    this._loesche = null;
    this._meldung = null;
    this._lnr = 0;
    this._beschaeftigt = false;
  }

  async laden() {
    const mitAuswahl = !!(this.rechte?.erfassen || this.rechte?.verwalten);
    const [fahrzeuge, auswahl] = await Promise.all([
      this.api.fahrzeuge(true),
      mitAuswahl ? this.api.auswahllisten() : Promise.resolve(null),
    ]);
    const eintraege = fahrzeuge.eintraege.filter((f) => f.typ === "real" && f.kraftstoffart !== "strom");
    if (this._wahl !== null && !eintraege.some((f) => f.id === this._wahl)) this._wahl = null;
    if (this._wahl === null) {
      const erstes = eintraege.find((f) => f.besitz && zustand(f.besitz, this.heute) === "zustand_aktiv");
      if (erstes) this._waehle(erstes.id);
    }
    return { fahrzeuge: eintraege, auswahl };
  }

  _waehle(id) {
    this._wahl = id;
    this._liste = null;
    this._zeilen = new Map();
    this._anzahl = SEITE;
    this._bearbeite = null;
    this._loesche = null;
    this._meldung = null;
    return this._ladeListe(id);
  }

  /** Lädt Belege und berechnete Werte; Antworten für ein früher gewähltes Fahrzeug werden verworfen. */
  async _ladeListe(id) {
    this._lnr += 1;
    const nr = this._lnr;
    const [belege, werte] = await Promise.all([
      this.api.tankungen(id).catch((err) => err),
      this.api.tankungsliste(id).catch(() => null),
    ]);
    if (nr !== this._lnr) return;
    if (belege instanceof Error || !belege || !Array.isArray(belege.eintraege)) {
      this._liste = [];
      this._meldung = { text: belege?.text ?? this.t.keine_verbindung };
      return;
    }
    this._liste = belege.eintraege;
    this._zeilen = new Map((werte?.eintraege ?? []).map((z) => [z.tankung_id, z]));
  }

  _neuLaden() {
    return this._wahl === null ? Promise.resolve() : this._ladeListe(this._wahl);
  }

  _darfAendern(e) {
    const r = this.rechte ?? {};
    return !!r.verwalten || (!!r.erfassen && e.erstellt_von === this.benutzer);
  }

  async _loescheJa(e) {
    if (this._beschaeftigt) return;
    this._beschaeftigt = true;
    try {
      await this.api.tankungLoeschen(e.id);
      this._loesche = null;
      this._meldung = null;
      await this._neuLaden();
    } catch (err) {
      this._loesche = null;
      this._meldung = { text: err?.text ?? this.t.fehler_intern };
      if (err?.code === "unauthorized") {
        this.dispatchEvent(new CustomEvent("ccp-unauthorized", { bubbles: true, composed: true }));
      }
      if (err?.code === "unauthorized" || err?.code === "not_found") await this._neuLaden();
    } finally {
      this._beschaeftigt = false;
    }
  }

  _formularGespeichert(ev) {
    ev.stopPropagation();
    this._bearbeite = null;
    this._meldung = null;
    return this._neuLaden();
  }

  _formularNeuLaden(ev) {
    ev.stopPropagation();
    this._meldung = { text: ev.detail?.text ?? this.t.fehler_intern };
    this._bearbeite = null;
    return this._neuLaden();
  }

  _formularZu(ev) {
    ev.stopPropagation();
    this._bearbeite = null;
  }

  kopf() {
    return nothing;
  }

  /** Angezeigte Teile eines Eintrags; Leeres bleibt leer. */
  _teile(e) {
    const t = this.t;
    const s = this.sprache;
    const z = this._zeilen.get(e.id);
    const fremd =
      e.original_betrag_cent !== null && e.original_betrag_cent !== undefined
        ? `${dezimal(e.original_betrag_cent / 100, 2, 2, s)} ${e.waehrung ?? ""}`.trim()
        : "";
    return {
      nummer: { kopf: t.spalte_nummer, wert: z?.nummer ?? "" },
      datum: { kopf: t.datum, wert: zeitpunktAnzeige(e.zeitpunkt, this.zeitzone) },
      km: { kopf: t.kilometerstand, wert: e.km === null || e.km === undefined ? "" : zahl(e.km, s) },
      gefahren: { kopf: t.spalte_gefahren, wert: z && z.gefahren !== null ? dezimal(z.gefahren, 0, 0, s) : "" },
      liter: { kopf: t.liter, wert: dezimal(e.menge_ml / 1000, 2, 3, s) },
      betrag: { kopf: t.spalte_betrag, wert: e.betrag_cent === null ? "" : betrag(e.betrag_cent, s) },
      je_liter: { kopf: t.spalte_je_liter, wert: z ? dezimal(Number(z.cent_je_liter) / 100, 2, 2, s) : "" },
      verbrauch: { kopf: t.spalte_verbrauch, wert: z ? dezimal(z.l_100km, 2, 2, s) : "" },
      anzeige: { kopf: t.anzeigeverbrauch, wert: dezimal(e.anzeige_verbrauch, 1, 2, s) },
      abweichung: { kopf: t.spalte_abweichung, wert: z ? dezimal(z.abweichung, 2, 2, s) : "" },
      teil: { kopf: t.vollgetankt, wert: Number(e.voll) === 0 ? t.teilbetankung : "" },
      sorte: { kopf: t.kraftstoffsorte, wert: e.kraftstoffsorte ?? "" },
      land: { kopf: t.land, wert: e.land ?? "" },
      fremd: { kopf: t.spalte_fremd, wert: fremd },
      tags: { kopf: t.tags, wert: (e.tags ?? []).join(", ") },
      merker: { kopf: t.spalte_merker, wert: (e.merker ?? []).map((m) => t.merker[m] ?? "").filter(Boolean).join(", ") },
      kommentar: { kopf: t.kommentar, wert: e.kommentar ?? "" },
    };
  }

  _aktionen(e) {
    const t = this.t;
    if (this._loesche === e.id) {
      return html`<span>${t.papierkorb_frage}</span>
        <button type="button" ?disabled=${this._beschaeftigt} @click=${() => this._loescheJa(e)}>${t.ja_loeschen}</button>
        <button type="button" @click=${() => (this._loesche = null)}>${t.abbrechen}</button>`;
    }
    if (!this._darfAendern(e)) return nothing;
    return html`<button
        type="button"
        @click=${() => {
          this._bearbeite = e.id;
          this._loesche = null;
        }}
      >
        ${t.aendern}</button
      ><button
        type="button"
        @click=${() => {
          this._loesche = e.id;
          this._bearbeite = null;
        }}
      >
        ${t.loeschen}
      </button>`;
  }

  _formular(e, fahrzeug) {
    return html`<ccp-tankung-formular
      .api=${this.api}
      .sprache=${this.sprache}
      .fahrzeug=${fahrzeug}
      .auswahl=${this._daten.auswahl}
      .tankungen=${this._liste}
      .eintrag=${e}
      .zeitzone=${this.zeitzone}
      .rechte=${this.rechte}
      .benutzer=${this.benutzer}
      ?narrow=${this.narrow}
      @ccp-gespeichert=${(ev) => this._formularGespeichert(ev)}
      @ccp-neuladen=${(ev) => this._formularNeuLaden(ev)}
      @ccp-geschlossen=${(ev) => this._formularZu(ev)}
    ></ccp-tankung-formular>`;
  }

  _tabelle(sichtbar, fahrzeug) {
    const t = this.t;
    const koepfe = this._teile({ betrag_cent: null });
    return html`<table>
      <thead>
        <tr>
          ${SPALTEN.map((k) => html`<th>${koepfe[k].kopf}</th>`)}
          <th>${t.spalte_aktionen}</th>
        </tr>
      </thead>
      <tbody>
        ${sichtbar.map((e) =>
          this._bearbeite === e.id
            ? html`<tr>
                <td colspan=${SPALTEN.length + 1}>${this._formular(e, fahrzeug)}</td>
              </tr>`
            : html`<tr>
                ${SPALTEN.map((k) => html`<td>${this._teile(e)[k].wert}</td>`)}
                <td>${this._aktionen(e)}</td>
              </tr>`,
        )}
      </tbody>
    </table>`;
  }

  _karten(sichtbar, fahrzeug) {
    return html`${sichtbar.map((e) => {
      if (this._bearbeite === e.id) return html`<article>${this._formular(e, fahrzeug)}</article>`;
      const teile = this._teile(e);
      return html`<article>
        ${SPALTEN.filter((k) => teile[k].wert !== "" && teile[k].wert !== null && teile[k].wert !== undefined).map(
          (k) =>
            html`<p>${["teil", "merker", "kommentar"].includes(k) ? nothing : html`<small>${teile[k].kopf}: </small>`}${teile[k].wert}</p>`,
        )}
        <div class="aktionen">${this._aktionen(e)}</div>
      </article>`;
    })}`;
  }

  inhalt() {
    const t = this.t;
    const { fahrzeuge } = this._daten;
    if (fahrzeuge.length === 0) return html`<p>${t.keine_fahrzeuge}</p>`;
    const fahrzeug = fahrzeuge.find((f) => f.id === this._wahl);
    let liste = nothing;
    if (fahrzeug) {
      if (this._liste === null) liste = html`<p class="leise">${t.laedt}</p>`;
      else if (this._liste.length === 0) liste = html`<p>${t.keine_tankungen}</p>`;
      else {
        const sortiert = [...this._liste].sort((a, b) => Date.parse(b.zeitpunkt) - Date.parse(a.zeitpunkt));
        const sichtbar = sortiert.slice(0, this._anzahl);
        liste = html`${this.narrow ? this._karten(sichtbar, fahrzeug) : this._tabelle(sichtbar, fahrzeug)}
        ${sortiert.length > this._anzahl
          ? html`<button type="button" @click=${() => (this._anzahl += SEITE)}>${t.weitere_anzeigen}</button>`
          : nothing}`;
      }
    }
    return html`<div class="wahl">
        ${fahrzeuge.map((f) => {
          const beendet = f.besitz && zustand(f.besitz, this.heute) === "zustand_beendet";
          return html`<button
            type="button"
            aria-pressed=${f.id === this._wahl ? "true" : "false"}
            @click=${() => this._waehle(f.id)}
          >
            ${f.name}${beendet ? html` (${t.zustand_beendet})` : nothing}
          </button>`;
        })}
      </div>
      ${this._meldung ? html`<p class="meldung" role="alert">${this._meldung.text}</p>` : nothing}
      ${liste}`;
  }
}

if (!customElements.get("ccp-tankungen")) customElements.define("ccp-tankungen", Tankungen);
