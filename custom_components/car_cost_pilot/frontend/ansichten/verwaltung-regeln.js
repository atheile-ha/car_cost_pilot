// Verwaltungsbereich Regeln: wiederkehrende Kosten je Fahrzeug.
import { html, nothing } from "../vendor/lit/lit-all.min.js";
import { eingabefeld, festText } from "../formular.js";
import { betragZuCent } from "../eingabe.js";
import { betrag, datum } from "../format.js";
import { VerwaltungBasis } from "./verwaltung-basis.js";
import { EINNAHMEN, MIT_ZEITRAUM, RHYTHMEN, regelPruefen, regelfelder } from "../bausteine/regelfelder.js";

const KATEGORIEN = [
  "behoerde",
  "versicherung",
  "leasing_miete",
  "pflege",
  "wartung",
  "sonstiges",
  "dienstwagen",
  "einnahme",
  "einnahme_energie",
];

export class VerwaltungRegeln extends VerwaltungBasis {
  static properties = { ...VerwaltungBasis.properties, _info: { state: true } };

  async laden() {
    const [regeln, fahrzeuge, listen] = await Promise.all([
      this.api.befehl("regeln", {}),
      this.api.befehl("fahrzeuge", { mit_beendeten: true }),
      this.api.befehl("auswahllisten"),
    ]);
    return { regeln: regeln?.eintraege ?? [], fahrzeuge: fahrzeuge.eintraege, unterarten: listen.unterarten };
  }

  _oeffnen(r) {
    const komma = this.sprache === "en" ? "." : ",";
    const { fahrzeuge } = this._daten;
    this._info = {};
    this.formularOeffnen(r ? "aendern" : "neu", r, {
      fahrzeug_id: r?.fahrzeug_id ?? (fahrzeuge.length === 1 ? fahrzeuge[0].id : ""),
      kategorie: r?.kategorie ?? "",
      unterart: r?.unterart ?? "",
      bezeichnung: r?.bezeichnung ?? "",
      betraege: r?.betraege.map((b) => ({ ab: b.ab, betrag: festText(Math.abs(b.betrag_cent), 2, komma) })) ?? [
        { ab: "", betrag: "" },
      ],
      rhythmus: !r ? "12" : RHYTHMEN.includes(r.intervall_monate) ? String(r.intervall_monate) : "andere",
      monate: r ? String(r.intervall_monate) : "",
      faelligkeitstag: r ? String(r.faelligkeitstag) : "1",
      start: r?.start ?? "",
      ende: r?.ende ?? "",
      modus: r?.modus ?? "automatisch",
      leistungszeitraum: r ? !!r.leistungszeitraum : true,
    });
  }

  speichere() {
    const t = this.t;
    const w = this._w;
    const fehler = {};
    for (const k of ["fahrzeug_id", "kategorie", "bezeichnung", "start", "modus"]) {
      if (!w[k].trim()) fehler[k] = t.fehler_pflicht;
    }
    const betraege = w.betraege.map((b, i) => {
      const cent = betragZuCent(b.betrag.trim());
      if (!b.ab) fehler[`ab${i}`] = t.fehler_pflicht;
      else if (i && b.ab <= w.betraege[i - 1].ab) fehler[`ab${i}`] = t.vw.fehler_reihenfolge;
      if (cent === null) fehler[`betrag${i}`] = t.fehler_betrag;
      return { ab: b.ab, betrag_cent: EINNAHMEN.includes(w.kategorie) && cent ? -cent : cent };
    });
    const { fehler: takt, monate, tag } = regelPruefen(w, w.start, t);
    Object.assign(fehler, takt);
    if (Object.keys(fehler).length) return this.zeigeFehlerfelder(fehler);
    const id = this._dialog.eintrag?.id;
    const werte = {
      fahrzeug_id: w.fahrzeug_id,
      kategorie: w.kategorie,
      unterart: w.unterart.trim() || null,
      bezeichnung: w.bezeichnung.trim(),
      betraege,
      intervall_monate: monate,
      faelligkeitstag: tag,
      start: w.start,
      ende: w.ende || null,
      modus: w.modus,
      leistungszeitraum: MIT_ZEITRAUM.includes(w.kategorie) && w.leistungszeitraum ? 1 : 0,
    };
    if (!id) for (const k of Object.keys(werte)) if (werte[k] === null) delete werte[k];
    return this.senden(async () => {
      await this.api.befehl("regel_speichern", id ? { eintrag_id: id, werte } : { werte });
      await this.fertig();
    });
  }

