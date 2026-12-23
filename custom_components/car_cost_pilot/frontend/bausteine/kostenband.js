// „Was ein Kilometer kostet“: Balken, Liste der Anteile und Tabelle, je Kilometer oder als Summe.
import { LitElement, css, html, nothing } from "../vendor/lit/lit-all.min.js";
import { betrag, dezimal } from "../format.js";
import { auswahl, detail, grundstile, knoepfe } from "../stile.js";
import { texte } from "../texte.js";
import { alsTabelle, kategorieName } from "./diagramm.js";
import "./dialog.js";
import { umschaltgruppe } from "./wahl.js";

// Von diesen Zeilen erscheint höchstens die zur Besitzart passende.
const NUR_BEI_BESITZ = { wertverlust: "kauf", leasing_miete: "leasing_miete", dienstwagen: "dienstwagen" };

export class Kostenband extends LitElement {
  static properties = {
    sprache: {},
    schmal: { type: Boolean, reflect: true },
    kosten: { attribute: false },
    gefahren: { attribute: false },
    besitzart: {},
    hinweise: { attribute: false },
    _mit: { state: true },
    _jeKm: { state: true },
    _aktiv: { state: true },
    _tabelle: { state: true },
  };

  static styles = [
    grundstile,
    knoepfe,
    auswahl,
    detail,
    css`
      :host { display: block; }
      .kopf { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px; }
      h2 { margin: 0; font-size: 14px; }
      .steuerung { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
      .wertverlustwahl { margin-top: 8px; }
      .gross { margin: 12px 0 0; font-size: 28px; font-weight: 600; font-variant-numeric: tabular-nums; }
      .gross small { font-size: 14px; font-weight: 400; color: var(--ccp-leise); }
      .band { display: flex; gap: 2px; height: 8px; margin: 12px 0; }
      .band i { display: block; border-radius: 4px; min-width: 4px; cursor: pointer; }
      .band i.aktiv { outline: 2px solid var(--ccp-text); }
      ul { list-style: none; margin: 0; padding: 0; }
      li { display: grid; grid-template-columns: 10px minmax(0, 1fr) 110px 52px; gap: 8px; align-items: center; padding: 4px; border-radius: 6px; }
      li.aktiv { background: color-mix(in srgb, var(--ccp-text) 10%, transparent); }
      li .zahl { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
      li.summe { border-top: 1px solid var(--ccp-rand); border-radius: 0; font-weight: 600; }
      .trenner { margin: 8px 0 0; padding: 8px 4px 0; border-top: 1px solid var(--ccp-rand); font-size: 12px; color: var(--ccp-leise); }
      table { width: 100%; border-collapse: collapse; }
      th, td { padding: 4px 8px 4px 0; text-align: left; }
      .r { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
      th .einheit { display: block; font-weight: 400; color: var(--ccp-leise); }
    `,
  ];

  constructor() {
    super();
    this._mit = true;
    this._jeKm = true;
    this._aktiv = null;
    this._tabelle = false;
  }

  _zeilen(t, mit) {
    const passt = (name) => !(name in NUR_BEI_BESITZ) || NUR_BEI_BESITZ[name] === this.besitzart;
    const alle = Object.entries(this.kosten.kategorien)
      .filter(([name, k]) => passt(name) && (k.angerechnet_cent !== 0 || k.gezahlt_cent !== 0))
      .map(([name, k]) => ({ schluessel: name, name: kategorieName(t, name), cent: k.angerechnet_cent }));
    const verlust = this.kosten.wertverlust.wertverlust_cent;
    if (mit && passt("wertverlust") && verlust !== 0 && verlust !== null) {
      alle.push({ schluessel: "wertverlust", name: t.kat_wertverlust, cent: verlust });
    }
    const ausgaben = alle.filter((z) => !z.schluessel.startsWith("einnahme")).sort((a, b) => b.cent - a.cent);
    return { ausgaben, einnahmen: alle.filter((z) => z.schluessel.startsWith("einnahme")) };
  }

  /** Wert einer Zeile in der gewählten Darstellung; ohne gefahrene Strecke gibt es keinen Wert je Kilometer. */
  _wert(cent) {
    if (!this._jeKm) return betrag(cent, this.sprache);
    return this.gefahren > 0 ? dezimal(cent / this.gefahren, 2, 2, this.sprache) : "–";
  }

  _markiere(schluessel) {
    this._aktiv = schluessel;
  }

  _zeile(z, anteil) {
    const s = z.schluessel;
    return html`<li
      class=${this._aktiv === s ? "aktiv" : ""}
      tabindex="0"
      @pointerenter=${() => this._markiere(s)}
      @pointerleave=${() => this._markiere(null)}
      @focusin=${() => this._markiere(s)}
      @focusout=${() => this._markiere(null)}
      @click=${() => this._markiere(s)}
    >
      <i class="punkt" style="background:var(--ccp-d-${s})"></i><span>${z.name}</span>
      <span class="zahl">${this._wert(z.cent)} ${this._jeKm ? texte(this.sprache).cent_km_kurz : "€"}</span>
      <span class="zahl">${anteil}</span>
    </li>`;
  }

