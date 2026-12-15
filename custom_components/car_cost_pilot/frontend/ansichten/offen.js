// Ansicht „Offene Posten“: aus Regeln vorgeschlagene Kostenposten prüfen und buchen.
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { betragZuCent } from "../eingabe.js";
import { betrag, datum } from "../format.js";
import { eingabefeld, festText, schluesselfeld } from "../formular.js";
import { AnsichtBasis } from "./basis.js";

const nz = (n) => (n === 0 ? 0 : n);

export class Offen extends AnsichtBasis {
  static properties = {
    ...AnsichtBasis.properties,
    rechte: { attribute: false },
    benutzer: {},
    zeitzone: {},
    _form: { state: true },
    _loesche: { state: true },
    _meldung: { state: true },
  };

  static styles = [
    AnsichtBasis.styles,
    css`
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
      .aktionen {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 8px;
        align-items: center;
      }
    `,
  ];

  constructor() {
    super();
    this._form = null;
    this._loesche = null;
    this._meldung = null;
    this._beschaeftigt = false;
  }

  async laden() {
    const r = this.rechte ?? {};
    if (!(r.erfassen && r.finanzdetails)) return { posten: [], fehler: [] };
    const fahrzeuge = (await this.api.fahrzeuge(true)).eintraege;
    const posten = [];
    const fehler = [];
    for (const f of fahrzeuge) {
      try {
        const antwort = await this.api.kostenposten(f.id, "offen");
        for (const e of antwort.eintraege ?? []) posten.push({ ...e, fahrzeug: f.name });
      } catch (err) {
        if (err?.code === "unauthorized") throw err;
        fehler.push(f.name);
      }
    }
    posten.sort((a, b) => {
      const x = a.regel_faellig_am ?? a.datum ?? "";
      const y = b.regel_faellig_am ?? b.datum ?? "";
      return x < y ? -1 : x > y ? 1 : 0;
    });
    return { posten, fehler };
  }

  kopf() {
    return nothing;
  }

  _melde(err) {
    this._meldung = { text: err?.text ?? this.t.fehler_intern };
    if (err?.code === "unauthorized") {
      this.dispatchEvent(new CustomEvent("ccp-unauthorized", { bubbles: true, composed: true }));
    }
  }

  _oeffne(e) {
    this._loesche = null;
    this._meldung = null;
    this._form = {
      id: e.id,
      betrag: festText(Math.abs(e.betrag_cent), 2, ","),
      art: e.betrag_cent < 0 ? "einnahme" : "ausgabe",
      datum: e.datum ?? "",
      bemerkung: e.bemerkung ?? "",
      fehler: {},
      orig: e,
    };
  }

  _setze(name, wert) {
    const fehler = { ...this._form.fehler };
    delete fehler[name];
    this._form = { ...this._form, [name]: wert, fehler };
  }

  async _buchen() {
    if (this._beschaeftigt || !this._form) return;
    const f = this._form;
    const o = f.orig;
    const t = this.t;
    const fehler = {};
    const c = betragZuCent(f.betrag.trim());
    if (c === null) fehler.betrag = f.betrag.trim() === "" ? t.fehler_pflicht : t.fehler_betrag;
    if (!/^\d{4}-\d{2}-\d{2}$/.test(f.datum)) fehler.datum = f.datum === "" ? t.fehler_pflicht : t.fehler_datum;
    if (Object.keys(fehler).length) {
      this._form = { ...f, fehler };
      await this.updateComplete;
      this.renderRoot.querySelector('[aria-invalid="true"]')?.focus();
      return;
    }
    const felder = {};
    const neu = nz(f.art === "einnahme" ? -c : c);
    if (neu !== o.betrag_cent) felder.betrag_cent = neu;
    if (f.datum !== o.datum) felder.datum = f.datum;
    const bem = f.bemerkung.trim();
    if (bem !== (o.bemerkung ?? "")) felder.bemerkung = bem === "" ? null : bem;
    this._beschaeftigt = true;
    try {
      await this.api.postenBestaetigen(o.id, felder);
      this._form = null;
      this._meldung = null;
      await this.lade();
    } catch (err) {
      this._melde(err);
    } finally {
      this._beschaeftigt = false;
    }
  }

