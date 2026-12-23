// Verwaltungsbereich Fahrzeuge mit Foto und Besitz.
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { eingabefeld, festText, schalterfeld } from "../formular.js";
import { betragZuCent, dezimalText, kilometer, mengeZuMl } from "../eingabe.js";
import { betrag, datum, mengeneinheit, zustand } from "../format.js";
import { fotoVorbereiten } from "../bausteine/foto.js";
import { symbol } from "../symbole.js";
import { VerwaltungBasis } from "./verwaltung-basis.js";

const ANTRIEBE = ["verbrenner", "hev", "phev", "elektro"];
const KRAFTSTOFFE = ["benzin", "diesel", "lpg", "cng"];
const BESITZ_FELDER = [
  "art", "bezugsweg", "finanzierung", "beginn", "anmeldedatum", "ende", "ende_geplant", "km_beginn",
  "kaufpreis_cent", "verkaufspreis_cent", "rate_cent", "sonderzahlung_cent", "versicherung_inklusive",
  "vereinbarte_laufleistung_km", "laufleistung_bezug", "km_modell", "satz_mehr_eur_km", "satz_minder_eur_km",
  "bruttolistenpreis_cent", "zinssatz",
];
const ARTEN = ["kauf", "leasing_miete", "dienstwagen"];
/** Bezugswege je Besitzart. */
const WEGE = {
  kauf: ["firmenangehoerige", "haendlerkauf", "privatkauf"],
  leasing_miete: ["firmenangehoerige", "freier_markt"],
  dienstwagen: ["firmenangehoerige", "freier_markt"],
};
/** Alter Kauf mit freiem Anbieter: gültig, aber noch nicht festgelegt. */
const wegOffen = (b) => b?.art === "kauf" && b.bezugsweg === "freier_markt";
const PROFIL = {
  tankung: ["anzeige_verbrauch", "kraftstoffsorte", "tags", "kommentar"],
  kostenposten: ["unterart", "km", "durchgefuehrt_von", "material", "bemerkung"],
  wartung: ["unterart", "km", "durchgefuehrt_von", "material", "bemerkung"],
};

export class VerwaltungFahrzeuge extends VerwaltungBasis {
  static properties = {
    ...VerwaltungBasis.properties,
    /** Nur den Dialog für ein neues Fahrzeug zeigen. */
    nurNeu: { attribute: false },
    _besitz: { state: true },
    _aktiv: { state: true },
  };

  static styles = [
    ...VerwaltungBasis.styles,
    css`
      .foto {
        width: 128px;
        aspect-ratio: 16 / 9;
        object-fit: cover;
      }
      .vorschau {
        width: min(320px, 100%);
      }
      /* Schmal: eine Zeile je Fahrzeug, Foto links, Angaben untereinander. */
      :host([schmal]) thead {
        display: none;
      }
      :host([schmal]) tbody tr {
        display: grid;
        grid-template-columns: 96px minmax(0, 1fr);
        column-gap: 12px;
        padding: 8px 12px;
        border-bottom: 1px solid var(--ccp-rand);
      }
      :host([schmal]) tbody tr:last-child {
        border-bottom: 0;
      }
      :host([schmal]) td {
        grid-column: 2;
        padding: 0;
        border: 0;
      }
      :host([schmal]) td:first-child {
        grid-column: 1;
        grid-row: 1 / span 4;
        align-self: center;
      }
      :host([schmal]) td .foto {
        width: 100%;
      }
      .aktivschalter {
        margin: 0 0 8px;
      }
      h2 + .aktivschalter {
        margin: 0;
      }
    `,
  ];

  async laden() {
    const [fahrzeuge, listen, bilder] = await Promise.all([
      this.api.befehl("fahrzeuge", { mit_beendeten: true }),
      this.api.befehl("auswahllisten"),
      this.api.befehl("fahrzeugbilder_klein", {}),
    ]);
    return { fahrzeuge: fahrzeuge.eintraege, sorten: listen.kraftstoffsorten, bilder: { ...bilder?.bilder } };
  }

  constructor() {
    super();
    this.nurNeu = false;
    this._besitz = null;
    this._besitzNeu = null;
    this._aktiv = null;
  }

  async lade() {
    await super.lade();
    if (this.nurNeu && this._daten && !this._dialog && !this._geoeffnet) {
      this._geoeffnet = true;
      this._fahrzeugOeffnen(null);
    }
  }

  schliesse() {
    const offen = !!this._dialog;
    super.schliesse();
    this._besitz = null;
    this._besitzNeu = null;
    this._aktiv = null;
    if (offen && this.nurNeu) this.dispatchEvent(new CustomEvent("ccp-fertig"));
  }

