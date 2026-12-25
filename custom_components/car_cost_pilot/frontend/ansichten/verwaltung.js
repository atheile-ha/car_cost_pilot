// Einstellungen: Darstellung für alle; Standardwerte, Auswahllisten, Aufbewahrung und Version nur für Admins.
import { css, html, live, nothing } from "../vendor/lit/lit-all.min.js";
import { eingabefeld } from "../formular.js";
import "../bausteine/auswahlfeld.js";
import { umschaltgruppe } from "../bausteine/wahl.js";
import { laenderEintraege, waehrungsEintraege } from "../laender.js";
import { auswahl, einstellungen, formular, grundstile, karten, knoepfe, rueckmeldung } from "../stile.js";
import { symbol } from "../symbole.js";
import { AnsichtBasis } from "./basis.js";
import "./verwaltung-fahrzeuge.js";
import "./verwaltung-regeln.js";
import "./verwaltung-papierkorb.js";
import "./verwaltung-berechtigungen.js";
import "./verwaltung-protokoll.js";

const ARTEN = ["benzin", "diesel", "lpg", "cng"];
const MAX_NAME = 60;
const DARSTELLUNGEN = ["auto", "hell", "dunkel"];
const ABSCHNITTE = [
  ["darstellung", "darstellung"],
  ["kategorien", "abschnitt_kategorien"],
  ["sorten", "abschnitt_sorten"],
  ["tags", "tags"],
  ["fahrzeuge", "bereich_fahrzeuge"],
  ["regeln", "bereich_regeln"],
  ["papierkorb", "bereich_papierkorb"],
  ["berechtigungen", "bereich_berechtigungen"],
  ["ueber", "abschnitt_ueber"],
  ["protokoll", "bereich_protokoll"],
];
/** Bereiche mit eigener Ansicht; sie werden nur bei Auswahl erzeugt. */
const EIGENE = ["fahrzeuge", "regeln", "papierkorb", "berechtigungen", "protokoll"];

/** Ganze Zahl im Bereich oder null. */
function ganzeZahl(text, von, bis) {
  const n = /^\d+$/.test(text.trim()) ? Number(text) : NaN;
  return n >= von && n <= bis ? n : null;
}

const NAME_EINZEILIG = 24;

/** Kopie von `werte`, in der der Eintrag von `von` an der Stelle `nach` steht. */
const verschoben = (werte, von, nach) => {
  const neu = [...werte];
  neu.splice(nach, 0, ...neu.splice(von, 1));
  return neu;
};

export class Verwaltung extends AnsichtBasis {
  static properties = {
    ...AnsichtBasis.properties,
    rechte: { attribute: false },
    stand: {},
    unterpfad: {},
    zeitzone: { attribute: false },
    _darstellung: { state: true },
    _land: { state: true },
    _waehrung: { state: true },
    _auswahl: { state: true },
    _abschnitt: { state: true },
    _kat: { state: true },
    _gesperrt: { state: true },
    _zug: { state: true },
    _ansage: { state: true },
    _meldung: { state: true },
    _neu: { state: true },
    _neuFehler: { state: true },
    _tage: { state: true },
    _monate: { state: true },
    _gespeichert: { state: true },
    _aufFehler: { state: true },
  };

