// Baustein ccp-auswahlfeld: Eingabe mit Vorschlagsliste (Combobox). Arten:
// `auswahl` (nur Listeneinträge, Wert ist der Schlüssel), `frei` (Freitext mit Vorschlägen),
// `mehrfach` (mehrere Schlüssel als Chips).
import { LitElement, css, html, live, nothing } from "../vendor/lit/lit-all.min.js";
import { beobachteFenster, fensterMasse } from "../bruecke.js";
import { symbol } from "../symbole.js";
import { uebersetzer } from "../texte.js";

const SICHTBAR = 8;
/** Größte Zeilenhöhe der Liste, für den Platzbedarf. */
const ZEILE = 44;
let zaehler = 0;

/** Kleinschreibung ohne Akzente, damit „osterreich“ auch „Österreich“ findet. */
const normal = (text) => String(text).normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

/** Treffer für `frage`: Wortanfang (oder Code-Anfang) vor Wortmitte, sonst in der Reihenfolge der Liste. */
function filtere(eintraege, frage) {
  const q = normal(frage.trim());
  if (!q) return eintraege;
  const stufen = [[], []];
  for (const eintrag of eintraege) {
    const text = normal(eintrag.text);
    const code = normal(eintrag.code ?? "");
    if (text.split(/[^\p{L}\p{N}]+/u).some((w) => w.startsWith(q)) || code.startsWith(q)) stufen[0].push(eintrag);
    else if (text.includes(q) || code.includes(q)) stufen[1].push(eintrag);
  }
  return [...stufen[0], ...stufen[1]];
}

class CcpAuswahlfeld extends LitElement {
  static properties = {
    art: { type: String },
    beschriftung: { type: String },
    eintraege: { attribute: false },
    wert: { attribute: false },
    sprache: { type: String },
    fehlertext: { attribute: false },
    pflicht: { attribute: false },
    optional: { attribute: false },
    _text: { state: true },
    _offen: { state: true },
    _aktiv: { state: true },
    _start: { state: true },
    _fehler: { state: true },
  };

  static styles = css`
    :host { display: block; font: inherit; color: var(--ccp-text); }
    *, *::before, *::after { box-sizing: border-box; }
    label { display: block; margin-bottom: 4px; font-size: 13px; font-weight: 600; }
    .box { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; min-height: 44px; padding: 2px 4px 2px 12px;
      border: 1px solid color-mix(in srgb, var(--ccp-text) 30%, transparent); border-radius: 8px; background: var(--ccp-flaeche); }
    .box:focus-within { outline: 2px solid var(--ccp-akzent); outline-offset: 1px; }
    input { flex: 1; min-width: 8ch; height: 38px; padding: 0; border: 0; outline: none;
      background: transparent; color: inherit; font: inherit; font-size: 16px; }
    .chip { display: inline-flex; align-items: center; gap: 2px; height: calc(var(--ccp-hoehe) - 8px); padding: 0 4px 0 10px;
      border-radius: 999px; background: var(--ccp-akzent-ton); }
    .chip button { display: grid; place-items: center; width: 24px; height: 24px; padding: 0; border: 0; border-radius: 50%;
      background: transparent; color: inherit; cursor: pointer; }
    .chip button:hover { background: var(--ccp-ton); }
    svg { width: 14px; height: 14px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; }
    /* Die Liste liegt über dem Inhalt (fixiert, Lage aus dem Feld) und verschiebt nichts. */
    [role="listbox"] { position: fixed; z-index: 10; max-height: calc(var(--ccp-hoehe) * ${SICHTBAR}); overflow-y: auto;
      box-shadow: 0 4px 12px var(--ccp-schatten); border: 1px solid var(--ccp-rand); border-radius: 8px; background: var(--ccp-flaeche); }
    [role="option"], .leer { display: flex; align-items: center; height: var(--ccp-hoehe); padding: 0 12px;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    [role="option"] { cursor: pointer; }
    [role="option"][aria-selected="true"] { background: var(--ccp-akzent-ton); }
    .leer { color: var(--ccp-leise); }
    .pfeil { display: grid; place-items: center; width: 28px; height: 38px; color: var(--ccp-leise); cursor: pointer; }
    .pfeil .symbol { width: 18px; height: 18px; transform: rotate(90deg); }
    .zeile { min-height: 16px; margin-top: 4px; font-size: 12px; line-height: 16px; }
    .fehler { color: var(--ccp-fehler); }
  `;

  constructor() {
    super();
    this.art = "auswahl";
    this.beschriftung = "";
    this.eintraege = [];
    this.wert = "";
    this.sprache = "de";
    this._text = undefined;
    this._offen = false;
    this._aktiv = -1;
    this._start = 0;
    this._fehler = false;
    this._nachrollen = false;
    this._kennung = `ccp-af-${(zaehler += 1)}`;
  }