  _zahlText(n, stellen) {
    return n == null ? "" : festText(n, stellen, this.sprache === "en" ? "." : ",", true);
  }

  _fahrzeugOeffnen(f) {
    const zahl = (n) => (n == null ? "" : String(n));
    this._foto = null;
    this._fotoFehler = null;
    this._profilGeaendert = false;
    this._besitz = null;
    this._besitzNeu = null;
    this._tankPruefen = false;
    this._sorteGeleert = false;
    this.formularOeffnen(f ? "aendern" : "neu", f, {
      name: f?.name ?? "",
      hersteller: f?.hersteller ?? "",
      modell: f?.modell ?? "",
      antrieb: f?.antrieb ?? "",
      kraftstoffart: f?.kraftstoffart ?? "",
      tankvolumen_ml: this._zahlText(f?.tankvolumen_ml, 3),
      akku_netto_wh: this._zahlText(f?.akku_netto_wh, 3),
      kennzeichen: f?.kennzeichen ?? "",
      fin: f?.fin ?? "",
      baujahr: zahl(f?.baujahr),
      kraftstoffsorte_standard: f?.kraftstoffsorte_standard ?? "",
      notiz: f?.notiz ?? "",
      min_strecke_extremwerte_km: zahl(f?.min_strecke_extremwerte_km),
      mindest_km_verlauf: zahl(f?.mindest_km_verlauf),
      pflichtfelder: { wartung: ["km"], ...f?.pflichtfelder },
    });
  }

  _fahrzeugWerte() {
    const t = this.t;
    const w = this._w;
    const fehler = {};
    const werte = {};
    const elektrisch = w.antrieb === "elektro" || w.antrieb === "phev";
    const art = w.antrieb === "elektro" ? "strom" : w.kraftstoffart;
    for (const k of ["name", "hersteller", "modell", "antrieb"]) {
      if (!w[k].trim()) fehler[k] = t.fehler_pflicht;
      werte[k] = w[k].trim();
    }
    if (!art) fehler.kraftstoffart = t.fehler_pflicht;
    werte.kraftstoffart = art;
    const zahl = (k, lesen, pflicht = false) => {
      const text = String(w[k]).trim();
      werte[k] = text ? lesen(text) : null;
      if (text && !(werte[k] > 0)) fehler[k] = t.vw.fehler_zahl;
      else if (!text && pflicht) fehler[k] = t.fehler_pflicht;
    };
    zahl("tankvolumen_ml", mengeZuMl);
    zahl("akku_netto_wh", mengeZuMl, elektrisch);
    zahl("baujahr", kilometer);
    zahl("min_strecke_extremwerte_km", kilometer);
    zahl("mindest_km_verlauf", kilometer);
    if (w.antrieb === "elektro") werte.tankvolumen_ml = null;
    if (!elektrisch) werte.akku_netto_wh = null;
    for (const k of ["kennzeichen", "fin", "kraftstoffsorte_standard", "notiz"]) werte[k] = w[k].trim() || null;
    if (art === "strom") werte.kraftstoffsorte_standard = null;
    werte.quelle_strom = elektrisch ? { typ: "manuell" } : null;
    if (this._profilGeaendert) werte.pflichtfelder = w.pflichtfelder;
    // Diese Spalten haben eine Vorgabe und dürfen nie leer sein.
    for (const k of ["min_strecke_extremwerte_km", "mindest_km_verlauf"]) if (werte[k] === null) delete werte[k];
    if (this._dialog.art === "neu") for (const k of Object.keys(werte)) if (werte[k] === null) delete werte[k];
    return { werte, fehler };
  }

  _setze(k, v) {
    const alt = this._w[k];
    super._setze(k, v);
    if (k === "kraftstoffart" && v !== alt) this._kraftstoffGewechselt(alt, v);
    if (k === "art" && this._besitz && !WEGE[v]?.includes(this._w.bezugsweg)) this._w = { ...this._w, bezugsweg: "" };
  }

  /** Die Zahl im Tank bleibt, die Einheit wechselt; eine unpassende Sorte entfällt. */
  _kraftstoffGewechselt(alt, neu) {
    this._tankPruefen ||= !!alt && !!this._w.tankvolumen_ml && mengeneinheit(alt) !== mengeneinheit(neu);
    const sorte = this._w.kraftstoffsorte_standard;
    this._sorteGeleert = !!sorte && !(this._daten.sorten[neu] ?? []).includes(sorte);
    if (this._sorteGeleert) this._w = { ...this._w, kraftstoffsorte_standard: "" };
  }