  _stufe(i, k, v) {
    this._setze("betraege", this._w.betraege.map((b, j) => (j === i ? { ...b, [k]: v } : b)));
    this._f = { ...this._f, [`${k}${i}`]: undefined };
  }

  _betraege() {
    const t = this.t;
    const stufen = this._w.betraege;
    return html`<fieldset class="ganz">
      <legend>${t.vw.betragshistorie}</legend>
      ${stufen.map(
        (b, i) => html`<div class="formular">
          ${eingabefeld({
            id: `ab${i}`,
            label: t.vw.ab_datum,
            art: "date",
            pflicht: true,
            wert: b.ab,
            fehler: this._f[`ab${i}`],
            bei: (v) => this._stufe(i, "ab", v),
          })}
          ${eingabefeld({
            id: `betrag${i}`,
            label: t.betrag,
            modus: "decimal",
            einheit: "€",
            pflicht: true,
            wert: b.betrag,
            fehler: this._f[`betrag${i}`],
            bei: (v) => this._stufe(i, "betrag", v),
          })}
          ${stufen.length > 1
            ? html`<button
                type="button"
                class="knopf"
                @click=${() => this._setze("betraege", stufen.filter((_, j) => j !== i))}
              >
                ${t.vw.stufe_entfernen}
              </button>`
            : nothing}
        </div>`,
      )}
      <button type="button" class="knopf" @click=${() => this._setze("betraege", [...stufen, { ab: "", betrag: "" }])}>
        ${t.vw.stufe_neu}
      </button>
    </fieldset>`;
  }

  formularKoerper() {
    const t = this.t;
    const w = this._w;
    const r = this._dialog.eintrag;
    const unterarten = (this._daten.unterarten[w.kategorie] ?? []).map((u) => [u, u]);
    const vorGebucht = r?.erzeugt_bis && w.start && w.start < r.start && w.start < r.erzeugt_bis;
    return html`<div class="formular">
      ${this.wahlFeld("fahrzeug_id", t.fahrzeug, this._daten.fahrzeuge.map((f) => [f.id, f.name]), { pflicht: true })}
      ${this.wahlFeld("kategorie", t.kategorie, KATEGORIEN.map((k) => [k, t.kat[k]]), { pflicht: true })}
      ${this.wahlFeld("unterart", t.unterart, unterarten, { frei: true })}
      ${this.textFeld("bezeichnung", t.bezeichnung, { pflicht: true })} ${this._betraege()}
      ${regelfelder({
        w,
        f: this._f,
        t,
        sprache: this.sprache,
        bei: (k, v) => this._setze(k, v),
        info: this._info,
        umschalten: (k) => (this._info = { ...this._info, [k]: !this._info[k] }),
        mitZeitraum: MIT_ZEITRAUM.includes(w.kategorie),
        start: this.textFeld("start", t.vw.start, {
          pflicht: true,
          art: "date",
          hinweis: vorGebucht ? t.vw.nicht_nachgebucht : undefined,
        }),
      })}
      ${r?.erzeugt_bis
        ? html`<div class="feld ganz">
            <span>${t.vw.gebucht_bis}: ${datum(r.erzeugt_bis, this.sprache)}</span>
            <button type="button" class="knopf" @click=${() => this._zuruecksetzenFragen(r)}>${t.vw.zuruecksetzen}</button>
          </div>`
        : nothing}
    </div>`;
  }

