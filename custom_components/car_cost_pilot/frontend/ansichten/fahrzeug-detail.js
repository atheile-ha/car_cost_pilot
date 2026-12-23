import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { betrag, besitzdauer, datum, dezimal, mengeneinheit, zahl } from "../format.js";
import { betragZuCent } from "../eingabe.js";
import { eingabefeld, festText, schluesselfeld } from "../formular.js";
import { aktuellerWert, formular, karten } from "../stile.js";
import { symbol } from "../symbole.js";
import { kategorieName } from "../bausteine/diagramm.js";
import "../bausteine/kostenband.js";
import { DialogeBasis } from "./dialoge-basis.js";

const QUELLEN = ["schaetzung", "dat_schwacke", "haendlerangebot"];
const LISTE = "/car_cost_pilot/fahrzeuge";

const istElektro = (f) => f.kraftstoffart === "strom";
const istKauf = (f) => f.besitz?.art === "kauf";

/** Detailansicht eines Fahrzeugs: Kennzahlen, Diagramme, Aktueller Wert, Fahrzeugdaten. */
export class FahrzeugDetail extends DialogeBasis {
  static properties = {
    ...DialogeBasis.properties,
    unterpfad: { type: String },
    _b: { state: true },
    _foto: { state: true },
    _w: { state: true },
    _posten: { state: true },
    _fe: { state: true },
    _laeuft: { state: true },
    _loeschFrage: { state: true },
  };

  static styles = [
    DialogeBasis.styles,
    karten,
    formular,
    aktuellerWert,
    css`
      .kopfblock { display: flex; align-items: flex-start; gap: 16px; margin-bottom: 16px; }
      .kopfzeile { flex: 1; min-width: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
      .kopfzeile h1 { flex: 1; min-width: 0; margin: 0; font-size: 20px; }
      .verweise { display: flex; gap: 8px; }
      .foto { width: 320px; max-width: 320px; height: auto; border-radius: 12px; }
      :host([schmal]) .kopfblock { flex-direction: column; }
      :host([schmal]) .foto { order: -1; width: 100%; }
      :host([schmal]) .verweise { flex-basis: 100%; }
      .gross { font-size: 28px; font-weight: 600; font-variant-numeric: tabular-nums; }
      .karte h2 { margin: 0 0 8px; font-size: 14px; }
      .karte .leise, .karte .hinweis { margin: 4px 0; }
      .bestaetigung { display: flex; gap: 8px; align-items: center; }
      .wertkurz { display: grid; grid-template-columns: max-content max-content; align-items: baseline; gap: 4px 32px; margin: 0; }
      .wertkurz dd { margin: 0; text-align: right; font-variant-numeric: tabular-nums; }
      .wertfuss { display: flex; justify-content: space-between; gap: 8px; margin-top: 32px; }
      .wertfuss .knopf + .knopf { margin-left: auto; }
      :host([schmal]) .wertkurz { grid-template-columns: minmax(0, 1fr) max-content; gap: 4px 16px; }
      :host([schmal]) .wertfuss { flex-direction: column; }
      :host([schmal]) .wertfuss .knopf + .knopf { margin-left: 0; }
    `,
  ];

  constructor() {
    super();
    this._b = {};
    this._foto = null;
    this._w = null;
    this._fe = {};
    this._loeschFrage = false;
  }

  updated(geaendert) {
    if (geaendert.has("unterpfad") && geaendert.get("unterpfad") !== undefined) {
      this._daten = null;
      this._b = {};
      this._foto = null;
      this.lade();
    }
  }