  speichere() {
    const { werte, fehler } = this._fahrzeugWerte();
    if (Object.keys(fehler).length) return this.zeigeFehlerfelder(fehler);
    return this.senden(async () => {
      const id = this._dialog.eintrag?.id;
      const besitz = this._besitzNeu;
      const neu = await this.api.befehl("fahrzeug_speichern", id ? { eintrag_id: id, werte } : { werte });
      // Ab hier ist das Fahrzeug gespeichert; ein späterer Fehler darf es nicht doppelt anlegen.
      this._dialog = { art: "aendern", eintrag: { ...this._dialog.eintrag, ...werte, ...neu } };
      const fahrzeug_id = this._dialog.eintrag.id;
      if (besitz && !(await this._besitzSenden(besitz.werte, fahrzeug_id))) return this.lade();
      if (this._foto === "entfernen") await this.api.befehl("fahrzeugbild_loeschen", { fahrzeug_id });
      else if (this._foto) await this.api.befehl("fahrzeugbild_speichern", { fahrzeug_id, ...this._foto });
      await this.fertig();
    });
  }

  async _fotoGewaehlt(ev) {
    const datei = ev.target.files?.[0];
    ev.target.value = "";
    if (!datei) return;
    this._fotoFehler = null;
    try {
      this._foto = await fotoVorbereiten(datei);
      this._geaendert = true;
    } catch (err) {
      this._fotoFehler = this.t.vw.foto_fehler[err.message];
    }
    this.requestUpdate();
  }

  _fotoHtml(f) {
    const t = this.t;
    const vorhanden = f ? this._daten.bilder[f.id] : null;
    let bild = vorhanden;
    if (this._foto === "entfernen") bild = null;
    else if (this._foto) bild = `data:image/jpeg;base64,${this._foto.klein}`;
    return html`<div class="feld ganz">
      <span class="leise">${t.vw.foto} ${t.optional}</span>
      ${bild ? html`<img class="foto vorschau" src=${bild} alt=${this._w.name} />` : nothing}
      <input type="file" accept="image/jpeg,image/png,image/webp" hidden @change=${(e) => this._fotoGewaehlt(e)} />
      <div>
        <button type="button" class="knopf" @click=${() => this.renderRoot.querySelector("input[type=file]").click()}>
          ${t.vw.foto_waehlen}
        </button>
        ${bild
          ? html`<button
              type="button"
              class="knopf"
              @click=${() => {
                this._foto = vorhanden ? "entfernen" : null;
                this._geaendert = true;
                this.requestUpdate();
              }}
            >
              ${t.vw.foto_entfernen}
            </button>`
          : nothing}
      </div>
      ${this._fotoFehler ? html`<span class="fehlertext" role="alert">${this._fotoFehler}</span>` : nothing}
    </div>`;
  }

  _profilHtml() {
    const t = this.t;
    return html`<details>
      <summary>${symbol("winkel")}${t.vw.pflichtfelder}</summary>
      ${Object.entries(PROFIL).map(
        ([gruppe, felder]) => html`<fieldset>
          <legend>${t.vw.gruppe[gruppe]}</legend>
          ${felder.map((k) =>
            schalterfeld({
              label: t.vw.profil[k],
              an: (this._w.pflichtfelder[gruppe] ?? []).includes(k),
              bei: (an) => {
                const liste = (this._w.pflichtfelder[gruppe] ?? []).filter((x) => x !== k);
                this._profilGeaendert = true;
                this._setze("pflichtfelder", { ...this._w.pflichtfelder, [gruppe]: an ? [...liste, k] : liste });
              },
            }),
          )}
        </fieldset>`,
      )}
    </details>`;
  }