  async _loescheJa(e) {
    if (this._beschaeftigt) return;
    this._beschaeftigt = true;
    try {
      await this.api.kostenpostenLoeschen(e.id);
      this._loesche = null;
      this._meldung = null;
      await this.lade();
    } catch (err) {
      this._loesche = null;
      this._melde(err);
    } finally {
      this._beschaeftigt = false;
    }
  }

  _formular() {
    const t = this.t;
    const f = this._form;
    return html`<form class="formular" novalidate @submit=${(ev) => ev.preventDefault()}>
      ${eingabefeld({
        id: "bestaetigen-betrag",
        label: t.betrag,
        wert: f.betrag,
        modus: "decimal",
        pflicht: true,
        fehler: f.fehler.betrag ?? "",
        bei: (v) => this._setze("betrag", v),
      })}
      ${schluesselfeld({
        id: "bestaetigen-art",
        label: t.art_betrag,
        wert: f.art,
        leer: false,
        optionen: [
          { wert: "ausgabe", text: t.art_ausgabe },
          { wert: "einnahme", text: t.art_einnahme },
        ],
        bei: (v) => this._setze("art", v),
      })}
      ${eingabefeld({
        id: "bestaetigen-datum",
        label: t.datum,
        art: "date",
        wert: f.datum,
        pflicht: true,
        fehler: f.fehler.datum ?? "",
        bei: (v) => this._setze("datum", v),
      })}
      ${eingabefeld({
        id: "bestaetigen-bemerkung",
        label: t.bemerkung,
        wert: f.bemerkung,
        bei: (v) => this._setze("bemerkung", v),
      })}
      <div class="aktionen">
        <button type="button" ?disabled=${this._beschaeftigt} @click=${() => this._buchen()}>${t.buchen}</button>
        <button type="button" @click=${() => (this._form = null)}>${t.abbrechen}</button>
      </div>
    </form>`;
  }

  _posten(e) {
    const t = this.t;
    const s = this.sprache;
    const r = this.rechte ?? {};
    return html`<article class="eintrag">
      <p><strong>${e.fahrzeug}</strong></p>
      <p>${e.bezeichnung}</p>
      <p>${t.kat?.[e.kategorie] ?? ""}${e.unterart ? ` / ${e.unterart}` : ""}</p>
      ${e.regel_faellig_am ? html`<p>${t.faellig}: ${datum(e.regel_faellig_am, s)}</p>` : nothing}
      ${e.leistung_von && e.leistung_bis
        ? html`<p>${t.leistung_von}: ${datum(e.leistung_von, s)} – ${datum(e.leistung_bis, s)}</p>`
        : nothing}
      <p>${betrag(e.betrag_cent, s)}</p>
      ${this._form?.id === e.id
        ? this._formular()
        : this._loesche === e.id
          ? html`<p>${t.regel_hinweis}</p>
              <div class="aktionen">
                <button type="button" ?disabled=${this._beschaeftigt} @click=${() => this._loescheJa(e)}>
                  ${t.ja_loeschen}
                </button>
                <button type="button" @click=${() => (this._loesche = null)}>${t.abbrechen}</button>
              </div>`
          : html`<div class="aktionen">
              <button type="button" @click=${() => this._oeffne(e)}>${t.bestaetigen}</button>
              ${r.verwalten
                ? html`<button
                    type="button"
                    @click=${() => {
                      this._loesche = e.id;
                      this._form = null;
                    }}
                  >
                    ${t.loeschen}
                  </button>`
                : nothing}
            </div>`}
    </article>`;
  }

  inhalt() {
    const t = this.t;
    const { posten, fehler } = this._daten;
    return html`${fehler.map(
        (name) => html`<p class="meldung" role="alert">${t.fehler_fahrzeug_laden} ${name}</p>`,
      )}
      ${this._meldung ? html`<p class="meldung" role="alert">${this._meldung.text}</p>` : nothing}
      ${posten.length === 0 && fehler.length === 0 ? html`<p>${t.keine_offenen}</p>` : nothing}
      ${posten.map((e) => this._posten(e))}`;
  }
}

if (!customElements.get("ccp-offen")) customElements.define("ccp-offen", Offen);
