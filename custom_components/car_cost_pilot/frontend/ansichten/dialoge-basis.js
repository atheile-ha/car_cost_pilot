// Gemeinsame Grundlage der Listenansichten: Dialoge für Neu, Details, Bearbeiten und Löschen.
import { css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { auswahl, detail, grundstile, knoepfe, rahmen, rueckmeldung, tabellen } from "../stile.js";
import { AnsichtBasis } from "./basis.js";
import "../bausteine/dialog.js";

export class DialogeBasis extends AnsichtBasis {
  static properties = {
    ...AnsichtBasis.properties,
    rechte: { attribute: false },
    benutzer: {},
    zeitzone: {},
    _dialog: { state: true },
    _verwerfen: { state: true },
    _frage: { state: true },
    _formLaeuft: { state: true },
    _meldung: { state: true },
    _namen: { state: true },
  };

  static styles = [
    grundstile,
    knoepfe,
    rahmen,
    auswahl,
    tabellen,
    detail,
    rueckmeldung,
    css`
      .dialogfuss-inhalt {
        display: flex;
        align-items: center;
        gap: 8px;
        flex: 1;
        justify-content: flex-end;
      }
      .dialogfuss-inhalt .links {
        margin-right: auto;
      }
      .eintrag {
        cursor: pointer;
      }
      .eintrag .ohne {
        justify-self: start;
      }
      ccp-tankung-formular,
      ccp-kosten-formular {
        display: block;
      }
    `,
  ];

  constructor() {
    super();
    this._dialog = null;
    this._verwerfen = false;
    this._frage = false;
    this._meldung = null;
    this._beschaeftigt = false;
    this._formLaeuft = false;
    this.addEventListener("laeuft", (e) => (this._formLaeuft = e.detail));
  }

  /* Unterklassen liefern: neuLaden(), loescheBefehl(e), dialogTitel(art, e), detailKoerper(e), formular(art, e). */

  darfAendern(e) {
    const r = this.rechte;
    return !!r.verwalten || (!!r.erfassen && e.erstellt_von === this.benutzer);
  }

  darfLoeschen(e) {
    return this.darfAendern(e);
  }

  /** Text der Löschfrage im Fuß. */
  frageText() {
    return this.t.papierkorb_frage;
  }

  /** Bei veraltetem Eintrag oder fehlendem Recht schließen und neu laden; sonst bleibt der Dialog offen. */
  get schliesstBeiVeraltet() {
    return true;
  }

  /** Beschriftung des Hauptknopfs der Einzelansicht. */
  aendernText() {
    return this.t.bearbeiten;
  }

  oeffne(art, eintrag = null, frage = false) {
    this._dialog = { art, eintrag };
    this._verwerfen = false;
    this._frage = frage;
    this._meldung = null;
    if (art === "details" && this.rechte?.verwalten && !this._namen) this._ladeNamen();
  }

  /** Namen der Benutzer, nur für Admins. Ohne Antwort bleibt die Angabe weg. */
  async _ladeNamen() {
    try {
      const { benutzer } = await this.api.befehl("berechtigungen");
      this._namen = new Map(benutzer.map((b) => [b.id, b.name]));
    } catch {
      this._namen = null;
    }
  }

  _erfasser(e) {
    if (!this.rechte?.verwalten || !this._namen || !e?.erstellt_von) return nothing;
    const name = this._namen.get(e.erstellt_von) ?? this.t.vw.unbekannt;
    return html`<p class="leise">${this.t.vw.erfasst_von.replace("{name}", name)}</p>`;
  }

  schliesse() {
    this._dialog = null;
    this._verwerfen = false;
    this._frage = false;
  }

  _schliessenAnfrage() {
    const form = this.renderRoot.querySelector("ccp-dialog [data-formular]");
    if (form?.geaendert) this._verwerfen = true;
    else this.schliesse();
  }

  _meldeFehler(err) {
    this._meldung = { text: err?.text ?? this.t.fehler_intern, fehler: true };
    if (err?.code === "unauthorized") {
      this.dispatchEvent(new CustomEvent("ccp-unauthorized", { bubbles: true, composed: true }));
    }
  }

  /** Meldet der umgebenden Ansicht, dass sich Daten geändert haben. */
  _datenGeaendert() {
    this.dispatchEvent(new CustomEvent("ccp-daten-geaendert", { bubbles: true, composed: true }));
  }

  /** Enter und Leertaste öffnen die Einzelansicht eines Listeneintrags. */
  _eintragTaste(ev, e) {
    if (ev.target !== ev.currentTarget || (ev.key !== "Enter" && ev.key !== " ")) return;
    ev.preventDefault();
    this.oeffne("details", e);
  }

  _formularGespeichert(ev) {
    ev.stopPropagation();
    this._datenGeaendert();
    this.schliesse();
    this._meldung = { text: ev.detail?.text ?? this.t.gespeichert, fehler: false };
    return this.neuLaden();
  }

  _formularNeuLaden(ev) {
    ev.stopPropagation();
    this._datenGeaendert();
    this.schliesse();
    this._meldung = { text: ev.detail.text, fehler: true };
    return this.neuLaden();
  }

  _formularZu(ev) {
    ev.stopPropagation();
    this.schliesse();
  }

  async _loescheJa(e) {
    if (this._beschaeftigt) return;
    this._beschaeftigt = true;
    try {
      await this.loescheBefehl(e);
      this._datenGeaendert();
      this.schliesse();
      this._meldung = null;
      await this.neuLaden();
    } catch (err) {
      this._meldeFehler(err);
      if (this.schliesstBeiVeraltet && (err?.code === "unauthorized" || err?.code === "not_found")) {
        this.schliesse();
        await this.neuLaden();
      } else if (!this.schliesstBeiVeraltet) this._frage = false;
    } finally {
      this._beschaeftigt = false;
    }
  }

  /** Meldung als Zeile; Fehler als Alarm, Erfolg als Status. Bei offenem Dialog zeigt dieser den Fehler. */
  meldungHtml(imDialog = false) {
    const m = this._meldung;
    if (!m || (m.fehler && !!this._dialog !== imDialog)) return nothing;
    return html`<p class="meldung ${m.fehler ? "fehler" : ""}" role=${m.fehler ? "alert" : "status"}>${m.text}</p>`;
  }

  /** Fußzeile der Formulardialoge: Abbrechen und Speichern; das Formular sendet über speichere(). */
  formularFuss() {
    const t = this.t;
    return html`<div slot="fuss" class="dialogfuss-inhalt">
      <button type="button" class="knopf" @click=${() => this._schliessenAnfrage()}>${t.abbrechen}</button>
      <button
        type="button"
        class="knopf haupt"
        ?disabled=${this._formLaeuft}
        @click=${() => this.renderRoot.querySelector("ccp-dialog [data-formular]").speichere()}
      >
        ${t.speichern}
      </button>
    </div>`;
  }

  _fuss() {
    const t = this.t;
    const { art, eintrag } = this._dialog;
    if (this._verwerfen) {
      return html`<div slot="fuss" class="dialogfuss-inhalt">
        <span class="links">${t.verwerfen_frage}</span>
        <button type="button" class="knopf" @click=${() => (this._verwerfen = false)}>${t.weiter_bearbeiten}</button>
        <button type="button" class="knopf haupt gefahr" @click=${() => this.schliesse()}>${t.verwerfen}</button>
      </div>`;
    }
    if (art !== "details") return this.formularFuss(art, eintrag);
    if (this._frage) {
      return html`<div slot="fuss" class="dialogfuss-inhalt">
        <span class="links">${this.frageText(eintrag)}</span>
        <button type="button" class="knopf" @click=${() => (this._frage = false)}>${t.abbrechen}</button>
        <button
          type="button"
          class="knopf haupt gefahr"
          ?disabled=${this._beschaeftigt}
          @click=${() => this._loescheJa(eintrag)}
        >
          ${t.ja_loeschen}
        </button>
      </div>`;
    }
    const aendern = this.darfAendern(eintrag);
    const loeschen = this.darfLoeschen(eintrag);
    if (!aendern && !loeschen) return nothing;
    return html`<div slot="fuss" class="dialogfuss-inhalt">
      ${loeschen
        ? html`<button type="button" class="knopf links" @click=${() => (this._frage = true)}>${t.loeschen}</button>`
        : nothing}
      <button type="button" class="knopf haupt" @click=${() => this.oeffne("aendern", eintrag)}>
        ${this.aendernText(eintrag)}
      </button>
    </div>`;
  }

  dialogHtml() {
    if (!this._dialog) return nothing;
    const { art, eintrag } = this._dialog;
    return html`<ccp-dialog
      .titel=${this.dialogTitel(art, eintrag)}
      .sprache=${this.sprache}
      ?schmal=${this.schmal}
      ?breit=${art === "kosten" || art === "tankungen"}
      @ccp-schliessen=${(ev) => {
        ev.stopPropagation();
        this.schliesse();
      }}
    >
      ${this.meldungHtml(true)}
      ${art === "details"
        ? html`${this.detailKoerper(eintrag)} ${this._erfasser(eintrag)}`
        : this.formular(art, eintrag)}
      ${this._fuss()}
    </ccp-dialog>`;
  }
}