  formularKoerper() {
    const t = this.t;
    const w = this._w;
    const f = this._dialog.eintrag;
    const elektro = w.antrieb === "elektro";
    const elektrisch = elektro || w.antrieb === "phev";
    const sorten = (this._daten.sorten[w.kraftstoffart] ?? []).map((s) => [s, s]);
    return html`<div class="formular">
        ${this.textFeld("name", t.vw.name, { pflicht: true })}
        ${this.textFeld("hersteller", t.hersteller, { pflicht: true })}
        ${this.textFeld("modell", t.modell, { pflicht: true })}
        ${this.wahlFeld("antrieb", t.antrieb_name, ANTRIEBE.map((a) => [a, t.vw.antrieb[a]]), { pflicht: true })}
        ${elektro
          ? eingabefeld({ id: "kraftstoffart", label: t.vw.kraftstoffart, wert: t.kraftstoff.strom, nurLesen: true })
          : this.wahlFeld("kraftstoffart", t.vw.kraftstoffart, KRAFTSTOFFE.map((k) => [k, t.kraftstoff[k]]), {
              pflicht: true,
            })}
        ${elektro
          ? nothing
          : this.textFeld("tankvolumen_ml", t.tankvolumen, { modus: "decimal", einheit: mengeneinheit(w.kraftstoffart), hinweis: this._tankPruefen ? t.vw.bitte_pruefen : t.vw.tank_hinweis })}
        ${elektrisch
          ? this.textFeld("akku_netto_wh", t.vw.akku, { pflicht: true, modus: "decimal", einheit: "kWh" })
          : nothing}
        ${this.textFeld("kennzeichen", t.kennzeichen)} ${this.textFeld("fin", t.fin)}
        ${this.textFeld("baujahr", t.baujahr, { modus: "numeric" })}
        ${elektro ? nothing : this.wahlFeld("kraftstoffsorte_standard", t.kraftstoffsorte_standard, sorten)}
        ${this._sorteGeleert && !elektro ? html`<p class="hinweis ganz" role="status">${t.vw.sorte_geleert}</p>` : nothing}
        ${this.textFeld("notiz", t.vw.notiz, { zeilen: 2 })} ${this._fotoHtml(f)}
      </div>
      <details>
        <summary>${symbol("winkel")}${t.vw.auswertung}</summary>
        <div class="formular">
          ${this.textFeld("min_strecke_extremwerte_km", t.vw.min_strecke, { modus: "numeric", einheit: "km" })}
          ${this.textFeld("mindest_km_verlauf", t.vw.min_verlauf, { modus: "numeric", einheit: "km" })}
          ${elektro
            ? nothing
            : eingabefeld({ id: "quelle_kraftstoff", label: t.vw.quelle_kraftstoff, wert: t.vw.von_hand, nurLesen: true })}
          ${elektrisch
            ? html`<div class="feld">
                <label for="quelle_strom">${t.vw.quelle_strom}</label>
                <div class="eingabe">
                  <select id="quelle_strom">
                    <option value="manuell">${t.vw.von_hand}</option>
                    <option value="integration" disabled>${t.vw.online}</option>
                  </select>
                </div>
                <span class="hinweis">${t.vw.online_hinweis}</span>
              </div>`
            : nothing}
        </div>
      </details>
      ${this._profilHtml()} ${this._besitzKarte(f)}`;
  }

  /** Speichert den vorgemerkten Besitz; bei einem Fehler bleibt der Dialog offen und nennt den Grund. */
  async _besitzSenden(werte, fahrzeug_id) {
    const { eintrag } = this._dialog;
    const id = eintrag.besitz?.id;
    const daten = { ...werte, fahrzeug_id };
    if (!id) for (const k of Object.keys(daten)) if (daten[k] === null) delete daten[k];
    try {
      const neu = await this.api.befehl("besitz_speichern", id ? { eintrag_id: id, werte: daten } : { werte: daten });
      this._dialog = { art: "aendern", eintrag: { ...eintrag, besitz: { ...eintrag.besitz, ...daten, ...neu } } };
      this._besitzNeu = null;
      return true;
    } catch (err) {
      if (err?.code === "unauthorized" || err?.code === "not_found") throw err;
      this._meldeFehler({ ...err, text: `${this.t.vw.besitz}: ${this.grundText(err) ?? err?.text ?? this.t.fehler_intern}` });
      return false;
    }
  }

  _besitzKarte(f) {
    const t = this.t;
    const b = this._besitzNeu ? this._besitzNeu.werte : f?.besitz;
    const zeile = (name, wert) => (wert == null ? nothing : html`<div>${name}: ${wert}</div>`);
    const geld = (c) => (c == null ? null : betrag(c, this.sprache));
    return html`<div class="karte">
      <h3>${t.vw.besitz}</h3>
      ${this._besitzNeu ? html`<span class="marke">${t.vw.nicht_gespeichert}</span>` : nothing}
      ${b
        ? html`${zeile(t.vw.art, t.vw.besitzart[b.art])}
          ${zeile(t.vw.bezugsweg, wegOffen(b) ? t.vw.weg_offen : t.vw.weg[b.bezugsweg])}
          ${zeile(t.vw.beginn, datum(b.beginn, this.sprache))}
          ${zeile(t.vw.ende, b.ende ? datum(b.ende, this.sprache) : null)}
          ${zeile(t.kaufpreis, geld(b.kaufpreis_cent))} ${zeile(t.verkaufspreis, geld(b.verkaufspreis_cent))}
          ${zeile(t.rate, geld(b.rate_cent))}`
        : html`<p class="leise">${t.vw.kein_besitz}</p>`}
      <button type="button" class="knopf" @click=${() => this._besitzOeffnen(f)}>
        ${b ? t.vw.besitz_bearbeiten : t.vw.besitz_erfassen}
      </button>
    </div>`;
  }

