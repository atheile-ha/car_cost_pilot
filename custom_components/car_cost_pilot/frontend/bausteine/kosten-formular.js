// Formular zum Erfassen und Ändern eines Kostenpostens. Die Eingaben liegen in diesem Element,
// damit sie ein Neuladen der umgebenden Ansicht überstehen.
import { LitElement, css, html, keyed, nothing } from "../vendor/lit/lit-all.min.js";
import { auswahl, formularstile, grundstile, knoepfe } from "../stile.js";
import { symbol } from "../symbole.js";
import { texte } from "../texte.js";
import { betrag, heute } from "../format.js";
import { betragZuCent, kilometer } from "../eingabe.js";
import { auswahlfeld, eingabefeld, festText, schalterfeld, schluesselfeld } from "../formular.js";
import "./auswahlfeld.js";
import { fahrzeugwahl, istInaktiv } from "./wahl.js";
import { MIT_ZEITRAUM, regelPruefen, regelfelder } from "./regelfelder.js";

export const KATEGORIEN = [
  "behoerde",
  "versicherung",
  "leasing_miete",
  "pflege",
  "wartung",
  "sonstiges",
  "dienstwagen",
  "einnahme",
  "einnahme_energie",
];
const EINNAHME = ["einnahme", "einnahme_energie"];
const MAX_POSITIONEN = 100;
const VORSCHLAGSFELDER = ["durchgefuehrt_von", "material"];
const TEXTFELDER = ["durchgefuehrt_von", "bemerkung"];
const IN_DETAILS = ["leistung_von", "leistung_bis", ...TEXTFELDER];

function ereignis(name, detail) {
  return new CustomEvent(name, { detail, bubbles: true, composed: true });
}

const nz = (n) => (n === 0 ? 0 : n);

/** Betrag mit optionalem Minuszeichen in Cent, sonst null. */
function vorzeichenCent(text) {
  const t = text.trim();
  const minus = t.startsWith("-");
  const c = betragZuCent(minus ? t.slice(1).trim() : t);
  if (c === null) return null;
  return minus ? -c : c;
}

function betragText(cent) {
  return `${cent < 0 ? "-" : ""}${festText(Math.abs(cent), 2, ",")}`;
}

function gueltigesDatum(text) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return false;
  const d = new Date(`${text}T00:00:00Z`);
  return !Number.isNaN(d.getTime()) && d.toISOString().slice(0, 10) === text;
}

export class KostenFormular extends LitElement {
  static properties = {
    api: { attribute: false },
    sprache: {},
    fahrzeuge: { attribute: false },
    auswahl: { attribute: false },
    zeitzone: {},
    rechte: { attribute: false },
    benutzer: {},
    schmal: { type: Boolean, reflect: true },
    eintrag: { attribute: false },
    fahrzeugId: { attribute: false },
    _vorschlaege: { state: true },
    _zeitraumHinweis: { state: true },
    _w: { state: true },
    _fehler: { state: true },
    _offen: { state: true },
    _laeuft: { state: true },
    _meldung: { state: true },
    _info: { state: true },
  };

  static styles = [
    grundstile,
    knoepfe,
    formularstile,
    auswahl,
    css`
      .aktionen {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 12px;
        align-items: center;
      }
      .aktionen {
        margin-top: 16px;
        justify-content: flex-end;
      }
      .inhalt {
        display: flex;
        flex-direction: column;
        gap: 12px;
        margin-top: 8px;
      }
      .position {
        display: flex;
        flex-direction: column;
        gap: 8px;
        padding: 10px 12px 12px;
        border: 1px solid var(--ccp-rand);
        border-radius: 8px;
        background: var(--ccp-ton);
      }
      .kopf {
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-weight: 600;
      }
      .zeile {
        display: grid;
        grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
        gap: 8px;
        align-items: start;
      }
      :host([schmal]) .zeile {
        grid-template-columns: minmax(0, 1fr);
      }
      .hinzu {
        align-self: flex-start;
      }
    `,
  ];

  constructor() {
    super();
    this._w = null;
    this._fehler = {};
    this._offen = false;
    this._laeuft = false;
    this._meldung = null;
    this._unklar = false;
    this._eid = null;
    this._anfang = null;
    this._vorschlaege = { durchgefuehrt_von: [], material: [] };
    this._geladen = {};
    this._zeitraumHinweis = false;
    this._info = {};
  }