  static styles = [
    grundstile,
    knoepfe,
    formular,
    karten,
    einstellungen,
    rueckmeldung,
    auswahl,
    css`
      [hidden] {
        display: none !important;
      }
      h1 {
        margin-bottom: 16px;
      }
      /* Bereichsleiste oben, bei Platzmangel waagerecht scrollbar */
      .einstellungen {
        grid-template-columns: minmax(0, 1fr);
      }
      /* Schatten am Rand zeigen, dass die Leiste weitergeht. */
      .abschnitte {
        display: flex;
        overflow-x: auto;
        background:
          linear-gradient(to right, var(--ccp-rollmaske) 40%, transparent) left / 40px 100% no-repeat local,
          linear-gradient(to left, var(--ccp-rollmaske) 40%, transparent) right / 40px 100% no-repeat local,
          radial-gradient(farthest-side at 0 50%, var(--ccp-rollschatten), transparent) left / 16px 100% no-repeat scroll,
          radial-gradient(farthest-side at 100% 50%, var(--ccp-rollschatten), transparent) right / 16px 100% no-repeat scroll;
      }
      .abschnitte button {
        white-space: nowrap;
        flex: none;
      }
      .zwei {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 16px;
        align-items: start;
      }
      :host([schmal]) .zwei {
        grid-template-columns: minmax(0, 1fr);
      }
      .karte + .karte {
        margin-top: 16px;
      }
      .zwei > .karte + .karte {
        margin-top: 0;
      }
      .karte > .hinweis {
        margin-bottom: 8px;
      }
      ul {
        list-style: none;
      }
      .zeile {
        padding-left: 0;
      }
      .namenfeld {
        display: flex;
        flex: 1;
        min-width: 0;
      }
      .nurlesen {
        position: absolute;
        width: 1px;
        height: 1px;
        overflow: hidden;
        clip-path: inset(50%);
        white-space: nowrap;
      }
      .griff {
        flex: none;
        cursor: grab;
        touch-action: none;
      }
      .zeile.gezogen {
        background: var(--ccp-ton);
      }
      .zeile textarea.name {
        field-sizing: content;
        height: auto;
        padding: 10px 8px;
        line-height: 20px;
        resize: none;
      }
      .zeile .name {
        flex: 1;
        min-width: 0;
        height: var(--ccp-hoehe);
        border: 1px solid transparent;
        border-radius: 8px;
        background: transparent;
        color: inherit;
        font: inherit;
        padding: 0 8px;
      }
      .zeile .name:hover {
        border-color: var(--ccp-rand);
      }
      .zeile.aus .name {
        color: var(--ccp-leise);
      }
      .punkt {
        display: block;
        width: 10px;
        height: 10px;
        border-radius: 3px;
        background: var(--farbe, var(--ccp-leise));
      }
      .symbolknopf[aria-pressed="true"] {
        background: var(--ccp-akzent-ton);
      }
      .symbolknopf[disabled],
      .auge.gesperrt {
        opacity: 0.4;
        cursor: default;
      }
      .auge {
        position: relative;
      }
      .auge.aus svg {
        opacity: 0.4;
      }
      .auge input {
        position: absolute;
        inset: 0;
        width: 100%;
        height: 100%;
        margin: 0;
        opacity: 0;
        cursor: pointer;
      }
      .auge:focus-within {
        outline: 2px solid var(--ccp-akzent);
      }
      .hinzu {
        display: flex;
        align-items: flex-end;
        gap: 8px;
        margin-top: 16px;
      }
      .hinzu .feld {
        flex: 1;
      }
      .hinzu .knopf {
        margin-bottom: 0;
      }
      .aufbewahrung {
        display: grid;
        gap: 16px;
        max-width: 420px;
      }
      dl {
        display: grid;
        grid-template-columns: max-content 1fr;
        gap: 8px 16px;
      }
      dt {
        color: var(--ccp-leise);
      }
      dd {
        margin: 0;
      }
    `,
  ];

  constructor() {
    super();
    this._auswahl = null;
    this._abschnitt = "darstellung";
    this._darstellung = "auto";
    this._land = "";
    this._waehrung = "";
    this._kat = null;
    this._gesperrt = false;
    this._zug = null;
    this._ansage = "";
    this._meldung = null;
    this._neu = {};
    this._neuFehler = {};
    this._tage = "";
    this._monate = "";
    this._gespeichert = { tage: 0, monate: 0 };
    this._aufFehler = {};
    this._bereiche = {};
  }

  async laden() {
    const eigene = this.api.eigeneEinstellungen().catch(() => null);
    if (!this.rechte?.verwalten) return { eigene: await eigene };
    const [einst, auswahl] = await Promise.all([this.api.einstellungen(), this.api.auswahllisten()]);
    return { eigene: await eigene, einst, auswahl };
  }

