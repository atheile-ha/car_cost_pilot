// Eigene SVG-Diagramme: Linien und gestapelte Säulen mit Kästchen, Tastatur und Tabelle.
import { LitElement, css, html, svg } from "../vendor/lit/lit-all.min.js";
import { achsentext, dezimal } from "../format.js";
import { detail, grundstile, knoepfe, tabellen } from "../stile.js";
import { aktiveSprache, uebersetzer } from "../texte.js";
import "./dialog.js";

/** Gemeinsame Schaltfläche „Als Tabelle“ für Diagramme und Kostenband. */
export const alsTabelle = (text, oeffnen) => html`<button type="button" class="knopf" @click=${oeffnen}>${text}</button>`;

const HOEHE = 200;
const LINKS = 52;
const RECHTS = 12;
const OBEN = 10;
const UNTEN = 38;
const SCHRITTE = [1, 2, 2.5, 5, 10];

/** Aufsteigende Marken der Achse in schönen Schritten; gleiche Grenzen werden geweitet. */
export function teilung(min, max) {
  const [von, bis] = min === max ? [min - (min === 0 ? 1 : Math.abs(min) * 0.1), max + (max === 0 ? 1 : Math.abs(max) * 0.1)] : [min, max];
  const roh = (bis - von) / 4;
  const stufe = 10 ** Math.floor(Math.log10(roh));
  const schritt = stufe * SCHRITTE.find((f) => f * stufe >= roh * (1 - 1e-9));
  const erste = Math.floor(von / schritt + 1e-9);
  const letzte = Math.ceil(bis / schritt - 1e-9);
  return Array.from({ length: letzte - erste + 1 }, (_, i) => Number(((erste + i) * schritt).toPrecision(12)));
}

/** Nachkommastellen, die der Abstand der Marken braucht. */
function stellenFuer(marken) {
  const schritt = marken[1] - marken[0];
  return [0, 1, 2, 3, 4, 5, 6].find((d) => Math.abs(schritt - Number(schritt.toFixed(d))) < 1e-9);
}

/**
 * Werteachse: Marken in schönen Schritten. Säulen beginnen bei 0; Linien beziehen 0 nur ein, wenn das
 * Minimum höchstens 40 % des Maximums beträgt, sonst enger Ausschnitt mit 8 % Rand (konstant: ± 5 %).
 */
export function werteachse(min, max, hoehe, art) {
  const mitNull = art === "saeulen" || 5 * min <= 2 * max;
  const rand = max > min ? 0.08 * (max - min) : 0.05 * Math.abs(max);
  const marken = mitNull ? teilung(Math.min(0, min), Math.max(0, max)) : teilung(min - rand, max + rand);
  return { marken, stellen: stellenFuer(marken) };
}

/** Punktmarken: bis 60 Punkte werden gezeichnet, darüber nur die Linie, ein einzelner Punkt steht allein. */
export function punktmodus(anzahl) {
  if (anzahl === 1) return "einzel";
  return anzahl <= 60 ? "punkte" : "linie";
}

const TAG_MS = 86400000;
const KANDIDATEN = [
  ["tag", 1], ["tag", 2], ["tag", 5], ["woche", 1], ["woche", 2],
  ["monat", 1], ["monat", 2], ["monat", 3], ["monat", 6],
  ["jahr", 1], ["jahr", 2], ["jahr", 5], ["jahr", 10],
];

/** Tagesnummern (seit 1970) der Marken eines Kandidaten in [lo, hi]; bricht bei mehr als `grenze` Marken ab. */
function kandidatMarken([art, k], lo, hi, grenze) {
  const liste = [];
  if (art === "tag" || art === "woche") {
    for (let nr = Math.ceil(lo); nr <= hi && liste.length <= grenze; nr += 1) {
      const d = new Date(nr * TAG_MS);
      const passt =
        art === "tag" ? (d.getUTCDate() - 1) % k === 0 : d.getUTCDay() === 1 && (k === 1 || Math.floor((nr - 4) / 7) % 2 === 0);
      if (passt) liste.push(nr);
    }
    return liste;
  }
  const start = new Date(lo * TAG_MS);
  for (let m = start.getUTCFullYear() * 12 + start.getUTCMonth(); liste.length <= grenze; m += 1) {
    const jahr = Math.floor(m / 12);
    const nr = Date.UTC(jahr, m % 12, 1) / TAG_MS;
    if (nr > hi) break;
    const passt = art === "monat" ? (m % 12) % k === 0 : m % 12 === 0 && jahr % k === 0;
    if (nr >= lo && passt) liste.push(nr);
  }
  return liste;
}