  async laden() {
    const nr = this._nr;
    const liste = await this.api.fahrzeuge(true);
    const f = liste.eintraege.find((x) => x.id === this.unterpfad) ?? null;
    if (!f) return { fahrzeug: null, k: null };
    const r = this.rechte;
    const bereich = (schluessel, aufruf) =>
      aufruf().then(
        (w) => (Array.isArray(w?.eintraege) ? { w } : { fehler: true }),
        () => ({ fehler: true }),
      ).then((e) => {
        if (nr === this._nr) this._b = { ...this._b, [schluessel]: e };
      });
    if (r.finanzdetails) {
      bereich("verlauf", () => this.api.verlauf(f.id));
      bereich("kalenderjahre", () => this.api.kalenderjahre(f.id));
      if (istKauf(f)) bereich("restwerte", () => this.api.restwerte(f.id));
    }
    if (!istElektro(f)) bereich("tankungen", () => this.api.tankungen(f.id));
    this._ladeFoto(f.id, nr);
    const k = await this.api.kennzahlen(f.id).catch(() => null);
    return { fahrzeug: f, k };
  }

  /** Kostenposten des Fahrzeugs für das Popup; bis zur Antwort bleibt die Liste leer. */
  async _postenOeffnen(f) {
    this._posten = null;
    this.oeffne("kosten");
    const nr = this._nr;
    try {
      const antwort = await this.api.kostenposten(f.id);
      this._posten = Array.isArray(antwort?.eintraege) ? antwort.eintraege : false;
    } catch {
      this._posten = false;
    }
    if (nr !== this._nr) this._posten = null;
  }

  /** Kompakte Tabelle für die Popups Kosten und Tankungen. */
  _postenTabelle(zeilen, kopf) {
    const t = this.t;
    if (zeilen === false) return html`<p class="meldung fehler" role="alert">${t.bereich_fehler}</p>`;
    if (zeilen === null) return html`<p class="leise">${t.laedt}</p>`;
    if (zeilen.length === 0) return html`<p class="leise">${t.keine_daten_bereich}</p>`;
    return html`<div class="wertverlauf">
      <table>
        <thead><tr>${kopf.map((k) => html`<th>${k}</th>`)}</tr></thead>
        <tbody>
          ${zeilen.map((z) => html`<tr>${z.map((c, i) => html`<td class=${i === z.length - 1 ? "r" : ""}>${c}</td>`)}</tr>`)}
        </tbody>
      </table>
    </div>`;
  }

  _kostenPopup() {
    const t = this.t;
    const s = this.sprache;
    const zeilen = Array.isArray(this._posten)
      ? [...this._posten]
          .sort((a, b) => (a.datum < b.datum ? 1 : -1))
          .map((e) => [
            datum(e.datum, s),
            kategorieName(t, e.kategorie) ?? e.kategorie,
            e.betrag_cent == null ? "" : betrag(e.betrag_cent, s),
          ])
      : this._posten;
    return this._postenTabelle(zeilen, [t.datum, t.kategorie, t.betrag]);
  }

  _tankungenPopup() {
    const t = this.t;
    const einheit = mengeneinheit(this._daten.fahrzeug.kraftstoffart);
    const s = this.sprache;
    const w = this._b.tankungen;
    const zeilen = w?.w
      ? [...w.w.eintraege]
          .sort((a, b) => Date.parse(b.zeitpunkt) - Date.parse(a.zeitpunkt))
          .map((e) => [
            datum(e.zeitpunkt.slice(0, 10), s),
            `${dezimal(e.menge_ml / 1000, 2, 3, s)} ${einheit}`,
            e.betrag_cent == null ? "" : betrag(e.betrag_cent, s),
          ])
      : w
        ? false
        : null;
    return this._postenTabelle(zeilen, [t.datum, t.menge, t.betrag]);
  }

  /** Das große Foto wird nur geholt, wenn es eines gibt; ohne Foto bleibt der Kopf ohne Platzhalter. */
  async _ladeFoto(id, nr) {
    try {
      const { bilder } = await this.api.fahrzeugbilderKlein([id]);
      if (!bilder?.[id]) return;
      const { gross } = await this.api.fahrzeugbild(id);
      if (nr === this._nr) this._foto = gross;
    } catch {
      // Ohne Foto ist die Ansicht vollständig.
    }
  }

  neuLaden() {
    return this.lade();
  }