  willUpdate(geaendert) {
    super.willUpdate(geaendert);
    if (geaendert.has("unterpfad")) {
      this._abschnitt = ABSCHNITTE.find(([s]) => s === this.unterpfad)?.[0] ?? "darstellung";
    }
    if (geaendert.has("_daten") && this._daten) {
      const { eigene, einst, auswahl } = this._daten;
      this._darstellung = DARSTELLUNGEN.includes(eigene?.darstellung) ? eigene.darstellung : "auto";
      if (!einst) return;
      this._land = einst.standard_land;
      this._waehrung = einst.standard_waehrung;
      this._auswahl = auswahl;
      this._tage = String(einst.papierkorb_tage);
      this._monate = String(einst.protokoll_monate);
      this._gespeichert = { tage: einst.papierkorb_tage, monate: einst.protokoll_monate };
      // Zuerst die erste Kategorie, die schon Unterarten hat.
      this._kat = (auswahl.kategorien.find((k) => auswahl.unterarten[k.schluessel].length) ?? auswahl.kategorien[0]).schluessel;
    }
  }

  kopf() {
    return html`<h1>${this.t.ansicht_verwaltung}</h1>`;
  }

  // ------------------------------------------------------------------ Ändern
  _fehlerMelden(fehler) {
    this._meldung = { fehler: true, text: fehler.text };
    if (fehler.code === "unauthorized") {
      this.dispatchEvent(new CustomEvent("ccp-unauthorized", { bubbles: true, composed: true }));
    }
  }

  /** Führt eine Änderung an einer Liste aus; der Bereich ist währenddessen gesperrt, bei Fehler wird neu geladen. */
  async _aendere(aktion) {
    this._gesperrt = true;
    this._meldung = null;
    try {
      await aktion();
    } catch (fehler) {
      this._fehlerMelden(fehler);
      try {
        this._auswahl = await this.api.auswahllisten();
      } catch (ladefehler) {
        this._fehlerMelden(ladefehler);
      }
    } finally {
      this._gesperrt = false;
    }
  }

  /** Speichert die ganze Liste `liste` (Wert wie in `auswahllisten`). */
  _speichere(liste, ganz) {
    return this._aendere(async () => {
      await this.api.auswahllisteSpeichern(liste, ganz);
      this._auswahl = { ...this._auswahl, [liste]: ganz };
    });
  }

  _hole(liste, gruppe) {
    return liste === "tags" ? this._auswahl.tags : this._auswahl[liste][gruppe];
  }

  _komplett(liste, gruppe, werte) {
    return liste === "tags" ? werte : { ...this._auswahl[liste], [gruppe]: werte };
  }

  /** Name prüfen: Randleerzeichen entfernen; Fehlertext-Schlüssel oder null. */
  _pruefe(roh, vorhandene, ausser) {
    const wert = roh.trim();
    let fehler = null;
    if (!wert) fehler = "fehler_listenwert_leer";
    else if (wert.length > MAX_NAME) fehler = "fehler_listenwert_lang";
    else if (wert !== ausser && vorhandene.includes(wert)) fehler = "fehler_listenwert_doppelt";
    return { wert, fehler };
  }

  /** Reihenfolge der Anzeige; während des Ziehens ist die Verschiebung vorweggenommen. */
  _reihe(werte) {
    const zug = this._zug;
    return zug?.basis === werte ? verschoben(werte, zug.von, zug.nach) : werte;
  }

  /** Speichert die neue Stelle, sagt sie an und hält den Fokus am Griff des Eintrags. */
  async _ordne(basis, von, nach, name, speichern, liste) {
    if (this._gesperrt || nach === von || nach < 0 || nach >= basis.length) return;
    this._ansage = "";
    await speichern(verschoben(basis, von, nach));
    if (this._meldung?.fehler) return;
    this._ansage = this.t.stelle.replace("{name}", name).replace("{n}", nach + 1).replace("{m}", basis.length);
    await this.updateComplete;
    liste.querySelectorAll(".griff")[nach]?.focus();
  }