/**
 * Zeitachse: Marken auf Kalendergrenzen, `von`/`bis` als `JJJJ-MM-TT`, Bereich = Daten plus 2 % Rand.
 * Gewählt wird der kleinste Kandidat mit höchstens floor(breite / 72) Marken.
 * Rückgabe: [{ datum, oben, unten }], `unten` (größere Einheit) nur an der ersten Marke und beim Wechsel.
 */
export function zeitachse(von, bis, breite, sprache = aktiveSprache()) {
  const vonNr = Date.parse(von) / TAG_MS;
  const bisNr = Date.parse(bis) / TAG_MS;
  const rand = 0.02 * (bisNr - vonNr);
  const lo = vonNr - rand;
  const hi = bisNr + rand;
  const grenze = Math.floor(breite / 72);
  let gewaehlt = KANDIDATEN.at(-1);
  let nummern = kandidatMarken(gewaehlt, lo, hi, grenze);
  for (const kandidat of KANDIDATEN.slice(0, -1)) {
    const liste = kandidatMarken(kandidat, lo, hi, grenze);
    if (liste.length <= grenze) {
      gewaehlt = kandidat;
      nummern = liste;
      break;
    }
  }
  const [art] = gewaehlt;
  const oben = art === "jahr" ? "jahr" : art === "monat" ? "monat" : "tag";
  const schluessel = (nr) => {
    const d = new Date(nr * TAG_MS);
    return art === "monat" ? d.getUTCFullYear() : d.getUTCFullYear() * 12 + d.getUTCMonth();
  };
  let letzte = null;
  return nummern.map((nr) => {
    const aktuell = schluessel(nr);
    const wechsel = art !== "jahr" && aktuell !== letzte;
    letzte = aktuell;
    return {
      datum: new Date(nr * TAG_MS).toISOString().slice(0, 10),
      oben: achsentext(nr, oben, sprache),
      unten: wechsel ? achsentext(nr, art === "monat" ? "jahr" : "monatjahr", sprache) : null,
    };
  });
}

function gemeinsam(k, breite, lo, hi, sprache, art) {
  const { marken, stellen: s } = werteachse(lo, hi, HOEHE, art);
  const unten = marken[0];
  const oben = marken.at(-1);
  const innenH = HOEHE - OBEN - UNTEN;
  const y = (w) => OBEN + (1 - (w - unten) / (oben - unten)) * innenH;
  const gitter = marken.map(
    (m) => svg`<line class="gitter" x1=${LINKS} x2=${breite - RECHTS} y1=${y(m)} y2=${y(m)}></line>
      <text x=${LINKS - 6} y=${y(m) + 4} text-anchor="end">${dezimal(m, s, s, sprache)}</text>`,
  );
  return { y, gitter, innenB: breite - LINKS - RECHTS };
}

/** Alle vorhandenen Werte; `null` heißt: diese Reihe hat an dem Punkt keinen. */
const alleWerte = (k) => k.punkte.flatMap((p) => p.werte).filter((w) => w !== null);

/** Raute als Punktform für Näherungen (`p.marke`). */
const raute = (x, y, farbe) =>
  svg`<path class="punkt-naeherung" d="M${x} ${y - 5}L${x + 5} ${y}L${x} ${y + 5}L${x - 5} ${y}Z"
    style="fill:var(--ccp-flaeche);stroke:var(${farbe});stroke-width:2"></path>`;

const tagNr = (datum) => Date.parse(datum) / TAG_MS;

