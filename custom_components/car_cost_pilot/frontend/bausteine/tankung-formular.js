// Formular zum Erfassen und Ändern einer Tankung. Die Eingaben liegen in diesem Element,
// damit sie ein Neuladen der umgebenden Ansicht überstehen.
import { LitElement, css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { formularstile, grundstile, knoepfe } from "../stile.js";
import { symbol } from "../symbole.js";
import { texte } from "../texte.js";
import { betrag, datum, dezimal, zahl } from "../format.js";
import {
  betragZuCent,
  datumUhrzeitAus,
  dezimalText,
  fremdwaehrungZuCent,
  kilometer,
  mengeZuMl,
  zeitpunktAus,
} from "../eingabe.js";
import { auswahlfeld, eingabefeld, festText, schalterfeld } from "../formular.js";
import { laenderEintraege, waehrungsEintraege } from "../laender.js";
import "./auswahlfeld.js";

const ZUKUNFT_MS = 10 * 60 * 1000;
const IN_DETAILS = ["land", "waehrung", "tags", "kommentar"];

function ereignis(name, detail) {
  return new CustomEvent(name, { detail, bubbles: true, composed: true });
}

/** Vergleichbare Form eines Wertes: leer ist null, Zahlentexte werden Zahlen. */
function norm(wert) {
  if (typeof wert === "string" && /^-?\d+(\.\d+)?$/.test(wert)) return Number(wert);
  return wert;
}

/** Gesamtpreis in Cent aus Menge (ml) und Preis je Liter (Tausendstel), kaufmännisch gerundet. */
const gesamtAus = (ml, promille) => Number((BigInt(ml) * BigInt(promille) + 5000n) / 10000n);
/** Preis je Liter (Tausendstel) aus Gesamtpreis in Cent und Menge (ml), kaufmännisch gerundet. */
const jeAus = (cent, ml) => Number((BigInt(cent) * 10000n + BigInt(ml) / 2n) / BigInt(ml));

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
    schmal: { type: Boolean, reflect: true },
    imDialog: { type: Boolean },
    eintrag: { attribute: false },
    _w: { state: true },
    _fehler: { state: true },
    _offen: { state: true },
    _info: { state: true },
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
      .mit-info {
        display: flex;
        align-items: flex-start;
        gap: 4px;
      }
      .mit-info .feld {
        flex: 1;
      }
      /* Auf Höhe des Eingabefelds unter der Beschriftung */
      .mit-info .symbolknopf {
        height: 44px;
        margin-top: 23px;
        font-size: 18px;
      }
      #anzeige-info {
        margin: 4px 0 0;
      }
      .paar {
        display: flex;
        flex-direction: column;
        gap: 4px;
        min-width: 0;
      }
      .paar-felder {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 8px;
        align-items: end;
      }
    `,
  ];

  constructor() {
    super();
    this._w = null;
    this._fehler = {};
    this._offen = false;
    this._info = false;
    this._laeuft = false;
    this._meldung = null;
    this._unklar = false;
    this._sorteHand = false;
    this._fid = null;
    this._eid = null;
    this._start = null;
    this._anfang = null;
  }

  get t() {
    return texte(this.sprache);
  }

  /** Wurde seit dem Öffnen etwas geändert? */
  get geaendert() {
    return JSON.stringify(this._w) !== this._anfang;
  }

  _jetzt() {
    return datumUhrzeitAus(new Date().toISOString(), this.zeitzone);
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
      je: "",
      fuehrend: "gesamt",
      voll: true,
      vorher: "",
      fuellstand: "",
      adblue: false,
      adblueMenge: "",
      adblueBetrag: "",
      anzeige: "",
      datum: jetzt.datum,
      uhrzeit: jetzt.uhrzeit,
      sorte: this._standardSorte(),
      land: this.auswahl.vorgaben?.land ?? "DE",
      waehrung: this.auswahl.vorgaben?.waehrung ?? "EUR",
      // null: noch nichts eingegeben, der zuletzt verwendete Kurs der Währung gilt.
      kurs: null,
      tags: [],
      kommentar: "",
    };
  }

  _ausEintrag(e) {
    const f = datumUhrzeitAus(e.zeitpunkt, this.zeitzone);
    const fremd = e.original_betrag_cent !== null && e.original_betrag_cent !== undefined;
    return {
      km: e.km === null || e.km === undefined ? "" : String(e.km),
      liter: festText(e.menge_ml, 3, ",", true),
      preis: festText(fremd ? e.original_betrag_cent : e.betrag_cent, 2, ","),
      je: "",
      fuehrend: "gesamt",
      voll: Number(e.voll) !== 0,
      vorher: e.fuellstand_vorher_prozent == null ? "" : String(e.fuellstand_vorher_prozent),
      fuellstand: e.fuellstand_prozent == null ? "" : String(e.fuellstand_prozent),
      adblue: false,
      adblueMenge: "",
      adblueBetrag: "",
      anzeige: e.anzeige_verbrauch == null ? "" : String(e.anzeige_verbrauch),
      datum: f.datum,
      uhrzeit: f.uhrzeit,
      sorte: e.kraftstoffsorte ?? "",
      land: e.land ?? "",
      waehrung: e.waehrung ?? "",
      kurs: e.kurs_eur === null || e.kurs_eur === undefined ? null : String(e.kurs_eur),
      tags: [...(e.tags ?? [])],
      kommentar: e.kommentar ?? "",
    };
  }

  updated(geaendert) {
    if (geaendert.has("_laeuft")) this.dispatchEvent(new CustomEvent("laeuft", { detail: this._laeuft, bubbles: true, composed: true }));
  }

  willUpdate() {
    const eid = this.eintrag?.id ?? null;
    if (this._w === null || eid !== this._eid) {
      this._eid = eid;
      this._w = this.eintrag ? this._ausEintrag(this.eintrag) : this._leer();
      this._anfang = JSON.stringify(this._w);
      this._start = { datum: this._w.datum, uhrzeit: this._w.uhrzeit };
      this._fid = this.fahrzeug?.id;
      this._fehler = {};
      this._meldung = null;
      this._sorteHand = false;
      return;
    }
    const fid = this.fahrzeug?.id;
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

  /** Das zuletzt bearbeitete Preisfeld führt; das andere folgt daraus und der Menge. */
  _setzePreis(feld, wert) {
    this._w = { ...this._w, [feld]: wert, fuehrend: feld === "preis" ? "gesamt" : "je" };
    if (this._fehler.preis || this._fehler.je) {
      const rest = { ...this._fehler };
      delete rest.preis;
      delete rest.je;
      this._fehler = rest;
    }
  }

  _pflichtfelder() {
    return new Set(this.fahrzeug?.pflichtfelder?.tankung ?? []);
  }

  /** Jüngste gespeicherte Tankung des Fahrzeugs in dieser Währung mit Kurs, sonst undefined. */
  _letzterKurs(waehrung) {
    return this.tankungen
      .filter((e) => e.waehrung === waehrung && e.kurs_eur != null)
      .sort((a, b) => Date.parse(b.zeitpunkt) - Date.parse(a.zeitpunkt))[0];
  }

  /** Der geltende Kurs als Text: die Eingabe, sonst der zuletzt verwendete. */
  _kurs(w) {
    return w.kurs ?? String(this._letzterKurs(w.waehrung)?.kurs_eur ?? "");
  }

  _setzeWaehrung(waehrung) {
    this._setze("kurs", null);
    this._setze("waehrung", waehrung);
  }

  /** Menge (ml), Gesamtpreis (Cent) und Preis je Liter (Tausendstel); ungültige oder fehlende Werte sind null. */
  _preise(w) {
    const m = mengeZuMl(w.liter);
    const ml = m !== null && m >= 1 && m <= 999999 ? m : null;
    let cent = null;
    let je = null;
    if (w.fuehrend === "gesamt") {
      cent = betragZuCent(w.preis);
      if (cent !== null && ml !== null) je = jeAus(cent, ml);
    } else {
      const pm = mengeZuMl(w.je);
      je = pm !== null && pm >= 1 && pm <= 99999 ? pm : null;
      if (je !== null && ml !== null) cent = gesamtAus(ml, je);
    }
    return { ml, cent, je };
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

    const { ml, cent } = this._preise(w);
    if (ml === null) fehler.liter = w.liter === "" ? "fehler_pflicht" : "fehler_liter";
    else werte.menge_ml = ml;

    const fuehrt = w.fuehrend === "gesamt" ? "preis" : "je";
    const gegeben = w[fuehrt];
    if (gegeben === "") fehler.preis = "fehler_pflicht";
    else if (ml !== null || fuehrt === "preis") {
      if (cent === null || cent > 9999999) fehler[fuehrt] = fuehrt === "preis" ? "fehler_preis" : "fehler_je_liter";
    } else if (mengeZuMl(w.je) === null || mengeZuMl(w.je) > 99999 || mengeZuMl(w.je) < 1) fehler.je = "fehler_je_liter";

    let kurs = null;
    if (fremd) {
      const text = this._kurs(w);
      kurs = dezimalText(text, 6);
      if (kurs === null || Number(kurs) === 0) fehler.kurs = text === "" ? "fehler_pflicht" : "fehler_kurs";
    }
    if (cent !== null && cent <= 9999999 && !fehler.preis && !fehler.je) {
      if (!fremd) {
        werte.betrag_cent = cent;
        werte.original_betrag_cent = null;
        werte.kurs_eur = null;
      } else if (!fehler.kurs) {
        const summe = fremdwaehrungZuCent(cent, kurs);
        if (summe === null || summe > 9999999) fehler.kurs = "fehler_kurs";
        else {
          werte.betrag_cent = summe;
          werte.original_betrag_cent = cent;
          werte.kurs_eur = kurs;
        }
      }
    }

    werte.voll = w.voll ? 1 : 0;
    const prozent = (text) => (/^\d{1,3}$/.test(text) ? Number(text) : -1);
    werte.fuellstand_vorher_prozent = null;
    werte.fuellstand_prozent = null;
    if (!w.voll && w.fuellstand !== "") {
      const p = prozent(w.fuellstand);
      if (p < 1 || p > 100) fehler.fuellstand = "fehler_fuellstand";
      else werte.fuellstand_prozent = p;
    }
    if (!w.voll && w.vorher !== "") {
      const p = prozent(w.vorher);
      if (p < 0 || p > 99) fehler.vorher = "fehler_fuellstand_vorher";
      else if (werte.fuellstand_prozent !== null && p >= werte.fuellstand_prozent) fehler.vorher = "fehler_vorher_nachher";
      else werte.fuellstand_vorher_prozent = p;
    }

    if (!w.voll) {
      // Teilbetankung: kein Bordcomputer-Wert. Ein alter Teil-Datensatz bleibt unberührt.
      if (!this.eintrag || Number(this.eintrag.voll) !== 0) werte.anzeige_verbrauch = null;
    } else if (w.anzeige === "") {
      if (pflicht.has("anzeige_verbrauch")) fehler.anzeige = "fehler_pflicht";
      werte.anzeige_verbrauch = null;
    } else {
      const a = dezimalText(w.anzeige, 2);
      if (a === null) fehler.anzeige = "fehler_anzeige";
      else werte.anzeige_verbrauch = a;
    }

    if (w.adblue) {
      const am = mengeZuMl(w.adblueMenge);
      if (am === null || am < 1 || am > 999999) fehler.adblueMenge = w.adblueMenge === "" ? "fehler_pflicht" : "fehler_liter";
      const ab = betragZuCent(w.adblueBetrag);
      if (ab === null || ab > 9999999) fehler.adblueBetrag = w.adblueBetrag === "" ? "fehler_pflicht" : "fehler_preis";
      if (!fehler.adblueMenge && !fehler.adblueBetrag) werte.adblue = { menge_ml: am, betrag_cent: ab };
    }

    if (w.datum === "") fehler.datum = "fehler_pflicht";
    else if (w.uhrzeit === "") fehler.uhrzeit = "fehler_pflicht";
    else {
      const z = zeitpunktAus(w.datum, w.uhrzeit, this.zeitzone);
      if (z === null) fehler.uhrzeit = "fehler_uhrzeit";
      else if (Date.parse(z) > Date.now() + ZUKUNFT_MS) fehler.uhrzeit = "fehler_zukunft";
      else werte.zeitpunkt = z;
    }

    if (w.sorte === "") {
      if (pflicht.has("kraftstoffsorte")) fehler.sorte = "fehler_pflicht";
      werte.kraftstoffsorte = null;
    } else werte.kraftstoffsorte = w.sorte;

    // Aus der Auswahlliste kommen nur Codes; leer ist nur ein alter Datensatz ohne Angabe.
    werte.land = w.land || null;
    werte.waehrung = w.waehrung || null;

    if (pflicht.has("tags") && w.tags.length === 0) fehler.tags = "fehler_pflicht";
    werte.tags = [...w.tags];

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
      else if (k === "tags") {
        if (JSON.stringify([...(e[k] ?? [])].sort()) !== JSON.stringify([...v].sort())) diff[k] = v;
      } else if (k === "voll") {
        if (Number(e.voll) !== v) diff[k] = v;
      } else if (!gleich(v, e[k])) diff[k] = v;
    }
    return diff;
  }

  /** Öffentlich für die Fußzeile des Dialogs. */
  speichere() {
    return this._speichern();
  }

  async _speichern() {
    if (this._laeuft) return;
    this._laeuft = true;
    try {
      this._meldung = null;
      if (!this.fahrzeug) {
        this._meldung = { art: "alert", text: this.t.fahrzeug_waehlen };
        return;
      }
      const { fehler, werte } = this._pruefe(this._w);
      this._fehler = fehler;
      if (Object.keys(fehler).length) {
        if (Object.keys(fehler).some((k) => IN_DETAILS.includes(k) && !this._sichtbar(k))) this._offen = true;
        await this.updateComplete;
        const falsch = this.renderRoot.querySelector('[aria-invalid="true"]');
        (falsch?.shadowRoot?.querySelector("input") ?? falsch)?.focus();
        return;
      }
      const { adblue, ...ohneAdblue } = werte;
      if (this.eintrag) {
        const diff = this._unterschied(ohneAdblue);
        if (Object.keys(diff).length === 0) {
          this.dispatchEvent(ereignis("ccp-geschlossen"));
          return;
        }
        await this.api.tankungSpeichern(diff, this.eintrag.id);
        this.dispatchEvent(ereignis("ccp-gespeichert", { eintrag: { ...this.eintrag, ...diff }, geaendert: true }));
        return;
      }
      const voll = { fahrzeug_id: this.fahrzeug.id, ...ohneAdblue };
      for (const k of ["original_betrag_cent", "kurs_eur", "anzeige_verbrauch", "kraftstoffsorte", "kommentar", "fuellstand_prozent", "fuellstand_vorher_prozent", "land", "waehrung"]) {
        if (voll[k] === null) delete voll[k];
      }
      if (this._unklar && (await this._schonGespeichert(voll))) {
        this._unklar = false;
        this._erfolg(voll);
        return;
      }
      await this.api.tankungSpeichern(voll, undefined, adblue);
      this._unklar = false;
      this._erfolg(voll);
    } catch (err) {
      this._fehlerBehandeln(err);
    } finally {
      this._laeuft = false;
    }
  }

  /** Felder, die nur im aufklappbaren Bereich stehen, solange das Profil sie nicht verlangt. */
  _sichtbar(name) {
    return this._pflichtfelder().has(name);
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

  /** Mengeneinheit des Kraftstoffs: Gase in kg, alles andere in L. */
  _einheit() {
    return ["cng", "lng"].includes(this.fahrzeug?.kraftstoffart) ? "kg" : "L";
  }

  /** Hinweise zu gültigen Werten; sie blockieren nie. */
  _hinweise(werte) {
    const t = this.t;
    const h = {};
    const grenze = this.fahrzeug?.tankvolumen_ml;
    if (werte.menge_ml !== undefined && Number.isFinite(grenze) && grenze > 0 && werte.menge_ml > grenze) {
      h.liter = t.hinweis_menge;
    }
    if (werte.km !== undefined && werte.zeitpunkt !== undefined) {
      const zeit = Date.parse(werte.zeitpunkt);
      const eigene = this.tankungen.filter((e) => e.id !== this.eintrag?.id);
      const davor = eigene.filter((e) => Date.parse(e.zeitpunkt) < zeit).sort((a, b) => Date.parse(b.zeitpunkt) - Date.parse(a.zeitpunkt))[0];
      const danach = eigene.filter((e) => Date.parse(e.zeitpunkt) > zeit).sort((a, b) => Date.parse(a.zeitpunkt) - Date.parse(b.zeitpunkt))[0];
      if (davor && werte.km < davor.km) h.km = `${t.hinweis_km_unter} ${t.km_letzter.replace("{km}", zahl(davor.km, this.sprache))}`;
      else if (danach && werte.km > danach.km) h.km = t.hinweis_km_ueber;
      else if (davor) h.km = `${zahl(werte.km - davor.km, this.sprache)} ${t.km_seit}`;
      if (davor && davor.voll && this._w.voll && werte.menge_ml > 0 && werte.km > davor.km) {
        const verbrauch = (werte.menge_ml / 10 / (werte.km - davor.km));
        h.verbrauch = t.verbrauch_errechnet.replace("{wert}", dezimal(verbrauch, 1, 1, this.sprache)).replace("{einheit}", this._einheit());
      }
    }
    const volumen = this.fahrzeug?.tankvolumen_ml;
    const { fuellstand_vorher_prozent: vor, fuellstand_prozent: nach, menge_ml: ml } = werte;
    if (vor !== null && nach !== null && ml !== undefined && volumen > 0) {
      const erwartet = (volumen * (nach - vor)) / 100;
      if (erwartet >= 5000 && Math.abs(ml - erwartet) * 4 > erwartet) {
        h.menge_fuellstand = t.hinweis_fuellstand_menge.replace("{liter}", dezimal(erwartet / 1000, 0, 1, this.sprache));
      }
    }
    return h;
  }

  _fuellstandPaar(w, hinweis, fehlertext) {
    const t = this.t;
    const feld = (id, name, label) =>
      eingabefeld({
        id,
        label,
        wert: w[name],
        modus: "numeric",
        einheit: "%",
        fehler: fehlertext(name),
        bei: (v) => this._setze(name, v),
      });
    return html`<div class="paar">
      <div class="paar-felder">
        ${feld("vorher", "vorher", t.fuellstand_vorher)} ${feld("fuellstand", "fuellstand", t.fuellstand_nachher)}
      </div>
      <span class="hinweis">${this.fahrzeug?.tankvolumen_ml > 0 ? t.fuellstand_hinweis : t.fuellstand_ohne_volumen}</span>
      ${hinweis ? html`<span class="hinweis" role="status">${hinweis}</span>` : nothing}
    </div>`;
  }

  render() {
    const t = this.t;
    const w = this._w;
    const f = this._fehler;
    const fehlertext = (name) => (f[name] ? t[f[name]] : "");
    const pflicht = this._pflichtfelder();
    const { werte } = this._pruefe(w);
    const h = this._hinweise(werte);
    const { cent, je } = this._preise(w);
    const fremd = !!w.waehrung && w.waehrung !== "EUR";
    const waehrung = fremd ? w.waehrung : "€";
    const sorten = [...(this.auswahl.kraftstoffsorten[this.fahrzeug?.kraftstoffart] ?? [])];
    if (w.sorte && !sorten.includes(w.sorte)) sorten.push(w.sorte);
    const tags = [...this.auswahl.tags];
    for (const x of w.tags) if (!tags.includes(x)) tags.push(x);
    const gesamtGefuehrt = w.fuehrend === "gesamt";
    const kurs = this._kurs(w);
    const eurCent = fremd && cent !== null ? fremdwaehrungZuCent(cent, dezimalText(kurs, 6)) : null;
    const zuletzt = w.kurs === null ? this._letzterKurs(w.waehrung) : undefined;
    const kursHinweis = [
      zuletzt && t.zuletzt_verwendet.replace("{datum}", datum(datumUhrzeitAus(zuletzt.zeitpunkt, this.zeitzone).datum, this.sprache)),
      eurCent !== null && betrag(eurCent, this.sprache),
    ]
      .filter(Boolean)
      .join(" · ");

    const tagsFeld = () =>
      html`<ccp-auswahlfeld
        art="mehrfach"
        .sprache=${this.sprache}
        .beschriftung=${t.tags}
        .wert=${w.tags}
        .eintraege=${tags.map((x) => ({ schluessel: x, text: x }))}
        .fehlertext=${fehlertext("tags")}
        .pflicht=${pflicht.has("tags")}
        .optional=${pflicht.has("tags") ? "" : t.optional}
        aria-invalid=${f.tags ? "true" : nothing}
        @ccp-geaendert=${(e) => this._setze("tags", e.detail.wert)}
      ></ccp-auswahlfeld>`;
    const listenfeld = (label, wert, eintraege, bei) =>
      html`<ccp-auswahlfeld
        .sprache=${this.sprache}
        .beschriftung=${label}
        .wert=${wert}
        .eintraege=${eintraege}
        @ccp-geaendert=${(e) => bei(e.detail.wert)}
      ></ccp-auswahlfeld>`;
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

    return html`<form class="formular" novalidate @submit=${(e) => e.preventDefault()}>
      ${eingabefeld({
        id: "km",
        label: t.kilometerstand,
        wert: w.km,
        modus: "numeric",
        pflicht: true,
        einheit: "km",
        fehler: fehlertext("km"),
        hinweis: h.km,
        bei: (v) => this._setze("km", v),
      })}
      ${eingabefeld({
        id: "liter",
        label: t.menge,
        wert: w.liter,
        modus: "decimal",
        pflicht: true,
        einheit: this._einheit(),
        fehler: fehlertext("liter"),
        hinweis: h.liter,
        bei: (v) => this._setze("liter", v),
      })}
      ${eingabefeld({
        id: "je",
        label: t.preis_je_liter,
        wert: gesamtGefuehrt ? (je === null ? "" : festText(je, 3, ",")) : w.je,
        modus: "decimal",
        pflicht: true,
        einheit: `${waehrung}/${this._einheit()}`,
        berechnet: gesamtGefuehrt && je !== null,
        hinweis: gesamtGefuehrt && je !== null ? t.berechnet_aus_gesamt : undefined,
        fehler: fehlertext("je"),
        bei: (v) => this._setzePreis("je", v),
      })}
      ${eingabefeld({
        id: "preis",
        label: t.gesamtpreis,
        wert: gesamtGefuehrt ? w.preis : cent === null ? "" : festText(cent, 2, ","),
        modus: "decimal",
        pflicht: true,
        einheit: waehrung,
        berechnet: !gesamtGefuehrt && cent !== null,
        hinweis: !gesamtGefuehrt && cent !== null ? t.berechnet_aus_je : undefined,
        fehler: fehlertext("preis"),
        bei: (v) => this._setzePreis("preis", v),
      })}
      ${fremd
        ? eingabefeld({
            id: "kurs",
            label: t.kurs,
            wert: kurs,
            modus: "decimal",
            pflicht: true,
            hinweis: kursHinweis,
            fehler: fehlertext("kurs"),
            bei: (v) => this._setze("kurs", v),
          })
        : nothing}
      ${auswahlfeld({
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
      })}
      ${w.voll
        ? html`<div>
            <div class="mit-info">
              ${eingabefeld({
                id: "anzeige",
                label: t.anzeigeverbrauch,
                wert: w.anzeige,
                modus: "decimal",
                pflicht: pflicht.has("anzeige_verbrauch"),
                optional: pflicht.has("anzeige_verbrauch") ? undefined : t.optional,
                einheit: `${this._einheit()}/100 km`,
                hinweis: h.verbrauch,
                fehler: fehlertext("anzeige"),
                bei: (v) => this._setze("anzeige", v),
              })}
              <button
                type="button"
                class="symbolknopf"
                aria-label=${t.anzeige_info}
                aria-expanded=${this._info ? "true" : "false"}
                aria-controls="anzeige-info"
                @click=${() => (this._info = !this._info)}
              >
                ⓘ
              </button>
            </div>
            <p class="hinweis" id="anzeige-info" ?hidden=${!this._info}>${t.anzeige_info_text}</p>
          </div>`
        : nothing}
      ${schalterfeld({
        label: t.vollgetankt,
        an: w.voll,
        bei: (v) => {
          if (v) this._w = { ...this._w, vorher: "", fuellstand: "" };
          this._setze("voll", v);
        },
      })}
      ${w.voll ? nothing : this._fuellstandPaar(w, h.menge_fuellstand, fehlertext)}
      ${this.fahrzeug?.kraftstoffart === "diesel" && !this.eintrag
        ? html`${schalterfeld({ label: t.adblue_mit, an: w.adblue, bei: (v) => this._setze("adblue", v) })}
          ${w.adblue
            ? html`${eingabefeld({
                id: "adblue-menge",
                label: t.adblue_menge,
                wert: w.adblueMenge,
                modus: "decimal",
                pflicht: true,
                einheit: "L",
                fehler: fehlertext("adblueMenge"),
                bei: (v) => this._setze("adblueMenge", v),
              })}
              ${eingabefeld({
                id: "adblue-betrag",
                label: t.adblue_betrag,
                wert: w.adblueBetrag,
                modus: "decimal",
                pflicht: true,
                einheit: "€",
                hinweis: t.adblue_hinweis,
                fehler: fehlertext("adblueBetrag"),
                bei: (v) => this._setze("adblueBetrag", v),
              })}`
            : nothing}`
        : nothing}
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
      ${pflicht.has("tags") ? tagsFeld() : nothing} ${pflicht.has("kommentar") ? kommentarFeld() : nothing}
      <details class="mehr" ?open=${this._offen} @toggle=${(e) => (this._offen = e.target.open)}>
        <summary>${symbol("winkel")}${t.details_tank}</summary>
        ${listenfeld(t.land, w.land, laenderEintraege(this.sprache), (v) => this._setze("land", v))}
        ${listenfeld(t.waehrung, w.waehrung, waehrungsEintraege(this.sprache), (v) => this._setzeWaehrung(v))}
        ${pflicht.has("tags") ? nothing : tagsFeld()}
        ${pflicht.has("kommentar") ? nothing : kommentarFeld()}
      </details>
      ${this._meldung
        ? html`<p class="meldung" role=${this._meldung.art === "alert" ? "alert" : "status"}>${this._meldung.text}</p>`
        : nothing}
      ${this.imDialog
        ? nothing
        : html`<div class="aktionen">
            <button type="button" class="knopf haupt" ?disabled=${this._laeuft} @click=${this._speichern}>
              ${t.tankung_speichern}
            </button>
          </div>`}
    </form>`;
  }
}

if (!customElements.get("ccp-tankung-formular")) customElements.define("ccp-tankung-formular", TankungFormular);