  _griff(basis, i, name, ordne) {
    const text = `${this.t.verschieben}: ${name}`;
    return html`<button
      type="button"
      class="symbolknopf griff"
      aria-label=${text}
      title=${text}
      aria-disabled=${String(this._gesperrt)}
      @keydown=${(e) => {
        const schritt = { ArrowUp: -1, ArrowDown: 1 }[e.key];
        if (!schritt) return;
        e.preventDefault();
        ordne(i, i + schritt, e.currentTarget.closest("ul"));
      }}
      @pointerdown=${(e) => {
        if (this._gesperrt || e.button > 0) return;
        e.preventDefault();
        e.currentTarget.setPointerCapture?.(e.pointerId);
        this._zug = { basis, von: i, nach: i };
      }}
      @pointermove=${(e) => {
        if (!this._zug) return;
        const zeilen = [...e.currentTarget.closest("ul").children];
        const nach = zeilen.findIndex((z) => e.clientY < z.getBoundingClientRect().bottom);
        this._zug = { ...this._zug, nach: nach < 0 ? zeilen.length - 1 : nach };
      }}
      @pointerup=${(e) => {
        const zug = this._zug;
        this._zug = null;
        if (zug) ordne(zug.von, zug.nach, e.currentTarget.closest("ul"));
      }}
      @pointercancel=${() => (this._zug = null)}
    >
      ${symbol("griff")}
    </button>`;
  }

  /** Name als Feld; lange Namen brechen in einem mehrzeiligen Feld um. */
  _namensfeld(wert, label, gesperrt, bei) {
    if (wert.length <= NAME_EINZEILIG) {
      return html`<input
        class="name"
        type="text"
        aria-label=${label ?? nothing}
        .value=${live(wert)}
        ?disabled=${gesperrt}
        @change=${(e) => bei(e.target.value)}
      />`;
    }
    return html`<textarea
      class="name"
      rows=${Math.ceil(wert.length / NAME_EINZEILIG)}
      aria-label=${label ?? nothing}
      .value=${live(wert)}
      ?disabled=${gesperrt}
      @keydown=${(e) => {
        if (e.key !== "Enter") return;
        e.preventDefault();
        e.target.blur();
      }}
      @change=${(e) => bei(e.target.value)}
    ></textarea>`;
  }

  _kategorie(i, aenderung) {
    const neu = this._auswahl.kategorien.map((k, j) => (j === i ? { ...k, ...aenderung } : k));
    return this._speichere("kategorien", neu);
  }

  _kategorieName(k) {
    return k.name ?? this.t.kat[k.schluessel];
  }

  _kategorieUmbenennen(i, roh) {
    const k = this._auswahl.kategorien[i];
    const wert = roh.trim();
    const name = wert === "" || wert === this.t.kat[k.schluessel] ? null : wert;
    return this._kategorie(i, { name });
  }

  _benenneUm(liste, gruppe, alt, roh) {
    const werte = this._hole(liste, gruppe);
    const { wert, fehler } = this._pruefe(roh, werte, alt);
    if (fehler) {
      this._meldung = { fehler: true, text: this.t[fehler] };
      return this.requestUpdate();
    }
    return this._aendere(async () => {
      const daten = gruppe === undefined ? { liste, alt, neu: wert } : { liste, gruppe, alt, neu: wert };
      const antwort = await this.api.auswahlwertUmbenennen(daten);
      const neu = werte.map((w) => (w === alt ? wert : w));
      this._auswahl = { ...this._auswahl, [liste]: this._komplett(liste, gruppe, neu) };
      this._meldung = { fehler: false, text: this.t.geaendert_n.replace("{n}", antwort.geaendert) };
    });
  }

  _entferne(liste, gruppe, i) {
    const werte = this._hole(liste, gruppe).filter((_, j) => j !== i);
    return this._speichere(liste, this._komplett(liste, gruppe, werte));
  }

  _fuegeHinzu(liste, gruppe, schluessel) {
    const werte = this._hole(liste, gruppe);
    const { wert, fehler } = this._pruefe(this._neu[schluessel] ?? "", werte);
    this._neuFehler = { ...this._neuFehler, [schluessel]: fehler ? this.t[fehler] : null };
    if (fehler) return undefined;
    this._neu = { ...this._neu, [schluessel]: "" };
    return this._speichere(liste, this._komplett(liste, gruppe, [...werte, wert]));
  }

  async _speichereAufbewahrung() {
    const tage = ganzeZahl(this._tage, 1, 3650);
    const monate = ganzeZahl(this._monate, 1, 120);
    this._aufFehler = { tage: tage === null, monate: monate === null };
    if (tage === null || monate === null) return;
    this._meldung = null;
    try {
      await this.api.einstellungenSpeichern({ papierkorb_tage: tage, protokoll_monate: monate });
      this._gespeichert = { tage, monate };
      this._meldung = { fehler: false, text: this.t.gespeichert };
    } catch (fehler) {
      this._fehlerMelden(fehler);
    }
  }

