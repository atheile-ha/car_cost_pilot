// Gemeinsame Grundlage der Verwaltungsbereiche mit Formulardialogen: Werte, Fehler am Feld, Senden.
import { css, html } from "../vendor/lit/lit-all.min.js";
import { formular, karten } from "../stile.js";
import { eingabefeld } from "../formular.js";
import { DialogeBasis } from "./dialoge-basis.js";
import "../bausteine/auswahlfeld.js";

/** Feste Gründe des Servers; nur diese werden in Worte übersetzt. */
const GRUENDE = [
  "besitz_ueberlappt",
  "besitz_vorhanden",
  "kaufpreis_fehlt",
  "rate_fehlt",
  "staffel_fehlt",
  "fahrzeug_geloescht",
  "kein_jpeg",
  "metadaten",
  "zu_gross",
  "masse",
];
const GRUND_FELD = {
  besitz_ueberlappt: "beginn",
  besitz_vorhanden: "art",
  kaufpreis_fehlt: "kaufpreis_cent",
  rate_fehlt: "rate_cent",
  staffel_fehlt: "km_modell",
};

export class VerwaltungBasis extends DialogeBasis {
  static properties = {
    ...DialogeBasis.properties,
    _w: { state: true },
    _f: { state: true },
  };

  static styles = [
    ...DialogeBasis.styles,
    formular,
    karten,
    css`
      .tabelle tbody tr {
        cursor: pointer;
      }
      .zeilenknopf {
        border: 0;
        background: none;
        padding: 0;
        font: inherit;
        color: inherit;
        text-align: left;
        cursor: pointer;
      }
      .formular {
        margin-bottom: 8px;
      }
      details {
        margin: 8px 0;
      }
    `,
  ];

  constructor() {
    super();
    this._w = {};
    this._f = {};
    this._geaendert = false;
  }

  /** Grund des Servers in Worten, sonst `null`. */
  grundText(err) {
    const grund = GRUENDE.find((g) => err?.text?.includes(g));
    return grund ? this.t.vw.grund[grund] : null;
  }

  formularOeffnen(art, eintrag, werte) {
    this.oeffne(art, eintrag);
    this._w = werte;
    this._f = {};
    this._geaendert = false;
  }

  _setze(k, v) {
    this._w = { ...this._w, [k]: v };
    this._f = { ...this._f, [k]: undefined };
    this._geaendert = true;
  }

  _schliessenAnfrage() {
    if (this._frage) this._frage = false;
    else if (this._geaendert) this._verwerfen = true;
    else this.schliesse();
  }

  textFeld(k, label, o = {}) {
    return eingabefeld({
      id: k,
      label,
      wert: this._w[k] ?? "",
      fehler: this._f[k],
      optional: o.pflicht ? undefined : this.t.optional,
      ...o,
      bei: (v) => this._setze(k, v),
    });
  }

  /** Auswahl aus festen Paaren `[wert, text]`; `frei` erlaubt eigene Werte. */
  wahlFeld(k, label, paare, o = {}) {
    return html`<div class="feld">
      <ccp-auswahlfeld
        art=${o.frei ? "frei" : "auswahl"}
        .sprache=${this.sprache}
        .beschriftung=${label}
        .wert=${this._w[k] ?? ""}
        .eintraege=${paare.map(([schluessel, text]) => ({ schluessel, text }))}
        .fehlertext=${this._f[k]}
        .pflicht=${!!o.pflicht}
        .optional=${o.pflicht ? "" : this.t.optional}
        aria-invalid=${this._f[k] ? "true" : "false"}
        @ccp-geaendert=${(e) => this._setze(k, e.detail.wert)}
      ></ccp-auswahlfeld>
    </div>`;
  }

  async zeigeFehlerfelder(fehler) {
    this._f = fehler;
    await this.updateComplete;
    const el = this.renderRoot.querySelector('[aria-invalid="true"]');
    (el?.shadowRoot?.querySelector("input") ?? el)?.focus();
  }

  /** Server-Antwort am passenden Feld oder als Meldung im Dialog. */
  async fehlerZeigen(err) {
    const grund = GRUENDE.find((g) => err?.text?.includes(g));
    const spalte = /Ungültige (?:Angabe|Eingabe): (\w+)/.exec(err?.text ?? "")?.[1];
    const text = this.grundText(err) ?? (spalte ? this.t.vw.fehler_wert : null);
    const feld = GRUND_FELD[grund] ?? spalte;
    if (text && feld in this._w) return this.zeigeFehlerfelder({ [feld]: text });
    this._meldeFehler(text ? { ...err, text } : err);
    if (err?.code === "not_found") {
      this.schliesse();
      await this.lade();
    }
  }

  /** Führt genau einen Befehl zugleich aus. */
  async senden(tun) {
    if (this._beschaeftigt) return;
    this._beschaeftigt = true;
    this._formLaeuft = true;
    this._meldung = null;
    try {
      await tun();
    } catch (err) {
      this._frage = false;
      await this.fehlerZeigen(err);
    } finally {
      this._beschaeftigt = false;
      this._formLaeuft = false;
    }
  }

  async fertig() {
    this.schliesse();
    this._meldung = { text: this.t.gespeichert, fehler: false };
    await this.lade();
  }

  neuLaden() {
    return this.lade();
  }

  formularFuss() {
    const t = this.t;
    const frage = this._frage;
    if (frage) {
      return html`<div slot="fuss" class="dialogfuss-inhalt">
        <span class="links">${frage.text}</span>
        <button type="button" class="knopf" @click=${() => (this._frage = false)}>${t.abbrechen}</button>
        <button type="button" class="knopf haupt gefahr" ?disabled=${this._formLaeuft} @click=${frage.tun}>
          ${frage.ja}
        </button>
      </div>`;
    }
    const loeschen = this.loeschKnopf();
    return html`<div slot="fuss" class="dialogfuss-inhalt">
      ${loeschen
        ? html`<button type="button" class="knopf links" @click=${() => (this._frage = loeschen.frage)}>
            ${loeschen.text}
          </button>`
        : ""}
      <button type="button" class="knopf" @click=${() => this._schliessenAnfrage()}>${t.abbrechen}</button>
      <button type="button" class="knopf haupt" ?disabled=${this._formLaeuft} @click=${() => this.speichere()}>
        ${t.speichern}
      </button>
    </div>`;
  }

  /** Löschknopf links im Fuß: `{text, frage: {text, ja, tun}}` oder `null`. */
  loeschKnopf() {
    return null;
  }

  formular() {
    return this.formularKoerper();
  }
}