  connectedCallback() {
    super.connectedCallback();
    document.addEventListener("scroll", this._lage, true);
    this._abmelden = beobachteFenster(this._lage);
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    document.removeEventListener("scroll", this._lage, true);
    this._abmelden();
  }

  /** Lage der Liste am Feld (fixiert): darunter, bei zu wenig Platz darüber; immer im Fenster. */
  _lage = () => {
    const liste = this.renderRoot.querySelector('[role="listbox"]');
    if (!liste) return;
    const r = this.renderRoot.querySelector(".box").getBoundingClientRect();
    const bedarf = Math.min(this._treffer().length || 1, SICHTBAR) * ZEILE;
    const fenster = fensterMasse();
    const unten = fenster.hoehe - r.bottom - 8;
    const oben = r.top - 8;
    const nachOben = bedarf > unten && oben > unten;
    liste.style.position = "fixed";
    liste.style.top = nachOben ? "auto" : `${r.bottom + 4}px`;
    liste.style.bottom = nachOben ? `${fenster.hoehe - r.top + 4}px` : "auto";
    liste.style.maxHeight = bedarf > (nachOben ? oben : unten) ? `${Math.max(nachOben ? oben : unten, ZEILE)}px` : "";
    liste.style.left = `${Math.max(0, Math.min(r.left, fenster.breite - r.width))}px`;
    liste.style.width = `${r.width}px`;
  };

  updated() {
    this._lage();
    if (!this._nachrollen) return;
    this._nachrollen = false;
    const liste = this.renderRoot.querySelector('[role="listbox"]');
    liste.scrollTop = this._start * liste.querySelector('[role="option"]').offsetHeight;
  }

  /** Auswählbare Einträge: bei `mehrfach` ohne die gewählten, bei `auswahl` mit einem fremden aktuellen Wert. */
  _alle() {
    if (this.art === "mehrfach") return this.eintraege.filter((e) => !this.wert.includes(e.schluessel));
    if (this.art === "auswahl" && this.wert !== "" && !this.eintraege.some((e) => e.schluessel === this.wert)) {
      return [{ schluessel: this.wert, text: String(this.wert) }, ...this.eintraege];
    }
    return this.eintraege;
  }

  _treffer() {
    return filtere(this._alle(), this._text ?? "");
  }

  _textVon(schluessel) {
    return this.eintraege.find((e) => e.schluessel === schluessel)?.text ?? String(schluessel);
  }

  _anzeige() {
    if (this.art === "mehrfach") return this._text ?? "";
    return this._text ?? (this.art === "frei" ? String(this.wert) : this._textVon(this.wert));
  }

  _melde(wert) {
    if (wert === this.wert) return;
    this.wert = wert;
    this.dispatchEvent(new CustomEvent("ccp-geaendert", { detail: { wert }, bubbles: true, composed: true }));
  }

  _waehle(eintrag) {
    this._text = undefined;
    this._offen = false;
    this._aktiv = -1;
    this._melde(this.art === "mehrfach" ? [...this.wert, eintrag.schluessel] : this.art === "frei" ? eintrag.text : eintrag.schluessel);
  }

  _entferne(schluessel) {
    this._melde(this.wert.filter((s) => s !== schluessel));
  }

  _eingabe(ereignis) {
    this._text = ereignis.target.value;
    this._offen = true;
    this._aktiv = -1;
    this._start = 0;
    this._fehler = false;
  }

  _bewege(schritt) {
    const n = this._treffer().length;
    this._aktiv = Math.min(Math.max(this._offen ? this._aktiv + schritt : 0, 0), n - 1);
    this._offen = true;
    if (this._aktiv >= 0 && this._aktiv < this._start) this._start = this._aktiv;
    if (this._aktiv >= this._start + SICHTBAR) this._start = this._aktiv - SICHTBAR + 1;
    this._nachrollen = this._aktiv >= 0;
  }

  _taste(ereignis) {
    const taste = ereignis.key;
    if (taste === "ArrowDown" || taste === "ArrowUp") {
      ereignis.preventDefault();
      this._bewege(taste === "ArrowDown" ? 1 : -1);
    } else if (taste === "Enter") {
      if (this._offen && this._aktiv >= 0) {
        ereignis.preventDefault();
        this._waehle(this._treffer()[this._aktiv]);
      } else if (this.art === "frei") {
        ereignis.preventDefault();
        this._melde(this._anzeige());
        this._text = undefined;
        this._offen = false;
      }
    } else if (taste === "Escape" && this._offen) {
      ereignis.preventDefault();
      ereignis.stopPropagation();
      this._offen = false;
    } else if (taste === "Backspace" && this.art === "mehrfach" && ereignis.target.value === "") {
      this._melde(this.wert.slice(0, -1));
    }
  }