  /** Wirkt sofort; schlägt das Speichern fehl, gilt wieder der alte Wert. */
  async _waehleDarstellung(wert) {
    const alt = this._darstellung;
    this._meldung = null;
    this._setzeDarstellung(wert);
    try {
      await this.api.eigeneEinstellungSpeichern("darstellung", wert);
    } catch (fehler) {
      this._setzeDarstellung(alt);
      this._fehlerMelden(fehler);
    }
  }

  _setzeDarstellung(wert) {
    this._darstellung = wert;
    this.dispatchEvent(new CustomEvent("ccp-darstellung", { detail: { wert }, bubbles: true, composed: true }));
  }

  async _speichereStandardwerte() {
    this._meldung = null;
    try {
      await this.api.einstellungenSpeichern({ standard_land: this._land, standard_waehrung: this._waehrung });
      Object.assign(this._daten.einst, { standard_land: this._land, standard_waehrung: this._waehrung });
      this._meldung = { fehler: false, text: this.t.gespeichert };
    } catch (fehler) {
      this._fehlerMelden(fehler);
    }
  }

  _darstellungAbschnitt() {
    const t = this.t;
    return html`<section class="karte">
        <h3>${t.darstellung}</h3>
        ${umschaltgruppe({
          eintraege: DARSTELLUNGEN.map((wert) => ({ wert, text: t[`darstellung_${wert}`] })),
          gewaehlt: this._darstellung,
          bei: (wert) => this._waehleDarstellung(wert),
          beschriftung: t.darstellung,
        })}
      </section>
      ${this.rechte?.verwalten ? this._standardwerte() : nothing}`;
  }

  _standardwerte() {
    const t = this.t;
    return html`<section class="karte">
      <h3>${t.standardwerte}</h3>
      <p class="hinweis">${t.standardwerte_hinweis}</p>
      <div class="aufbewahrung">
        <ccp-auswahlfeld
          art="auswahl"
          .sprache=${this.sprache}
          .beschriftung=${t.standardland}
          .wert=${this._land}
          .eintraege=${laenderEintraege(this.sprache)}
          @ccp-geaendert=${(e) => (this._land = e.detail.wert)}
        ></ccp-auswahlfeld>
        <ccp-auswahlfeld
          art="auswahl"
          .sprache=${this.sprache}
          .beschriftung=${t.standardwaehrung}
          .wert=${this._waehrung}
          .eintraege=${waehrungsEintraege(this.sprache)}
          @ccp-geaendert=${(e) => (this._waehrung = e.detail.wert)}
        ></ccp-auswahlfeld>
        <div><button type="button" class="knopf haupt" @click=${this._speichereStandardwerte}>${t.speichern}</button></div>
      </div>
    </section>`;
  }

  // ------------------------------------------------------------------ Darstellung
  _symbolknopf(name, text, aktion, gesperrt) {
    return html`<button
      type="button"
      class="symbolknopf"
      aria-label=${text}
      title=${text}
      ?disabled=${gesperrt}
      @click=${aktion}
    >
      ${symbol(name)}
    </button>`;
  }

  _hinweise() {
    return html`<p class="hinweis">${this.t.umbenennen_hinweis} ${this.t.entfernen_hinweis}</p>`;
  }

