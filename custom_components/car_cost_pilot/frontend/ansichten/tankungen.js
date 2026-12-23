// Ansicht „Tankungen“: Liste je Fahrzeug mit Einzelansicht, Neu, Bearbeiten und Löschen in Dialogen.
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { betrag, dezimal, mengeneinheit, zahl, zeitpunktAnzeige, zustand } from "../format.js";
import { symbol } from "../symbole.js";
import { DialogeBasis } from "./dialoge-basis.js";
import { fahrzeugwahl, umschaltgruppe, waehlbareFahrzeuge } from "../bausteine/wahl.js";
import "../bausteine/tankung-formular.js";

const SEITE = 50;

export class Tankungen extends DialogeBasis {
  static properties = {
    ...DialogeBasis.properties,
    inaktivAnzeigen: { type: Boolean },
    fahrzeugwahl: {},
    fahrzeugFest: {},
    unterpfad: {},
    _art: { state: true },
    _neuArt: { state: true },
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
    this._art = "";
    this._neuArt = "tankung";
  }

  async laden() {
    const mitAuswahl = !!(this.rechte?.erfassen || this.rechte?.verwalten);
    const [fahrzeuge, auswahl] = await Promise.all([
      this.api.fahrzeuge(true),
      mitAuswahl ? this.api.auswahllisten() : Promise.resolve(null),
    ]);
    const eintraege = fahrzeuge.eintraege.filter((f) => f.typ === "real");
    if (this.fahrzeugFest) {
      this._daten = { fahrzeuge: eintraege, alle: fahrzeuge.eintraege.length, auswahl };
      if (this._wahl !== this.fahrzeugFest) this._waehle(this.fahrzeugFest);
      return this._daten;
    }
    if (this._wahl !== null && !eintraege.some((f) => f.id === this._wahl)) this._wahl = null;
    if (this._wahl === null) {
      const gemerkt = eintraege.find((f) => f.id === this.unterpfad) ?? eintraege.find((f) => f.id === this.fahrzeugwahl);
      const erstes = gemerkt ?? eintraege.find((f) => f.besitz && zustand(f.besitz, this.heute) === "zustand_aktiv");
      this._daten = { fahrzeuge: eintraege, alle: fahrzeuge.eintraege.length, auswahl };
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
    this._art = "";
    this.schliesse();
    this._meldung = null;
    return this._ladeListe(id);
  }

  /** Lädt Belege und berechnete Werte; Antworten für ein früher gewähltes Fahrzeug werden verworfen. */
  async _ladeListe(id) {
    this._lnr += 1;
    const nr = this._lnr;
    const fahrzeug = this._daten.fahrzeuge.find((f) => f.id === id);
    const [tanken, laden] = this._arten(fahrzeug);
    const keine = { eintraege: [] };
    const [belege, ladungen, werte] = await Promise.all([
      tanken ? this.api.tankungen(id).catch((err) => err) : keine,
      laden ? this.api.ladungen(id).catch((err) => err) : keine,
      tanken ? this.api.tankungsliste(id).catch(() => null) : null,
    ]);
    if (nr !== this._lnr) return;
    const gestoert = [belege, ladungen].find((a) => a instanceof Error || !Array.isArray(a?.eintraege));
    if (gestoert !== undefined) {
      this._liste = [];
      this._meldung = { text: gestoert?.text ?? this.t.keine_verbindung, fehler: true };
      return;
    }
    this._liste = [...belege.eintraege, ...ladungen.eintraege.map((e) => ({ ...e, art: "ladung" }))];
    this._zeilen = new Map((werte?.eintraege ?? []).map((z) => [z.tankung_id, z]));
  }

  neuLaden() {
    return this._ladeListe(this._wahl);
  }

  loescheBefehl(e) {
    return e.art === "ladung" ? this.api.ladungLoeschen(e.id) : this.api.tankungLoeschen(e.id);
  }

  /** Einträge aus der Lade-Integration lassen sich weder ändern noch löschen. */
  darfAendern(e) {
    return !this._ausIntegration(e) && super.darfAendern(e);
  }

  _ausIntegration(e) {
    return e.art === "ladung" && !!e.herkunft && e.herkunft !== "manuell";
  }

  /** [kann tanken, kann laden] */
  _arten(f) {
    const strom = f?.kraftstoffart === "strom";
    return [!strom, strom || f?.antrieb === "phev"];
  }

  dialogTitel(art) {
    const t = this.t;
    const neu = this._neuArt === "ladung" ? t.en_neuer_ladevorgang : t.neue_tankung;
    const details = this._dialog?.eintrag?.art === "ladung" ? t.art_ladevorgang : t.dialog_tankung;
    return { neu, details, aendern: t.bearbeiten }[art];
  }

  _neu() {
    const [tanken] = this._arten(this._fahrzeug);
    this._neuArt = !tanken || this._art === "ladung" ? "ladung" : "tankung";
    this.oeffne("neu");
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
    if (e.art === "ladung") return this._ladungswerte(e);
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

  _ladungswerte(e) {
    const s = this.sprache;
    const hat = (x) => x !== null && x !== undefined;
    const kwh = hat(e.wh_gemessen) ? e.wh_gemessen / 1000 : null;
    const stand = [e.soc_vor, e.soc_nach].map((x) => (hat(x) ? `${x} %` : "–"));
    return {
      datum: zeitpunktAnzeige(e.start, this.zeitzone),
      km: hat(e.km) ? `${zahl(e.km, s)} km` : "",
      gefahren: "",
      menge: kwh === null ? "" : `${dezimal(kwh, 2, 3, s)} kWh`,
      je_liter: kwh && hat(e.betrag_cent) ? `${dezimal(e.betrag_cent / 100 / kwh, 2, 2, s)} €/kWh` : "",
      betrag: hat(e.betrag_cent) ? betrag(e.betrag_cent, s) : "",
      verbrauch: "",
      naeherung: false,
      anzeige: hat(e.anzeige_verbrauch) ? dezimal(e.anzeige_verbrauch, 1, 2, s) : "",
      abweichung: "",
      teil: "",
      sorte: e.ladeart ? String(e.ladeart).toUpperCase() : "",
      fuellstand: "",
      ladestand: hat(e.soc_vor) || hat(e.soc_nach) ? `${stand[0]} – ${stand[1]}` : "",
      land: "",
      waehrung: "",
      fremd: "",
      tags: (e.tags ?? []).join(", "),
      merker: (e.merker ?? []).map((m) => this.t.merker[m] ?? "").filter(Boolean).join(", "),
      kommentar: e.kommentar ?? "",
    };
  }

  /** Symbol je Art, nur wenn das Fahrzeug tankt und lädt. */
  _artSymbol(e) {
    const [tanken, laden] = this._arten(this._fahrzeug);
    if (!tanken || !laden) return nothing;
    const ladung = e.art === "ladung";
    return html`<span title=${ladung ? this.t.art_ladevorgang : this.t.art_tankung}
      >${symbol(ladung ? "energie" : "tanken")}<span class="nur-leser">${ladung ? this.t.art_ladevorgang : this.t.art_tankung}</span></span
    >`;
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
    const herkunft = this._ausIntegration(e) ? this.t.en_aus_integration : "";
    const liste = [teil, ...(e.tags ?? []), w.waehrung, herkunft].filter(Boolean);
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
      [e.art === "ladung" ? t.preis_je.replace("{einheit}", "kWh") : this._preisJe, w.je_liter],
      [t.spalte_betrag, w.betrag],
      [t.spalte_fremd, w.fremd],
      [t.land, w.land],
      [t.spalte_verbrauch, w.naeherung ? `${w.verbrauch} (${t.aus_fuellstand})` : w.verbrauch],
      [e.art === "ladung" ? t.bordcomputer : t.anzeigeverbrauch, w.anzeige],
      [t.spalte_abweichung, w.abweichung],
      [e.art === "ladung" ? t.ladeart : t.kraftstoffsorte, w.sorte],
      [t.en_ladestand, w.ladestand ?? ""],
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
    const t = this.t;
    const [tanken, laden] = this._arten(this._fahrzeug);
    const ladung = art === "neu" ? this._neuArt === "ladung" : e?.art === "ladung";
    const wahl =
      art === "neu" && tanken && laden && !this._art
        ? umschaltgruppe({
            eintraege: [{ wert: "tankung", text: t.art_tankung }, { wert: "ladung", text: t.art_ladevorgang }],
            gewaehlt: this._neuArt,
            bei: (w) => (this._neuArt = w),
            beschriftung: t.en_art,
          })
        : nothing;
    return html`${wahl}<ccp-tankung-formular
      data-formular
      imDialog
      .api=${this.api}
      .sprache=${this.sprache}
      .fahrzeug=${this._fahrzeug}
      .auswahl=${this._daten.auswahl}
      .tankungen=${this._liste.filter((x) => x.art !== "ladung")}
      .ladungen=${this._liste.filter((x) => x.art === "ladung")}
      .energieart=${ladung ? "strom" : "kraftstoff"}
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
    const [tanken, laden] = this._arten(this._fahrzeug);
    const preisJe = !laden ? this._preisJe : tanken ? t.en_preis_je_einheit : t.preis_je.replace("{einheit}", "kWh");
    return html`<div class="tabelle">
      <table>
        <thead>
          <tr>
            <th>${t.datum}</th>
            <th class="r">${t.kilometerstand}</th>
            <th class="r">${t.menge}</th>
            <th class="r">${preisJe}</th>
            <th class="r">${t.spalte_betrag}</th>
            ${tanken ? html`<th class="r">${t.spalte_verbrauch}<span class="einheit">${this._einheit}/100 km</span></th>` : nothing}
            ${laden ? html`<th class="r">${t.en_ladestand}</th>` : nothing}
            <th class="r breit">${tanken ? t.anzeigeverbrauch : t.bordcomputer}</th>
            <th>${!laden ? t.spalte_kraftstoff : tanken ? t.en_art : t.ladeart}</th>
            <th>${t.spalte_aktionen}</th>
          </tr>
        </thead>
        <tbody>
          ${sichtbar.map((e) => {
            const w = this._werte(e);
            return html`<tr @click=${() => this.oeffne("details", e)}>
              <td>${this._artSymbol(e)} ${w.datum}${this._detailsKnopf(e)}</td>
              <td class="r">${w.km}${w.gefahren ? html`<small>+${w.gefahren}</small>` : nothing}</td>
              <td class="r">${w.menge}</td>
              <td class="r">${w.je_liter}</td>
              <td class="r"><b>${w.betrag}</b></td>
              ${tanken ? html`<td class="r">${this._verbrauch(w) || "–"}</td>` : nothing}
              ${laden ? html`<td class="r">${w.ladestand || "–"}</td>` : nothing}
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
        return html`<div
          class="eintrag"
          role="button"
          tabindex="0"
          @click=${() => this.oeffne("details", e)}
          @keydown=${(ev) => this._eintragTaste(ev, e)}
        >
          <b>${this._artSymbol(e)} ${w.datum}</b>
          <b class="r zahl">${w.betrag}</b>
          <span class="leise zahl">${[w.km, w.menge].filter(Boolean).join(", ")}</span>
          <span class="r zahl leise">${e.art === "ladung" ? w.ladestand : this._verbrauch(w)}</span>
          <span>${w.sorte} ${this._marken(e, w)}</span>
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
    const [tanken, laden] = this._arten(fahrzeug);
    const zeit = (e) => Date.parse(e.art === "ladung" ? e.start : e.zeitpunkt);
    let liste = nothing;
    if (fahrzeug) {
      const gefiltert = this._liste?.filter((e) => !this._art || (e.art === "ladung") === (this._art === "ladung"));
      if (this._liste === null) liste = html`<p class="leise">${t.laedt}</p>`;
      else if (gefiltert.length === 0) liste = html`<p>${tanken && this._art !== "ladung" ? t.keine_tankungen : t.en_keine_ladungen}</p>`;
      else {
        const sortiert = [...gefiltert].sort((a, b) => zeit(b) - zeit(a));
        const sichtbar = sortiert.slice(0, this._anzahl);
        liste = html`${this.schmal ? this._eintraege(sichtbar) : this._tabelle(sichtbar)}
        ${sortiert.length > this._anzahl
          ? html`<button type="button" class="knopf" @click=${() => (this._anzahl += SEITE)}>${t.weitere_anzeigen}</button>`
          : nothing}`;
      }
    }
    return html`<div class="werkzeuge">
        ${this.fahrzeugFest
          ? nothing
          : fahrzeugwahl({ fahrzeuge, gewaehlt: this._wahl, bei: (id) => this._waehleNutzer(id), t, heute: this.heute })}
        ${fahrzeug && tanken && laden
          ? umschaltgruppe({
              eintraege: [
                { wert: "", text: t.en_alle },
                { wert: "tankung", text: t.en_tankungen },
                { wert: "ladung", text: t.en_ladungen },
              ],
              gewaehlt: this._art,
              bei: (w) => {
                this._art = w;
                this._anzahl = SEITE;
              },
              beschriftung: t.en_art,
            })
          : nothing}
        <span class="luft"></span>
        ${darfNeu && fahrzeug
          ? html`<button type="button" class="knopf haupt" @click=${() => this._neu()}>
              ${symbol("plus")}${!tanken || this._art === "ladung" ? t.en_neuer_ladevorgang : t.neue_tankung}
            </button>`
          : nothing}
      </div>
      ${fahrzeug && laden ? html`<p class="hinweis">${t.en_strom_nicht_in_km}</p>` : nothing}
      ${this.meldungHtml()} ${liste} ${this.dialogHtml()}`;
  }
}

if (!customElements.get("ccp-tankungen")) customElements.define("ccp-tankungen", Tankungen);