  _oeffne() {
    this.renderRoot.querySelector("input").focus();
    this._offen = true;
  }

  _verlassen() {
    this._offen = false;
    this._aktiv = -1;
    if (this._text === undefined) return;
    if (this.art === "frei") {
      this._melde(this._text);
      this._text = undefined;
    } else if (this.art === "mehrfach") {
      this._text = undefined;
    } else {
      const gleich = normal(this._text);
      const eintrag = this._alle().find((e) => normal(e.text) === gleich);
      if (eintrag) this._waehle(eintrag);
      else this._fehler = true;
    }
  }

  _rolle(ereignis) {
    const liste = ereignis.target;
    const zeile = liste.querySelector('[role="option"]').offsetHeight;
    const letzte = Math.max(this._treffer().length - SICHTBAR, 0);
    this._start = Math.min(Math.floor(liste.scrollTop / zeile), letzte);
  }

  _liste(t, treffer) {
    if (treffer.length === 0) {
      return html`<div class="leer">${t("keine_treffer")}</div>`;
    }
    const sichtbar = treffer.slice(this._start, this._start + SICHTBAR);
    const oben = this._start;
    const unten = treffer.length - this._start - sichtbar.length;
    return html`<div role="presentation" style=${`height: calc(var(--ccp-hoehe) * ${oben})`}></div>
      ${sichtbar.map((eintrag, i) => {
        const index = this._start + i;
        return html`<div
          role="option"
          id=${`${this._kennung}-o${index}`}
          aria-selected=${index === this._aktiv ? "true" : "false"}
          @mousedown=${(e) => e.preventDefault()}
          @click=${() => this._waehle(eintrag)}
        >${eintrag.text}</div>`;
      })}
      <div role="presentation" style=${`height: calc(var(--ccp-hoehe) * ${unten})`}></div>`;
  }

  render() {
    const t = uebersetzer(this.sprache);
    const treffer = this._treffer();
    const hatListe = this._offen && (treffer.length > 0 || this.art === "auswahl");
    const chips = this.art === "mehrfach" ? this.wert : [];
    return html`
      <label id="${this._kennung}-label" for=${this._kennung}
        >${this.beschriftung}${this.optional ? html` <span>${this.optional}</span>` : nothing}</label
      >
      <div class="box">
        ${chips.map(
          (schluessel) => html`<span class="chip">${this._textVon(schluessel)}<button
            type="button"
            aria-label=${t("tag_entfernen", { name: this._textVon(schluessel) })}
            @click=${() => this._entferne(schluessel)}
          >${symbol("zu")}</button></span>`,
        )}
        <input
          id=${this._kennung}
          role="combobox"
          autocomplete="off"
          aria-autocomplete="list"
          aria-labelledby="${this._kennung}-label"
          aria-required=${this.pflicht ? "true" : nothing}
          aria-expanded=${hatListe ? "true" : "false"}
          aria-controls="${this._kennung}-liste"
          aria-activedescendant=${hatListe && this._aktiv >= 0 ? `${this._kennung}-o${this._aktiv}` : nothing}
          aria-invalid=${this._fehler || this.fehlertext ? "true" : "false"}
          aria-describedby=${[this._fehler && `${this._kennung}-liste-fehler`, this.fehlertext && `${this._kennung}-fehler`].filter(Boolean).join(" ") || nothing}
          .value=${live(this._anzeige())}
          @focus=${() => (this._offen = true)}
          @click=${() => (this._offen = true)}
          @input=${(e) => this._eingabe(e)}
          @keydown=${(e) => this._taste(e)}
          @blur=${() => this._verlassen()}
        />
        <span class="pfeil" aria-hidden="true" @mousedown=${(e) => e.preventDefault()} @click=${() => this._oeffne()}>${symbol("winkel")}</span>
      </div>
      ${hatListe
        ? html`<div role="listbox" id="${this._kennung}-liste" aria-label=${this.beschriftung} @scroll=${(e) => this._rolle(e)}>
            ${this._liste(t, treffer)}
          </div>`
        : nothing}
      <div class="zeile">
        ${this._fehler ? html`<div class="fehler" id="${this._kennung}-liste-fehler" role="alert">${t("bitte_aus_liste")}</div>` : nothing}
        ${this.fehlertext ? html`<div class="fehler" id="${this._kennung}-fehler">${this.fehlertext}</div>` : nothing}
      </div>
    `;
  }
}

if (!customElements.get("ccp-auswahlfeld")) {
  customElements.define("ccp-auswahlfeld", CcpAuswahlfeld);
}