  get t() {
    return texte(this.sprache);
  }

  /** Wurde seit dem Öffnen etwas geändert? */
  get geaendert() {
    return JSON.stringify(this._w) !== this._anfang;
  }

  /** Kategorien mit Namen aus den Auswahllisten; inaktive nur, wenn sie gewählt sind. */
  _kategorien() {
    const t = this.t;
    const liste = this.auswahl.kategorien;
    return KATEGORIEN.map((k) => ({ wert: k, text: liste.find((x) => x.schluessel === k)?.name ?? t.kat[k] })).filter(
      (o) => this._w.kategorie === o.wert || liste.find((x) => x.schluessel === o.wert)?.aktiv !== false,
    );
  }

  _leer(fid) {
    return {
      fid,
      datum: heute(this.zeitzone),
      kategorie: "",
      unterart: "",
      bezeichnung: "",
      betrag: "",
      art: "ausgabe",
      pos: [],
      km: "",
      zeitraum: false,
      leistung_von: "",
      leistung_bis: "",
      durchgefuehrt_von: "",
      bemerkung: "",
      wiederholen: false,
      rhythmus: "12",
      monate: "",
      faelligkeitstag: "1",
      erste: null,
      ende: "",
      modus: "automatisch",
      leistungszeitraum: true,
    };
  }

  _ausEintrag(e) {
    const einnahme = typeof e.betrag_cent === "number" && e.betrag_cent < 0;
    const anzeige = (c) => betragText(einnahme ? nz(-c) : c);
    return {
      fid: e.fahrzeug_id,
      datum: e.datum,
      kategorie: e.kategorie ?? "",
      unterart: e.unterart ?? "",
      bezeichnung: e.bezeichnung ?? "",
      betrag: Number.isInteger(e.betrag_cent) ? festText(Math.abs(e.betrag_cent), 2, ",") : "",
      art: einnahme ? "einnahme" : "ausgabe",
      pos: (e.positionen ?? []).map((p) => ({
        bezeichnung: p.bezeichnung ?? "",
        betrag: anzeige(p.betrag_cent),
        material: p.material ?? "",
      })),
      km: e.km == null ? "" : String(e.km),
      zeitraum: !!(e.leistung_von || e.leistung_bis),
      leistung_von: e.leistung_von ?? "",
      leistung_bis: e.leistung_bis ?? "",
      durchgefuehrt_von: e.durchgefuehrt_von ?? "",
      bemerkung: e.bemerkung ?? "",
    };
  }

  updated(geaendert) {
    if (geaendert.has("_laeuft")) this.dispatchEvent(new CustomEvent("laeuft", { detail: this._laeuft, bubbles: true, composed: true }));
    this._ladeVorschlaege();
  }

  /** Je Feld ein Befehl; das Material gehört zum gewählten Fahrzeug und wird mit ihm neu geladen. */
  _ladeVorschlaege() {
    for (const feld of VORSCHLAGSFELDER) {
      const fid = feld === "material" ? this._w.fid : null;
      if (fid === "" || this._geladen[feld] === fid) continue;
      this._geladen[feld] = fid;
      this._hole(feld, fid);
    }
  }

  async _hole(feld, fid) {
    let werte = [];
    try {
      werte = (await this.api.kostenpostenVorschlaege(feld, fid)).werte;
    } catch {
      // Ohne Vorschläge bleibt das Feld ein gewöhnliches Textfeld.
    }
    if (this._geladen[feld] === fid) this._vorschlaege = { ...this._vorschlaege, [feld]: werte };
  }

  willUpdate() {
    const eid = this.eintrag?.id ?? null;
    if (this._w === null || eid !== this._eid) {
      this._eid = eid;
      const liste = this.fahrzeuge;
      const vorwahl = liste.length === 1 ? liste[0].id : (liste.find((x) => x.id === this.fahrzeugId)?.id ?? "");
      this._w = this.eintrag ? this._ausEintrag(this.eintrag) : this._leer(vorwahl);
      this._zeitraumHinweis = false;
      this._fehler = {};
      this._meldung = null;
      this._unklar = false;
      this._anfang = JSON.stringify(this._w);
      const w = this._w;
      this._offen = !!this.eintrag && (w.pos.length > 0 || IN_DETAILS.some((k) => !!w[k]));
    }
  }

