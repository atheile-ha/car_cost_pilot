// Ansicht „Tankungen“: Liste je Fahrzeug mit Einzelansicht, Neu, Bearbeiten und Löschen in Dialogen.
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { betrag, dezimal, mengeneinheit, zahl, zeitpunktAnzeige, zustand } from "../format.js";
import { symbol } from "../symbole.js";
import { DialogeBasis } from "./dialoge-basis.js";
import { fahrzeugwahl, waehlbareFahrzeuge } from "../bausteine/wahl.js";
import "../bausteine/tankung-formular.js";

const SEITE = 50;

export class Tankungen extends DialogeBasis {
  static properties = {
    ...DialogeBasis.properties,
    inaktivAnzeigen: { type: Boolean },
    fahrzeugwahl: {},
    unterpfad: {},
    _wahl: { state: true },
    _liste: { state: true },
    _zeilen: { state: true },
    _anzahl: { state: true },
  };

  static styles = [
    DialogeBasis.styles,
    css`
      .tabelle {
        container-type: inline-size;
      }
      @container (max-width: 1000px) {
        .breit {
          display: none;
        }
      }
      tbody tr {
        cursor: pointer;
      }
      .steckbrief dd {
        white-space: pre-line;
      }
    `,
  ];

  constructor() {
    super();
    this._wahl = null;
    this._liste = null;
    this._zeilen = new Map();
    this._anzahl = SEITE;
    this._lnr = 0;
  }

  async laden() {
    const mitAuswahl = !!(this.rechte?.erfassen || this.rechte?.verwalten);
    const [fahrzeuge, auswahl] = await Promise.all([
      this.api.fahrzeuge(true),
      mitAuswahl ? this.api.auswahllisten() : Promise.resolve(null),
    ]);
    const eintraege = fahrzeuge.eintraege.filter((f) => f.typ === "real" && f.kraftstoffart !== "strom");
    if (this._wahl !== null && !eintraege.some((f) => f.id === this._wahl)) this._wahl = null;
    if (this._wahl === null) {
      const gemerkt = eintraege.find((f) => f.id === this.unterpfad) ?? eintraege.find((f) => f.id === this.fahrzeugwahl);
      const erstes = gemerkt ?? eintraege.find((f) => f.besitz && zustand(f.besitz, this.heute) === "zustand_aktiv");
      if (erstes) this._waehle(erstes.id);
    }
    if (this.gespeichert) this._meldung = { text: this.t.gespeichert, fehler: false };
    this.gespeichert = false;
    return { fahrzeuge: eintraege, alle: fahrzeuge.eintraege.length, auswahl };
  }

  _waehleNutzer(id) {
    this.dispatchEvent(new CustomEvent("ccp-fahrzeug-gewaehlt", { detail: { id }, bubbles: true, composed: true }));
    return this._waehle(id);
  }

  _waehle(id) {
    this._wahl = id;
    this._liste = null;
    this._zeilen = new Map();
    this._anzahl = SEITE;
    this.schliesse();
    this._meldung = null;
    return this._ladeListe(id);
  }

  /** Lädt Belege und berechnete Werte; Antworten für ein früher gewähltes Fahrzeug werden verworfen. */
  async _ladeListe(id) {
    this._lnr += 1;
    const nr = this._lnr;
    const [belege, werte] = await Promise.all([
      this.api.tankungen(id).catch((err) => err),
      this.api.tankungsliste(id).catch(() => null),
    ]);
    if (nr !== this._lnr) return;
    if (belege instanceof Error || !belege || !Array.isArray(belege.eintraege)) {
      this._liste = [];
      this._meldung = { text: belege?.text ?? this.t.keine_verbindung, fehler: true };
      return;
    }
    this._liste = belege.eintraege;
    this._zeilen = new Map((werte?.eintraege ?? []).map((z) => [z.tankung_id, z]));
  }

  neuLaden() {
    return this._ladeListe(this._wahl);
  }