  _kategorienZeilen() {
    const t = this.t;
    const kategorien = this._auswahl.kategorien;
    const sperre = this._gesperrt;
    const aktive = kategorien.filter((k) => k.aktiv).length;
    const ordne = (von, nach, ul) =>
      this._ordne(kategorien, von, nach, this._kategorieName(kategorien[von]), (neu) => this._speichere("kategorien", neu), ul);
    return html`<ul>
      ${this._reihe(kategorien).map((k, stelle) => {
        const i = kategorien.indexOf(k);
        const name = this._kategorieName(k);
        const letzte = k.aktiv && aktive === 1;
        return html`<li class=${this._zug?.basis === kategorien && this._zug.nach === stelle ? "zeile gezogen" : k.aktiv ? "zeile" : "zeile aus"}>
          ${this._griff(kategorien, stelle, name, ordne)}
          <button
            type="button"
            class="symbolknopf"
            aria-label=${t.kat_waehlen}
            title=${t.kat_waehlen}
            aria-pressed=${String(this._kat === k.schluessel)}
            @click=${() => (this._kat = k.schluessel)}
          >
            <span class="punkt" style=${`--farbe: var(--ccp-d-${k.schluessel}, var(--ccp-leise))`}></span>
          </button>
          ${this._namensfeld(name, name, sperre, (w) => this._kategorieUmbenennen(i, w))}
          <label class=${k.aktiv ? "symbolknopf auge" : "symbolknopf auge aus"} title=${t.anzeigen}>
            <input
              type="checkbox"
              role="switch"
              aria-label=${t.anzeigen}
              .checked=${live(k.aktiv)}
              ?disabled=${sperre || letzte}
              @change=${(e) => this._kategorie(i, { aktiv: e.target.checked })}
            />
            ${symbol("auge")}
          </label>
        </li>`;
      })}
    </ul>`;
  }

  /** Liste von Namen mit Umbenennen, Entfernen und Reihenfolge, darunter das Feld zum Hinzufügen. */
  _wertliste(liste, gruppe, schluessel, neuLabel, hinzuText) {
    const t = this.t;
    const werte = this._hole(liste, gruppe);
    const sperre = this._gesperrt;
    const speichern = (neu) => this._speichere(liste, this._komplett(liste, gruppe, neu));
    const ordne = (von, nach, ul) => this._ordne(werte, von, nach, werte[von], speichern, ul);
    return html`<ul>
        ${this._reihe(werte).map(
          (wert, stelle) => html`<li class=${this._zug?.basis === werte && this._zug.nach === stelle ? "zeile gezogen" : "zeile"}>
            ${this._griff(werte, stelle, wert, ordne)}
            <label class="namenfeld">
              <span class="nurlesen">${wert}</span>
              ${this._namensfeld(wert, null, sperre, (w) => this._benenneUm(liste, gruppe, wert, w))}
            </label>
            ${this._symbolknopf("korb", t.entfernen, () => this._entferne(liste, gruppe, werte.indexOf(wert)), sperre)}
          </li>`,
        )}
      </ul>
      <div class="hinzu">
        ${eingabefeld({
          id: `neu-${schluessel}`,
          label: neuLabel,
          wert: this._neu[schluessel] ?? "",
          fehler: this._neuFehler[schluessel],
          bei: (w) => (this._neu = { ...this._neu, [schluessel]: w }),
        })}
        <button type="button" class="knopf" ?disabled=${sperre} @click=${() => this._fuegeHinzu(liste, gruppe, schluessel)}>
          ${hinzuText}
        </button>
      </div>`;
  }

  _kategorien() {
    const t = this.t;
    const k = this._auswahl.kategorien.find((x) => x.schluessel === this._kat);
    return html`<div class="zwei">
      <section class="karte">
        <h3>${t.abschnitt_kategorien}</h3>
        <p class="hinweis">${t.kat_hinweis}</p>
        ${this._kategorienZeilen()}
      </section>
      <section class="karte">
        <h3>${t.unterarten_von} ${this._kategorieName(k)}</h3>
        ${this._hinweise()} ${this._wertliste("unterarten", k.schluessel, "unterart", t.neue_unterart, t.unterart_hinzufuegen)}
      </section>
    </div>`;
  }

  _sorten() {
    const t = this.t;
    return html`${ARTEN.map(
      (art) => html`<section class="karte">
        <h3>${t.sorten_fuer.replace("{art}", t.kraftstoff[art])}</h3>
        ${this._hinweise()} ${this._wertliste("kraftstoffsorten", art, art, t.neue_sorte, t.sorte_hinzufuegen)}
      </section>`,
    )}`;
  }

  _tags() {
    const t = this.t;
    return html`<section class="karte">
      <h3>${t.tags}</h3>
      ${this._hinweise()} ${this._wertliste("tags", undefined, "tag", t.neuer_tag, t.tag_hinzufuegen)}
    </section>`;
  }