  _setze(name, wert) {
    this._w = { ...this._w, [name]: wert };
    if (this._fehler[name]) {
      const rest = { ...this._fehler };
      delete rest[name];
      this._fehler = rest;
    }
  }

  _setzeKategorie(kategorie) {
    const liste = this._unterarten({ kategorie });
    const unterart = liste.includes(this._w.unterart) ? this._w.unterart : "";
    this._setze("kategorie", kategorie);
    this._w = { ...this._w, unterart, art: EINNAHME.includes(kategorie) ? "einnahme" : this._w.art };
    const ohne = !MIT_ZEITRAUM.includes(kategorie);
    this._zeitraumHinweis = ohne && !!(this._w.leistung_von || this._w.leistung_bis);
    if (ohne) this._w = { ...this._w, zeitraum: false, leistung_von: "", leistung_bis: "" };
    if (this._fehler.unterart) this._setze("unterart", unterart);
  }

  _setzePosition(i, name, wert) {
    this._w = { ...this._w, pos: this._w.pos.map((p, k) => (k === i ? { ...p, [name]: wert } : p)) };
    const schluessel = { bezeichnung: `pb${i}`, betrag: `pc${i}` }[name];
    if (this._fehler[schluessel]) {
      const rest = { ...this._fehler };
      delete rest[schluessel];
      this._fehler = rest;
    }
  }

  _wiederholen(an) {
    const tag = /-(\d\d)$/.exec(this._w.datum)?.[1];
    this._w = { ...this._w, wiederholen: an, faelligkeitstag: an && tag ? String(Number(tag)) : this._w.faelligkeitstag };
  }

  _fahrzeug(w) {
    return this.fahrzeuge.find((f) => f.id === w.fid);
  }

  _pflicht(w) {
    const pf = this._fahrzeug(w)?.pflichtfelder;
    const s = new Set(pf?.kostenposten ?? []);
    if (w.kategorie === "wartung" && (pf?.wartung?.includes("km") ?? true)) s.add("km");
    return s;
  }

  _unterarten(w) {
    return this.auswahl?.unterarten?.[w.kategorie] ?? [];
  }

  /** Prüft die Eingaben; liefert Fehlerschlüssel je Feld und die gültigen Werte. */
  _pruefe(w) {
    const pflicht = this._pflicht(w);
    const fehler = {};
    const werte = {};

    if (!this.eintrag) {
      if (!w.fid) fehler.fid = "fehler_fahrzeug";
      else werte.fahrzeug_id = w.fid;
    }
    if (!gueltigesDatum(w.datum)) fehler.datum = w.datum === "" ? "fehler_pflicht" : "fehler_datum";
    else werte.datum = w.datum;

    if (!w.kategorie) fehler.kategorie = "fehler_pflicht";
    else werte.kategorie = w.kategorie;

    if (w.unterart === "") {
      if (pflicht.has("unterart") && this._unterarten(w).length) fehler.unterart = "fehler_pflicht";
      werte.unterart = null;
    } else werte.unterart = w.unterart;

    const bez = w.bezeichnung.trim();
    if (bez === "") fehler.bezeichnung = "fehler_pflicht";
    else werte.bezeichnung = bez;

    const vz = w.art === "einnahme" ? -1 : 1;
    if (w.pos.length) {
      let summe = 0;
      const positionen = [];
      w.pos.forEach((p, i) => {
        const pb = p.bezeichnung.trim();
        if (pb === "") fehler[`pb${i}`] = "fehler_pflicht";
        const c = vorzeichenCent(p.betrag);
        if (c === null) fehler[`pc${i}`] = p.betrag.trim() === "" ? "fehler_pflicht" : "fehler_betrag";
        else summe += c;
        const material = p.material.trim();
        positionen.push({ bezeichnung: pb, betrag_cent: c === null ? 0 : nz(vz * c), ...(material && { material }) });
      });
      if (Math.abs(summe) > 99999999) fehler.betrag = "fehler_betrag";
      werte.betrag_cent = nz(vz * summe);
      werte.positionen = positionen;
    } else {
      const c = betragZuCent(w.betrag.trim());
      if (c === null) fehler.betrag = w.betrag.trim() === "" ? "fehler_pflicht" : "fehler_betrag";
      else werte.betrag_cent = nz(vz * c);
      werte.positionen = null;
    }

    const km = w.km.trim();
    if (km === "") {
      if (pflicht.has("km")) fehler.km = "fehler_pflicht";
      werte.km = null;
    } else if (kilometer(km) === null) fehler.km = "fehler_km";
    else werte.km = kilometer(km);

    const von = w.zeitraum ? w.leistung_von : "";
    const bis = w.zeitraum ? w.leistung_bis : "";
    if (von === "" && bis === "") {
      werte.leistung_von = null;
      werte.leistung_bis = null;
    } else if (!gueltigesDatum(von) || !gueltigesDatum(bis)) {
      if (!gueltigesDatum(von)) fehler.leistung_von = "fehler_zeitraum";
      if (!gueltigesDatum(bis)) fehler.leistung_bis = "fehler_zeitraum";
    } else if (bis < von) fehler.leistung_bis = "fehler_zeitraum";
    else {
      werte.leistung_von = von;
      werte.leistung_bis = bis;
    }

    for (const k of TEXTFELDER) {
      const v = w[k].trim();
      if (v === "") {
        if (pflicht.has(k)) fehler[k] = "fehler_pflicht";
        werte[k] = null;
      } else werte[k] = v;
    }

    return { fehler, werte };
  }