  loescheBefehl(e) {
    return this.api.tankungLoeschen(e.id);
  }

  dialogTitel(art) {
    const t = this.t;
    return { neu: t.neue_tankung, details: t.dialog_tankung, aendern: t.bearbeiten }[art];
  }

  kopf() {
    return nothing;
  }

  get _fahrzeug() {
    return this._daten.fahrzeuge.find((f) => f.id === this._wahl);
  }

  /** Mengeneinheit des gewählten Fahrzeugs. */
  get _einheit() {
    return mengeneinheit(this._fahrzeug?.kraftstoffart);
  }

  /** Beschriftung „Preis je Einheit“ des gewählten Fahrzeugs. */
  get _preisJe() {
    return this.t.preis_je.replace("{einheit}", this.t[`einheit_${this._einheit}`]);
  }

  /** Angezeigte Werte eines Eintrags; Leeres bleibt leer. */
  _werte(e) {
    const t = this.t;
    const s = this.sprache;
    const z = this._zeilen.get(e.id);
    const fremd =
      e.original_betrag_cent !== null && e.original_betrag_cent !== undefined
        ? `${dezimal(e.original_betrag_cent / 100, 2, 2, s)} ${e.waehrung ?? ""}`.trim()
        : "";
    // Verbrauch oder, bei ausgeschlossenem Zwischenstück (R5a), der Grund in Worten.
    let verbrauch = "";
    let naeherung = false;
    if (z && z.l_100km !== null) {
      naeherung = !!z.aus_fuellstand;
      verbrauch = `${naeherung ? "≈ " : ""}${dezimal(z.l_100km, 2, 2, s)} ${this._einheit}/100 km`;
    } else if (z?.ausgeschlossen) {
      verbrauch = z.ausgeschlossen === "km_nicht_positiv" ? t.grund_km : t.grund_fuellstand;
    } else if (z && this._fuellstandOhneTankvolumen(e)) {
      verbrauch = t.grund_tankvolumen;
    }
    return {
      datum: zeitpunktAnzeige(e.zeitpunkt, this.zeitzone),
      km: e.km === null || e.km === undefined ? "" : `${zahl(e.km, s)} km`,
      gefahren: z && z.gefahren !== null ? `${dezimal(z.gefahren, 0, 0, s)} km` : "",
      menge: `${dezimal(e.menge_ml / 1000, 2, 3, s)} ${this._einheit}`,
      je_liter: z ? `${dezimal(Number(z.cent_je_liter) / 100, 2, 2, s)} €/${this._einheit}` : "",
      betrag: e.betrag_cent === null ? "" : betrag(e.betrag_cent, s),
      verbrauch,
      naeherung,
      anzeige: e.anzeige_verbrauch === null || e.anzeige_verbrauch === undefined ? "" : dezimal(e.anzeige_verbrauch, 1, 2, s),
      abweichung: z && z.abweichung !== null && z.abweichung !== undefined ? dezimal(z.abweichung, 2, 2, s) : "",
      teil: Number(e.voll) === 0 ? t.teilbetankung : "",
      sorte: e.kraftstoffsorte ?? "",
      fuellstand:
        e.fuellstand_prozent === null || e.fuellstand_prozent === undefined ? "" : `${e.fuellstand_prozent} %`,
      land: e.land ?? "",
      waehrung: e.original_betrag_cent !== null && e.original_betrag_cent !== undefined ? (e.waehrung ?? "") : "",
      fremd,
      tags: (e.tags ?? []).join(", "),
      merker: (e.merker ?? []).map((m) => t.merker[m] ?? "").filter(Boolean).join(", "),
      kommentar: e.kommentar ?? "",
    };
  }

  _fuellstandOhneTankvolumen(e) {
    const fahrzeug = this._fahrzeug;
    return fahrzeug?.tankvolumen_ml == null && (e.fuellstand_prozent ?? e.fuellstand_vorher_prozent) != null;
  }