  kopf() {
    const t = this.t;
    const f = this._daten?.fahrzeug;
    const verweise = f && (this.rechte?.erfassen || this.rechte?.finanzdetails);
    return html`<div class="kopfblock">
      <div class="kopfzeile">
        <a class="symbolknopf" href=${LISTE} aria-label=${t.zurueck} title=${t.zurueck}>${symbol("zurueck")}</a>
        ${f ? html`<h1>${f.name}</h1>` : html`<h1></h1>`}
        ${verweise
          ? html`<div class="verweise">
              <button type="button" class="knopf" @click=${() => this._postenOeffnen(f)}>${t.kosten}</button>
              ${istElektro(f)
                ? nothing
                : html`<button type="button" class="knopf" @click=${() => this.oeffne("tankungen")}>${t.tankungen}</button>`}
            </div>`
          : nothing}
      </div>
      ${f && this._foto ? html`<img class="foto" src=${this._foto} alt=${f.name} />` : nothing}
    </div>`;
  }

  inhalt() {
    const t = this.t;
    const { fahrzeug: f, k } = this._daten;
    if (!f) {
      return html`<p class="leer">${t.nicht_gefunden} <a href=${LISTE}>${t.zu_den_fahrzeugen}</a></p>`;
    }
    const fin = this.rechte?.finanzdetails;
    const kauf = istKauf(f);
    return html`${this.meldungHtml()}
      <div class="raster">
        <section class="karte ganz">${this._kennzahlen(f, k)}</section>
        ${k?.kosten ? html`<section class="karte ganz">${this._kmKosten(f, k)}</section>` : nothing}
        ${fin ? html`<section class="karte">${this._kmVerlauf(f)}</section>` : nothing}
        ${fin ? html`<section class="karte">${this._jahre()}</section>` : nothing}
        ${istElektro(f) ? nothing : html`<section class="karte">${this._preis(f)}</section>`}
        ${istElektro(f) ? nothing : html`<section class="karte">${this._verbrauch(f, k)}</section>`}
        ${fin && kauf ? html`<section class="karte ganz">${this._wert(f, k)}</section>` : nothing}
        <section class="karte ganz">${this._daten_block(f, k)}</section>
      </div>
      ${this.dialogHtml()}`;
  }

  // ---- Kennzahlen ----
  _kz(name, wert, klein) {
    return html`<div><dt>${name}</dt><dd>${wert}${klein ? html` <small>${klein}</small>` : nothing}</dd></div>`;
  }

  _kennzahlen(f, k) {
    const t = this.t;
    if (!k) return html`<p class="meldung fehler" role="alert">${t.bereich_fehler}</p>`;
    const l = k.verbrauch?.real_l_100km;
    const zeilen = [
      this._kz(f.besitz?.ende ? t.besitzdauer : t.in_besitz, besitzdauer(k.zeit.besitzmonate, this.sprache)),
      this._kz(t.kilometerstand, html`${zahl(k.km.km_aktuell, this.sprache)} <small>km</small>`),
      this._kz(t.km_seit_uebernahme, html`${zahl(k.km.gefahren, this.sprache)} <small>km</small>`),
      this._kz(t.fahrleistung, zahl(k.km.fahrleistung_jahr, this.sprache), t.je_jahr_einheit),
    ];
    if (!istElektro(f) && l != null) {
      zeilen.push(this._kz(f.antrieb === "phev" ? t.kraftstoffverbrauch : t.verbrauch, dezimal(l, 2, 2, this.sprache), `${mengeneinheit(f.kraftstoffart)}/100 km`));
    }
    if (k.kosten) zeilen.push(this._kz(t.kosten, betrag(k.kosten.je_monat.gesamt, this.sprache), t.im_monat));
    if (k.km.prognose_ende != null) zeilen.push(this._kz(t.prognose, zahl(k.km.prognose_ende, this.sprache), "km"));
    if (f.besitz?.vereinbarte_laufleistung_km != null) {
      zeilen.push(this._kz(t.km_vereinbart, zahl(f.besitz.vereinbarte_laufleistung_km, this.sprache), "km"));
    }
    return html`<dl class="kennzahlen">${zeilen}</dl>`;
  }

