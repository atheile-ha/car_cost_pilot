// Formular zum Erfassen und Ändern einer Tankung. Die Eingaben liegen in diesem Element,
// damit sie ein Neuladen der umgebenden Ansicht überstehen.
import { LitElement, html, nothing } from "../vendor/lit/lit-all.min.js";
import { formularstile, grundstile } from "../stile.js";
import { texte } from "../texte.js";
import { betrag, dezimal, zahl } from "../format.js";
import {
  betragZuCent,
  datumUhrzeitAus,
  dezimalText,
  fremdwaehrungZuCent,
  kilometer,
  mengeZuMl,
  zeitpunktAus,
} from "../eingabe.js";
import { auswahlfeld, eingabefeld, festText, mehrfachfeld, schalterfeld } from "../formular.js";

const MERKER = ["anzeige_geschaetzt", "km_geschaetzt", "tankinhalt_geschaetzt", "reset"];
const ZUKUNFT_MS = 10 * 60 * 1000;
const IN_DETAILS = ["datum", "uhrzeit", "sorte", "land", "waehrung", "tags", "kommentar"];

function ereignis(name, detail) {
  return new CustomEvent(name, { detail, bubbles: true, composed: true });
}

/** Vergleichbare Form eines Wertes: leer ist null, Zahlentexte werden Zahlen. */
function norm(wert) {
  if (wert === undefined || wert === "") return null;
  if (typeof wert === "string" && /^-?\d+(\.\d+)?$/.test(wert)) return Number(wert);
  return wert;
}

export class TankungFormular extends LitElement {
  static properties = {
    api: { attribute: false },
    sprache: {},
    fahrzeug: { attribute: false },
    auswahl: { attribute: false },
    tankungen: { attribute: false },
    zeitzone: {},
    rechte: { attribute: false },
    benutzer: {},
    narrow: { type: Boolean },
    eintrag: { attribute: false },
    _w: { state: true },
    _fehler: { state: true },
    _offen: { state: true },
    _laeuft: { state: true },
    _meldung: { state: true },
  };

  static styles = [grundstile, formularstile];

  constructor() {
    super();
    this._w = null;
    this._fehler = {};
    this._offen = false;
    this._laeuft = false;
    this._meldung = null;
    this._unklar = false;
    this._sorteHand = false;
    this._fid = null;
    this._eid = null;
    this._start = null;
  }

  get t() {
    return texte(this.sprache);
  }

  _zone() {
    return this.zeitzone || "UTC";
  }

  _jetzt() {
    return datumUhrzeitAus(new Date().toISOString(), this._zone()) ?? { datum: "", uhrzeit: "" };
  }

  _standardSorte() {
    return this.fahrzeug?.kraftstoffsorte_standard ?? "";
  }

  _leer() {
    const jetzt = this._jetzt();
    return {
      km: "",
      liter: "",
      preis: "",
      voll: true,
      anzeige: "",
      datum: jetzt.datum,
      uhrzeit: jetzt.uhrzeit,
      sorte: this._standardSorte(),
      land: "DE",
      waehrung: "EUR",
      original: "",
      kurs: "",
      tags: [],
      merker: [],
      kommentar: "",
    };
  }

  _ausEintrag(e) {
    const f = datumUhrzeitAus(e.zeitpunkt, this._zone()) ?? { datum: "", uhrzeit: "" };
    return {
      km: e.km === null || e.km === undefined ? "" : String(e.km),
      liter: festText(e.menge_ml, 3, ",", true),
      preis: festText(e.betrag_cent, 2, ","),
      voll: Number(e.voll) !== 0,
      anzeige: e.anzeige_verbrauch === null || e.anzeige_verbrauch === undefined ? "" : String(e.anzeige_verbrauch),
      datum: f.datum,
      uhrzeit: f.uhrzeit,
      sorte: e.kraftstoffsorte ?? "",
      land: e.land ?? "",
      waehrung: e.waehrung ?? "",
      original: e.original_betrag_cent === null || e.original_betrag_cent === undefined ? "" : festText(e.original_betrag_cent, 2, ","),
      kurs: e.kurs_eur === null || e.kurs_eur === undefined ? "" : String(e.kurs_eur),
      tags: [...(e.tags ?? [])],
      merker: [...(e.merker ?? [])],
      kommentar: e.kommentar ?? "",
    };
  }