  /** Verbrauch in Liste und Tabelle; eine Näherung trägt ihre Erklärung als Titel und für Screenreader. */
  _verbrauch(w) {
    if (!w.naeherung) return w.verbrauch;
    const text = this.t.aus_fuellstand;
    return html`<span title=${text}>${w.verbrauch}<span class="nur-leser">${text}</span></span>`;
  }

  /** Marken: Teilbetankung, Tags, Fremdwährung. */
  _marken(e, w) {
    const teil = w.teil && w.fuellstand ? `${w.teil}, ${w.fuellstand}` : w.teil;
    const liste = [teil, ...(e.tags ?? []), w.waehrung].filter(Boolean);
    return liste.map((m) => html`<span class="marke">${m}</span>`);
  }

  _detailKoerper(e) {
    const t = this.t;
    const w = this._werte(e);
    const zeilen = [
      [t.datum, w.datum],
      [t.kilometerstand, w.km],
      [t.spalte_gefahren, w.gefahren],
      [t.menge, w.menge],
      [this._preisJe, w.je_liter],
      [t.spalte_betrag, w.betrag],
      [t.spalte_fremd, w.fremd],
      [t.land, w.land],
      [t.spalte_verbrauch, w.naeherung ? `${w.verbrauch} (${t.aus_fuellstand})` : w.verbrauch],
      [t.anzeigeverbrauch, w.anzeige],
      [t.spalte_abweichung, w.abweichung],
      [t.kraftstoffsorte, w.sorte],
      [t.vollgetankt, w.teil],
      [t.fuellstand, w.fuellstand],
      [t.tags, w.tags],
      [t.spalte_merker, w.merker],
      [t.kommentar, w.kommentar],
    ].filter(([, wert]) => wert !== "");
    return html`<dl class="steckbrief">
      ${zeilen.map(([k, v]) => html`<div><dt>${k}</dt><dd>${v}</dd></div>`)}
    </dl>`;
  }

  detailKoerper(e) {
    return this._detailKoerper(e);
  }

  formular(art, e) {
    return html`<ccp-tankung-formular
      data-formular
      imDialog
      .api=${this.api}
      .sprache=${this.sprache}
      .fahrzeug=${this._fahrzeug}
      .auswahl=${this._daten.auswahl}
      .tankungen=${this._liste}
      .eintrag=${art === "aendern" ? e : null}
      .zeitzone=${this.zeitzone}
      .rechte=${this.rechte}
      .benutzer=${this.benutzer}
      ?schmal=${this.schmal}
      @ccp-gespeichert=${(ev) => this._formularGespeichert(ev)}
      @ccp-neuladen=${(ev) => this._formularNeuLaden(ev)}
      @ccp-geschlossen=${(ev) => this._formularZu(ev)}
    ></ccp-tankung-formular>`;
  }

  _symbolknopf(name, text, aktion) {
    return html`<button
      type="button"
      class="symbolknopf"
      aria-label=${text}
      title=${text}
      @click=${(ev) => {
        ev.stopPropagation();
        aktion();
      }}
    >
      ${symbol(name)}
    </button>`;
  }

  _detailsKnopf(e) {
    return html`<button
      type="button"
      class="knopf ohne"
      @click=${(ev) => {
        ev.stopPropagation();
        this.oeffne("details", e);
      }}
    >
      ${this.t.details}
    </button>`;
  }