  // ---- Was ein Kilometer kostet ----
  _kmKosten(f, k) {
    const t = this.t;
    const hinweise = k.hinweise
      .map((h) => ({ stromverbrauch_nicht_berechnet: t.ohne_stromkosten, restwert_fehlt: t.ohne_wertverlust_fehlt })[h.code])
      .filter(Boolean);
    return html`<ccp-kostenband
      .sprache=${this.sprache}
      ?schmal=${this.schmal}
      .kosten=${k.kosten}
      .gefahren=${k.km.gefahren}
      .besitzart=${f.besitz?.art}
      .hinweise=${hinweise}
    ></ccp-kostenband>`;
  }

  // ---- Diagramme ----
  _bereich(titel, schluessel, inhalt) {
    const t = this.t;
    const e = this._b[schluessel];
    if (e?.fehler) return html`<h2 class="abschnitt">${titel}</h2><p class="meldung fehler" role="alert">${t.bereich_fehler}</p>`;
    if (e === undefined) return html`<h2 class="abschnitt">${titel}</h2><p class="leise">${t.laedt}</p>`;
    return inhalt(e.w);
  }

  /** Bereich ohne Diagramm: eigene Überschrift mit Hinweis. */
  _leer(titel, text) {
    return html`<h2 class="abschnitt">${titel}</h2><p class="leer">${text}</p>`;
  }

  _kmVerlauf(f) {
    const t = this.t;
    const kauf = istKauf(f);
    return this._bereich(t.kosten_je_km, "verlauf", (w) => {
      const pk = w.eintraege
        .filter((p) => p.je_km != null && (!kauf || p.je_km_ohne_wertverlust != null))
        .map((p) => ({ datum: p.datum, text: datum(p.datum, this.sprache), werte: kauf ? [p.je_km, p.je_km_ohne_wertverlust] : [p.je_km] }));
      if (w.eintraege.length === 0) return this._leer(t.kosten_je_km, t.keine_daten_bereich);
      if (pk.length < 2) return this._leer(t.kosten_je_km, t.ab_km.replace("{km}", zahl(f.mindest_km_verlauf ?? 2000, this.sprache)));
      const reihen = kauf
        ? [{ name: t.mit_wertverlust, farbe: "--ccp-akzent" }, { name: t.ohne_wertverlust, farbe: "--ccp-leise" }]
        : [{ name: t.kosten_je_km, farbe: "--ccp-akzent" }];
      return html`<ccp-diagramm
        .sprache=${this.sprache}
        ?schmal=${this.schmal}
        .konfig=${{ art: "linien", titel: t.kosten_je_km, kopf: t.daten_x_achse, einheit: t.cent_km_kurz, stellen: 1, punkte: pk, reihen }}
      ></ccp-diagramm>`;
    });
  }

  _jahre() {
    const t = this.t;
    return this._bereich(t.kosten_je_jahr, "kalenderjahre", (w) => {
      const jahre = [...w.eintraege].sort((a, b) => a.jahr - b.jahr).slice(-5);
      const namen = [...new Set(jahre.flatMap((j) => Object.keys(j.kategorien)))].filter((n) => n !== "einnahme");
      const wert = (j, n) => n === "wertverlust" ? j.wertverlust_cent : (j.kategorien[n]?.angerechnet_cent ?? 0);
      const alle = [...namen, "wertverlust"].filter((n) => jahre.some((j) => wert(j, n) > 0));
      if (!alle.length) return this._leer(t.kosten_je_jahr, t.keine_daten_bereich);
      return html`<ccp-diagramm
        .sprache=${this.sprache}
        ?schmal=${this.schmal}
        .konfig=${{
          art: "saeulen",
          titel: t.kosten_je_jahr,
          kopf: t.einheit.jahr[0],
          einheit: "€",
          stellen: 0,
          punkte: jahre.map((j) => ({ text: String(j.jahr), werte: alle.map((n) => wert(j, n) / 100) })),
          reihen: alle.map((n) => ({ name: n === "wertverlust" ? t.kat_wertverlust : kategorieName(t, n), farbe: `--ccp-d-${n}` })),
        }}
      ></ccp-diagramm>`;
    });
  }