  /** Aus den Eingaben wird nur eine Regel: Datum und Betrag sind Start und erster Betrag. */
  _pruefeRegel(w) {
    const { fehler, werte } = this._pruefe({ ...w, pos: [], km: "", zeitraum: false, durchgefuehrt_von: "" });
    for (const k of ["km", "durchgefuehrt_von", "bemerkung"]) delete fehler[k];
    const start = w.erste ?? w.datum;
    if (!gueltigesDatum(start)) fehler.erste = start === "" ? "fehler_pflicht" : "fehler_datum";
    const takt = regelPruefen(w, start, this.t);
    for (const k of Object.keys(takt.fehler)) fehler[k] = takt.fehler[k];
    const regel = {
      fahrzeug_id: werte.fahrzeug_id,
      kategorie: werte.kategorie,
      unterart: werte.unterart,
      bezeichnung: werte.bezeichnung,
      betraege: [{ ab: start, betrag_cent: werte.betrag_cent }],
      intervall_monate: takt.monate,
      faelligkeitstag: takt.tag,
      start,
      ende: w.ende || null,
      modus: w.modus,
      leistungszeitraum: MIT_ZEITRAUM.includes(w.kategorie) && w.leistungszeitraum ? 1 : 0,
    };
    for (const k of Object.keys(regel)) if (regel[k] === null) delete regel[k];
    return { fehler, werte: regel };
  }

  /** Nur geänderte Felder gegenüber dem bearbeiteten Eintrag. */
  _unterschied(werte) {
    const e = this.eintrag;
    const gleich = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
    const diff = {};
    for (const [k, v] of Object.entries(werte)) {
      if (k === "positionen") {
        const alt = e.positionen
          ? e.positionen.map((p) => ({
              bezeichnung: p.bezeichnung,
              betrag_cent: p.betrag_cent,
              ...(p.material && { material: p.material }),
            }))
          : null;
        if (!gleich(alt, v)) diff[k] = v;
      } else if (!gleich(e[k], v)) diff[k] = v;
    }
    return diff;
  }

  _sichtbar(name, pflicht) {
    if (/^p[bcm]\d+$/.test(name)) return false;
    return !IN_DETAILS.includes(name) || pflicht.has(name);
  }

