// Element `car-cost-pilot-panel`: Zustand, Kopfzeile, Navigation und aktive Ansicht.
import { LitElement, html, nothing } from "./vendor/lit/lit-all.min.js";
import "./ansichten/kein-zugriff.js";
import { ANSICHTEN, navigationsEintraege } from "./ansichten.js";
import { erzeugeApi } from "./api.js";
import { beobachteBreite, menueUmschalten, navigiere } from "./bruecke.js";
import { heute } from "./format.js";
import { grundstile, knoepfe, rahmen, variablen } from "./stile.js";
import { symbol } from "./symbole.js";
import { sprachcode, uebersetzer } from "./texte.js";

const RECHTE = ["verwalten", "erfassen", "finanzdetails", "admin"];
const SCHMAL_BREITE = 760;
const MEHR = ["mehr", "offen", "verwaltung"];

class CarCostPilotPanel extends LitElement {
  static properties = {
    narrow: { type: Boolean },
    route: { attribute: false, hasChanged: (neu, alt) => neu.path !== alt?.path },
    panel: { attribute: false },
    schmal: { type: Boolean, reflect: true },
    dunkel: { type: Boolean, reflect: true },
    _status: { state: true },
    _rechte: { state: true },
    _fehler: { state: true },
    _breite: { state: true },
    _fahrzeug: { state: true },
    _inaktivZeigen: { state: true },
  };

  static styles = [variablen, grundstile, knoepfe, rahmen];

  constructor() {
    super();
    this.narrow = false;
    this.schmal = false;
    this.dunkel = false;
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
    this._breite = null;
    this._fahrzeug = null;
    this._inaktivZeigen = false;
    this._trenneBreite = null;
    this._api = erzeugeApi(() => this._hass);
  }

  connectedCallback() {
    super.connectedCallback();
    this._trenneBreite = beobachteBreite(this, (breite) => {
      this._breite = breite;
    });
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    this._trenneBreite();
  }

  willUpdate() {
    this.schmal = Boolean(this.narrow) || (this._breite !== null && this._breite < SCHMAL_BREITE);
  }