/** Lage eines Tages in Pixeln: linear in der Zeit, Daten plus 2 % Rand; ein einzelner Punkt steht in der Mitte. */
function tagX(k, nr, breite) {
  const innen = breite - LINKS - RECHTS;
  const n = k.punkte.length;
  const von = tagNr(k.punkte[0].datum);
  const spanne = tagNr(k.punkte[n - 1].datum) - von;
  if (spanne === 0) return LINKS + innen / 2;
  return LINKS + (innen * (0.02 + (nr - von) / spanne)) / 1.04;
}

const linienX = (k, i, breite) => tagX(k, tagNr(k.punkte[i].datum), breite);

const ARTEN = {
  linien: {
    x: linienX,
    zeichne(k, breite, cursor, sprache) {
      const n = k.punkte.length;
      // Jede Reihe hat mindestens einen Wert.
      const { y, gitter } = gemeinsam(k, breite, Math.min(...alleWerte(k)), Math.max(...alleWerte(k)), sprache, "linien");
      const x = (i) => linienX(k, i, breite);
      const modus = punktmodus(n);
      const reihen = k.reihen.map((r, j) => {
        const da = k.punkte.map((p, i) => ({ p, i, w: p.werte[j] })).filter((e) => e.w !== null);
        const pfad = da.map((e, nr) => `${nr === 0 ? "M" : "L"}${x(e.i)} ${y(e.w)}`).join(" ");
        const punkte = da.map((e) =>
          e.p.marke
            ? raute(x(e.i), y(e.w), r.farbe)
            : modus === "punkte"
              ? svg`<circle class="punkt-marke" cx=${x(e.i)} cy=${y(e.w)} r="2.5" style="fill:var(${r.farbe})"></circle>`
              : "",
        );
        const ende = da.at(-1);
        return svg`<path class="linie" d=${pfad} style="stroke:var(${r.farbe})"></path>${punkte}
          ${ende.p.marke ? "" : svg`<circle class="ende" cx=${x(ende.i)} cy=${y(ende.w)} r="4" style="fill:var(${r.farbe})"></circle>`}`;
      });
      const marken = zeitachse(k.punkte[0].datum, k.punkte[n - 1].datum, breite, sprache).map((m) => {
        const mx = tagX(k, tagNr(m.datum), breite);
        return svg`<text x=${mx} y=${HOEHE - 20} text-anchor="middle">${m.oben}</text>
          ${m.unten ? svg`<text class="achse-unten" x=${mx} y=${HOEHE - 6} text-anchor="middle">${m.unten}</text>` : ""}`;
      });
      return svg`${gitter}${reihen}${marken}
        ${cursor >= 0 ? svg`<line class="zeiger" x1=${x(cursor)} x2=${x(cursor)} y1=${OBEN} y2=${HOEHE - UNTEN}></line>` : ""}`;
    },
  },
  saeulen: {
    x: (k, i, breite) => LINKS + ((breite - LINKS - RECHTS) * (i + 0.5)) / k.punkte.length,
    zeichne(k, breite, cursor, sprache) {
      const n = k.punkte.length;
      const summen = k.punkte.map((p) => p.werte.reduce((s, w) => s + Math.max(0, w), 0));
      const { y, gitter, innenB } = gemeinsam(k, breite, 0, Math.max(...summen), sprache, "saeulen");
      const dicke = (innenB / n) * 0.6;
      const saeulen = k.punkte.map((p, i) => {
        let unten = 0;
        const teile = p.werte.map((w, j) => {
          const von = unten;
          unten += Math.max(0, w);
          return svg`<rect x=${this.x(k, i, breite) - dicke / 2} y=${y(unten)} width=${dicke} height=${y(von) - y(unten)}
            style="fill:var(${k.reihen[j].farbe})"></rect>`;
        });
        return svg`${teile}<text x=${this.x(k, i, breite)} y=${HOEHE - 6} text-anchor="middle">${p.text}</text>`;
      });
      return svg`${gitter}${saeulen}
        ${cursor >= 0 ? svg`<line class="zeiger" x1=${this.x(k, cursor, breite)} x2=${this.x(k, cursor, breite)} y1=${OBEN} y2=${HOEHE - UNTEN}></line>` : ""}`;
    },
  },
};

/** Name einer Kostenkategorie; der Kraftstoff hat einen eigenen Text. */
export const kategorieName = (t, name) => (name === "tanken" ? t.kat_tanken : t.kat[name]);