  /** Zweiter Dialog über dem Fahrzeug; die Eingaben darunter bleiben erhalten. */
  _besitzOeffnen(f) {
    const b = f?.besitz ?? {};
    const geld = (c) => (c == null ? "" : festText(c, 2, this.sprache === "en" ? "." : ","));
    const komma = (s) => (s == null ? "" : this.sprache === "en" ? String(s) : String(s).replace(".", ","));
    const text = (v) => (v == null ? "" : String(v));
    this._besitz = { altWeg: wegOffen(this._besitzNeu?.werte ?? b), geaendert: this._geaendert, fehler: this._f };
    const gespeichert = {
      art: b.art ?? "",
      bezugsweg: wegOffen(b) ? "" : (b.bezugsweg ?? ""),
      finanzierung: b.finanzierung ?? "netto",
      beginn: b.beginn ?? "",
      anmeldedatum: b.anmeldedatum ?? "",
      ende: b.ende ?? "",
      ende_geplant: !!b.ende_geplant,
      km_beginn: text(b.km_beginn),
      kaufpreis_cent: geld(b.kaufpreis_cent),
      verkaufspreis_cent: geld(b.verkaufspreis_cent),
      rate_cent: geld(b.rate_cent),
      sonderzahlung_cent: geld(b.sonderzahlung_cent),
      versicherung_inklusive: !!b.versicherung_inklusive,
      vereinbarte_laufleistung_km: text(b.vereinbarte_laufleistung_km),
      laufleistung_bezug: b.laufleistung_bezug ?? "",
      km_modell: b.km_modell ?? "",
      satz_mehr_eur_km: komma(b.satz_mehr_eur_km),
      satz_minder_eur_km: komma(b.satz_minder_eur_km),
      bruttolistenpreis_cent: geld(b.bruttolistenpreis_cent),
      zinssatz: komma(b.zinssatz),
    };
    this._w = { ...this._w, ...gespeichert, ...this._besitzNeu?.roh };
    this._f = {};
    this._geaendert = false;
  }

  _besitzZu(uebernommen = false) {
    this._f = this._besitz.fehler;
    this._geaendert = uebernommen || this._besitz.geaendert;
    this._besitz = null;
    this._frage = false;
  }

  _besitzAbbrechen() {
    if (!this._geaendert) return this._besitzZu();
    const t = this.t;
    this._frage = {
      text: t.verwerfen_frage,
      ja: t.verwerfen,
      nein: t.weiter_bearbeiten,
      tun: () => this._besitzZu(),
    };
  }

  /** Prüft die Felder und legt die Angaben im Fahrzeugdialog ab; gesendet wird erst mit dem Fahrzeug. */
  _besitzUebernehmen() {
    const t = this.t;
    const w = this._w;
    const fehler = {};
    const werte = {
      art: w.art,
      bezugsweg: w.bezugsweg,
      finanzierung: w.finanzierung,
      beginn: w.beginn,
      anmeldedatum: w.anmeldedatum || null,
      ende: w.ende || null,
      ende_geplant: w.ende_geplant ? 1 : 0,
    };
    if (!werte.bezugsweg && this._besitz.altWeg && w.art === "kauf") werte.bezugsweg = "freier_markt";
    for (const k of ["art", "bezugsweg", "beginn"]) if (!werte[k]) fehler[k] = t.fehler_pflicht;
    const zahl = (k, lesen, meldung, pflicht = false) => {
      const text = w[k].trim();
      werte[k] = text ? lesen(text) : null;
      if (text && werte[k] === null) fehler[k] = meldung;
      else if (!text && pflicht) fehler[k] = t.fehler_pflicht;
    };
    const satz = (s) => dezimalText(s, 4);
    zahl("km_beginn", kilometer, t.fehler_km, true);
    zahl("kaufpreis_cent", betragZuCent, t.fehler_betrag, w.art === "kauf");
    zahl("verkaufspreis_cent", betragZuCent, t.fehler_betrag);
    zahl("rate_cent", betragZuCent, t.fehler_betrag, w.art === "leasing_miete");
    zahl("sonderzahlung_cent", betragZuCent, t.fehler_betrag);
    zahl("vereinbarte_laufleistung_km", kilometer, t.fehler_km, !!w.laufleistung_bezug);
    zahl("satz_mehr_eur_km", satz, t.vw.fehler_zahl);
    zahl("satz_minder_eur_km", satz, t.vw.fehler_zahl);
    zahl("bruttolistenpreis_cent", betragZuCent, t.fehler_betrag);
    zahl("zinssatz", satz, t.vw.fehler_zahl);
    werte.laufleistung_bezug = w.laufleistung_bezug || null;
    werte.km_modell = w.km_modell || null;
    werte.versicherung_inklusive = w.versicherung_inklusive ? 1 : 0;
    if (w.vereinbarte_laufleistung_km.trim() && !w.laufleistung_bezug) fehler.laufleistung_bezug = t.fehler_pflicht;
    // Angaben anderer Besitzarten werden geleert.
    if (w.art !== "kauf") werte.kaufpreis_cent = werte.verkaufspreis_cent = null;
    if (w.art !== "leasing_miete") {
      for (const k of ["rate_cent", "sonderzahlung_cent", "vereinbarte_laufleistung_km"]) werte[k] = null;
      for (const k of ["laufleistung_bezug", "km_modell", "versicherung_inklusive"]) werte[k] = null;
    }
    if (werte.km_modell !== "satz") werte.satz_mehr_eur_km = werte.satz_minder_eur_km = null;
    if (Object.keys(fehler).length) return this.zeigeFehlerfelder(fehler);
    const roh = Object.fromEntries(BESITZ_FELDER.map((k) => [k, w[k]]));
    this._besitzNeu = { werte, roh };
    this._besitzZu(true);
  }