  _tabelle(sichtbar) {
    const t = this.t;
    return html`<div class="tabelle">
      <table>
        <thead>
          <tr>
            <th>${t.datum}</th>
            <th class="r">${t.kilometerstand}</th>
            <th class="r">${t.menge}</th>
            <th class="r">${this._preisJe}</th>
            <th class="r">${t.spalte_betrag}</th>
            <th class="r">${t.spalte_verbrauch}<span class="einheit">${this._einheit}/100 km</span></th>
            <th class="r breit">${t.anzeigeverbrauch}</th>
            <th>${t.spalte_kraftstoff}</th>
            <th>${t.spalte_aktionen}</th>
          </tr>
        </thead>
        <tbody>
          ${sichtbar.map((e) => {
            const w = this._werte(e);
            return html`<tr @click=${() => this.oeffne("details", e)}>
              <td>${w.datum}${this._detailsKnopf(e)}</td>
              <td class="r">${w.km}${w.gefahren ? html`<small>+${w.gefahren}</small>` : nothing}</td>
              <td class="r">${w.menge}</td>
              <td class="r">${w.je_liter}</td>
              <td class="r"><b>${w.betrag}</b></td>
              <td class="r">${this._verbrauch(w) || "–"}</td>
              <td class="r breit">${w.anzeige || "–"}${w.abweichung ? html`<small>${w.abweichung}</small>` : nothing}</td>
              <td>${w.sorte} ${this._marken(e, w)}</td>
              <td class="aktionen">
                ${this.darfAendern(e)
                  ? html`${this._symbolknopf("stift", t.bearbeiten, () => this.oeffne("aendern", e))}${this._symbolknopf(
                      "korb",
                      t.loeschen,
                      () => this.oeffne("details", e, true),
                    )}`
                  : nothing}
              </td>
            </tr>`;
          })}
        </tbody>
      </table>
    </div>`;
  }

  _eintraege(sichtbar) {
    return html`<div class="eintraege">
      ${sichtbar.map((e) => {
        const w = this._werte(e);
        return html`<div class="eintrag" @click=${() => this.oeffne("details", e)}>
          <b>${w.datum}</b>
          <b class="r zahl">${w.betrag}</b>
          <span class="leise zahl">${w.km}, ${w.menge}</span>
          <span class="r zahl leise">${this._verbrauch(w)}</span>
          <span>${w.sorte} ${this._marken(e, w)}</span>
          ${this._detailsKnopf(e)}
        </div>`;
      })}
    </div>`;
  }

  inhalt() {
    const t = this.t;
    const { alle } = this._daten;
    if (alle === 0) return html`<p>${t.keine_fahrzeuge}</p>`;
    const fahrzeuge = waehlbareFahrzeuge(this._daten.fahrzeuge, {
      inaktivAnzeigen: this.inaktivAnzeigen,
      gewaehlt: this._wahl,
      heute: this.heute,
    });
    if (fahrzeuge.length === 0) return html`<p>${t.kein_fahrzeug_tanken}</p>`;
    const fahrzeug = fahrzeuge.find((f) => f.id === this._wahl);
    const darfNeu = !!(this.rechte.erfassen || this.rechte.verwalten);
    let liste = nothing;
    if (fahrzeug) {
      if (this._liste === null) liste = html`<p class="leise">${t.laedt}</p>`;
      else if (this._liste.length === 0) liste = html`<p>${t.keine_tankungen}</p>`;
      else {
        const sortiert = [...this._liste].sort((a, b) => Date.parse(b.zeitpunkt) - Date.parse(a.zeitpunkt));
        const sichtbar = sortiert.slice(0, this._anzahl);
        liste = html`${this.schmal ? this._eintraege(sichtbar) : this._tabelle(sichtbar)}
        ${sortiert.length > this._anzahl
          ? html`<button type="button" class="knopf" @click=${() => (this._anzahl += SEITE)}>${t.weitere_anzeigen}</button>`
          : nothing}`;
      }
    }
    return html`<div class="werkzeuge">
        ${fahrzeugwahl({ fahrzeuge, gewaehlt: this._wahl, bei: (id) => this._waehleNutzer(id), t, heute: this.heute })}
        <span class="luft"></span>
        ${darfNeu && fahrzeug
          ? html`<button type="button" class="knopf haupt" @click=${() => this.oeffne("neu")}>${symbol("plus")}${t.neue_tankung}</button>`
          : nothing}
      </div>
      ${this.meldungHtml()} ${liste} ${this.dialogHtml()}`;
  }
}

if (!customElements.get("ccp-tankungen")) customElements.define("ccp-tankungen", Tankungen);