/**
 * Diagramm mit Kästchen (Maus, Tippen, Pfeiltasten, Escape) und Tabelle.
 * `konfig`: { art: "linien"|"saeulen", titel, kopf, einheit, stellen, punkte: [{ text, werte }], reihen: [{ name, farbe }] }
 */
export class Diagramm extends LitElement {
  static properties = {
    konfig: { attribute: false },
    sprache: {},
    schmal: { type: Boolean, reflect: true },
    _cursor: { state: true },
    _tabelle: { state: true },
  };

  static styles = [
    grundstile,
    knoepfe,
    detail,
    tabellen,
    css`
      :host {
        display: block;
      }
      .kopf {
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 4px 12px;
        margin: 0 0 4px;
      }
      .kopf h2 {
        margin: 0;
        font-size: 14px;
      }
      .steuerung {
        display: flex;
        align-items: center;
        gap: 8px;
      }
      :host([schmal]) .kopf {
        flex-direction: column;
        align-items: stretch;
      }
      :host([schmal]) ccp-dialog th,
      :host([schmal]) ccp-dialog td {
        padding-left: 6px;
        padding-right: 6px;
      }
      :host([schmal]) .steuerung {
        justify-content: flex-end;
        flex-wrap: wrap;
      }
      .diagramm svg:focus-visible {
        outline: 2px solid var(--ccp-akzent);
        outline-offset: 2px;
      }
      .legende {
        margin-top: 8px;
        flex-wrap: wrap;
      }
    `,
  ];

  constructor() {
    super();
    this._cursor = -1;
    this._tabelle = false;
  }

  willUpdate(geaendert) {
    if (geaendert.has("konfig")) this._cursor = -1;
  }

  get _breite() {
    return this.schmal ? 340 : 640;
  }

  _maus(ev) {
    const k = this.konfig;
    const r = ev.currentTarget.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * this._breite;
    const abstand = k.punkte.map((_, i) => Math.abs(ARTEN[k.art].x(k, i, this._breite) - px));
    this._cursor = Math.max(0, abstand.indexOf(Math.min(...abstand)));
  }

  _taste(ev) {
    const n = this.konfig.punkte.length;
    const neu = {
      ArrowRight: () => Math.min(n - 1, this._cursor + 1),
      ArrowLeft: () => Math.max(0, this._cursor - 1),
      Escape: () => -1,
    }[ev.key];
    if (neu) {
      ev.preventDefault();
      this._cursor = neu();
    }
  }

  _wert(w) {
    const s = this.konfig.stellen;
    return `${dezimal(w, s, s, this.sprache)} ${this.konfig.einheit}`;
  }

  _beschriftung() {
    const k = this.konfig;
    const letzte = k.punkte.at(-1);
    const werte = this._reihenwerte(letzte).map(([name, w]) => `${name} ${w}`).join(", ");
    return `${k.titel}: ${werte} (${letzte.text}${letzte.marke ? `, ${letzte.quelle}` : ""})`;
  }

  /** Vorhandene Werte eines Punktes als [Reihenname, Anzeige]; Näherungen tragen „≈“. */
  _reihenwerte(p) {
    return this.konfig.reihen
      .map((r, j) => [r.name, p.werte[j]])
      .filter(([, w]) => w !== null)
      .map(([name, w]) => [name, `${p.marke ? "≈ " : ""}${this._wert(w)}`]);
  }

  _kaestchen() {
    const k = this.konfig;
    const p = k.punkte[this._cursor];
    const prozent = (ARTEN[k.art].x(k, this._cursor, this._breite) / this._breite) * 100;
    return html`<div class="tipp" role="tooltip" style="left:clamp(0px, calc(${prozent}% - 70px), calc(100% - 160px)); top:0">
      <b>${p.text}</b>
      ${this._reihenwerte(p).map(([name, w]) => html`<div>${name}: ${w}</div>`)}
      ${p.marke ? html`<div>${p.quelle}</div>` : ""}
    </div>`;
  }

