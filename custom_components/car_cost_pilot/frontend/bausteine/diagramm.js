// Eigene SVG-Diagramme: Linien und gestapelte Säulen mit Kästchen, Tastatur und Tabelle; dazu das Band der Kostenanteile.
import { LitElement, css, html, svg } from "../vendor/lit/lit-all.min.js";
import { achsentext, dezimal } from "../format.js";
import { detail, grundstile, tabellen } from "../stile.js";
import { aktiveSprache, uebersetzer } from "../texte.js";

const HOEHE = 200;
const LINKS = 52;
const RECHTS = 12;
const OBEN = 10;
const UNTEN = 26;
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

const alleWerte = (k) => k.punkte.flatMap((p) => p.werte);

const ARTEN = {
  linien: {
    x: (i, n, breite) => LINKS + ((breite - LINKS - RECHTS) * i) / (n - 1),
    zeichne(k, breite, cursor, sprache) {
      const n = k.punkte.length;
      const { y, gitter } = gemeinsam(k, breite, Math.min(...alleWerte(k)), Math.max(...alleWerte(k)), sprache, "linien");
      const x = (i) => this.x(i, n, breite);
      const reihen = k.reihen.map((r, j) => {
        const pfad = k.punkte.map((p, i) => `${i === 0 ? "M" : "L"}${x(i)} ${y(p.werte[j])}`).join(" ");
        const ende = k.punkte.at(-1);
        return svg`<path class="linie" d=${pfad} style="stroke:var(${r.farbe})"></path>
          <circle class="ende" cx=${x(n - 1)} cy=${y(ende.werte[j])} r="4" style="fill:var(${r.farbe})"></circle>`;
      });
      return svg`${gitter}${reihen}
        <text x=${LINKS} y=${HOEHE - 6} text-anchor="start">${k.punkte[0].text}</text>
        <text x=${breite - RECHTS} y=${HOEHE - 6} text-anchor="end">${k.punkte[n - 1].text}</text>
        ${cursor >= 0 ? svg`<line class="zeiger" x1=${x(cursor)} x2=${x(cursor)} y1=${OBEN} y2=${HOEHE - UNTEN}></line>` : ""}`;
    },
  },
  saeulen: {
    x: (i, n, breite) => LINKS + ((breite - LINKS - RECHTS) * (i + 0.5)) / n,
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
          return svg`<rect x=${this.x(i, n, breite) - dicke / 2} y=${y(unten)} width=${dicke} height=${y(von) - y(unten)}
            style="fill:var(${k.reihen[j].farbe})"></rect>`;
        });
        return svg`${teile}<text x=${this.x(i, n, breite)} y=${HOEHE - 6} text-anchor="middle">${p.text}</text>`;
      });
      return svg`${gitter}${saeulen}
        ${cursor >= 0 ? svg`<line class="zeiger" x1=${this.x(cursor, n, breite)} x2=${this.x(cursor, n, breite)} y1=${OBEN} y2=${HOEHE - UNTEN}></line>` : ""}`;
    },
  },
};

/** Name einer Kostenkategorie; der Kraftstoff hat einen eigenen Text. */
export const kategorieName = (t, name) => (name === "tanken" ? t.kat_tanken : t.kat[name]);

/** Anteile am Band: Kategorien ohne Einnahmen, dazu der Wertverlust; nur positive Beträge. */
export function bandAnteile(kosten, t) {
  const teile = Object.entries(kosten.kategorien)
    .filter(([name]) => !name.startsWith("einnahme"))
    .map(([name, k]) => ({ name: kategorieName(t, name), cent: k.angerechnet_cent, farbe: `--ccp-d-${name}` }));
  teile.push({ name: t.kat_wertverlust, cent: kosten.wertverlust.wertverlust_cent, farbe: "--ccp-d-wertverlust" });
  return teile.filter((a) => a.cent > 0);
}

/** Band der Kostenanteile; `anteile`: [{ name, cent, farbe }], nur positive Anteile, Einnahmen gehören nicht hinein. */
export function band(anteile, beschriftung) {
  return html`<div class="band" role="img" aria-label=${beschriftung}>
    ${anteile.map((a) => html`<i style="flex:${a.cent};background:var(${a.farbe})" title=${a.name}></i>`)}
  </div>`;
}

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
  };

  static styles = [
    grundstile,
    detail,
    tabellen,
    css`
      :host {
        display: block;
      }
      .diagramm svg:focus-visible {
        outline: 2px solid var(--ccp-akzent);
        outline-offset: 2px;
      }
      details {
        margin-top: 8px;
      }
      summary {
        cursor: pointer;
        min-height: 36px;
        display: flex;
        align-items: center;
        font-weight: 500;
      }
      :host([schmal]) summary {
        min-height: 44px;
      }
      .tabelle {
        overflow-x: auto;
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
    const abstand = k.punkte.map((_, i) => Math.abs(ARTEN[k.art].x(i, k.punkte.length, this._breite) - px));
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
    const werte = k.reihen.map((r, j) => `${r.name} ${this._wert(letzte.werte[j])}`).join(", ");
    return `${k.titel}: ${werte} (${letzte.text})`;
  }

  _kaestchen() {
    const k = this.konfig;
    const p = k.punkte[this._cursor];
    const prozent = (ARTEN[k.art].x(this._cursor, k.punkte.length, this._breite) / this._breite) * 100;
    return html`<div class="tipp" role="tooltip" style="left:clamp(0px, calc(${prozent}% - 70px), calc(100% - 160px)); top:0">
      <b>${p.text}</b>
      ${k.reihen.map((r, j) => html`<div>${r.name}: ${this._wert(p.werte[j])}</div>`)}
    </div>`;
  }

  render() {
    const k = this.konfig;
    const b = this._breite;
    return html`<div class="diagramm">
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
      ${k.reihen.length > 1
        ? html`<div class="legende">
            ${k.reihen.map((r) => html`<span><i class="punkt" style="background:var(${r.farbe})"></i>${r.name}</span>`)}
          </div>`
        : ""}
      <details>
        <summary>${uebersetzer(this.sprache)("als_tabelle")}</summary>
        <div class="tabelle">
          <table>
            <thead>
              <tr>
                <th>${k.kopf}</th>
                ${k.reihen.map((r) => html`<th class="r">${r.name} (${k.einheit})</th>`)}
              </tr>
            </thead>
            <tbody>
              ${k.punkte.map(
                (p) => html`<tr>
                  <td>${p.text}</td>
                  ${p.werte.map((w) => html`<td class="r">${dezimal(w, k.stellen, k.stellen, this.sprache)}</td>`)}
                </tr>`,
              )}
            </tbody>
          </table>
        </div>
      </details>`;
  }
}

if (!customElements.get("ccp-diagramm")) customElements.define("ccp-diagramm", Diagramm);