  _sortiert(w) {
    return [...w.eintraege].sort((a, b) => String(a.zeitpunkt).localeCompare(String(b.zeitpunkt)));
  }

  _linie(titel, punkte, einheit, stellen) {
    const t = this.t;
    if (punkte.length < 1) return this._leer(titel, t.keine_daten_bereich);
    return html`<ccp-diagramm
      .sprache=${this.sprache}
      ?schmal=${this.schmal}
      .konfig=${{
        art: "linien",
        titel,
        kopf: t.daten_x_achse,
        einheit,
        stellen,
        punkte: punkte.map((p) => ({ datum: p.tag, text: datum(p.tag, this.sprache), werte: [p.wert] })),
        reihen: [{ name: titel, farbe: "--ccp-akzent" }],
      }}
    ></ccp-diagramm>`;
  }

  _preis(f) {
    const t = this.t;
    return this._bereich(t.kraftstoffpreis, "tankungen", (w) => {
      const p = this._sortiert(w)
        .filter((x) => x.menge_ml > 0 && x.betrag_cent != null)
        .map((x) => ({ tag: String(x.zeitpunkt).slice(0, 10), wert: (x.betrag_cent * 10) / x.menge_ml }));
      return this._linie(t.kraftstoffpreis, p, `€/${mengeneinheit(f.kraftstoffart)}`, 3);
    });
  }

  /** Verbrauch je Segment aus den Kennzahlen: berechnet und, wenn überall vorhanden, Bordcomputer; Datum über ende_id. */
  _verbrauch(f, k) {
    const t = this.t;
    const titel = f.antrieb === "phev" ? t.kraftstoffverbrauch : t.verbrauch;
    return this._bereich(titel, "tankungen", (w) => {
      const tage = new Map(w.eintraege.map((x) => [x.id, String(x.zeitpunkt).slice(0, 10)]));
      const alle = k?.verbrauch.segmente ?? [];
      const segmente = alle.filter((s) => s.l_100km !== null && tage.has(s.ende_id));
      // Zwischenstücke aus dem Füllstand (R5a), soweit dort kein Segment endet.
      const enden = new Set(alle.map((s) => s.ende_id));
      const stuecke = (k?.verbrauch.zwischenstuecke ?? []).filter(
        (z) => z.aus_fuellstand && z.l_100km !== null && !enden.has(z.ende_id) && tage.has(z.ende_id),
      );
      if (segmente.length + stuecke.length < 1) return this._leer(titel, t.keine_daten_bereich);
      const mitAnzeige = segmente.length > 0 && segmente.every((s) => s.anzeige !== null);
      const reihen = [{ name: t.berechnet, farbe: "--ccp-akzent" }, { name: t.anzeigeverbrauch, farbe: "--ccp-leise" }].slice(0, mitAnzeige ? 2 : 1);
      return html`<ccp-diagramm
        .sprache=${this.sprache}
        ?schmal=${this.schmal}
        .konfig=${{
          art: "linien",
          titel,
          kopf: t.daten_x_achse,
          einheit: `${mengeneinheit(f.kraftstoffart)}/100 km`,
          stellen: 2,
          punkte: [...segmente, ...stuecke]
            .map((s) => ({ ende: tage.get(s.ende_id), s }))
            .sort((a, b) => a.ende.localeCompare(b.ende))
            .map(({ ende, s }) => ({
              datum: ende,
              text: datum(ende, this.sprache),
              werte: [s.l_100km, s.anzeige ?? null].slice(0, reihen.length),
              marke: !!s.aus_fuellstand,
              quelle: s.aus_fuellstand ? t.aus_fuellstand : t.volltankung,
            })),
          reihen,
          quelle: stuecke.length > 0 ? t.quelle : null,
        }}
      ></ccp-diagramm>`;
    });
  }

