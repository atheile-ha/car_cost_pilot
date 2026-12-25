// Element `car-cost-pilot-panel`: Zustand, Kopfzeile, Navigation und aktive Ansicht.
import { LitElement, css, html, nothing } from "./vendor/lit/lit-all.min.js";
import "./ansichten/kein-zugriff.js";
import { ANSICHTEN, navigationsEintraege } from "./ansichten.js";
import { erzeugeApi } from "./api.js";
import { beobachteBreite, einmalNeuLaden, menueUmschalten, navigiere, neuLaden, standAus } from "./bruecke.js";
import { heute } from "./format.js";
import { grundstile, knoepfe, rahmen, variablen } from "./stile.js";
import { symbol } from "./symbole.js";
import { sprachcode, uebersetzer } from "./texte.js";

const RECHTE = ["verwalten", "erfassen", "finanzdetails", "admin"];
const SCHMAL_BREITE = 760;

/** Offener Dialog oder geändertes Formular irgendwo unterhalb (auch in Schattenbäumen). */
function hatOffenes(wurzel) {
  return [...wurzel.querySelectorAll("*")].some(
    (el) => el.localName === "ccp-dialog" || el.geaendert || el._geaendert || (el.shadowRoot && hatOffenes(el.shadowRoot)),
  );
}

class CarCostPilotPanel extends LitElement {
  static properties = {
    _neueVersion: { state: true },
    narrow: { type: Boolean },
    route: { attribute: false, hasChanged: (neu, alt) => neu.path !== alt?.path },
    panel: { attribute: false },
    schmal: { type: Boolean, reflect: true },
    dunkel: { type: Boolean, reflect: true },
    eigen: { reflect: true },
    _offen: { state: true },
    _status: { state: true },
    _rechte: { state: true },
    _fehler: { state: true },
    _breite: { state: true },
    _fahrzeug: { state: true },
    _inaktivZeigen: { state: true },
  };

  static styles = [variablen, grundstile, knoepfe, rahmen,
    css`:host { background: var(--ccp-grund); min-height: 100vh; min-height: 100dvh; }
      .versionsleiste { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
        padding: 8px 16px; background: var(--ccp-akzent-ton); border-bottom: 1px solid var(--ccp-rand); }`];

  constructor() {
    super();
    this.narrow = false;
    this.schmal = false;
    this.dunkel = false;
    this.eigen = null;
    this._offen = 0;
    this._wahl = "auto";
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
    this._neueVersion = false;
    this._eingabe = false;
    this.addEventListener("input", () => {
      this._eingabe = true;
    });
    this._sichtbar = () => {
      if (document.visibilityState === "visible") this._frageStand();
    };
  }

  /** Weicht der Stand von Home Assistant vom eigenen ab: neu laden, mit offenen Eingaben nur anbieten. */
  _pruefeStand(stand) {
    const eigener = standAus(import.meta.url);
    if (!stand || !eigener || stand === eigener) return;
    if (this._eingabe || hatOffenes(this.shadowRoot) || !einmalNeuLaden(stand)) this._neueVersion = true;
  }

  /** Falls ein offenes Panel die neue Konfiguration nicht selbst bekommt. */
  _frageStand() {
    this._pruefeStand(this._hass?.panels?.car_cost_pilot?.config?.stand);
  }

  connectedCallback() {
    super.connectedCallback();
    this._trenneBreite = beobachteBreite(this, (breite) => {
      this._breite = breite;
    });
    document.addEventListener("visibilitychange", this._sichtbar);
  }

  disconnectedCallback() {
    super.disconnectedCallback();
    this._trenneBreite();
    document.removeEventListener("visibilitychange", this._sichtbar);
  }

  willUpdate(geaendert) {
    if (geaendert.has("panel")) this._pruefeStand(this.panel?.config?.stand);
    this.schmal = Boolean(this.narrow) || (this._breite !== null && this._breite < SCHMAL_BREITE);
  }

  /** Home Assistant setzt `hass` bei jeder Zustandsänderung: nur relevante Änderungen zählen. */
  set hass(hass) {
    const wiederVerbunden = this._hass?.connected === false && hass.connected === true;
    this._hass = hass;
    if (wiederVerbunden) this._frageStand();
    const sprache = sprachcode(hass.language);
    const versteckt = hass.dockedSidebar === "always_hidden";
    if (sprache !== this._sprache || versteckt !== this._versteckt) {
      this._sprache = sprache;
      this._versteckt = versteckt;
      this.requestUpdate();
    }
    this._farbe();
    if (hass.user.id !== this._benutzer) {
      this._benutzer = hass.user.id;
      this._fahrzeug = null;
      this._wahl = "auto";
      this._offen = 0;
      this._ladeRechte(false);
    }
  }

