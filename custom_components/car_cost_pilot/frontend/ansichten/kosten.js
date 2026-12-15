// Ansicht „Kosten“: Kostenposten je Fahrzeug, Erfassen, Ändern und Löschen.
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { betrag, datum, zahl, zustand } from "../format.js";
import { schluesselfeld } from "../formular.js";
import { AnsichtBasis } from "./basis.js";
import { KATEGORIEN } from "../bausteine/kosten-formular.js";

const SEITE = 50;
const OFFEN_ADRESSE = "/car_cost_pilot/offen";

export class Kosten extends AnsichtBasis {
  static properties = {
    ...AnsichtBasis.properties,
    rechte: { attribute: false },
    benutzer: {},
    zeitzone: {},
    _wahl: { state: true },
    _liste: { state: true },
    _anzahl: { state: true },
    _filter: { state: true },
    _neu: { state: true },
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
      a {
        display: inline-flex;
        align-items: center;
        min-height: 44px;
        color: var(--primary-color, #03a9f4);
      }
    `,
  ];

  constructor() {
    super();
    this._wahl = null;
    this._liste = null;
    this._anzahl = SEITE;
    this._filter = "";
    this._neu = false;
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
    const eintraege = fahrzeuge.eintraege;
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
    this._anzahl = SEITE;
    this._bearbeite = null;
    this._loesche = null;
    this._meldung = null;
    return this._ladeListe(id);
  }

  /** Lädt die Posten; Antworten für ein früher gewähltes Fahrzeug werden verworfen. */
  async _ladeListe(id) {
    this._lnr += 1;
    const nr = this._lnr;
    const antwort = await this.api.kostenposten(id).catch((err) => err);
    if (nr !== this._lnr) return;
    if (antwort instanceof Error || !antwort || !Array.isArray(antwort.eintraege)) {
      this._liste = [];
      this._meldung = { text: antwort?.text ?? this.t.keine_verbindung };
      return;
    }
    this._liste = antwort.eintraege;
  }

  _neuLaden() {
    return this._wahl === null ? Promise.resolve() : this._ladeListe(this._wahl);
  }

  _darfAendern(e) {
    if (e.status === "offen") return false;
    const r = this.rechte ?? {};
    return !!r.verwalten || (!!r.erfassen && e.erstellt_von === this.benutzer);
  }

  async _loescheJa(e) {
    if (this._beschaeftigt) return;
    this._beschaeftigt = true;
    try {
      await this.api.kostenpostenLoeschen(e.id);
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

  _zuOffen(ev) {
    ev.preventDefault();
    this.dispatchEvent(
      new CustomEvent("ccp-navigieren", { detail: { adresse: OFFEN_ADRESSE }, bubbles: true, composed: true }),
    );
  }

  kopf() {
    return nothing;
  }

  _weitere(e) {
    const s = this.sprache;
    const t = this.t;
    const teile = [];
    if (e.km !== null && e.km !== undefined) teile.push(`${t.kilometerstand}: ${zahl(e.km, s)}`);
    if (e.leistung_von && e.leistung_bis) {
      teile.push(`${t.leistung_von}: ${datum(e.leistung_von, s)} – ${datum(e.leistung_bis, s)}`);
    }
    if (e.durchgefuehrt_von) teile.push(`${t.durchgefuehrt_von}: ${e.durchgefuehrt_von}`);
    if (e.material) teile.push(`${t.material}: ${e.material}`);
    if ((e.tags ?? []).length) teile.push(`${t.tags}: ${e.tags.join(", ")}`);
    if (e.bemerkung) teile.push(`${t.bemerkung}: ${e.bemerkung}`);
    return teile;
  }

  _kategorie(e) {
    const k = this.t.kat?.[e.kategorie] ?? "";
    return e.unterart ? `${k} / ${e.unterart}` : k;
  }

  _bezeichnung(e, fahrzeug) {
    const t = this.t;
    const vorher = fahrzeug?.besitz?.beginn && e.datum < fahrzeug.besitz.beginn;
    return html`${e.bezeichnung}
    ${e.status === "offen" ? html`<em> (${t.status_offen})</em>` : nothing}
    ${vorher ? html`<em> (${t.vor_uebernahme})</em>` : nothing}
    ${(e.positionen ?? []).length
      ? html`<details>
          <summary>${t.positionen}</summary>
          <ul>
            ${e.positionen.map((p) => html`<li>${p.bezeichnung}: ${betrag(p.betrag_cent, this.sprache)}</li>`)}
          </ul>
        </details>`
      : nothing}`;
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

  _formular(e) {
    return html`<ccp-kosten-formular
      .api=${this.api}
      .sprache=${this.sprache}
      .fahrzeuge=${this._daten.fahrzeuge}
      .auswahl=${this._daten.auswahl}
      .eintrag=${e}
      .zeitzone=${this.zeitzone}
      .rechte=${this.rechte}
      .benutzer=${this.benutzer}
      ?narrow=${this.narrow}
      @ccp-gespeichert=${(ev) => this._formularGespeichert(ev)}
      @ccp-neuladen=${(ev) => this._formularNeuLaden(ev)}
      @ccp-geschlossen=${(ev) => this._formularZu(ev)}
    ></ccp-kosten-formular>`;
  }

  _tabelle(sichtbar, fahrzeug) {
    const t = this.t;
    return html`<table>
      <thead>
        <tr>
          <th>${t.datum}</th>
          <th>${t.kategorie}</th>
          <th>${t.bezeichnung}</th>
          <th>${t.spalte_betrag}</th>
          <th>${t.weitere_angaben}</th>
          <th>${t.spalte_aktionen}</th>
        </tr>
      </thead>
      <tbody>
        ${sichtbar.map((e) =>
          this._bearbeite === e.id
            ? html`<tr class="eintrag">
                <td colspan="6">${this._formular(e)}</td>
              </tr>`
            : html`<tr class="eintrag">
                <td>${datum(e.datum, this.sprache)}</td>
                <td>${this._kategorie(e)}</td>
                <td>${this._bezeichnung(e, fahrzeug)}</td>
                <td>${betrag(e.betrag_cent, this.sprache)}</td>
                <td>${this._weitere(e).map((z) => html`<div>${z}</div>`)}</td>
                <td>${this._aktionen(e)}</td>
              </tr>`,
        )}
      </tbody>
    </table>`;
  }

  _karten(sichtbar, fahrzeug) {
    return html`${sichtbar.map((e) => {
      if (this._bearbeite === e.id) return html`<article class="eintrag">${this._formular(e)}</article>`;
      return html`<article class="eintrag">
        <p>${datum(e.datum, this.sprache)}</p>
        <p>${this._kategorie(e)}</p>
        <p>${this._bezeichnung(e, fahrzeug)}</p>
        <p>${betrag(e.betrag_cent, this.sprache)}</p>
        ${this._weitere(e).map((z) => html`<p>${z}</p>`)}
        <div class="aktionen">${this._aktionen(e)}</div>
      </article>`;
    })}`;
  }

  inhalt() {
    const t = this.t;
    const r = this.rechte ?? {};
    const { fahrzeuge } = this._daten;
    if (fahrzeuge.length === 0) return html`<p>${t.keine_fahrzeuge}</p>`;
    const fahrzeug = fahrzeuge.find((f) => f.id === this._wahl);
    let liste = nothing;
    if (fahrzeug) {
      if (this._liste === null) liste = html`<p class="leise">${t.laedt}</p>`;
      else {
        const gefiltert = this._liste.filter((e) => !this._filter || e.kategorie === this._filter);
        if (gefiltert.length === 0) liste = html`<p>${t.keine_kosten}</p>`;
        else {
          const sortiert = [...gefiltert].sort((a, b) => (a.datum < b.datum ? 1 : a.datum > b.datum ? -1 : 0));
          const sichtbar = sortiert.slice(0, this._anzahl);
          liste = html`${this.narrow ? this._karten(sichtbar, fahrzeug) : this._tabelle(sichtbar, fahrzeug)}
          ${sortiert.length > this._anzahl
            ? html`<button type="button" @click=${() => (this._anzahl += SEITE)}>${t.weitere_anzeigen}</button>`
            : nothing}`;
        }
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
      <div class="aktionen">
        ${r.erfassen
          ? html`<button type="button" aria-expanded=${this._neu ? "true" : "false"} @click=${() => (this._neu = !this._neu)}>
              ${t.neuer_kostenposten}
            </button>`
          : nothing}
        ${r.erfassen && r.finanzdetails
          ? html`<a href=${OFFEN_ADRESSE} @click=${(ev) => this._zuOffen(ev)}>${t.ansicht_offen}</a>`
          : nothing}
      </div>
      ${!r.finanzdetails ? html`<p class="hinweis">${t.nur_eigene}</p>` : nothing}
      ${r.erfassen && this._neu
        ? html`<ccp-kosten-formular
            .api=${this.api}
            .sprache=${this.sprache}
            .fahrzeuge=${fahrzeuge}
            .auswahl=${this._daten.auswahl}
            .zeitzone=${this.zeitzone}
            .rechte=${this.rechte}
            .benutzer=${this.benutzer}
            ?narrow=${this.narrow}
            @ccp-gespeichert=${(ev) => {
              ev.stopPropagation();
              return this._neuLaden();
            }}
            @ccp-geschlossen=${(ev) => {
              ev.stopPropagation();
              this._neu = false;
            }}
          ></ccp-kosten-formular>`
        : nothing}
      ${schluesselfeld({
        id: "filter-kategorie",
        label: t.kategorie,
        wert: this._filter,
        optionen: KATEGORIEN.map((k) => ({ wert: k, text: t.kat[k] })),
        bei: (v) => {
          this._filter = v;
          this._anzahl = SEITE;
        },
      })}
      ${this._meldung ? html`<p class="meldung" role="alert">${this._meldung.text}</p>` : nothing}
      ${liste}`;
  }
}

if (!customElements.get("ccp-kosten")) customElements.define("ccp-kosten", Kosten);
