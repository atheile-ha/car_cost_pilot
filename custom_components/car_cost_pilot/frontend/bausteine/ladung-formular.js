// Formular zum Erfassen eines Ladevorgangs (Elektro und Plug-in-Hybrid).
// Die Eingaben liegen in diesem Element; nach dem Speichern ist es leer.
import { LitElement, css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { formularstile, grundstile, knoepfe } from "../stile.js";
import { texte } from "../texte.js";
import { betrag, dezimal, zahl } from "../format.js";
import { betragZuCent, datumUhrzeitAus, kilometer, mengeZuMl, zeitpunktAus } from "../eingabe.js";
import { eingabefeld } from "../formular.js";

const ZUKUNFT_MS = 10 * 60 * 1000;

export class LadungFormular extends LitElement {
  static properties = {
    api: { attribute: false },
    sprache: {},
    fahrzeug: { attribute: false },
    zeitzone: {},
    _w: { state: true },
    _fehler: { state: true },
    _laeuft: { state: true },
    _meldung: { state: true },
  };

  static styles = [
    grundstile,
    knoepfe,
    formularstile,
    css`
      .aktionen {
        margin-top: 16px;
      }
      .aktionen .knopf {
        width: 100%;
      }
    `,
  ];

  constructor() {
    super();
    this._w = null;
    this._fehler = {};
    this._laeuft = false;
    this._meldung = null;
  }

  get t() {
    return texte(this.sprache);
  }

  _leer() {
    const jetzt = datumUhrzeitAus(new Date().toISOString(), this.zeitzone);
    return { kwh: "", preis: "", km: "", datum: jetzt.datum, uhrzeit: jetzt.uhrzeit, kommentar: "" };
  }

  willUpdate() {
    if (this._w === null) this._w = this._leer();
  }

  _setze(name, wert) {
    this._w = { ...this._w, [name]: wert };
    if (this._fehler[name]) this._fehler = { ...this._fehler, [name]: undefined };
  }

  _pruefe(w) {
    const fehler = {};
    const werte = {};
    const wh = mengeZuMl(w.kwh);
    if (wh === null || wh < 1 || wh > 999999) fehler.kwh = w.kwh === "" ? "fehler_pflicht" : "fehler_kwh";
    else werte.wh_gemessen = wh;
    const cent = betragZuCent(w.preis);
    if (cent === null || cent < 1 || cent > 9999999) fehler.preis = w.preis === "" ? "fehler_pflicht" : "fehler_ladung_betrag";
    else werte.betrag_cent = cent;
    const km = kilometer(w.km);
    if (km === null) fehler.km = w.km === "" ? "fehler_pflicht" : "fehler_km";
    else werte.km = km;
    if (w.datum === "") fehler.datum = "fehler_pflicht";
    else if (w.uhrzeit === "") fehler.uhrzeit = "fehler_pflicht";
    else {
      const z = zeitpunktAus(w.datum, w.uhrzeit, this.zeitzone);
      if (z === null) fehler.uhrzeit = "fehler_uhrzeit";
      else if (Date.parse(z) > Date.now() + ZUKUNFT_MS) fehler.uhrzeit = "fehler_zukunft";
      else werte.start = z;
    }
    if (w.kommentar.length > 2000) fehler.kommentar = "fehler_kommentar";
    else if (w.kommentar.trim() !== "") werte.kommentar = w.kommentar;
    return { fehler, werte };
  }

  async _speichern() {
    if (this._laeuft) return;
    this._laeuft = true;
    try {
      this._meldung = null;
      const { fehler, werte } = this._pruefe(this._w);
      this._fehler = fehler;
      if (Object.keys(fehler).length) return;
      await this.api.ladungSpeichern({ fahrzeug_id: this.fahrzeug.id, ...werte });
      this._meldung = {
        art: "status",
        text: `${this.t.ladung_gespeichert}: ${dezimal(werte.wh_gemessen / 1000, 2, 3, this.sprache)} kWh, ${betrag(werte.betrag_cent, this.sprache)}, ${zahl(werte.km, this.sprache)} km`,
      };
      this._w = this._leer();
    } catch (err) {
      this._meldung = { art: "alert", text: err?.text ?? this.t.fehler_intern };
      if (err?.code === "unauthorized") {
        this.dispatchEvent(new CustomEvent("ccp-unauthorized", { bubbles: true, composed: true }));
      }
    } finally {
      this._laeuft = false;
    }
  }

  render() {
    const t = this.t;
    const w = this._w;
    const fehlertext = (name) => (this._fehler[name] ? t[this._fehler[name]] : "");
    return html`<form class="formular" novalidate @submit=${(e) => e.preventDefault()}>
      ${eingabefeld({
        id: "kwh",
        label: t.ladung_kwh,
        wert: w.kwh,
        modus: "decimal",
        pflicht: true,
        einheit: "kWh",
        fehler: fehlertext("kwh"),
        bei: (v) => this._setze("kwh", v),
      })}
      ${eingabefeld({
        id: "preis",
        label: t.betrag,
        wert: w.preis,
        modus: "decimal",
        pflicht: true,
        einheit: "€",
        fehler: fehlertext("preis"),
        bei: (v) => this._setze("preis", v),
      })}
      ${eingabefeld({
        id: "km",
        label: t.kilometerstand,
        wert: w.km,
        modus: "numeric",
        pflicht: true,
        einheit: "km",
        fehler: fehlertext("km"),
        bei: (v) => this._setze("km", v),
      })}
      ${eingabefeld({
        id: "datum",
        label: t.datum,
        art: "date",
        wert: w.datum,
        pflicht: true,
        fehler: fehlertext("datum"),
        bei: (v) => this._setze("datum", v),
      })}
      ${eingabefeld({
        id: "uhrzeit",
        label: t.uhrzeit,
        art: "time",
        wert: w.uhrzeit,
        pflicht: true,
        fehler: fehlertext("uhrzeit"),
        bei: (v) => this._setze("uhrzeit", v),
      })}
      ${eingabefeld({
        id: "kommentar",
        label: t.kommentar,
        wert: w.kommentar,
        zeilen: 3,
        fehler: fehlertext("kommentar"),
        bei: (v) => this._setze("kommentar", v),
      })}
      ${this._meldung
        ? html`<p class="meldung" role=${this._meldung.art === "alert" ? "alert" : "status"}>${this._meldung.text}</p>`
        : nothing}
      <div class="aktionen">
        <button type="button" class="knopf haupt" ?disabled=${this._laeuft} @click=${this._speichern}>
          ${t.ladung_speichern}
        </button>
      </div>
    </form>`;
  }
}

if (!customElements.get("ccp-ladung-formular")) customElements.define("ccp-ladung-formular", LadungFormular);