  willUpdate() {
    const eid = this.eintrag?.id ?? null;
    if (this._w === null || eid !== this._eid) {
      this._eid = eid;
      this._w = this.eintrag ? this._ausEintrag(this.eintrag) : this._leer();
      this._start = { datum: this._w.datum, uhrzeit: this._w.uhrzeit };
      this._fid = this.fahrzeug?.id ?? null;
      this._fehler = {};
      this._meldung = null;
      this._sorteHand = false;
      return;
    }
    const fid = this.fahrzeug?.id ?? null;
    if (fid !== this._fid) {
      this._fid = fid;
      if (!this._sorteHand && !this.eintrag) this._w = { ...this._w, sorte: this._standardSorte() };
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

  _pflichtfelder() {
    return new Set(this.fahrzeug?.pflichtfelder?.tankung ?? []);
  }

  /** Prüft die Eingaben; liefert Fehlerschlüssel je Feld und die gültigen Werte. */
  _pruefe(w) {
    const pflicht = this._pflichtfelder();
    const fehler = {};
    const werte = {};
    const fremd = !!w.waehrung && w.waehrung !== "EUR";

    const km = kilometer(w.km);
    if (km === null) fehler.km = w.km === "" ? "fehler_pflicht" : "fehler_km";
    else werte.km = km;

    const ml = mengeZuMl(w.liter);
    if (ml === null || ml < 1 || ml > 999999) fehler.liter = w.liter === "" ? "fehler_pflicht" : "fehler_liter";
    else werte.menge_ml = ml;

    if (fremd) {
      const orig = betragZuCent(w.original);
      const kurs = dezimalText(w.kurs, 6);
      if (orig === null) fehler.original = w.original === "" ? "fehler_pflicht" : "fehler_preis";
      if (kurs === null) fehler.kurs = w.kurs === "" ? "fehler_pflicht" : "fehler_kurs";
      if (orig !== null && kurs !== null) {
        const summe = fremdwaehrungZuCent(orig, kurs);
        if (summe === null || summe > 9999999) fehler.kurs = "fehler_kurs";
        else {
          werte.betrag_cent = summe;
          werte.original_betrag_cent = orig;
          werte.kurs_eur = kurs;
        }
      }
    } else {
      const cent = betragZuCent(w.preis);
      if (cent === null || cent > 9999999) fehler.preis = w.preis === "" ? "fehler_pflicht" : "fehler_preis";
      else {
        werte.betrag_cent = cent;
        werte.original_betrag_cent = null;
        werte.kurs_eur = null;
      }
    }

    werte.voll = w.voll ? 1 : 0;

    if (w.anzeige === "") {
      if (pflicht.has("anzeige_verbrauch")) fehler.anzeige = "fehler_pflicht";
      werte.anzeige_verbrauch = null;
    } else {
      const a = dezimalText(w.anzeige, 2);
      if (a === null) fehler.anzeige = "fehler_anzeige";
      else werte.anzeige_verbrauch = a;
    }

    if (w.datum === "") fehler.datum = "fehler_pflicht";
    else if (w.uhrzeit === "") fehler.uhrzeit = "fehler_pflicht";
    else {
      const z = zeitpunktAus(w.datum, w.uhrzeit, this._zone());
      if (z === null) fehler.uhrzeit = "fehler_uhrzeit";
      else if (Date.parse(z) > Date.now() + ZUKUNFT_MS) fehler.uhrzeit = "fehler_zukunft";
      else werte.zeitpunkt = z;
    }

    if (w.sorte === "") {
      if (pflicht.has("kraftstoffsorte")) fehler.sorte = "fehler_pflicht";
      werte.kraftstoffsorte = null;
    } else werte.kraftstoffsorte = w.sorte;

    const leerErlaubt = (name, start) => !!this.eintrag && (start ?? "") === "";
    const land = w.land.trim().toUpperCase();
    if (land === "" && leerErlaubt("land", this.eintrag?.land)) werte.land = null;
    else if (!/^[A-Z]{2}$/.test(land)) fehler.land = land === "" ? "fehler_pflicht" : "fehler_land";
    else werte.land = land;

    const wk = w.waehrung.trim().toUpperCase();
    if (wk === "" && leerErlaubt("waehrung", this.eintrag?.waehrung)) werte.waehrung = null;
    else if (!/^[A-Z]{3}$/.test(wk)) fehler.waehrung = wk === "" ? "fehler_pflicht" : "fehler_waehrung";
    else werte.waehrung = wk;

    if (pflicht.has("tags") && w.tags.length === 0) fehler.tags = "fehler_pflicht";
    werte.tags = [...w.tags];
    werte.merker = MERKER.filter((m) => w.merker.includes(m));

    if (w.kommentar.length > 2000) fehler.kommentar = "fehler_kommentar";
    else if (w.kommentar.trim() === "") {
      if (pflicht.has("kommentar")) fehler.kommentar = "fehler_pflicht";
      werte.kommentar = null;
    } else werte.kommentar = w.kommentar;

    return { fehler, werte };
  }

  /** Nur geänderte Felder gegenüber dem bearbeiteten Eintrag. */
  _unterschied(werte) {
    const e = this.eintrag;
    const w = this._w;
    const gleich = (a, b) => JSON.stringify(norm(a ?? null)) === JSON.stringify(norm(b ?? null));
    const diff = {};
    const fremdUnveraendert =
      werte.original_betrag_cent !== null &&
      gleich(werte.original_betrag_cent, e.original_betrag_cent) &&
      gleich(werte.kurs_eur, e.kurs_eur);
    for (const [k, v] of Object.entries(werte)) {
      if (k === "zeitpunkt") {
        if (w.datum === this._start.datum && w.uhrzeit === this._start.uhrzeit) continue;
        diff[k] = v;
      } else if (k === "betrag_cent" && fremdUnveraendert) continue;
      else if (k === "tags" || k === "merker") {
        if (JSON.stringify([...(e[k] ?? [])].sort()) !== JSON.stringify([...v].sort())) diff[k] = v;
      } else if (k === "voll") {
        if (Number(e.voll) !== v) diff[k] = v;
      } else if (!gleich(v, e[k])) diff[k] = v;
    }
    return diff;
  }

  async _speichern() {
    if (this._laeuft) return;
    this._laeuft = true;
    try {
      const { fehler, werte } = this._pruefe(this._w);
      this._fehler = fehler;
      this._meldung = null;
      if (Object.keys(fehler).length) {
        if (Object.keys(fehler).some((k) => IN_DETAILS.includes(k) && !this._sichtbar(k))) this._offen = true;
        await this.updateComplete;
        this.renderRoot.querySelector('[aria-invalid="true"]')?.focus();
        return;
      }
      if (this.eintrag) {
        const diff = this._unterschied(werte);
        if (Object.keys(diff).length === 0) {
          this.dispatchEvent(ereignis("ccp-geschlossen"));
          return;
        }
        await this.api.tankungSpeichern(diff, this.eintrag.id);
        this.dispatchEvent(ereignis("ccp-gespeichert", { eintrag: { ...this.eintrag, ...diff }, geaendert: true }));
        return;
      }
      const voll = { fahrzeug_id: this.fahrzeug.id, ...werte };
      for (const k of ["original_betrag_cent", "kurs_eur", "anzeige_verbrauch", "kraftstoffsorte", "kommentar"]) {
        if (voll[k] === null) delete voll[k];
      }
      if (this._unklar && (await this._schonGespeichert(voll))) {
        this._unklar = false;
        this._erfolg(voll);
        return;
      }
      await this.api.tankungSpeichern(voll);
      this._unklar = false;
      this._erfolg(voll);
    } catch (err) {
      this._fehlerBehandeln(err);
    } finally {
      this._laeuft = false;
    }
  }

  _sichtbar(name) {
    const pflicht = this._pflichtfelder();
    if (name === "sorte") return pflicht.has("kraftstoffsorte");
    return pflicht.has(name);
  }

  /** Nach unklarem Ausgang: prüft, ob der Eintrag inzwischen gespeichert ist. */
  async _schonGespeichert(voll) {
    let liste;
    try {
      liste = await this.api.tankungen(this.fahrzeug.id);
    } catch {
      return false;
    }
    const zeit = Date.parse(voll.zeitpunkt);
    return (liste?.eintraege ?? []).some(
      (e) =>
        e.erstellt_von === this.benutzer &&
        Date.parse(e.zeitpunkt) === zeit &&
        e.km === voll.km &&
        e.menge_ml === voll.menge_ml &&
        e.betrag_cent === voll.betrag_cent,
    );
  }

  _erfolg(voll) {
    const ml = dezimal(voll.menge_ml / 1000, 2, 3, this.sprache);
    this._meldung = {
      art: "status",
      text: `${this.t.gespeichert}: ${ml} l, ${betrag(voll.betrag_cent, this.sprache)}, ${zahl(voll.km, this.sprache)} km`,
    };
    const neu = this._leer();
    this._w = {
      ...neu,
      sorte: this._sorteHand ? this._w.sorte : neu.sorte,
      land: this._w.land,
      waehrung: this._w.waehrung,
    };
    this._fehler = {};
    this.dispatchEvent(ereignis("ccp-gespeichert", { eintrag: { ...voll, erstellt_von: this.benutzer } }));
  }

  _fehlerBehandeln(err) {
    const code = err?.code;
    if (code === "verbindung") {
      this._unklar = true;
      this._meldung = { art: "alert", text: this.t.unklar };
    } else {
      this._meldung = { art: "alert", text: err?.text ?? this.t.fehler_intern };
    }
    if (code === "unauthorized") this.dispatchEvent(ereignis("ccp-unauthorized"));
    if (this.eintrag && (code === "unauthorized" || code === "not_found")) {
      this.dispatchEvent(ereignis("ccp-neuladen", { text: this._meldung.text }));
    }
  }

  _abbrechen() {
    this.dispatchEvent(ereignis("ccp-geschlossen"));
  }

  /** Hinweise zu gültigen Werten; sie blockieren nie. */
  _hinweise(werte) {
    const t = this.t;
    const h = {};
    if (werte.menge_ml !== undefined && werte.betrag_cent !== undefined) {
      const je = dezimal((werte.betrag_cent * 10) / werte.menge_ml, 3, 3, this.sprache);
      h.preis = `${t.hinweis_je_liter}: ${je} €/l`;
    }
    const grenze = this.fahrzeug?.tankvolumen_ml;
    if (werte.menge_ml !== undefined && Number.isFinite(grenze) && grenze > 0 && werte.menge_ml > grenze) {
      h.liter = t.hinweis_menge;
    }
    if (werte.km !== undefined && werte.zeitpunkt !== undefined) {
      const zeit = Date.parse(werte.zeitpunkt);
      const eigene = (this.tankungen ?? []).filter((e) => e.id !== this.eintrag?.id);
      const davor = eigene.filter((e) => Date.parse(e.zeitpunkt) < zeit).sort((a, b) => Date.parse(b.zeitpunkt) - Date.parse(a.zeitpunkt))[0];
      const danach = eigene.filter((e) => Date.parse(e.zeitpunkt) > zeit).sort((a, b) => Date.parse(a.zeitpunkt) - Date.parse(b.zeitpunkt))[0];
      if (davor && werte.km < davor.km) h.km = t.hinweis_km_unter;
      else if (danach && werte.km > danach.km) h.km = t.hinweis_km_ueber;
    }
    return h;
  }

  render() {
    if (this._w === null) return nothing;
    const t = this.t;
    const w = this._w;
    const f = this._fehler;
    const fehlertext = (name) => (f[name] ? t[f[name]] : "");
    const pflicht = this._pflichtfelder();
    const { werte } = this._pruefe(w);
    const h = this._hinweise(werte);
    const fremd = !!w.waehrung && w.waehrung !== "EUR";
    const sorten = [...(this.auswahl?.kraftstoffsorten ?? [])];
    if (w.sorte && !sorten.includes(w.sorte)) sorten.push(w.sorte);
    const tags = [...(this.auswahl?.tags ?? [])];
    for (const x of w.tags) if (!tags.includes(x)) tags.push(x);

    const sorteFeld = () =>
      auswahlfeld({
        id: "sorte",
        label: t.kraftstoffsorte,
        wert: w.sorte,
        optionen: sorten,
        pflicht: pflicht.has("kraftstoffsorte"),
        fehler: fehlertext("sorte"),
        bei: (v) => {
          this._sorteHand = true;
          this._setze("sorte", v);
        },
      });
    const tagsFeld = () =>
      mehrfachfeld({
        id: "tags",
        label: t.tags,
        gewaehlt: w.tags,
        optionen: tags,
        pflicht: pflicht.has("tags"),
        fehler: fehlertext("tags"),
        bei: (v) => this._setze("tags", v),
      });
    const kommentarFeld = () =>
      eingabefeld({
        id: "kommentar",
        label: t.kommentar,
        wert: w.kommentar,
        zeilen: 3,
        pflicht: pflicht.has("kommentar"),
        fehler: fehlertext("kommentar"),
        bei: (v) => this._setze("kommentar", v),
      });

    const preisTeil = fremd
      ? html`${eingabefeld({
          id: "original",
          label: t.originalbetrag,
          wert: w.original,
          modus: "decimal",
          pflicht: true,
          fehler: fehlertext("original"),
          bei: (v) => this._setze("original", v),
        })}
        ${eingabefeld({
          id: "kurs",
          label: t.kurs,
          wert: w.kurs,
          modus: "decimal",
          pflicht: true,
          fehler: fehlertext("kurs"),
          bei: (v) => this._setze("kurs", v),
        })}
        <p class="feld">
          ${t.gesamtpreis}:
          ${werte.betrag_cent !== undefined ? dezimal(werte.betrag_cent / 100, 2, 2, this.sprache) : nothing}
          ${h.preis ? html`<span class="hinweis">${h.preis}</span>` : nothing}
        </p>`
      : eingabefeld({
          id: "preis",
          label: t.gesamtpreis,
          wert: w.preis,
          modus: "decimal",
          pflicht: true,
          fehler: fehlertext("preis"),
          hinweis: h.preis,
          bei: (v) => this._setze("preis", v),
        });

    return html`<form class="formular" novalidate @submit=${(e) => e.preventDefault()}>
      ${eingabefeld({
        id: "km",
        label: t.kilometerstand,
        wert: w.km,
        modus: "numeric",
        pflicht: true,
        fehler: fehlertext("km"),
        hinweis: h.km,
        bei: (v) => this._setze("km", v),
      })}
      ${eingabefeld({
        id: "liter",
        label: t.liter,
        wert: w.liter,
        modus: "decimal",
        pflicht: true,
        fehler: fehlertext("liter"),
        hinweis: h.liter,
        bei: (v) => this._setze("liter", v),
      })}
      ${preisTeil}
      ${schalterfeld({ label: t.vollgetankt, an: w.voll, bei: (v) => this._setze("voll", v) })}
      ${eingabefeld({
        id: "anzeige",
        label: t.anzeigeverbrauch,
        wert: w.anzeige,
        modus: "decimal",
        pflicht: pflicht.has("anzeige_verbrauch"),
        fehler: fehlertext("anzeige"),
        bei: (v) => this._setze("anzeige", v),
      })}
      ${pflicht.has("kraftstoffsorte") ? sorteFeld() : nothing}
      ${pflicht.has("tags") ? tagsFeld() : nothing}
      ${pflicht.has("kommentar") ? kommentarFeld() : nothing}
      <details ?open=${this._offen} @toggle=${(e) => (this._offen = e.target.open)}>
        <summary>${t.weitere_angaben}</summary>
        ${eingabefeld({
          id: "datum",
          label: t.datum,
          art: "date",
          wert: w.datum,
          fehler: fehlertext("datum"),
          bei: (v) => this._setze("datum", v),
        })}
        ${eingabefeld({
          id: "uhrzeit",
          label: t.uhrzeit,
          art: "time",
          wert: w.uhrzeit,
          fehler: fehlertext("uhrzeit"),
          bei: (v) => this._setze("uhrzeit", v),
        })}
        ${pflicht.has("kraftstoffsorte") ? nothing : sorteFeld()}
        ${eingabefeld({
          id: "land",
          label: t.land,
          wert: w.land,
          fehler: fehlertext("land"),
          bei: (v) => this._setze("land", v.toUpperCase()),
        })}
        ${eingabefeld({
          id: "waehrung",
          label: t.waehrung,
          wert: w.waehrung,
          fehler: fehlertext("waehrung"),
          bei: (v) => this._setze("waehrung", v.toUpperCase()),
        })}
        ${pflicht.has("tags") ? nothing : tagsFeld()}
        ${MERKER.map((m) =>
          schalterfeld({
            label: t.merker[m],
            an: w.merker.includes(m),
            bei: (an) => this._setze("merker", an ? [...this._w.merker, m] : this._w.merker.filter((x) => x !== m)),
          }),
        )}
        ${pflicht.has("kommentar") ? nothing : kommentarFeld()}
      </details>
      ${this._meldung
        ? html`<p class="meldung" role=${this._meldung.art === "alert" ? "alert" : "status"}>${this._meldung.text}</p>`
        : nothing}
      <div class="aktionen">
        <button type="button" ?disabled=${this._laeuft} @click=${this._speichern}>${t.speichern}</button>
        ${this.eintrag ? html`<button type="button" @click=${this._abbrechen}>${t.abbrechen}</button>` : nothing}
      </div>
    </form>`;
  }
}

if (!customElements.get("ccp-tankung-formular")) customElements.define("ccp-tankung-formular", TankungFormular);