  _tabellenDialog() {
    const k = this.konfig;
    const t = uebersetzer(this.sprache);
    return html`<ccp-dialog
      .titel=${t("tabelle_titel").replace("{name}", k.titel)}
      .sprache=${this.sprache}
      ?schmal=${this.schmal}
      breit
      @ccp-schliessen=${() => (this._tabelle = false)}
    >
      ${k.art === "saeulen" ? this._jahresTabelle(k, t) : this._punktTabelle(k)}
    </ccp-dialog>`;
  }

  _zahl(w) {
    return dezimal(w, this.konfig.stellen, this.konfig.stellen, this.sprache);
  }

  _punktTabelle(k) {
    return html`<table>
      <thead>
        <tr>
          <th>${k.kopf}</th>
          ${k.reihen.map((r) => html`<th class="r">${r.name}<span class="einheit">${k.einheit}</span></th>`)}
          ${k.quelle ? html`<th>${k.quelle}</th>` : ""}
        </tr>
      </thead>
      <tbody>
        ${k.punkte.map(
          (p) => html`<tr>
            <td>${p.text}</td>
            ${p.werte.map((w) => html`<td class="r">${w === null ? "–" : `${p.marke ? "≈ " : ""}${this._zahl(w)}`}</td>`)}
            ${k.quelle ? html`<td>${p.quelle}</td>` : ""}
          </tr>`,
        )}
      </tbody>
    </table>`;
  }

  /** Säulen sind Jahre: Reihen in den Zeilen, Jahre in den Spalten, unten die Summe. */
  _jahresTabelle(k, t) {
    const umbrechbar = (name) => name.split("/").map((teil, i, alle) => (i < alle.length - 1 ? html`${teil}/<wbr />` : teil));
    const summe = (p) => p.werte.reduce((s, w) => s + w, 0);
    return html`<div class="rollt" data-rollt>
      <table>
        <thead>
          <tr>
            <th class="fest">${t("kategorie")}</th>
            ${k.punkte.map((p) => html`<th class="r">${p.text}<span class="einheit">${k.einheit}</span></th>`)}
          </tr>
        </thead>
        <tbody>
          ${k.reihen.map(
            (r, i) => html`<tr>
              <td class="fest">${umbrechbar(r.name)}</td>
              ${k.punkte.map((p) => html`<td class="r">${this._zahl(p.werte[i])}</td>`)}
            </tr>`,
          )}
          <tr class="summe">
            <td class="fest">${t("gesamt")}</td>
            ${k.punkte.map((p) => html`<td class="r">${this._zahl(summe(p))}</td>`)}
          </tr>
        </tbody>
      </table>
    </div>`;
  }

  render() {
    const k = this.konfig;
    const b = this._breite;
    return html`<div class="kopf">
        <h2>${k.titel}</h2>
        <div class="steuerung">
          <slot name="bedienung"></slot>
          ${k.ohneTabelle
            ? ""
            : html`${alsTabelle(uebersetzer(this.sprache)("als_tabelle"), () => (this._tabelle = true))}`}
        </div>
      </div>
      <div class="diagramm">
        <svg
          role="img"
          tabindex="0"
          viewBox="0 0 ${b} ${HOEHE}"
          aria-label=${this._beschriftung()}
          @mousemove=${this._maus}
          @click=${this._maus}
          @mouseleave=${() => (this._cursor = -1)}
          @keydown=${this._taste}
        >
          ${ARTEN[k.art].zeichne(k, b, this._cursor, this.sprache)}
        </svg>
        ${this._cursor >= 0 ? this._kaestchen() : ""}
      </div>
      ${k.punkte.length === 1 ? html`<p class="leise">${uebersetzer(this.sprache)("ein_messpunkt")}</p>` : ""}
      ${k.punkte.some((p) => p.marke) ? html`<p class="leise">◇ ≈ ${uebersetzer(this.sprache)("aus_fuellstand")}</p>` : ""}
      ${k.reihen.length > 1
        ? html`<div class="legende">
            ${k.reihen.map((r) => html`<span><i class="punkt" style="background:var(${r.farbe})"></i>${r.name}</span>`)}
          </div>`
        : ""}
      ${this._tabelle ? this._tabellenDialog() : ""}`;
  }
}

if (!customElements.get("ccp-diagramm")) customElements.define("ccp-diagramm", Diagramm);
