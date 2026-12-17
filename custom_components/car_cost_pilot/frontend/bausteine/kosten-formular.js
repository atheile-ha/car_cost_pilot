// Formular zum Erfassen und Ändern eines Kostenpostens. Die Eingaben liegen in diesem Element,
// damit sie ein Neuladen der umgebenden Ansicht überstehen.
import { LitElement, css, html, keyed, nothing } from "../vendor/lit/lit-all.min.js";
import { formularstile, grundstile, knoepfe } from "../stile.js";
import { texte } from "../texte.js";
import { betrag, heute } from "../format.js";
import { betragZuCent, kilometer } from "../eingabe.js";
import { auswahlfeld, eingabefeld, festText, mehrfachfeld, schluesselfeld } from "../formular.js";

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
const TEXTFELDER = ["durchgefuehrt_von", "material", "bemerkung"];
const IN_DETAILS = ["leistung_von", "leistung_bis", ...TEXTFELDER, "tags"];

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
    _w: { state: true },
    _fehler: { state: true },
    _offen: { state: true },
    _laeuft: { state: true },
    _meldung: { state: true },
  };

  static styles = [
    grundstile,
    knoepfe,
    formularstile,
    css`
      .wahl,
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
      button[aria-pressed="true"] {
        font-weight: 600;
        outline: 2px solid var(--ccp-akzent, var(--primary-color, #03a9f4));
      }
      .positionen-titel {
        font-weight: 600;
        margin: 12px 0 8px;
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
    const liste = this.auswahl?.kategorien ?? [];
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
      leistung_von: "",
      leistung_bis: "",
      durchgefuehrt_von: "",
      material: "",
      bemerkung: "",
      tags: [],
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
      pos: (e.positionen ?? []).map((p) => ({ bezeichnung: p.bezeichnung ?? "", betrag: anzeige(p.betrag_cent) })),
      km: e.km == null ? "" : String(e.km),
      leistung_von: e.leistung_von ?? "",
      leistung_bis: e.leistung_bis ?? "",
      durchgefuehrt_von: e.durchgefuehrt_von ?? "",
      material: e.material ?? "",
      bemerkung: e.bemerkung ?? "",
      tags: [...(e.tags ?? [])],
    };
  }

  willUpdate() {
    const eid = this.eintrag?.id ?? null;
    if (this._w === null || eid !== this._eid) {
      this._eid = eid;
      const liste = this.fahrzeuge;
      this._w = this.eintrag ? this._ausEintrag(this.eintrag) : this._leer(liste.length === 1 ? liste[0].id : "");
      this._fehler = {};
      this._meldung = null;
      this._unklar = false;
      this._anfang = JSON.stringify(this._w);
      const w = this._w;
      this._offen = !!this.eintrag && (w.pos.length > 0 || w.tags.length > 0 || IN_DETAILS.some((k) => !!w[k]));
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
    const liste = this.auswahl?.unterarten?.[kategorie] ?? [];
    const unterart = liste.includes(this._w.unterart) ? this._w.unterart : "";
    this._setze("kategorie", kategorie);
    this._w = { ...this._w, unterart, art: EINNAHME.includes(kategorie) ? "einnahme" : this._w.art };
    if (this._fehler.unterart) this._setze("unterart", unterart);
  }

  _setzePosition(i, name, wert) {
    this._w = { ...this._w, pos: this._w.pos.map((p, k) => (k === i ? { ...p, [name]: wert } : p)) };
    const schluessel = name === "bezeichnung" ? `pb${i}` : `pc${i}`;
    if (this._fehler[schluessel]) {
      const rest = { ...this._fehler };
      delete rest[schluessel];
      this._fehler = rest;
    }
  }

  _fahrzeug(w) {
    return this.fahrzeuge.find((f) => f.id === w.fid);
  }

  _pflicht(w) {
    const pf = this._fahrzeug(w)?.pflichtfelder;
    const s = new Set(pf?.kostenposten ?? []);
    if (w.kategorie === "wartung" && (pf ? (pf.wartung ?? []).includes("km") : true)) s.add("km");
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
        positionen.push({ bezeichnung: pb, betrag_cent: c === null ? 0 : nz(vz * c) });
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

    const { leistung_von: von, leistung_bis: bis } = w;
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

    if (pflicht.has("tags") && w.tags.length === 0) fehler.tags = "fehler_pflicht";
    werte.tags = [...w.tags];

    return { fehler, werte };
  }

  /** Nur geänderte Felder gegenüber dem bearbeiteten Eintrag. */
  _unterschied(werte) {
    const e = this.eintrag;
    const gleich = (a, b) => JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
    const diff = {};
    for (const [k, v] of Object.entries(werte)) {
      if (k === "tags") {
        if (JSON.stringify([...(e.tags ?? [])].sort()) !== JSON.stringify([...v].sort())) diff[k] = v;
      } else if (k === "positionen") {
        const alt = e.positionen ? e.positionen.map((p) => ({ bezeichnung: p.bezeichnung, betrag_cent: p.betrag_cent })) : null;
        if (!gleich(alt, v)) diff[k] = v;
      } else if (!gleich(e[k], v)) diff[k] = v;
    }
    return diff;
  }

  _sichtbar(name, pflicht) {
    if (/^p[bc]\d+$/.test(name)) return false;
    return !IN_DETAILS.includes(name) || pflicht.has(name);
  }

  async _speichern() {
    if (this._laeuft) return;
    this._laeuft = true;
    try {
      const { fehler, werte } = this._pruefe(this._w);
      this._fehler = fehler;
      this._meldung = null;
      if (Object.keys(fehler).length) {
        const pflicht = this._pflicht(this._w);
        if (Object.keys(fehler).some((k) => !this._sichtbar(k, pflicht))) this._offen = true;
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
        await this.api.kostenpostenSpeichern(diff, this.eintrag.id);
        this.dispatchEvent(ereignis("ccp-gespeichert", { geaendert: true }));
        return;
      }
      const voll = { ...werte };
      for (const [k, v] of Object.entries(voll)) {
        if (v === null || (Array.isArray(v) && v.length === 0 && k === "tags")) delete voll[k];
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
    return (liste?.eintraege ?? []).some(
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

  _abbrechen() {
    this.dispatchEvent(ereignis("ccp-geschlossen"));
  }

  _positionNeu() {
    if (this._w.pos.length >= MAX_POSITIONEN) return;
    this._w = { ...this._w, pos: [...this._w.pos, { bezeichnung: "", betrag: "" }] };
  }

  _positionWeg(i) {
    this._w = { ...this._w, pos: this._w.pos.filter((_p, k) => k !== i) };
    const rest = {};
    for (const [k, v] of Object.entries(this._fehler)) if (!/^p[bc]\d+$/.test(k)) rest[k] = v;
    this._fehler = rest;
  }

  _fahrzeugwahl(t) {
    const w = this._w;
    return html`<div class="feld">
      <div
        class="wahl"
        role="group"
        tabindex="-1"
        aria-label=${t.fahrzeug}
        aria-invalid=${this._fehler.fid ? "true" : nothing}
      >
        ${this.fahrzeuge.map(
          (f) => html`<button
            type="button"
            aria-pressed=${f.id === w.fid ? "true" : "false"}
            @click=${() => this._setze("fid", f.id)}
          >
            ${f.name}
          </button>`,
        )}
      </div>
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
    const tags = [...(this.auswahl?.tags ?? [])];
    for (const x of w.tags) if (!tags.includes(x)) tags.push(x);
    const mitPositionen = w.pos.length > 0;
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
    const zeitraum = () => html`${eingabefeld({
        id: "leistung_von",
        label: t.leistung_von,
        art: "date",
        wert: w.leistung_von,
        fehler: fehlertext("leistung_von"),
        bei: (v) => this._setze("leistung_von", v),
      })}
      ${eingabefeld({
        id: "leistung_bis",
        label: t.leistung_bis,
        art: "date",
        wert: w.leistung_bis,
        fehler: fehlertext("leistung_bis"),
        bei: (v) => this._setze("leistung_bis", v),
      })}`;
    const textFeld = (k) =>
      eingabefeld({
        id: k,
        label: t[k],
        wert: w[k],
        zeilen: k === "bemerkung" ? 3 : undefined,
        pflicht: pflicht.has(k),
        fehler: fehlertext(k),
        bei: (v) => this._setze(k, v),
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
    const draussen = (k) => pflicht.has(k);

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
      ${kmFeld()} ${draussen("durchgefuehrt_von") ? textFeld("durchgefuehrt_von") : nothing}
      ${TEXTFELDER.filter((k) => k !== "durchgefuehrt_von").filter(draussen).map(textFeld)}
      ${draussen("tags") ? tagsFeld() : nothing}
      <details ?open=${this._offen} @toggle=${(e) => (this._offen = e.target.open)}>
        <summary>${t.bereich_kosten}</summary>
        <div class="positionen-titel">${t.positionen}</div>
        ${w.pos.map(
          (p, i) => html`<div class="position">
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
            <button type="button" class="knopf" @click=${() => this._positionWeg(i)}>${t.position_weg}</button>
          </div>`,
        )}
        <button
          type="button"
          class="knopf"
          ?disabled=${w.pos.length >= MAX_POSITIONEN}
          @click=${() => this._positionNeu()}
        >
          ${t.position_hinzu}
        </button>
        ${zeitraum()} ${draussen("durchgefuehrt_von") ? nothing : textFeld("durchgefuehrt_von")}
        ${TEXTFELDER.filter((k) => k !== "durchgefuehrt_von")
          .filter((k) => !draussen(k))
          .map(textFeld)}
        ${draussen("tags") ? nothing : tagsFeld()}
      </details>
      ${this._meldung
        ? html`<p class="meldung" role=${this._meldung.art === "alert" ? "alert" : "status"}>${this._meldung.text}</p>`
        : nothing}
      <div class="aktionen">
        <button type="button" class="knopf" @click=${this._abbrechen}>${t.abbrechen}</button>
        <button type="button" class="knopf haupt" ?disabled=${this._laeuft} @click=${this._speichern}>
          ${t.speichern}
        </button>
      </div>
    </form>`;
  }
}

if (!customElements.get("ccp-kosten-formular")) customElements.define("ccp-kosten-formular", KostenFormular);