  async _speichern() {
    if (this._laeuft) return;
    this._laeuft = true;
    try {
      const regel = this._w.wiederholen;
      const { fehler, werte } = regel ? this._pruefeRegel(this._w) : this._pruefe(this._w);
      this._fehler = fehler;
      this._meldung = null;
      if (Object.keys(fehler).length) {
        const pflicht = this._pflicht(this._w);
        if (Object.keys(fehler).some((k) => !this._sichtbar(k, pflicht))) this._offen = true;
        await this.updateComplete;
        const ziel = this.renderRoot.querySelector('[aria-invalid="true"]');
        (ziel?.shadowRoot?.querySelector("input") ?? ziel)?.focus();
        return;
      }
      if (regel) {
        const { gebucht } = await this.api.befehl("regel_speichern", { werte });
        this.dispatchEvent(ereignis("ccp-gespeichert", { text: this.t.regel_angelegt.replace("{n}", gebucht) }));
        return;
      }
      if (this.eintrag) {
        const diff = this._unterschied(werte);
        if (Object.keys(diff).length === 0) {
          this.dispatchEvent(ereignis("ccp-geschlossen"));
          return;
        }
        await this.api.kostenpostenSpeichern(diff, this.eintrag.id);
        this.dispatchEvent(ereignis("ccp-gespeichert", { geaendert: true }));
        return;
      }
      const voll = { ...werte };
      for (const [k, v] of Object.entries(voll)) {
        if (v === null) delete voll[k];
      }
      if (this._unklar && (await this._schonGespeichert(voll))) {
        this._unklar = false;
        this.dispatchEvent(ereignis("ccp-gespeichert", {}));
        return;
      }
      await this.api.kostenpostenSpeichern(voll);
      this._unklar = false;
      this.dispatchEvent(ereignis("ccp-gespeichert", {}));
    } catch (err) {
      this._fehlerBehandeln(err);
    } finally {
      this._laeuft = false;
    }
  }

  /** Nach unklarem Ausgang: prüft, ob der Eintrag inzwischen gespeichert ist. */
  async _schonGespeichert(voll) {
    let liste;
    try {
      liste = await this.api.kostenposten(voll.fahrzeug_id);
    } catch {
      return false;
    }
    return liste.eintraege.some(
      (e) =>
        e.erstellt_von === this.benutzer &&
        e.datum === voll.datum &&
        e.kategorie === voll.kategorie &&
        e.bezeichnung === voll.bezeichnung &&
        e.betrag_cent === voll.betrag_cent,
    );
  }

  _fehlerBehandeln(err) {
    const code = err?.code;
    if (code === "verbindung") {
      this._unklar = true;
      this._meldung = { art: "alert", text: this.t.unklar_kosten };
    } else {
      this._meldung = { art: "alert", text: err?.text ?? this.t.fehler_intern };
    }
    if (code === "unauthorized") this.dispatchEvent(ereignis("ccp-unauthorized"));
    if (this.eintrag && (code === "unauthorized" || code === "not_found")) {
      this.dispatchEvent(ereignis("ccp-neuladen", { text: this._meldung.text }));
    }
  }

  /** Öffentlich für die Fußzeile des Dialogs. */
  speichere() {
    return this._speichern();
  }

  async _positionNeu() {
    const i = this._w.pos.length;
    if (i >= MAX_POSITIONEN) return;
    this._w = { ...this._w, pos: [...this._w.pos, { bezeichnung: "", betrag: "", material: "" }] };
    await this.updateComplete;
    this.renderRoot.querySelector(`#pos${i}-bezeichnung`).focus();
  }

  _positionWeg(i) {
    this._w = { ...this._w, pos: this._w.pos.filter((_p, k) => k !== i) };
    const rest = {};
    for (const [k, v] of Object.entries(this._fehler)) if (!/^p[bc]\d+$/.test(k)) rest[k] = v;
    this._fehler = rest;
  }

  _fahrzeugwahl(t) {
    const tag = heute(this.zeitzone);
    return html`<div class="feld ganz" tabindex="-1" aria-invalid=${this._fehler.fid ? "true" : nothing}>
      ${fahrzeugwahl({
        fahrzeuge: this.fahrzeuge.filter((f) => f.id === this._w.fid || !istInaktiv(f, tag)),
        gewaehlt: this._w.fid,
        bei: (id) => this._setze("fid", id),
        t,
        heute: tag,
      })}
      ${this._fehler.fid ? html`<span class="fehlertext">${t[this._fehler.fid]}</span>` : nothing}
    </div>`;
  }