  // ---- Aktueller Wert ----
  _wertEintraege() {
    return [...(this._b.restwerte.w.eintraege)].sort((a, b) => b.datum.localeCompare(a.datum));
  }

  _wert(f, k) {
    const t = this.t;
    const verkauft = Boolean(f.besitz.ende);
    const e = this._b.restwerte;
    const zeile = (name, cent, gross) => html`<dt>${name}</dt><dd class=${gross ? "gross" : ""}>${betrag(cent, this.sprache)}</dd>`;
    const aktuell = verkauft
      ? f.besitz.verkaufspreis_cent != null && zeile(t.verkaufspreis, f.besitz.verkaufspreis_cent, true)
      : k?.kosten && zeile(t.aktueller_wert_geschaetzt, k.kosten.wertverlust.restwert_cent, true);
    const ohneEintrag = !verkauft && e?.w && e.w.eintraege.length === 0;
    const veraltet = !verkauft && (k?.hinweise ?? []).some((h) => h.code === "restwert_veraltet");
    return html`<h2 class="abschnitt">${verkauft ? t.wertverlauf : t.aktueller_wert}</h2>
      <dl class="wertkurz">
        ${f.besitz.kaufpreis_cent != null ? zeile(t.kaufpreis, f.besitz.kaufpreis_cent) : nothing}
        ${aktuell || nothing}
      </dl>
      ${verkauft ? html`<p class="leise">${t.verkauft_am} ${datum(f.besitz.ende, this.sprache)}</p>` : nothing}
      ${ohneEintrag ? html`<p class="leise">${t.kein_wert}</p>` : nothing}
      ${veraltet ? html`<p class="hinweis">${t.wert_veraltet}</p>` : nothing}
      ${e === undefined ? html`<p class="leise">${t.laedt}</p>` : nothing}
      ${e?.fehler ? html`<p class="meldung fehler" role="alert">${t.bereich_fehler}</p>` : nothing}
      <div class="wertfuss">
        <button type="button" class="knopf ohne" @click=${() => this.oeffne("wertverlauf")}>${t.details}</button>
        ${this.rechte?.verwalten
          ? html`<button type="button" class="knopf" @click=${() => this._wertOeffnen(null)}>${t.wert_eintragen}</button>`
          : nothing}
      </div>`;
  }

  /** Linie vom Kaufpreis über die eingetragenen Werte bis heute (verkauft: bis zum Verkauf). */
  _wertDiagramm(b, eintraege) {
    const t = this.t;
    const ende = b.ende
      ? { datum: b.ende, wert_cent: b.verkaufspreis_cent }
      : { datum: this.heute, wert_cent: this._daten.k?.kosten?.wertverlust.restwert_cent };
    const punkte = [{ datum: b.beginn, wert_cent: b.kaufpreis_cent }, ...[...eintraege].reverse(), ende]
      .filter((p) => p.wert_cent != null)
      .map((p) => ({ datum: p.datum, text: datum(p.datum, this.sprache), werte: [p.wert_cent / 100] }));
    if (punkte.length < 2) return nothing;
    const reihen = [{ name: t.wert, farbe: "--ccp-akzent" }];
    return html`<ccp-diagramm
      .sprache=${this.sprache}
      ?schmal=${this.schmal}
      .konfig=${{ art: "linien", titel: t.wertverlauf, kopf: t.datum, einheit: "€", stellen: 0, punkte, reihen, ohneTabelle: true }}
    ></ccp-diagramm>`;
  }