  _besitzKoerper() {
    const t = this.t;
    const w = this._w;
    const geld = (k, label, pflicht = false) => this.textFeld(k, label, { pflicht, modus: "decimal", einheit: "€" });
    const datumFeld = (k, label, pflicht = false) => this.textFeld(k, label, { pflicht, art: "date" });
    const schalter = (k, label) => schalterfeld({ label, an: w[k], bei: (an) => this._setze(k, an) });
    const paare = (texte) => Object.entries(texte);
    return html`<div class="formular">
        ${this.wahlFeld("art", t.vw.art, ARTEN.map((a) => [a, t.vw.besitzart[a]]), { pflicht: true })}
        ${this.wahlFeld(
          "bezugsweg",
          t.vw.bezugsweg,
          (WEGE[w.art] ?? Object.keys(t.vw.weg)).map((k) => [k, t.vw.weg[k]]),
          { pflicht: true },
        )}
        ${this._besitz.altWeg && w.art === "kauf" && !w.bezugsweg
          ? html`<p class="hinweis ganz">${t.vw.weg_offen}. ${t.vw.weg_hinweis}</p>`
          : nothing}
        ${datumFeld("beginn", t.vw.beginn, true)}
        ${this.textFeld("km_beginn", t.vw.km_beginn, { pflicht: true, modus: "numeric", einheit: "km" })}
        ${datumFeld("anmeldedatum", t.vw.anmeldedatum)} ${datumFeld("ende", t.vw.ende)}
        ${schalter("ende_geplant", t.vw.ende_geplant)}
        ${this.wahlFeld("finanzierung", t.vw.finanzierung, paare(t.vw.finanzierungsart))}
        ${w.art === "kauf"
          ? html`${geld("kaufpreis_cent", t.kaufpreis, true)} ${geld("verkaufspreis_cent", t.verkaufspreis)}`
          : nothing}
        ${w.art === "leasing_miete"
          ? html`${geld("rate_cent", t.rate, true)} ${geld("sonderzahlung_cent", t.vw.sonderzahlung)}
              ${schalter("versicherung_inklusive", t.vw.versicherung_inklusive)}
              ${this.textFeld("vereinbarte_laufleistung_km", t.vw.laufleistung, { modus: "numeric", einheit: "km" })}
              ${this.wahlFeld("laufleistung_bezug", t.vw.laufleistung_bezug, paare(t.vw.bezug))}
              <div class="feld">
                <label for="km_modell">${t.vw.km_modell} <span class="leise">${t.optional}</span></label>
                <div class="eingabe">
                  <select id="km_modell" @change=${(e) => this._setze("km_modell", e.target.value)}>
                    <option value="" .selected=${w.km_modell === ""}></option>
                    <option value="satz" .selected=${w.km_modell === "satz"}>${t.vw.satz}</option>
                    <option value="staffel" .selected=${w.km_modell === "staffel"} disabled>${t.vw.staffel}</option>
                  </select>
                </div>
                ${this._f.km_modell ? html`<span class="fehlertext">${this._f.km_modell}</span>` : nothing}
              </div>
              ${w.km_modell === "satz"
                ? html`${this.textFeld("satz_mehr_eur_km", t.vw.satz_mehr, { modus: "decimal", einheit: "€/km" })}
                  ${this.textFeld("satz_minder_eur_km", t.vw.satz_minder, { modus: "decimal", einheit: "€/km" })}`
                : nothing}`
          : nothing}
        ${w.art === "dienstwagen" ? geld("bruttolistenpreis_cent", t.vw.bruttolistenpreis) : nothing}
      </div>
      <details>
        <summary>${symbol("winkel")}${t.vw.weitere}</summary>
        <div class="formular">
          ${w.art === "dienstwagen" ? nothing : geld("bruttolistenpreis_cent", t.vw.bruttolistenpreis)}
          ${this.textFeld("zinssatz", t.vw.zinssatz, { modus: "decimal", einheit: "%" })}
        </div>
      </details>`;
  }