  render() {
    const t = this.t;
    const w = this._w;
    const f = this._fehler;
    const fehlertext = (name) => (f[name] ? t[f[name]] : "");
    const pflicht = this._pflicht(w);
    const unterarten = [...this._unterarten(w)];
    if (w.unterart && !unterarten.includes(w.unterart)) unterarten.push(w.unterart);
    const mitPositionen = w.pos.length > 0 && !w.wiederholen;
    let summe = 0;
    for (const p of w.pos) summe += vorzeichenCent(p.betrag) ?? 0;

    const kmFeld = () =>
      eingabefeld({
        id: "km",
        label: t.kilometerstand,
        wert: w.km,
        modus: "numeric",
        pflicht: pflicht.has("km"),
        einheit: "km",
        fehler: fehlertext("km"),
        bei: (v) => this._setze("km", v),
      });
    const gespeichert = this.eintrag && (this.eintrag.leistung_von || this.eintrag.leistung_bis);
    const mitSchalter = MIT_ZEITRAUM.includes(w.kategorie) || (!!gespeichert && w.kategorie === this.eintrag.kategorie);
    const zeitraum = () => html`<div class="zeile">${eingabefeld({
        id: "leistung_von",
        label: t.von,
        art: "date",
        wert: w.leistung_von,
        fehler: fehlertext("leistung_von"),
        bei: (v) => this._setze("leistung_von", v),
      })}
      ${eingabefeld({
        id: "leistung_bis",
        label: t.bis,
        art: "date",
        wert: w.leistung_bis,
        fehler: fehlertext("leistung_bis"),
        bei: (v) => this._setze("leistung_bis", v),
      })}</div>`;
    const textFeld = (k) =>
      VORSCHLAGSFELDER.includes(k)
        ? html`<ccp-auswahlfeld
            art="frei"
            .sprache=${this.sprache}
            .beschriftung=${t[k]}
            .wert=${w[k]}
            .eintraege=${this._vorschlaege[k].map((x) => ({ schluessel: x, text: x }))}
            .fehlertext=${fehlertext(k)}
            .pflicht=${pflicht.has(k)}
            .optional=${pflicht.has(k) ? "" : t.optional}
            aria-invalid=${f[k] ? "true" : nothing}
            @input=${(e) => this._setze(k, e.composedPath()[0].value)}
            @ccp-geaendert=${(e) => this._setze(k, e.detail.wert)}
          ></ccp-auswahlfeld>`
        : eingabefeld({
            id: k,
            label: t[k],
            wert: w[k],
            zeilen: 3,
            pflicht: pflicht.has(k),
            fehler: fehlertext(k),
            bei: (v) => this._setze(k, v),
          });
    const draussen = (k) => pflicht.has(k);
    const materialPosition = (p, i) => html`<ccp-auswahlfeld
      art="frei"
      .sprache=${this.sprache}
      .beschriftung=${t.material_position}
      .wert=${p.material}
      .eintraege=${this._vorschlaege.material.map((x) => ({ schluessel: x, text: x }))}
      .optional=${t.optional}
      @input=${(e) => this._setzePosition(i, "material", e.composedPath()[0].value)}
      @ccp-geaendert=${(e) => this._setzePosition(i, "material", e.detail.wert)}
    ></ccp-auswahlfeld>`;
    const position = (p, i) => {
      const name = t.position_nr.replace("{nr}", i + 1);
      return html`<div class="position" role="group" aria-label=${name}>
        <div class="kopf">
          <span>${name}</span>
          <button
            type="button"
            class="knopf"
            aria-label=${t.position_entfernen_nr.replace("{nr}", i + 1)}
            @click=${() => this._positionWeg(i)}
          >
            ${t.entfernen}
          </button>
        </div>
        <div class="zeile">
          ${eingabefeld({
            id: `pos${i}-bezeichnung`,
            label: t.bezeichnung,
            wert: p.bezeichnung,
            pflicht: true,
            fehler: fehlertext(`pb${i}`),
            bei: (v) => this._setzePosition(i, "bezeichnung", v),
          })}
          ${eingabefeld({
            id: `pos${i}-betrag`,
            label: t.betrag,
            wert: p.betrag,
            modus: "text",
            pflicht: true,
            fehler: fehlertext(`pc${i}`),
            bei: (v) => this._setzePosition(i, "betrag", v),
          })}
        </div>
        ${materialPosition(p, i)}
      </div>`;
    };

    return html`<form class="formular" novalidate @submit=${(e) => e.preventDefault()}>
      ${this.eintrag ? nothing : this._fahrzeugwahl(t)}
      ${eingabefeld({
        id: "datum",
        label: t.datum,
        art: "date",
        wert: w.datum,
        pflicht: true,
        fehler: fehlertext("datum"),
        bei: (v) => this._setze("datum", v),
      })}
      ${schluesselfeld({
        id: "kategorie",
        label: t.kategorie,
        wert: w.kategorie,
        optionen: this._kategorien(),
        pflicht: true,
        fehler: fehlertext("kategorie"),
        bei: (v) => this._setzeKategorie(v),
      })}
      ${this._zeitraumHinweis ? html`<p class="hinweis ganz" role="status">${t.hinweis_zeitraum_entfernt}</p>` : nothing}
      ${unterarten.length
        ? keyed(
            w.kategorie,
            auswahlfeld({
              id: "unterart",
              label: t.unterart,
              wert: w.unterart,
              optionen: unterarten,
              pflicht: pflicht.has("unterart"),
              fehler: fehlertext("unterart"),
              bei: (v) => this._setze("unterart", v),
            }),
          )
        : nothing}
      ${eingabefeld({
        id: "bezeichnung",
        label: t.bezeichnung,
        wert: w.bezeichnung,
        pflicht: true,
        fehler: fehlertext("bezeichnung"),
        bei: (v) => this._setze("bezeichnung", v),
      })}
      ${mitPositionen
        ? nothing
        : eingabefeld({
            id: "betrag",
            label: t.betrag,
            wert: w.betrag,
            modus: "decimal",
            pflicht: true,
            fehler: fehlertext("betrag"),
            bei: (v) => this._setze("betrag", v),
          })}
      ${schluesselfeld({
        id: "art",
        label: t.art_betrag,
        wert: w.art,
        leer: false,
        optionen: [
          { wert: "ausgabe", text: t.art_ausgabe },
          { wert: "einnahme", text: t.art_einnahme },
        ],
        bei: (v) => this._setze("art", v),
      })}
      ${!this.eintrag && this.rechte?.verwalten
        ? html`<div class="schalterzelle ganz">
            ${schalterfeld({ label: t.wiederholen, an: w.wiederholen, bei: (v) => this._wiederholen(v) })}
          </div>`
        : nothing}
      ${w.wiederholen
        ? regelfelder({
            w,
            f: Object.fromEntries(["rhythmus", "monate", "faelligkeitstag", "ende", "modus"].map((k) => [k, f[k]])),
            t,
            sprache: this.sprache,
            bei: (k, v) => this._setze(k, v),
            info: this._info,
            umschalten: (k) => (this._info = { ...this._info, [k]: !this._info[k] }),
            mitZeitraum: MIT_ZEITRAUM.includes(w.kategorie),
            start: eingabefeld({
              id: "erste",
              label: t.erste_faelligkeit,
              art: "date",
              wert: w.erste ?? w.datum,
              pflicht: true,
              fehler: fehlertext("erste"),
              bei: (v) => this._setze("erste", v),
            }),
          })
        : html`${kmFeld()} ${TEXTFELDER.filter(draussen).map(textFeld)}`}
      <details ?hidden=${w.wiederholen} class="ganz" ?open=${this._offen} @toggle=${(e) => (this._offen = e.target.open)}>
        <summary>${symbol("winkel")}${t.bereich_kosten}</summary>
        <div class="inhalt">
          ${w.pos.map(position)}
          <button
            type="button"
            class="knopf hinzu"
            ?disabled=${w.pos.length >= MAX_POSITIONEN}
            @click=${() => this._positionNeu()}
          >
            ${t.position_hinzu}
          </button>
          ${mitPositionen
            ? eingabefeld({
                id: "betrag",
                label: t.summe_positionen,
                wert: betragText(summe),
                nurLesen: true,
                berechnet: true,
                fehler: fehlertext("betrag"),
                hinweis: betrag(summe, this.sprache),
                bei: () => {},
              })
            : nothing}
          ${mitSchalter
            ? schalterfeld({ label: t.zeitraum_schalter, an: w.zeitraum, bei: (v) => this._setze("zeitraum", v) })
            : nothing}
          ${mitSchalter && w.zeitraum ? zeitraum() : nothing}
          ${TEXTFELDER.filter((k) => !draussen(k)).map(textFeld)}
        </div>
      </details>
      ${this._meldung
        ? html`<p class="meldung" role="alert">${this._meldung.text}</p>`
        : nothing}
    </form>`;
  }
}

if (!customElements.get("ccp-kosten-formular")) customElements.define("ccp-kosten-formular", KostenFormular);