  /** Inhalt des Dialogs "Wertverlauf": Unterzeile, Datenpunkte, zuletzt der Kaufpreis. */
  _wertListe() {
    const t = this.t;
    const b = this._daten.fahrzeug.besitz;
    const e = this._b.restwerte;
    if (e === undefined) return html`<p class="leise">${t.laedt}</p>`;
    if (e.fehler) return html`<p class="meldung fehler" role="alert">${t.bereich_fehler}</p>`;
    const eintraege = this._wertEintraege();
    const n = eintraege.length;
    const sub = n === 0 ? t.kein_wert : (n === 1 ? t.geschaetzt_aus_1 : t.geschaetzt_aus_n.replace("{n}", n)).replace("{datum}", datum(eintraege[0].datum, this.sprache));
    return html`<p class="leise">${sub}</p>
      ${this._wertDiagramm(b, eintraege)}
      <div class="wertverlauf" style="max-height: calc(var(--ccp-hoehe) * 6 + 4px); overflow-y: auto">
        <table>
          <tbody>
            ${eintraege.map(
              (x) => html`<tr>
                <td>${datum(x.datum, this.sprache)}</td>
                <td>${t.quelle_art[x.quelle_art] ?? ""}</td>
                <td class="r">${betrag(x.wert_cent, this.sprache)}</td>
                <td class="stift">
                  ${this.rechte?.verwalten
                    ? html`<button type="button" class="symbolknopf" aria-label=${t.wert_bearbeiten} title=${t.wert_bearbeiten} @click=${() => this._wertOeffnen(x)}>${symbol("stift")}</button>`
                    : nothing}
                </td>
              </tr>`,
            )}
          </tbody>
        </table>
      </div>
      ${b.kaufpreis_cent != null
        ? html`<p class="leise">${t.kaufpreis}: ${betrag(b.kaufpreis_cent, this.sprache)} (${datum(b.beginn, this.sprache)})</p>`
        : nothing}`;
  }

  // ---- Fahrzeugdaten ----
  _daten_block(f, k) {
    const t = this.t;
    const b = f.besitz;
    const fin = this.rechte?.finanzdetails;
    const z = [];
    const add = (name, wert) => {
      if (wert != null && wert !== "") z.push(html`<div><dt>${name}</dt><dd>${wert}</dd></div>`);
    };
    add(t.fin, f.fin);
    add(t.hersteller, f.hersteller);
    add(t.modell, f.modell);
    add(t.antrieb_name, t.antrieb?.[f.antrieb]);
    add(t.kraftstoffsorte_standard, f.kraftstoffsorte_standard);
    add(t.kennzeichen, f.kennzeichen);
    add(t.baujahr, f.baujahr);
    add(t.besitz_seit, b?.beginn ? datum(b.beginn, this.sprache) : t.kein_besitz);
    if (!istElektro(f) && f.tankvolumen_ml != null) add(t.tankvolumen, `${zahl(f.tankvolumen_ml / 1000, this.sprache)} ${mengeneinheit(f.kraftstoffart)}`);
    if (f.akku_netto_wh != null) add(t.akku, `${zahl(f.akku_netto_wh / 1000, this.sprache)} kWh`);
    if (fin) {
      if (b?.kaufpreis_cent != null) add(t.kaufpreis, betrag(b.kaufpreis_cent, this.sprache));
      if (b?.rate_cent != null) add(t.rate, betrag(b.rate_cent, this.sprache));
      if (istKauf(f) && k?.kosten && !b.ende) add(t.aktueller_wert_geschaetzt, betrag(k.kosten.wertverlust.restwert_cent, this.sprache));
      if (b?.ende) {
        if (b.verkaufspreis_cent != null) add(t.verkaufspreis, betrag(b.verkaufspreis_cent, this.sprache));
        add(t.verkauft_am, datum(b.ende, this.sprache));
      }
    }
    return html`<h2 class="abschnitt">${t.fahrzeugdaten}</h2><dl class="steckbrief">${z}</dl>`;
  }

  // ---- Dialoge ----
  dialogTitel(art) {
    const t = this.t;
    return { restwert: t.wert_dialog, wertverlauf: t.wertverlauf, kosten: t.kosten, tankungen: t.tankungen }[art];
  }

  /** Der Wert-Dialog hat seine Schaltflächen im Formular. */
  formularFuss(art, eintrag) {
    if (art !== "wertverlauf") return nothing;
    return this.rechte?.verwalten
      ? html`<div slot="fuss" class="dialogfuss-inhalt">
          <button type="button" class="knopf haupt" @click=${() => this._wertOeffnen(null)}>${this.t.wert_eintragen}</button>
        </div>`
      : nothing;
  }

