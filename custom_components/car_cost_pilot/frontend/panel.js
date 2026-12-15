// Element `car-cost-pilot-panel`: Zustand, Kopfzeile, Navigation und aktive Ansicht.
import { LitElement, css, html, nothing } from "./vendor/lit/lit-all.min.js";
import "./ansichten/kein-zugriff.js";
import { ANSICHTEN } from "./ansichten.js";
import { erzeugeApi } from "./api.js";
import { menueUmschalten, navigiere } from "./bruecke.js";
import { heute } from "./format.js";
import { grundstile } from "./stile.js";
import { sprachcode, texte } from "./texte.js";

const RECHTE = ["verwalten", "erfassen", "finanzdetails", "admin"];

const MENUE_SYMBOL = html`<svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
  <path d="M3 6h18v2H3zm0 5h18v2H3zm0 5h18v2H3z" fill="currentColor"></path>
</svg>`;

class CarCostPilotPanel extends LitElement {
  static properties = {
    narrow: { type: Boolean },
    route: { attribute: false, hasChanged: (neu, alt) => neu.path !== alt?.path },
    panel: { attribute: false },
    _status: { state: true },
    _rechte: { state: true },
    _fehler: { state: true },
  };

  static styles = [
    grundstile,
    css`
      header {
        display: flex;
        align-items: center;
        gap: 8px;
        padding: 8px 16px;
        min-height: 56px;
        box-sizing: border-box;
        border-bottom: 1px solid var(--divider-color, #e0e0e0);
      }
      header button {
        background: transparent;
        color: inherit;
        padding: 0;
        min-width: 44px;
        justify-content: center;
      }
      main {
        padding: 16px;
        box-sizing: border-box;
        max-width: 1200px;
        margin: 0 auto;
      }
      nav {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        margin-bottom: 16px;
      }
      nav a {
        min-height: 44px;
        display: inline-flex;
        align-items: center;
        box-sizing: border-box;
        padding: 0 16px;
        border-radius: 8px;
        color: inherit;
        text-decoration: none;
        border: 1px solid var(--divider-color, #e0e0e0);
      }
      nav a[aria-current="page"] {
        background: var(--primary-color, #03a9f4);
        color: var(--text-primary-color, #fff);
        border-color: transparent;
      }
    `,
  ];

  constructor() {
    super();
    this.narrow = false;
    this._status = "laedt";
    this._rechte = null;
    this._lauf = 0;
    this._fehler = null;
    this._hass = null;
    this._sprache = null;
    this._versteckt = false;
    this._benutzer = null;
    this._ersetzt = null;
    this._el = null;
    this._elKennung = null;
    this._api = erzeugeApi(() => this._hass);
  }

  /** Home Assistant setzt `hass` bei jeder Zustandsänderung: nur relevante Änderungen zählen. */
  set hass(hass) {
    this._hass = hass;
    const sprache = sprachcode(hass.language);
    const versteckt = hass.dockedSidebar === "always_hidden";
    if (sprache !== this._sprache || versteckt !== this._versteckt) {
      this._sprache = sprache;
      this._versteckt = versteckt;
      this.requestUpdate();
    }
    if (hass.user.id !== this._benutzer) {
      this._benutzer = hass.user.id;
      this._ladeRechte(false);
    }
  }

  /** Lädt die Rechte; `still` lässt die Anzeige stehen, bis sich die Rechte ändern. */
  async _ladeRechte(still) {
    if (!still) {
      this._lauf += 1;
      this._status = "laedt";
      this._rechte = null;
      this._el = null;
    }
    const lauf = this._lauf;
    try {
      const rechte = await this._api.rechte();
      if (lauf !== this._lauf) return;
      if (still && RECHTE.every((name) => rechte[name] === this._rechte?.[name])) return;
      this._el = null;
      this._rechte = rechte;
      this._status = ANSICHTEN.some((a) => a.recht(rechte)) ? "bereit" : "kein_zugriff";
    } catch (fehler) {
      if (lauf !== this._lauf) return;
      this._fehler = fehler;
      this._status = "fehler";
    }
  }

  /** Eine Ansicht meldet `unauthorized`: Rechte einmal neu laden, keine Schleife. */
  _unberechtigt() {
    this._ladeRechte(true);
  }

  /** Erlaubte Ansichten, angeforderte Kennung und tatsächlich aktive Ansicht. */
  _waehle() {
    const erlaubt = ANSICHTEN.filter((a) => a.recht(this._rechte));
    const kennung = this.route.path.split("/").filter(Boolean).at(-1);
    const start = this.narrow && this._rechte.erfassen ? "tanken" : "fahrzeuge";
    const aktiv =
      erlaubt.find((a) => a.kennung === kennung) ?? erlaubt.find((a) => a.kennung === start) ?? erlaubt[0];
    return { erlaubt, kennung, aktiv };
  }

  updated() {
    if (this._status !== "bereit") return;
    const { kennung, aktiv } = this._waehle();
    if (aktiv.kennung !== kennung && this._ersetzt !== this.route.path) {
      // Unbekannte oder nicht erlaubte Kennung: Adresse ersetzen, nicht anhängen.
      this._ersetzt = this.route.path;
      navigiere(`/car_cost_pilot/${aktiv.kennung}`, true);
    }
  }

  render() {
    const t = texte(this._sprache);
    const menue = this.narrow || this._versteckt;
    return html`<header>
        ${menue
          ? html`<button type="button" aria-label=${t.menue} @click=${() => menueUmschalten(this)}>
              ${MENUE_SYMBOL}
            </button>`
          : nothing}
        <h1>${t.titel}</h1>
      </header>
      <main>${this._inhalt(t)}</main>`;
  }

  _inhalt(t) {
    if (this._status === "laedt") return html`<p class="leise">${t.laedt}</p>`;
    if (this._status === "fehler") {
      return html`<div class="fehler" role="alert">
        <p>${this._fehler.text}</p>
        <button type="button" @click=${() => this._ladeRechte(false)}>${t.erneut}</button>
      </div>`;
    }
    if (this._status === "kein_zugriff") {
      return html`<ccp-kein-zugriff .sprache=${this._sprache}></ccp-kein-zugriff>`;
    }
    const { erlaubt, aktiv } = this._waehle();
    if (this._el === null || this._elKennung !== aktiv.kennung) {
      this._el = document.createElement(aktiv.element);
      this._elKennung = aktiv.kennung;
    }
    this._el.api = this._api;
    this._el.sprache = this._sprache;
    this._el.heute = heute(this._hass.config.time_zone);
    this._el.narrow = this.narrow;
    this._el.version = this.panel.config.version;
    this._el.rechte = this._rechte;
    this._el.benutzer = this._benutzer;
    this._el.zeitzone = this._hass.config.time_zone;
    return html`<nav aria-label=${t.navigation}>
        ${erlaubt.map((a) => this._link(a, a === aktiv, t))}
      </nav>
      <div
        @ccp-unauthorized=${() => this._unberechtigt()}
        @ccp-navigieren=${(e) => navigiere(e.detail.adresse, false)}
      >
        ${this._el}
      </div>`;
  }

  _link(ansicht, aktiv, t) {
    const adresse = `/car_cost_pilot/${ansicht.kennung}`;
    const klick = (ereignis) => {
      ereignis.preventDefault();
      navigiere(adresse, false);
    };
    return html`<a href=${adresse} aria-current=${aktiv ? "page" : nothing} @click=${klick}
      >${t[ansicht.titel]}</a
    >`;
  }
}

if (!customElements.get("car-cost-pilot-panel")) {
  customElements.define("car-cost-pilot-panel", CarCostPilotPanel);
}