  loeschKnopf() {
    const t = this.t;
    const { art, eintrag } = this._dialog;
    if (art === "neu") return null;
    return {
      text: t.vw.fahrzeug_loeschen,
      frage: {
        text: t.vw.fahrzeug_frage.replace("{name}", eintrag.name),
        ja: t.vw.ja_papierkorb,
        tun: () =>
          this.senden(async () => {
            await this.api.befehl("fahrzeug_loeschen", { eintrag_id: eintrag.id });
            await this.fertig();
          }),
      },
    };
  }

  dialogTitel() {
    return this.t.fahrzeug;
  }

  kopfHtml() {
    return html`<div slot="kopf">${this._aktivSchalter(this._dialog.eintrag, !!this._besitzNeu)}</div>`;
  }

  zusatzHtml() {
    return html`${this._besitz ? this._besitzDialog() : nothing} ${this._aktiv ? this._aktivDialog() : nothing}`;
  }

  _besitzDialog() {
    const t = this.t;
    const f = this._dialog.eintrag;
    const frage = {
      text: t.papierkorb_frage,
      ja: t.ja_loeschen,
      tun: () => {
        this._besitzZu();
        return this.senden(async () => {
          await this.api.befehl("besitz_loeschen", { eintrag_id: f.besitz.id });
          this._besitzNeu = null;
          this._dialog = { art: "aendern", eintrag: { ...this._dialog.eintrag, besitz: null } };
          await this.lade();
        });
      },
    };
    return html`<ccp-dialog
      .titel=${t.vw.besitz}
      .sprache=${this.sprache}
      ?schmal=${this.schmal}
      @ccp-schliessen=${(ev) => {
        ev.stopPropagation();
        this._besitzZu();
      }}
    >
      ${this._besitzKoerper()}
      ${this._frage
        ? nothing
        : html`<div slot="fuss" class="dialogfuss-inhalt">
            ${f?.besitz
              ? html`<button type="button" class="knopf links" @click=${() => (this._frage = frage)}>
                  ${t.vw.besitz_loeschen}
                </button>`
              : nothing}
            <button type="button" class="knopf" @click=${() => this._besitzAbbrechen()}>${t.abbrechen}</button>
            <button type="button" class="knopf haupt" @click=${() => this._besitzUebernehmen()}>
              ${t.vw.uebernehmen}
            </button>
          </div>`}
    </ccp-dialog>`;
  }

  /** Aktiv heißt: kein eingetretenes Ende. Ohne gespeicherten Besitz ist der Schalter gesperrt. */
  _aktivSchalter(f, vorgemerkt = false) {
    const t = this.t;
    const b = f?.besitz;
    const grund = vorgemerkt ? t.vw.erst_speichern : b ? null : t.vw.erst_besitz;
    return html`<label class="schalter aktivschalter">
      <input
        type="checkbox"
        role="switch"
        .checked=${!!b && zustand(b, this.heute) !== "zustand_beendet"}
        ?disabled=${!!grund}
        @click=${(e) => {
          e.preventDefault();
          const aktiv = zustand(b, this.heute) !== "zustand_beendet";
          this._aktiv = { f, ein: !aktiv, datum: this.heute, preis: "", fehler: {}, meldung: null };
        }}
      />
      <span>${t.vw.ist_aktiv}${grund ? html` <span class="leise">(${grund})</span>` : nothing}</span>
    </label>`;
  }