  /** `dunkel` gilt für die Datenfarben; eigene Farben nur, wenn die Wahl vom Thema abweicht. */
  _farbe() {
    const thema = this._hass.themes?.darkMode === true;
    this.dunkel = this._wahl === "auto" ? thema : this._wahl === "dunkel";
    this.eigen = this.dunkel === thema ? null : this.dunkel ? "dunkel" : "hell";
    this.setAttribute("data-darstellung", this.dunkel ? "dunkel" : "hell");
  }

  /** Eigene Darstellung laden; ein Fehler gilt als „auto“, bis dahin gilt das Thema. */
  async _ladeDarstellung() {
    const benutzer = this._benutzer;
    let wahl = "auto";
    try {
      const antwort = await this._api.eigeneEinstellungen();
      if (antwort?.darstellung === "hell" || antwort?.darstellung === "dunkel") wahl = antwort.darstellung;
    } catch {
      // bleibt „auto“
    }
    if (benutzer !== this._benutzer) return;
    this._wahl = wahl;
    this._farbe();
  }

  /** Zählt offene Posten über alle Fahrzeuge; nur mit Erfassen und Finanzdetails, Fehler zeigen keinen Punkt. */
  async _ladeOffene() {
    const lauf = this._lauf;
    let offen = 0;
    try {
      if (this._rechte.erfassen && this._rechte.finanzdetails) {
        for (const f of (await this._api.fahrzeuge(true)).eintraege) {
          offen += (await this._api.kostenposten(f.id, "offen")).eintraege.length;
        }
      }
    } catch {
      offen = 0;
    }
    if (lauf === this._lauf) this._offen = offen;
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
      this._ladeOffene();
      if (rechte.erfassen || rechte.finanzdetails) this._ladeDarstellung();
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
      ${this._neueVersion
        ? html`<div class="versionsleiste" role="status">
            <span>${t("neue_version")}</span>
            <button type="button" class="knopf haupt" @click=${neuLaden}>${t("neu_laden")}</button>
          </div>`
        : nothing}
      <div class="inhalt">${this._inhalt(t)}</div>
      ${this.schmal ? this._navigation(eintraege, aktiv, t, "leiste") : nothing}`;
  }

  _navigation(eintraege, aktiv, t, klasse) {
    if (eintraege.length === 0) return nothing;
    return html`<nav class=${klasse} aria-label=${t("navigation")}>
      ${eintraege.map((a) => this._link(a, this._markiert(a, aktiv), t))}
    </nav>`;
  }

  /** „Offene Posten“ gehört zu „Kosten“ und markiert dessen Reiter. */
  _markiert(eintrag, aktiv) {
    return eintrag === aktiv || (eintrag.kennung === "kosten" && aktiv.kennung === "offen");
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
      this._eingabe = false;
      // Hinweis aus der Navigation, einmal an die neue Ansicht.
      this._el.gespeichert = this._gespeichert === true;
      this._gespeichert = false;
    }
    this._el.api = this._api;
    this._el.sprache = this._sprache;
    this._el.heute = heute(this._hass.config.time_zone);
    this._el.schmal = this.schmal;
    this._el.version = this.panel.config.version;
    this._el.stand = this.panel.config.stand;
    this._el.rechte = this._rechte;
    this._el.benutzer = this._benutzer;
    this._el.zeitzone = this._hass.config.time_zone;
    this._el.unterpfad = unterpfad;
    this._el.offen = this._offen;
    this._el.inaktivAnzeigen = this._inaktivZeigen;
    // Erfassen bekommt keine Vorauswahl.
    this._el.fahrzeugwahl = aktiv.kennung === "tanken" ? null : this._fahrzeug;
    return html`<div
      @ccp-unauthorized=${() => this._unberechtigt()}
      @ccp-navigieren=${(e) => {
        this._gespeichert = e.detail.gespeichert === true;
        navigiere(e.detail.adresse, false);
      }}
      @ccp-darstellung=${(e) => {
        this._wahl = e.detail.wert;
        this._farbe();
      }}
      @ccp-offene-geaendert=${() => this._ladeOffene()}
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