  render() {
    const t = texte(this.sprache);
    const kauf = this.besitzart === "kauf";
    const mit = kauf && this._mit;
    const k = this.kosten;
    const je = mit ? k.je_km.gesamt : k.je_km.gesamt_ohne_wertverlust;
    const summe = mit || !kauf ? k.gesamt_cent : k.gesamt_ohne_wertverlust_cent;
    const einheit = this._jeKm ? t.cent_km_kurz : "€";
    const { ausgaben, einnahmen } = this._zeilen(t, mit);
    const balken = ausgaben.filter((z) => z.cent > 0);
    const basis = balken.reduce((s, z) => s + z.cent, 0);
    const anteil = (cent) => (cent > 0 ? `${dezimal((100 * cent) / basis, 0, 0, this.sprache)} %` : "");
    const gesamt = !this._jeKm ? betrag(summe, this.sprache) : je == null ? "–" : dezimal(je, 1, 1, this.sprache);
    return html`<div class="abschnitt"><div class="kopf">
        <h2>${t.was_km_kostet}</h2>
        <div class="steuerung">
          ${umschaltgruppe({
            eintraege: [{ wert: "km", text: t.je_km }, { wert: "summe", text: t.gesamt }],
            gewaehlt: this._jeKm ? "km" : "summe",
            bei: (w) => (this._jeKm = w === "km"),
            beschriftung: t.was_km_kostet,
          })}
          ${alsTabelle(t.als_tabelle, () => (this._tabelle = true))}
        </div>
      </div>
      ${kauf
        ? html`<div class="wertverlustwahl">${umschaltgruppe({
            eintraege: [{ wert: "mit", text: t.mit_wertverlust }, { wert: "ohne", text: t.ohne_wertverlust }],
            gewaehlt: mit ? "mit" : "ohne",
            bei: (w) => (this._mit = w === "mit"),
            beschriftung: t.kat_wertverlust,
          })}</div>`
        : nothing}
      <p class="gross">${!this._jeKm ? gesamt : je == null ? t.keine_kosten_je_km : html`${gesamt} <small>${t.cent_je_km}</small>`}</p>
      <div class="band" role="img" aria-label=${t.zusammensetzung}>
        ${balken.map(
          (z) => html`<i
            class=${this._aktiv === z.schluessel ? "aktiv" : ""}
            style="flex:${z.cent};background:var(--ccp-d-${z.schluessel})"
            title="${z.name}: ${this._wert(z.cent)} ${einheit}"
            @pointerenter=${() => this._markiere(z.schluessel)}
            @pointerleave=${() => this._markiere(null)}
            @click=${() => this._markiere(z.schluessel)}
          ></i>`,
        )}
      </div>
      <ul>
        ${ausgaben.map((z) => this._zeile(z, anteil(z.cent)))}
      </ul>
      ${einnahmen.length
        ? html`<p class="trenner">${t.einnahmen_nicht_im_balken}</p>
            <ul>
              ${einnahmen.map((z) => this._zeile(z, ""))}
            </ul>`
        : nothing}
      <ul>
        <li class="summe"><span></span><span>${t.gesamt}</span><span class="zahl">${gesamt}</span><span></span></li>
      </ul>
      ${this.hinweise.map((h) => html`<p class="hinweis">${h}</p>`)}
      ${this._tabelle ? this._tabellenDialog(t, [...ausgaben, ...einnahmen], anteil, einheit, gesamt) : nothing}</div>`;
  }

  _tabellenDialog(t, zeilen, anteil, einheit, gesamt) {
    return html`<ccp-dialog
      .titel=${t.tabelle_titel.replace("{name}", t.was_km_kostet)}
      .sprache=${this.sprache}
      ?schmal=${this.schmal}
      breit
      @ccp-schliessen=${() => (this._tabelle = false)}
    >
      <table>
        <thead>
          <tr><th>${t.kategorie}</th><th class="r">${t.betrag}<span class="einheit">${einheit}</span></th><th class="r">${t.anteil}</th></tr>
        </thead>
        <tbody>
          ${zeilen.map(
            (z) => html`<tr>
              <td>${z.name}</td>
              <td class="r">${this._wert(z.cent)}</td>
              <td class="r">${z.schluessel.startsWith("einnahme") ? "" : anteil(z.cent)}</td>
            </tr>`,
          )}
          <tr><th>${t.gesamt}</th><th class="r">${gesamt}</th><th></th></tr>
        </tbody>
      </table>
    </ccp-dialog>`;
  }
}

if (!customElements.get("ccp-kostenband")) customElements.define("ccp-kostenband", Kostenband);