  formular(art, eintrag) {
    if (art === "kosten") return this._kostenPopup();
    if (art === "tankungen") return this._tankungenPopup();
    return art === "wertverlauf" ? this._wertListe() : this._wertFormular(eintrag);
  }

  _wertOeffnen(x) {
    this._w = x
      ? { datum: x.datum, wert: festText(x.wert_cent, 2, ","), quelle: x.quelle_art ?? "schaetzung" }
      : { datum: "", wert: "", quelle: "schaetzung" };
    this._fe = {};
    this._loeschFrage = false;
    this.oeffne("restwert", x);
  }

  _setze(feld, wert) {
    this._w = { ...this._w, [feld]: wert };
  }

  _wertFormular(eintrag) {
    const t = this.t;
    const w = this._w;
    const fe = this._fe;
    return html`<form class="formular" novalidate @submit=${(ev) => this._wertSpeichern(ev, eintrag)}>
      ${eingabefeld({ id: "w-datum", label: t.datum, art: "date", wert: w.datum, bei: (v) => this._setze("datum", v), pflicht: true, fehler: fe.datum })}
      ${eingabefeld({ id: "w-wert", label: t.wert, modus: "decimal", wert: w.wert, bei: (v) => this._setze("wert", v), pflicht: true, einheit: "€", fehler: fe.wert })}
      ${schluesselfeld({
        id: "w-quelle",
        label: t.quelle,
        wert: w.quelle,
        bei: (v) => this._setze("quelle", v),
        optionen: QUELLEN.map((q) => ({ wert: q, text: t.quelle_art[q] })),
        leer: false,
      })}
      ${eintrag && this._loeschFrage
        ? html`<div class="bestaetigung">
            <button type="button" class="knopf" @click=${() => (this._loeschFrage = false)}>${t.abbrechen}</button>
            <button type="button" class="knopf gefahr" ?disabled=${this._laeuft} @click=${() => this._wertLoeschen(eintrag)}>${t.wert_loeschen}</button>
          </div>`
        : nothing}
      <div class="aktionen">
        ${eintrag && !this._loeschFrage
          ? html`<button type="button" class="knopf" @click=${() => (this._loeschFrage = true)}>${t.wert_loeschen}</button>`
          : nothing}
        <button type="button" class="knopf" @click=${() => this.schliesse()}>${t.abbrechen}</button>
        <button type="submit" class="knopf haupt" ?disabled=${this._laeuft}>${t.speichern}</button>
      </div>
    </form>`;
  }

  async _wertSpeichern(ev, eintrag) {
    ev.preventDefault();
    const t = this.t;
    const f = this._daten.fahrzeug;
    const w = this._w;
    const fe = {};
    if (!w.datum || w.datum < f.besitz.beginn || w.datum > this.heute) fe.datum = t.datum_wert_fehler;
    const cent = betragZuCent(w.wert);
    if (cent === null) fe.wert = t.wert_fehler;
    this._fe = fe;
    if (Object.keys(fe).length) return;
    const werte = { fahrzeug_id: f.id, datum: w.datum, wert_cent: cent, quelle_art: w.quelle };
    this._laeuft = true;
    try {
      await this.api.restwertSpeichern(werte, eintrag?.id);
      this.schliesse();
      await this.neuLaden();
    } catch (err) {
      this._meldeFehler(err);
    } finally {
      this._laeuft = false;
    }
  }

  async _wertLoeschen(eintrag) {
    this._laeuft = true;
    try {
      await this.api.restwertLoeschen(eintrag.id);
      this.schliesse();
      await this.neuLaden();
    } catch (err) {
      this._meldeFehler(err);
    } finally {
      this._laeuft = false;
    }
  }
}

if (!customElements.get("ccp-fahrzeug-detail")) customElements.define("ccp-fahrzeug-detail", FahrzeugDetail);