  _zuruecksetzenFragen(r) {
    this._frage = {
      text: this.t.vw.zuruecksetzen_frage,
      ja: this.t.vw.ja_zuruecksetzen,
      tun: () =>
        this.senden(async () => {
          await this.api.befehl("regel_speichern", { eintrag_id: r.id, werte: { erzeugt_bis: null } });
          await this.fertig();
        }),
    };
  }

  loeschKnopf() {
    const t = this.t;
    const r = this._dialog.eintrag;
    if (!r) return null;
    return {
      text: t.vw.regel_loeschen,
      frage: {
        text: t.papierkorb_frage,
        ja: t.ja_loeschen,
        tun: () =>
          this.senden(async () => {
            await this.api.befehl("regel_loeschen", { eintrag_id: r.id });
            await this.fertig();
          }),
      },
    };
  }

  dialogTitel() {
    return this.t.vw.regel;
  }

  _aktuell(r) {
    const bisHeute = r.betraege.filter((b) => b.ab <= this.heute);
    return (bisHeute.at(-1) ?? r.betraege[0])?.betrag_cent;
  }

  inhalt() {
    const t = this.t;
    const { regeln, fahrzeuge } = this._daten;
    const takt = (n) => (RHYTHMEN.includes(n) ? t.vw.takt[n] : t.vw.alle_monate.replace("{n}", n));
    return html`${this.meldungHtml()}
      <div class="werkzeuge">
        <button type="button" class="knopf haupt" @click=${() => this._oeffnen(null)}>${t.vw.neue_regel}</button>
      </div>
      ${fahrzeuge.map((f) => {
        const eigene = regeln.filter((r) => r.fahrzeug_id === f.id);
        if (!eigene.length) return nothing;
        return html`<h3>${f.name}</h3>
          ${this.schmal ? this._liste(eigene, takt) : this._tabellenform(eigene, takt)}`;
      })}
      ${this.dialogHtml()}`;
  }
  _liste(regeln, takt) {
    const t = this.t;
    return html`<div class="eintraege">
      ${regeln.map(
        (r) => html`<button type="button" class="eintrag" @click=${() => this._oeffnen(r)}>
          <b>${r.bezeichnung}</b>
          <span class="r">${betrag(this._aktuell(r), this.sprache)}</span>
          <span class="ganz">${t.kat[r.kategorie]} · ${takt(r.intervall_monate)} · ${t.vw.modusart[r.modus]}</span>
          <small class="ganz">${t.vw.gebucht_bis}: ${r.erzeugt_bis ? datum(r.erzeugt_bis, this.sprache) : "–"}</small>
        </button>`,
      )}
    </div>`;
  }

  _tabellenform(regeln, takt) {
    const t = this.t;
    return html`<table class="tabelle">
      <thead>
        <tr>
          <th>${t.bezeichnung}</th>
          <th>${t.kategorie}</th>
          <th class="r">${t.betrag}</th>
          <th>${t.vw.rhythmus}</th>
          <th>${t.vw.modus}</th>
          <th>${t.vw.gebucht_bis}</th>
        </tr>
      </thead>
      <tbody>
        ${regeln.map(
          (r) => html`<tr @click=${() => this._oeffnen(r)}>
            <td><button type="button" class="zeilenknopf">${r.bezeichnung}</button></td>
            <td>${t.kat[r.kategorie]}</td>
            <td class="r">${betrag(this._aktuell(r), this.sprache)}</td>
            <td>${takt(r.intervall_monate)}</td>
            <td>${t.vw.modusart[r.modus]}</td>
            <td>${r.erzeugt_bis ? datum(r.erzeugt_bis, this.sprache) : "–"}</td>
          </tr>`,
        )}
      </tbody>
    </table>`;
  }
}

if (!customElements.get("ccp-verwaltung-regeln")) {
  customElements.define("ccp-verwaltung-regeln", VerwaltungRegeln);
}
