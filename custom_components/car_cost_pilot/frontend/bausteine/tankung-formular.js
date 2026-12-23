// Formular für alle Energiearten: Tankung, Ladevorgang und AdBlue. Die Eingaben liegen in
// diesem Element, damit sie ein Neuladen der umgebenden Ansicht überstehen.
import { LitElement, css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { formularstile, grundstile, knoepfe } from "../stile.js";
import { symbol } from "../symbole.js";
import { texte } from "../texte.js";
import { betrag, datum, dezimal, mengeneinheit, zahl } from "../format.js";
import {
  betragZuCent,
  datumUhrzeitAus,
  dezimalText,
  fremdwaehrungZuCent,
  kilometer,
  mengeZuMl,
  zeitpunktAus,
} from "../eingabe.js";
import { auswahlfeld, eingabefeld, festText, schalterfeld, schluesselfeld } from "../formular.js";
import { laenderEintraege, waehrungsEintraege } from "../laender.js";
import "./auswahlfeld.js";

const ZUKUNFT_MS = 10 * 60 * 1000;
const KOSTEN_ADRESSE = "/car_cost_pilot/kosten";
const IN_DETAILS = ["land", "waehrung", "tags", "kommentar"];
const LADEARTEN = [
  { wert: "ac", text: "AC" },
  { wert: "dc", text: "DC" },
];

function ereignis(name, detail) {
  return new CustomEvent(name, { detail, bubbles: true, composed: true });
}

/** Vergleichbare Form eines Wertes: leer ist null, Zahlentexte werden Zahlen. */
function norm(wert) {
  if (typeof wert === "string" && /^-?\d+(\.\d+)?$/.test(wert)) return Number(wert);
  return wert;
}

/** Gesamtpreis in Cent aus Menge (Tausendstel) und Preis je Einheit (Tausendstel), kaufmännisch gerundet. */
const gesamtAus = (ml, promille) => Number((BigInt(ml) * BigInt(promille) + 5000n) / 10000n);
/** Preis je Einheit (Tausendstel) aus Gesamtpreis in Cent und Menge, kaufmännisch gerundet. */
const jeAus = (cent, ml) => Number((BigInt(cent) * 10000n + BigInt(ml) / 2n) / BigInt(ml));

export class TankungFormular extends LitElement {
  static properties = {
    api: { attribute: false },
    sprache: {},
    energieart: {},
    fahrzeug: { attribute: false },
    auswahl: { attribute: false },
    tankungen: { attribute: false },
    ladungen: { attribute: false },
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
      .formular {
        align-items: start;
      }
      .aktionen {
        margin-top: 16px;
      }
      .aktionen .knopf {
        width: 100%;
      }
      /* Auf Höhe der Eingabefelder unter der Beschriftung */
      .schalterzelle {
        padding-top: 21px;
      }
      .mit-info {
        display: flex;
        align-items: flex-start;
        gap: 4px;
        min-width: 0;
      }
      .mit-info .feld {
        flex: 1;
      }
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
      .paar-zeile {
        display: block;
        min-height: 16px;
        font-size: 12px;
        line-height: 16px;
      }
    `,
  ];

  constructor() {
    super();
    this.energieart = "kraftstoff";
    this.tankungen = [];
    this.ladungen = [];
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
    this._art = null;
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

  get _strom() {
    return this.energieart === "strom";
  }

  get _adblue() {
    return this.energieart === "adblue";
  }

  /** Mengeneinheit der Eingabe: AdBlue in Litern, Strom in kWh, sonst nach Kraftstoff. */
  _einheit() {
    if (this._adblue) return "L";
    return this._strom ? "kWh" : mengeneinheit(this.fahrzeug?.kraftstoffart);
  }

  _jetzt() {
    return datumUhrzeitAus(new Date().toISOString(), this.zeitzone);
  }

  _standardSorte() {
    return this.energieart === "kraftstoff" ? (this.fahrzeug?.kraftstoffsorte_standard ?? "") : "";
  }

  _leer() {
    const jetzt = this._jetzt();
    return {
      km: "",
      liter: "",
      preis: "",
      je: "",
      fuehrend: "gesamt",
      voll: !this._strom,
      vorher: "",
      fuellstand: "",
      adblue: false,
      adblueMenge: "",
      adblueBetrag: "",
      anzeige: "",
      datum: jetzt.datum,
      uhrzeit: jetzt.uhrzeit,
      sorte: this._standardSorte(),
      ladeart: "",
      land: this.auswahl?.vorgaben?.land ?? "DE",
      waehrung: this.auswahl?.vorgaben?.waehrung ?? "EUR",
      // null: noch nichts eingegeben, der zuletzt verwendete Kurs der Währung gilt.
      kurs: null,
      tags: [],
      kommentar: "",
    };
  }

  _ausEintrag(e) {
    const f = datumUhrzeitAus(e.zeitpunkt ?? e.start, this.zeitzone);
    const fremd = e.original_betrag_cent !== null && e.original_betrag_cent !== undefined;
    const voll = this._strom ? e.soc_nach === 100 && e.soc_vor == null : Number(e.voll) !== 0;
    const stand = (wert) => (wert == null || (this._strom && voll) ? "" : String(wert));
    return {
      ...this._leer(),
      km: e.km === null || e.km === undefined ? "" : String(e.km),
      liter: festText(this._strom ? e.wh_gemessen : e.menge_ml, 3, ",", true),
      preis: festText(fremd ? e.original_betrag_cent : e.betrag_cent, 2, ","),
      voll,
      vorher: stand(this._strom ? e.soc_vor : e.fuellstand_vorher_prozent),
      fuellstand: stand(this._strom ? e.soc_nach : e.fuellstand_prozent),
      anzeige: e.anzeige_verbrauch == null ? "" : String(e.anzeige_verbrauch),
      datum: f.datum,
      uhrzeit: f.uhrzeit,
      sorte: e.kraftstoffsorte ?? "",
      ladeart: e.ladeart ?? "",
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
    if (this._w === null || eid !== this._eid || this.energieart !== this._art) {
      this._eid = eid;
      this._art = this.energieart;
      this._w = this.eintrag ? this._ausEintrag(this.eintrag) : this._leer();
      this._anfang = JSON.stringify(this._w);
      this._start = { datum: this._w.datum, uhrzeit: this._w.uhrzeit };
      this._fid = this.fahrzeug?.id;
      this._fehler = {};
      this._meldung = null;
      this._unklar = false;
      this._sorteHand = false;
      return;
    }
    const fid = this.fahrzeug?.id;
    if (fid !== this._fid) {
      this._fid = fid;
      if (!this._sorteHand && !this.eintrag) this._w = { ...this._w, sorte: this._standardSorte() };
    }
  }

  _ohneFehler(...namen) {
    if (!namen.some((n) => this._fehler[n])) return;
    const rest = { ...this._fehler };
    for (const n of namen) delete rest[n];
    this._fehler = rest;
  }

  _setze(name, wert) {
    this._w = { ...this._w, [name]: wert };
    this._ohneFehler(name);
  }

  /** Das zuletzt bearbeitete Preisfeld führt; das andere folgt daraus und der Menge. */
  _setzePreis(feld, wert) {
    this._w = { ...this._w, [feld]: wert, fuehrend: feld === "preis" ? "gesamt" : "je" };
    this._ohneFehler("preis", "je");
  }

  _pflichtfelder() {
    return new Set(this.energieart === "kraftstoff" ? (this.fahrzeug?.pflichtfelder?.tankung ?? []) : []);
  }

  /** Jüngste gespeicherte Erfassung derselben Art in dieser Währung mit Kurs, sonst undefined. */
  _letzterKurs(waehrung) {
    const zeit = (e) => Date.parse(e.zeitpunkt ?? e.start);
    return (this._strom ? this.ladungen : this.tankungen)
      .filter((e) => e.waehrung === waehrung && e.kurs_eur != null)
      .sort((a, b) => zeit(b) - zeit(a))[0];
  }

  /** Der geltende Kurs als Text: die Eingabe, sonst der zuletzt verwendete. */
  _kurs(w) {
    return w.kurs ?? String(this._letzterKurs(w.waehrung)?.kurs_eur ?? "");
  }

  _setzeWaehrung(waehrung) {
    this._setze("kurs", null);
    this._setze("waehrung", waehrung);
  }

  /** Menge (Tausendstel), Gesamtpreis (Cent) und Preis je Einheit; ungültige oder fehlende Werte sind null. */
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
      je = pm !== null && pm >= (this._strom ? 0 : 1) && pm <= 99999 ? pm : null;
      if (je !== null && ml !== null) cent = gesamtAus(ml, je);
    }
    return { ml, cent, je };
  }

  /** Fehlerschlüssel für die Stände vorher und nachher; setzt die gültigen Werte. */
  _pruefeStaende(w, fehler) {
    const prozent = (text) => (/^\d{1,3}$/.test(text) ? Number(text) : -1);
    let vor = null;
    let nach = null;
    if (w.voll) return { vor, nach };
    if (w.fuellstand !== "") {
      const p = prozent(w.fuellstand);
      if (p < 1 || p > 100) fehler.fuellstand = "fehler_fuellstand";
      else nach = p;
    }
    if (w.vorher !== "") {
      const p = prozent(w.vorher);
      if (p < 0 || p > 99) fehler.vorher = "fehler_fuellstand_vorher";
      else if (nach !== null && p >= nach) fehler.vorher = this._strom ? "fehler_ladestand" : "fehler_vorher_nachher";
      else vor = p;
    }
    return { vor, nach };
  }

  /** Prüft die Eingaben; liefert Fehlerschlüssel je Feld und die gültigen Werte. */
  _pruefe(w) {
    const pflicht = this._pflichtfelder();
    const fehler = {};
    const werte = {};
    const fremd = !this._adblue && !!w.waehrung && w.waehrung !== "EUR";

    const km = kilometer(w.km);
    if (km === null) fehler.km = w.km === "" ? "fehler_pflicht" : "fehler_km";
    else werte.km = km;

    const { ml, cent } = this._preise(w);
    if (ml === null) fehler.liter = w.liter === "" ? "fehler_pflicht" : this._strom ? "fehler_kwh" : "fehler_liter";
    else werte[this._strom ? "wh_gemessen" : "menge_ml"] = ml;

    const fuehrt = w.fuehrend === "gesamt" ? "preis" : "je";
    const gegeben = w[fuehrt];
    if (gegeben === "") fehler.preis = "fehler_pflicht";
    else if (ml !== null || fuehrt === "preis") {
      if (cent === null || cent > 9999999) fehler[fuehrt] = fuehrt === "preis" ? "fehler_preis" : "fehler_je_liter";
    } else if (mengeZuMl(w.je) === null || mengeZuMl(w.je) > 99999 || mengeZuMl(w.je) < (this._strom ? 0 : 1)) fehler.je = "fehler_je_liter";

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

    if (w.datum === "") fehler.datum = "fehler_pflicht";
    else if (w.uhrzeit === "") fehler.uhrzeit = "fehler_pflicht";
    else {
      const z = zeitpunktAus(w.datum, w.uhrzeit, this.zeitzone);
      if (z === null) fehler.uhrzeit = "fehler_uhrzeit";
      else if (Date.parse(z) > Date.now() + ZUKUNFT_MS) fehler.uhrzeit = "fehler_zukunft";
      else werte[this._strom ? "start" : "zeitpunkt"] = z;
    }

    if (w.kommentar.length > 2000) fehler.kommentar = "fehler_kommentar";
    else if (w.kommentar.trim() === "") {
      if (pflicht.has("kommentar")) fehler.kommentar = "fehler_pflicht";
      werte.kommentar = null;
    } else werte.kommentar = w.kommentar;

    if (this._adblue) return { fehler, werte };

    const { vor, nach } = this._pruefeStaende(w, fehler);
    if (this._strom) {
      werte.soc_vor = w.voll ? null : vor;
      werte.soc_nach = w.voll ? 100 : nach;
      werte.ladeart = w.ladeart || null;
    } else {
      werte.voll = w.voll ? 1 : 0;
      werte.fuellstand_vorher_prozent = vor;
      werte.fuellstand_prozent = nach;
      if (w.sorte === "") {
        if (pflicht.has("kraftstoffsorte")) fehler.sorte = "fehler_pflicht";
        werte.kraftstoffsorte = null;
      } else werte.kraftstoffsorte = w.sorte;
    }

    if (!w.voll) {
      // Teilmenge: kein Bordcomputer-Wert. Ein alter Teil-Datensatz bleibt unberührt.
      const warVoll = this._strom
        ? this.eintrag?.soc_nach === 100 && this.eintrag?.soc_vor == null
        : Number(this.eintrag?.voll) !== 0;
      if (!this.eintrag || warVoll) werte.anzeige_verbrauch = null;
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

    // Aus der Auswahlliste kommen nur Codes; leer ist nur ein alter Datensatz ohne Angabe.
    werte.land = w.land || null;
    werte.waehrung = w.waehrung || null;

    if (pflicht.has("tags") && w.tags.length === 0) fehler.tags = "fehler_pflicht";
    werte.tags = [...w.tags];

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
      if (k === "zeitpunkt" || k === "start") {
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
        if (Object.keys(fehler).some((k) => IN_DETAILS.includes(k) && !this._pflichtfelder().has(k))) this._offen = true;
        await this.updateComplete;
        const falsch = this.renderRoot.querySelector('[aria-invalid="true"]');
        (falsch?.shadowRoot?.querySelector("input") ?? falsch)?.focus();
        return;
      }
      if (this._adblue) await this._speichereAdblue(werte);
      else if (this.eintrag) await this._aendere(werte);
      else await this._lege(werte);
    } catch (err) {
      this._fehlerBehandeln(err);
    } finally {
      this._laeuft = false;
    }
  }

  async _speichereAdblue(werte) {
    const daten = { fahrzeug_id: this.fahrzeug.id };
    for (const k of ["menge_ml", "betrag_cent", "zeitpunkt", "km", "kommentar"]) {
      if (werte[k] !== null) daten[k] = werte[k];
    }
    await this.api.adblueSpeichern(daten);
    this._w = this._leer();
    this._fehler = {};
    this._meldung = { art: "status", text: this.t.adblue_gespeichert, zuKosten: true };
  }

  _zuKosten(ev) {
    ev.preventDefault();
    this.dispatchEvent(ereignis("ccp-navigieren", { adresse: KOSTEN_ADRESSE }));
  }

  async _aendere(werte) {
    const { adblue: _, ...ohneAdblue } = werte;
    const diff = this._unterschied(ohneAdblue);
    if (Object.keys(diff).length === 0) {
      this.dispatchEvent(ereignis("ccp-geschlossen"));
      return;
    }
    if (this._strom) await this.api.ladungSpeichern(diff, this.eintrag.id);
    else await this.api.tankungSpeichern(diff, this.eintrag.id);
    this.dispatchEvent(ereignis("ccp-gespeichert", { eintrag: { ...this.eintrag, ...diff }, geaendert: true }));
  }

  async _lege(werte) {
    const { adblue, ...ohneAdblue } = werte;
    const voll = { fahrzeug_id: this.fahrzeug.id, ...ohneAdblue };
    for (const k of Object.keys(voll)) if (voll[k] === null) delete voll[k];
    if (!(this._unklar && (await this._schonGespeichert(voll)))) {
      if (this._strom) await this.api.ladungSpeichern(voll);
      else await this.api.tankungSpeichern(voll, undefined, adblue);
    }
    this._unklar = false;
    this._erfolg(voll);
  }

  /** Nach unklarem Ausgang: prüft, ob der Eintrag inzwischen gespeichert ist. */
  async _schonGespeichert(voll) {
    let liste;
    try {
      liste = await (this._strom ? this.api.ladungen(this.fahrzeug.id) : this.api.tankungen(this.fahrzeug.id));
    } catch {
      return false;
    }
    const zeit = Date.parse(voll.zeitpunkt ?? voll.start);
    const menge = this._strom ? "wh_gemessen" : "menge_ml";
    return (liste?.eintraege ?? []).some(
      (e) =>
        e.erstellt_von === this.benutzer &&
        Date.parse(e.zeitpunkt ?? e.start) === zeit &&
        e.km === voll.km &&
        e[menge] === voll[menge] &&
        e.betrag_cent === voll.betrag_cent,
    );
  }

  _erfolg(voll) {
    const t = this.t;
    const einheit = this._einheit();
    const menge = dezimal((voll.wh_gemessen ?? voll.menge_ml) / 1000, 2, 3, this.sprache);
    this._meldung = {
      art: "status",
      text: `${this._strom ? t.ladung_gespeichert : t.gespeichert}: ${menge} ${einheit === "L" ? "l" : einheit}, ${betrag(voll.betrag_cent, this.sprache)}, ${zahl(voll.km, this.sprache)} km`,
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
      const art = this._strom ? "unklar_ladung" : this._adblue ? "unklar_adblue" : "unklar";
      this._meldung = { art: "alert", text: this.t[art] };
    } else {
      this._meldung = { art: "alert", text: err?.text ?? this.t.fehler_intern };
    }
    if (code === "unauthorized") this.dispatchEvent(ereignis("ccp-unauthorized"));
    if (this.eintrag && (code === "unauthorized" || code === "not_found")) {
      this.dispatchEvent(ereignis("ccp-neuladen", { text: this._meldung.text }));
    }
  }

  /** Tankungen und Ladungen des Fahrzeugs ohne den bearbeiteten Eintrag, nach Zeit aufsteigend. */
  _nachbarn() {
    const reihe = (liste, strom) =>
      liste
        .filter((e) => e.km != null && !(strom === this._strom && e.id === this.eintrag?.id))
        .map((e) => ({ zeit: Date.parse(e.zeitpunkt ?? e.start), km: e.km, voll: e.voll, strom }));
    return [...reihe(this.tankungen, false), ...reihe(this.ladungen, true)].sort((a, b) => a.zeit - b.zeit);
  }

  /** Hinweise zu gültigen Werten; sie blockieren nie. */
  _hinweise(werte) {
    const t = this.t;
    const h = {};
    const einheit = this._einheit();
    const kraftstoff = this.energieart === "kraftstoff";
    const volumen = this.fahrzeug?.tankvolumen_ml;
    if (kraftstoff && werte.menge_ml !== undefined && volumen > 0 && werte.menge_ml > volumen) h.liter = t.hinweis_menge;
    const zeitpunkt = werte.zeitpunkt ?? werte.start;
    if (werte.km !== undefined && zeitpunkt !== undefined) {
      const zeit = Date.parse(zeitpunkt);
      const alle = this._nachbarn();
      const davor = alle.filter((e) => e.zeit < zeit).at(-1);
      const danach = alle.find((e) => e.zeit > zeit);
      const text = (name, e) => t[e.strom ? `${name}_ladung` : name];
      if (davor && werte.km < davor.km) {
        h.km = `${text("hinweis_km_unter", davor)} ${t.km_letzter.replace("{km}", zahl(davor.km, this.sprache))}`;
      } else if (danach && werte.km > danach.km) h.km = text("hinweis_km_ueber", danach);
      else if (davor) h.km = `${zahl(werte.km - davor.km, this.sprache)} ${t[davor.strom ? "km_seit_ladung" : "km_seit"]}`;
      const tankung = alle.filter((e) => !e.strom && e.zeit < zeit).at(-1);
      if (kraftstoff && tankung?.voll && this._w.voll && werte.menge_ml > 0 && werte.km > tankung.km) {
        const verbrauch = werte.menge_ml / 10 / (werte.km - tankung.km);
        h.verbrauch = t.verbrauch_errechnet.replace("{wert}", dezimal(verbrauch, 1, 1, this.sprache)).replace("{einheit}", einheit);
      }
    }
    const { fuellstand_vorher_prozent: vor, fuellstand_prozent: nach, menge_ml: ml } = werte;
    if (kraftstoff && vor != null && nach != null && ml !== undefined && volumen > 0) {
      const erwartet = (volumen * (nach - vor)) / 100;
      if (erwartet >= 5000 && Math.abs(ml - erwartet) * 4 > erwartet) {
        h.menge_fuellstand = t.hinweis_fuellstand_menge
          .replace("{liter}", dezimal(erwartet / 1000, 0, 1, this.sprache))
          .replace("{einheit}", einheit);
      }
    }
    return h;
  }

  /** Stände vorher und nachher mit einer gemeinsamen Zeile für Fehler oder Hinweis darunter. */
  _paar(w, hinweis) {
    const t = this.t;
    // Sobald beide Werte dastehen, wird beim Tippen geprüft.
    const live = {};
    if (w.vorher !== "" && w.fuellstand !== "") this._pruefeStaende(w, live);
    const gemeinsam = [this._fehler.vorher ?? live.vorher, this._fehler.fuellstand ?? live.fuellstand].filter(Boolean);
    const beide = gemeinsam.some((s) => s === "fehler_ladestand" || s === "fehler_vorher_nachher");
    const feld = (id, label) => {
      const falsch = beide || !!(this._fehler[id] ?? live[id]);
      return eingabefeld({
        id,
        label,
        wert: w[id],
        modus: "numeric",
        einheit: "%",
        ungueltig: falsch,
        beschrieben: falsch ? "fuellstand-paar-fehler" : undefined,
        ohneZeile: true,
        bei: (v) => this._setze(id, v),
      });
    };
    const erklaerung = this._strom ? "" : this.fahrzeug?.tankvolumen_ml > 0 ? t.fuellstand_hinweis : t.fuellstand_ohne_volumen;
    return html`<div class="paar">
      <div class="paar-felder">
        ${feld("vorher", this._strom ? t.ladestand_vorher : t.fuellstand_vorher)}
        ${feld("fuellstand", this._strom ? t.ladestand_nachher : t.fuellstand_nachher)}
      </div>
      <span class="paar-zeile"
        >${gemeinsam.length
          ? html`<span class="fehlertext" id="fuellstand-paar-fehler">${gemeinsam.map((s) => t[s]).join(" ")}</span>`
          : html`<span class="hinweis">${erklaerung}</span>`}</span
      >
      ${hinweis ? html`<span class="hinweis" role="status">${hinweis}</span>` : nothing}
    </div>`;
  }

  render() {
    const t = this.t;
    const w = this._w;
    const f = this._fehler;
    const einheit = this._einheit();
    const einheitswort = t[`einheit_${einheit}`];
    const fehlertext = (name) => (f[name] ? t[f[name]].replace("{einheit}", name === "adblueMenge" ? "L" : einheit) : "");
    const pflicht = this._pflichtfelder();
    const { werte } = this._pruefe(w);
    const h = this._hinweise(werte);
    const { cent, je } = this._preise(w);
    const fremd = !this._adblue && !!w.waehrung && w.waehrung !== "EUR";
    const waehrung = fremd ? w.waehrung : "€";
    const gesamtGefuehrt = w.fuehrend === "gesamt";
    const kurs = this._kurs(w);
    const eurCent = fremd && cent !== null ? fremdwaehrungZuCent(cent, dezimalText(kurs, 6)) : null;
    const zuletzt = w.kurs === null ? this._letzterKurs(w.waehrung) : undefined;
    const kursHinweis = [
      zuletzt &&
        t.zuletzt_verwendet.replace(
          "{datum}",
          datum(datumUhrzeitAus(zuletzt.zeitpunkt ?? zuletzt.start, this.zeitzone).datum, this.sprache),
        ),
      eurCent !== null && betrag(eurCent, this.sprache),
    ]
      .filter(Boolean)
      .join(" · ");

    const kmFeld = () =>
      eingabefeld({
        id: "km",
        label: t.kilometerstand,
        wert: w.km,
        modus: "numeric",
        pflicht: true,
        einheit: "km",
        fehler: fehlertext("km"),
        hinweis: h.km,
        bei: (v) => this._setze("km", v),
      });
    const mengeFeld = () =>
      eingabefeld({
        id: "liter",
        label: t.menge,
        wert: w.liter,
        modus: "decimal",
        pflicht: true,
        einheit,
        fehler: fehlertext("liter"),
        hinweis: h.liter,
        bei: (v) => this._setze("liter", v),
      });
    const preisFeld = () =>
      eingabefeld({
        id: "preis",
        label: t.gesamtpreis,
        wert: gesamtGefuehrt ? w.preis : cent === null ? "" : festText(cent, 2, ","),
        modus: "decimal",
        pflicht: true,
        einheit: waehrung,
        berechnet: !gesamtGefuehrt && cent !== null,
        hinweis: !gesamtGefuehrt && cent !== null ? t.berechnet_aus_je.replace("{einheit}", einheitswort) : undefined,
        fehler: fehlertext("preis"),
        bei: (v) => this._setzePreis("preis", v),
      });
    const zeitFelder = () => [
      eingabefeld({
        id: "datum",
        label: t.datum,
        art: "date",
        wert: w.datum,
        pflicht: true,
        fehler: fehlertext("datum"),
        bei: (v) => this._setze("datum", v),
      }),
      eingabefeld({
        id: "uhrzeit",
        label: t.uhrzeit,
        art: "time",
        wert: w.uhrzeit,
        pflicht: true,
        fehler: fehlertext("uhrzeit"),
        bei: (v) => this._setze("uhrzeit", v),
      }),
    ];
    const kommentarFeld = () =>
      html`<div class="ganz">${eingabefeld({
        id: "kommentar",
        label: t.kommentar,
        wert: w.kommentar,
        zeilen: 3,
        pflicht: pflicht.has("kommentar"),
        fehler: fehlertext("kommentar"),
        bei: (v) => this._setze("kommentar", v),
      })}</div>`;
    const abschluss = () => html`${this._meldung
        ? html`<p class="meldung ganz" role=${this._meldung.art === "alert" ? "alert" : "status"}>
            ${this._meldung.text}
            ${this._meldung.zuKosten
              ? html`<a href=${KOSTEN_ADRESSE} @click=${(ev) => this._zuKosten(ev)}>${this.t.ansicht_kosten}</a>`
              : nothing}
          </p>`
        : nothing}
      ${this.imDialog
        ? nothing
        : html`<div class="aktionen ganz">
            <button type="button" class="knopf haupt" ?disabled=${this._laeuft} @click=${this._speichern}>
              ${this._adblue ? t.speichern : this._strom ? t.ladung_speichern : t.tankung_speichern}
            </button>
          </div>`}`;
    const formular = (inhalt) =>
      html`<form class="formular" novalidate @submit=${(e) => e.preventDefault()}>${inhalt} ${abschluss()}</form>`;

    if (this._adblue) {
      return formular(html`${kmFeld()} ${mengeFeld()} ${preisFeld()}
        <div></div>
        ${zeitFelder()} ${kommentarFeld()}`);
    }

    const sorten = [...(this.auswahl.kraftstoffsorten[this.fahrzeug?.kraftstoffart] ?? [])];
    if (w.sorte && !sorten.includes(w.sorte)) sorten.push(w.sorte);
    const tags = [...this.auswahl.tags];
    for (const x of w.tags) if (!tags.includes(x)) tags.push(x);
    const tagsFeld = () =>
      html`<div class="ganz"><ccp-auswahlfeld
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
      ></ccp-auswahlfeld></div>`;
    const listenfeld = (label, wert, eintraege, bei) =>
      html`<ccp-auswahlfeld
        .sprache=${this.sprache}
        .beschriftung=${label}
        .wert=${wert}
        .eintraege=${eintraege}
        @ccp-geaendert=${(e) => bei(e.detail.wert)}
      ></ccp-auswahlfeld>`;
    const mengeneinheitJe100 = `${einheit}/100 km`;

    return formular(html`${kmFeld()} ${mengeFeld()}
      ${eingabefeld({
        id: "je",
        label: t.preis_je.replace("{einheit}", einheitswort),
        wert: gesamtGefuehrt ? (je === null ? "" : festText(je, 3, ",")) : w.je,
        modus: "decimal",
        pflicht: true,
        einheit: `${waehrung}/${einheit}`,
        berechnet: gesamtGefuehrt && je !== null,
        hinweis: gesamtGefuehrt && je !== null ? t.berechnet_aus_gesamt : undefined,
        fehler: fehlertext("je"),
        bei: (v) => this._setzePreis("je", v),
      })}
      ${preisFeld()}
      ${fremd
        ? html`${eingabefeld({
              id: "kurs",
              label: t.kurs,
              wert: kurs,
              modus: "decimal",
              pflicht: true,
              hinweis: kursHinweis,
              fehler: fehlertext("kurs"),
              bei: (v) => this._setze("kurs", v),
            })}
            <div></div>`
        : nothing}
      ${this._strom
        ? schluesselfeld({
            id: "ladeart",
            label: t.ladeart,
            optional: t.optional,
            wert: w.ladeart,
            optionen: LADEARTEN,
            bei: (v) => this._setze("ladeart", v),
          })
        : auswahlfeld({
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
      <div class="schalterzelle">
        ${schalterfeld({
          label: this._strom ? t.vollgeladen : t.vollgetankt,
          an: w.voll,
          bei: (v) => {
            if (v) this._w = { ...this._w, vorher: "", fuellstand: "" };
            this._ohneFehler("vorher", "fuellstand");
            this._setze("voll", v);
          },
        })}
      </div>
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
                einheit: mengeneinheitJe100,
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
        : this._paar(w, h.menge_fuellstand)}
      ${!this._strom && this.fahrzeug?.kraftstoffart === "diesel" && !this.eintrag
        ? html`<div class="schalterzelle">
              ${schalterfeld({ label: t.adblue_mit, an: w.adblue, bei: (v) => this._setze("adblue", v) })}
            </div>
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
        : html`<div></div>`}
      ${zeitFelder()}
      ${pflicht.has("tags") ? tagsFeld() : nothing} ${pflicht.has("kommentar") ? kommentarFeld() : nothing}
      <details class="mehr ganz" ?open=${this._offen} @toggle=${(e) => (this._offen = e.target.open)}>
        <summary>${symbol("winkel")}${t.details_tank}</summary>
        ${listenfeld(t.land, w.land, laenderEintraege(this.sprache), (v) => this._setze("land", v))}
        ${listenfeld(t.waehrung, w.waehrung, waehrungsEintraege(this.sprache), (v) => this._setzeWaehrung(v))}
        ${pflicht.has("tags") ? nothing : tagsFeld()}
        ${pflicht.has("kommentar") ? nothing : kommentarFeld()}
      </details>`);
  }
}

if (!customElements.get("ccp-tankung-formular")) customElements.define("ccp-tankung-formular", TankungFormular);