  _aktivDialog() {
    const t = this.t;
    const a = this._aktiv;
    const b = a.f.besitz;
    const zu = () => (this._aktiv = null);
    const feld = (k, label, o) =>
      eingabefeld({
        id: `aktiv_${k}`,
        label,
        wert: a[k],
        fehler: a.fehler[k],
        ...o,
        bei: (v) => (this._aktiv = { ...this._aktiv, [k]: v, fehler: {} }),
      });
    return html`<ccp-dialog
      klein
      .titel=${t.bitte_bestaetigen}
      .sprache=${this.sprache}
      @ccp-schliessen=${(ev) => {
        ev.stopPropagation();
        zu();
      }}
    >
      <p>${(a.ein ? t.vw.aktiv_ein_text : t.vw.aktiv_aus_text).replace("{name}", a.f.name)}</p>
      ${a.ein
        ? b.verkaufspreis_cent != null
          ? html`<p>${t.vw.verkaufspreis_weg}</p>`
          : nothing
        : html`<div class="formular">
            ${feld("datum", t.vw.ende, { art: "date" })}
            ${b.art === "kauf"
              ? feld("preis", t.verkaufspreis, { optional: t.optional, modus: "decimal", einheit: "€" })
              : nothing}
          </div>`}
      ${a.meldung ? html`<p class="meldung fehler" role="alert">${a.meldung}</p>` : nothing}
      <div slot="fuss" class="dialogfuss-inhalt">
        <button type="button" class="knopf" @click=${zu}>${t.abbrechen}</button>
        <button type="button" class="knopf haupt" @click=${() => this._aktivSpeichern()}>
          ${a.ein ? t.vw.aktiv_ein_ja : t.vw.aktiv_aus_ja}
        </button>
      </div>
    </ccp-dialog>`;
  }

  async _aktivSpeichern() {
    const t = this.t;
    const { f, ein, datum: tag, preis } = this._aktiv;
    const werte = { fahrzeug_id: f.id, ende: ein ? null : tag, ende_geplant: 0 };
    const fehler = {};
    if (ein) {
      if (f.besitz.verkaufspreis_cent != null) werte.verkaufspreis_cent = null;
    } else {
      if (!tag) fehler.datum = t.fehler_pflicht;
      if (preis.trim()) {
        werte.verkaufspreis_cent = betragZuCent(preis.trim());
        if (werte.verkaufspreis_cent === null) fehler.preis = t.fehler_betrag;
      }
    }
    if (Object.keys(fehler).length) return (this._aktiv = { ...this._aktiv, fehler });
    if (this._beschaeftigt) return;
    this._beschaeftigt = true;
    try {
      await this.api.befehl("besitz_speichern", { eintrag_id: f.besitz.id, werte });
      this._aktiv = null;
      const eintrag = this._dialog?.eintrag;
      if (eintrag) this._dialog = { ...this._dialog, eintrag: { ...eintrag, besitz: { ...eintrag.besitz, ...werte } } };
      else this._meldung = { text: t.gespeichert, fehler: false };
      this._datenGeaendert();
      await this.lade();
    } catch (err) {
      this._aktiv = { ...this._aktiv, meldung: this.grundText(err) ?? err?.text ?? t.fehler_intern };
      if (err?.code === "unauthorized") this._meldeFehler(err);
    } finally {
      this._beschaeftigt = false;
    }
  }

  inhalt() {
    if (this.nurNeu) return this.dialogHtml();
    const t = this.t;
    const { fahrzeuge, bilder } = this._daten;
    const besitz = (b) => (b ? `${t.vw.besitzart[b.art]}, ${datum(b.beginn, this.sprache)}` : t.vw.kein_besitz);
    return html`${this.meldungHtml()}
      <div class="werkzeuge">
        <button type="button" class="knopf haupt" @click=${() => this._fahrzeugOeffnen(null)}>${t.vw.neues_fahrzeug}</button>
      </div>
      <table class="tabelle">
        <thead>
          <tr>
            <th>${t.vw.foto}</th>
            <th>${t.vw.name}</th>
            <th>${t.antrieb_name}</th>
            <th>${t.vw.besitz}</th>
            <th>${t.vw.status}</th>
          </tr>
        </thead>
        <tbody>
          ${fahrzeuge.map(
            (f) => html`<tr @click=${() => this._fahrzeugOeffnen(f)}>
              <td>${bilder[f.id] ? html`<img class="foto" src=${bilder[f.id]} alt=${f.name} />` : nothing}</td>
              <td>
                <button type="button" class="zeilenknopf">${f.name}</button>
                ${zustand(f.besitz, this.heute) === "zustand_beendet"
                  ? html`<span class="marke">${t.inaktiv}</span>`
                  : nothing}
              </td>
              <td>${t.vw.antrieb[f.antrieb]}</td>
              <td>${besitz(f.besitz)}</td>
              <td @click=${(e) => e.stopPropagation()}>${this._aktivSchalter(f)}</td>
            </tr>`,
          )}
        </tbody>
      </table>
      ${this._dialog ? this.dialogHtml() : this._aktiv ? this._aktivDialog() : nothing}`;
  }
}

if (!customElements.get("ccp-verwaltung-fahrzeuge")) {
  customElements.define("ccp-verwaltung-fahrzeuge", VerwaltungFahrzeuge);
}