  _aufbewahrung() {
    const t = this.t;
    const tage = ganzeZahl(this._tage, 1, 3650);
    const monate = ganzeZahl(this._monate, 1, 120);
    const kuerzer = (tage !== null && tage < this._gespeichert.tage) || (monate !== null && monate < this._gespeichert.monate);
    return html`<section class="karte">
      <h3>${t.abschnitt_aufbewahrung}</h3>
      <div class="aufbewahrung">
        ${eingabefeld({
          id: "papierkorb",
          label: t.papierkorb_tage,
          modus: "numeric",
          wert: this._tage,
          fehler: this._aufFehler.tage ? t.fehler_tage : null,
          bei: (w) => (this._tage = w),
        })}
        ${eingabefeld({
          id: "protokoll",
          label: t.protokoll_monate,
          modus: "numeric",
          wert: this._monate,
          fehler: this._aufFehler.monate ? t.fehler_monate : null,
          bei: (w) => (this._monate = w),
        })}
        ${kuerzer ? html`<p class="hinweis">${t.kuerzen_hinweis}</p>` : nothing}
        <div>
          <button type="button" class="knopf haupt" @click=${this._speichereAufbewahrung}>${t.speichern}</button>
        </div>
      </div>
    </section>`;
  }

  _ueber() {
    return html`<section class="karte">
      <h3>${this.t.abschnitt_ueber}</h3>
      <dl>
        <dt>${this.t.version}</dt>
        <dd>${this.version}</dd>
        <dt>${this.t.stand}</dt>
        <dd>${this.stand}</dd>
      </dl>
      <p class="hinweis">${this.t.ueber_text}</p>
    </section>`;
  }

  _oeffneBereich(schluessel) {
    this._abschnitt = schluessel;
    const adresse = `/car_cost_pilot/verwaltung/${schluessel}`;
    this.dispatchEvent(new CustomEvent("ccp-navigieren", { detail: { adresse }, bubbles: true, composed: true }));
  }

  updated(geaendert) {
    super.updated(geaendert);
    // Der aktive Bereich liegt auch in der rollenden Leiste im sichtbaren Teil.
    this.renderRoot
      .querySelector('.abschnitte [aria-pressed="true"]')
      ?.scrollIntoView?.({ block: "nearest", inline: "nearest" });
  }

  _eigenerBereich(schluessel) {
    const el = (this._bereiche[schluessel] ??= document.createElement(`ccp-verwaltung-${schluessel}`));
    for (const k of ["api", "sprache", "heute", "schmal", "version", "rechte", "zeitzone"]) el[k] = this[k];
    return el;
  }

  inhalt() {
    const t = this.t;
    const m = this._meldung;
    const meldung = m ? html`<p class="meldung ${m.fehler ? "fehler" : ""}" role=${m.fehler ? "alert" : "status"}>${m.text}</p>` : nothing;
    if (!this.rechte?.verwalten) {
      if (EIGENE.includes(this.unterpfad)) return html`<ccp-kein-zugriff .sprache=${this.sprache}></ccp-kein-zugriff>`;
      return html`${meldung}${this._darstellungAbschnitt()}`;
    }
    const bereiche = {
      darstellung: this._darstellungAbschnitt(),
      kategorien: this._kategorien(),
      sorten: this._sorten(),
      tags: this._tags(),
      ueber: this._ueber(),
    };
    return html`${meldung}
      <p class="nurlesen" aria-live="polite">${this._ansage}</p>
      <div class="einstellungen">
        <nav class="abschnitte" data-rollt>
          ${ABSCHNITTE.map(
            ([schluessel, text]) =>
              html`<button type="button" aria-pressed=${String(this._abschnitt === schluessel)} @click=${() => this._oeffneBereich(schluessel)}>
                ${t[text]}
              </button>`,
          )}
        </nav>
        <div>
          ${EIGENE.includes(this._abschnitt)
            ? html`${this._eigenerBereich(this._abschnitt)}${this._abschnitt === "papierkorb" ? this._aufbewahrung() : nothing}`
            : Object.entries(bereiche).map(([s, inhalt]) => html`<div ?hidden=${this._abschnitt !== s}>${inhalt}</div>`)}
        </div>
      </div>`;
  }
}

if (!customElements.get("ccp-verwaltung")) {
  customElements.define("ccp-verwaltung", Verwaltung);
}