  /** Home Assistant setzt `hass` bei jeder Zustandsänderung: nur relevante Änderungen zählen. */
  set hass(hass) {
    this._hass = hass;
    const sprache = sprachcode(hass.language);
    const versteckt = hass.dockedSidebar === "always_hidden";
    const dunkel = hass.themes?.darkMode === true;
    if (sprache !== this._sprache || versteckt !== this._versteckt || dunkel !== this.dunkel) {
      this._sprache = sprache;
      this._versteckt = versteckt;
      this.dunkel = dunkel;
      this.requestUpdate();
    }
    if (hass.user.id !== this._benutzer) {
      this._benutzer = hass.user.id;
      this._fahrzeug = null;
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

  /** Erlaubte Ansichten, angeforderte Kennung (erster Adressteil), Unterpfad und aktive Ansicht. */
  _waehle() {
    const erlaubt = ANSICHTEN.filter((a) => a.recht(this._rechte));
    const teile = this.route.path.split("/").filter(Boolean);
    if (teile[0] === "car_cost_pilot") teile.shift();
    const [kennung, ...rest] = teile;
    const start = this.schmal && this._rechte.erfassen ? "tanken" : "fahrzeuge";
    const aktiv =
      erlaubt.find((a) => a.kennung === kennung) ?? erlaubt.find((a) => a.kennung === start) ?? erlaubt[0];
    return { erlaubt, kennung, unterpfad: rest.join("/"), aktiv };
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
    const t = uebersetzer(this._sprache);
    const menue = this.schmal || this._versteckt;
    const eintraege = this._status === "bereit" ? navigationsEintraege(this._rechte) : [];
    const aktiv = this._status === "bereit" ? this._waehle().aktiv : null;
    return html`<div class="kopfzeile">
        ${menue
          ? html`<button
              type="button"
              class="symbolknopf"
              aria-label=${t("menue")}
              title=${t("menue")}
              @click=${() => menueUmschalten(this)}
            >
              ${symbol("menue")}
            </button>`
          : nothing}
        <h1>${t("titel")}</h1>
        ${this.schmal ? nothing : this._navigation(eintraege, aktiv, t, "reiter")}
      </div>
      <div class="inhalt">${this._inhalt(t)}</div>
      ${this.schmal ? this._navigation(eintraege, aktiv, t, "leiste") : nothing}`;
  }

  _navigation(eintraege, aktiv, t, klasse) {
    if (eintraege.length === 0) return nothing;
    return html`<nav class=${klasse} aria-label=${t("navigation")}>
      ${eintraege.map((a) => this._link(a, this._markiert(a, aktiv), t))}
    </nav>`;
  }

  /** Mehr ist auch auf den Ansichten dahinter markiert. */
  _markiert(eintrag, aktiv) {
    if (eintrag.kennung === "mehr") return MEHR.includes(aktiv.kennung);
    return eintrag === aktiv;
  }

  _inhalt(t) {
    if (this._status === "laedt") return html`<p class="leise">${t("laedt")}</p>`;
    if (this._status === "fehler") {
      return html`<div class="meldung fehler" role="alert">
        <p>${this._fehler.text}</p>
        <button type="button" class="knopf" @click=${() => this._ladeRechte(false)}>${t("erneut")}</button>
      </div>`;
    }
    if (this._status === "kein_zugriff") {
      return html`<ccp-kein-zugriff .sprache=${this._sprache}></ccp-kein-zugriff>`;
    }
    const { aktiv, unterpfad } = this._waehle();
    if (this._el === null || this._elKennung !== aktiv.kennung) {
      this._el = document.createElement(aktiv.element);
      this._elKennung = aktiv.kennung;
    }
    this._el.api = this._api;
    this._el.sprache = this._sprache;
    this._el.heute = heute(this._hass.config.time_zone);
    this._el.schmal = this.schmal;
    this._el.version = this.panel.config.version;
    this._el.rechte = this._rechte;
    this._el.benutzer = this._benutzer;
    this._el.zeitzone = this._hass.config.time_zone;
    this._el.unterpfad = unterpfad;
    this._el.inaktivAnzeigen = this._inaktivZeigen;
    // Erfassen bekommt keine Vorauswahl.
    this._el.fahrzeugwahl = aktiv.kennung === "tanken" ? null : this._fahrzeug;
    return html`<div
      @ccp-unauthorized=${() => this._unberechtigt()}
      @ccp-navigieren=${(e) => navigiere(e.detail.adresse, false)}
      @ccp-fahrzeug-gewaehlt=${(e) => {
        this._fahrzeug = e.detail.id;
      }}
      @ccp-inaktive-schalten=${(e) => {
        this._inaktivZeigen = e.detail.an;
      }}
    >
      ${this._el}
    </div>`;
  }

  _ansichtTitel(titel, t) {
    const titel_map = {
      ansicht_fahrzeuge: () => t("ansicht_fahrzeuge"),
      ansicht_tanken: () => t("ansicht_tanken"),
      ansicht_tankungen: () => t("ansicht_tankungen"),
      ansicht_kosten: () => t("ansicht_kosten"),
      ansicht_mehr: () => t("ansicht_mehr"),
      ansicht_offen: () => t("ansicht_offen"),
      ansicht_verwaltung: () => t("ansicht_verwaltung"),
    };
    return titel_map[titel]();
  }

  _link(ansicht, aktiv, t) {
    const adresse = `/car_cost_pilot/${ansicht.kennung}`;
    const klick = (ereignis) => {
      ereignis.preventDefault();
      navigiere(adresse, false);
    };
    return html`<a href=${adresse} aria-current=${aktiv ? "page" : nothing} @click=${klick}
      >${symbol(ansicht.symbol)}<span>${this._ansichtTitel(ansicht.titel, t)}</span></a
    >`;
  }
}

if (!customElements.get("car-cost-pilot-panel")) {
  customElements.define("car-cost-pilot-panel", CarCostPilotPanel);
}
