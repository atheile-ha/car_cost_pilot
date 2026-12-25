// Ansicht „Offene Posten“: aus Regeln vorgeschlagene Kostenposten prüfen und im Dialog buchen.
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { betragZuCent } from "../eingabe.js";
import { betrag, datum } from "../format.js";
import { eingabefeld, festText, schluesselfeld } from "../formular.js";
import { DialogeBasis } from "./dialoge-basis.js";

const nz = (n) => (n === 0 ? 0 : n);

export class Offen extends DialogeBasis {
  static properties = {
    ...DialogeBasis.properties,
    _form: { state: true },
  };

  static styles = [
    DialogeBasis.styles,
    css`
      .eintraege .eintrag {
        display: grid;
        gap: 4px;
        cursor: default;
      }
      .eintrag p {
        margin: 2px 0;
      }
      .aktionen {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-top: 16px;
        justify-content: flex-end;
      }
      .steckbrief dd {
        white-space: pre-line;
      }
    `,
  ];

  constructor() {
    super();
    this._form = null;
  }

  async laden() {
    const fahrzeuge = (await this.api.fahrzeuge(true)).eintraege;
    const posten = [];
    const fehler = [];
    for (const f of fahrzeuge) {
      try {
        const antwort = await this.api.kostenposten(f.id, "offen");
        for (const e of antwort.eintraege ?? []) posten.push({ ...e, fahrzeug: f.name });
      } catch (err) {
        if (err?.code === "unauthorized") {
          this._meldeFehler(err);
          this._meldung = null;
          break;
        }
        fehler.push(f.name);
      }
    }
    posten.sort((a, b) => {
      const x = a.regel_faellig_am ?? a.datum;
      const y = b.regel_faellig_am ?? b.datum;
      return x.localeCompare(y);
    });
    return { posten, fehler };
  }

  kopf() {
    return nothing;
  }

  neuLaden() {
    return this.lade();
  }

  loescheBefehl(e) {
    return this.api.kostenpostenLoeschen(e.id);
  }

  darfAendern() {
    return true;
  }

  darfLoeschen() {
    return !!this.rechte.verwalten;
  }

  frageText() {
    return `${this.t.papierkorb_frage} ${this.t.regel_hinweis}`;
  }

  get schliesstBeiVeraltet() {
    return false;
  }

  aendernText() {
    return this.t.pruefen_buchen;
  }

  dialogTitel(art, e) {
    return art === "aendern" ? this.t.pruefen_buchen : (e?.bezeichnung ?? "");
  }

  oeffne(art, eintrag = null, frage = false) {
    super.oeffne(art, eintrag, frage);
    this._form =
      art === "aendern"
        ? {
            betrag: festText(Math.abs(eintrag.betrag_cent), 2, ","),
            art: eintrag.betrag_cent < 0 ? "einnahme" : "ausgabe",
            datum: eintrag.datum ?? "",
            bemerkung: eintrag.bemerkung ?? "",
            fehler: {},
          }
        : null;
  }

  _kategorie(e) {
    const name = this.t.kat?.[e.kategorie] ?? "";
    return name && e.unterart ? `${name} / ${e.unterart}` : name;
  }

  _zeitraum(e) {
    return e.leistung_von && e.leistung_bis
      ? `${datum(e.leistung_von, this.sprache)} – ${datum(e.leistung_bis, this.sprache)}`
      : "";
  }

  detailKoerper(e) {
    const t = this.t;
    const s = this.sprache;
    const zeilen = [
      [t.fahrzeug, e.fahrzeug],
      [t.kategorie, this._kategorie(e)],
      [t.faellig, e.regel_faellig_am ? datum(e.regel_faellig_am, s) : ""],
      [t.leistung_von, this._zeitraum(e)],
      [t.spalte_betrag, betrag(e.betrag_cent, s)],
      [t.bemerkung, e.bemerkung ?? ""],
    ].filter(([, wert]) => wert !== "");
    return html`<dl class="steckbrief">
      ${zeilen.map(([k, v]) => html`<div><dt>${k}</dt><dd>${v}</dd></div>`)}
    </dl>`;
  }

  _setze(name, wert) {
    const fehler = { ...this._form.fehler };
    delete fehler[name];
    this._form = { ...this._form, [name]: wert, fehler };
  }

  async _buchen(o) {
    if (this._beschaeftigt || !this._form) return;
    const f = this._form;
    const t = this.t;
    const fehler = {};
    const c = betragZuCent(f.betrag.trim());
    if (c === null) fehler.betrag = f.betrag.trim() === "" ? t.fehler_pflicht : t.fehler_betrag;
    if (f.datum === "") fehler.datum = t.fehler_pflicht;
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
      this.schliesse();
      this._meldung = { text: t.gespeichert, fehler: false };
      this.dispatchEvent(new CustomEvent("ccp-offene-geaendert", { bubbles: true, composed: true }));
      await this.neuLaden();
    } catch (err) {
      this._meldeFehler(err);
    } finally {
      this._beschaeftigt = false;
    }
  }

  formular(art, o) {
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
    </form>`;
  }

  formularFuss(art, o) {
    const t = this.t;
    return html`<div slot="fuss" class="dialogfuss-inhalt">
      <button type="button" class="knopf" @click=${() => this.schliesse()}>${t.abbrechen}</button>
      <button type="button" class="knopf haupt" ?disabled=${this._beschaeftigt} @click=${() => this._buchen(o)}>
        ${t.buchen}
      </button>
    </div>`;
  }

  _posten(e) {
    const t = this.t;
    const s = this.sprache;
    return html`<article class="eintrag">
      <p><strong>${e.fahrzeug}</strong></p>
      <p>${e.bezeichnung}</p>
      <p>${this._kategorie(e)}</p>
      ${e.regel_faellig_am ? html`<p>${t.faellig}: ${datum(e.regel_faellig_am, s)}</p>` : nothing}
      ${this._zeitraum(e) ? html`<p>${t.leistung_von}: ${this._zeitraum(e)}</p>` : nothing}
      <p class="zahl">${betrag(e.betrag_cent, s)}</p>
      <div class="aktionen">
        <button type="button" class="knopf ohne" @click=${() => this.oeffne("details", e)}>${t.details}</button>
        <button type="button" class="knopf" @click=${() => this.oeffne("aendern", e)}>${t.pruefen_buchen}</button>
      </div>
    </article>`;
  }

  inhalt() {
    const t = this.t;
    const { posten, fehler } = this._daten;
    return html`${fehler.map(
        (name) => html`<p class="meldung" role="alert">${t.fehler_fahrzeug_laden} ${name}</p>`,
      )}
      ${this.meldungHtml()} ${posten.length === 0 && fehler.length === 0 ? html`<p>${t.keine_offenen}</p>` : nothing}
      ${posten.map((e) => this._posten(e))} ${this.dialogHtml()}`;
  }
}

if (!customElements.get("ccp-offen")) customElements.define("ccp-offen", Offen);
