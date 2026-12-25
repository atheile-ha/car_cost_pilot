// Felder einer Dauerregel, gemeinsam für Regeldialog und neuen Kostenposten.
import { html, nothing } from "../vendor/lit/lit-all.min.js";
import { eingabefeld, schalterfeld } from "../formular.js";
import { kilometer } from "../eingabe.js";
import "./auswahlfeld.js";
import { mitErklaerung } from "./erklaerung.js";

export const RHYTHMEN = [1, 3, 6, 12];
export const MIT_ZEITRAUM = ["behoerde", "versicherung", "leasing_miete", "dienstwagen"];
export const EINNAHMEN = ["einnahme", "einnahme_energie"];

/** Prüft Rhythmus, Fälligkeitstag und Ende; `fehler` sind fertige Texte. */
export function regelPruefen(w, start, t) {
  const fehler = {};
  const monate = kilometer(w.rhythmus === "andere" ? w.monate.trim() : w.rhythmus);
  if (!(monate > 0)) fehler.monate = t.vw.fehler_zahl;
  const tag = kilometer(w.faelligkeitstag.trim());
  if (!(tag >= 1 && tag <= 31)) fehler.faelligkeitstag = t.vw.fehler_tag;
  if (w.ende && w.ende < start) fehler.ende = t.vw.fehler_ende;
  return { fehler, monate, tag };
}

function wahl({ name, label, paare, w, f, t, sprache, bei }) {
  return html`<ccp-auswahlfeld
    art="auswahl"
    .sprache=${sprache}
    .beschriftung=${label}
    .wert=${w[name]}
    .eintraege=${paare.map(([schluessel, text]) => ({ schluessel, text }))}
    .fehlertext=${f[name]}
    .pflicht=${true}
    aria-invalid=${f[name] ? "true" : "false"}
    @ccp-geaendert=${(e) => bei(name, e.detail.wert)}
  ></ccp-auswahlfeld>`;
}

/**
 * `w` Werte, `f` Fehlertexte, `bei(name, wert)` meldet Änderungen, `info` die offenen Erklärungen,
 * `umschalten(id)` öffnet eine davon, `start` steht zwischen Fälligkeitstag und Ende.
 */
export function regelfelder({ w, f, t, sprache, bei, info, umschalten, mitZeitraum, start = nothing }) {
  const gemeinsam = { w, f, t, sprache, bei };
  const feld = (name, label, o = {}) =>
    eingabefeld({
      id: name,
      label,
      wert: w[name],
      fehler: f[name],
      ...o,
      bei: (v) => bei(name, v),
    });
  return html`<div class="feld">
      ${wahl({
        name: "rhythmus",
        label: t.vw.rhythmus,
        paare: [...RHYTHMEN.map(String), "andere"].map((k) => [k, t.vw.takt[k]]),
        ...gemeinsam,
      })}
    </div>
    ${w.rhythmus === "andere" ? feld("monate", t.vw.monate, { pflicht: true, modus: "numeric" }) : nothing}
    ${feld("faelligkeitstag", t.vw.faelligkeitstag, {
      pflicht: true,
      modus: "numeric",
      hinweis: w.faelligkeitstag.trim() === "1" ? t.vw.tag_werktag : t.vw.tag_kalender,
    })}
    ${start} ${feld("ende", t.vw.ende, { art: "date", optional: t.optional })}
    ${mitErklaerung({
      feld: wahl({ name: "modus", label: t.vw.modus, paare: Object.entries(t.vw.modusart), ...gemeinsam }),
      id: "info-modus",
      label: t.vw.modus_info,
      text: t.vw.modus_info_text,
      offen: info.modus,
      bei: () => umschalten("modus"),
      klasse: "modus",
    })}
    ${mitZeitraum
      ? mitErklaerung({
          feld: schalterfeld({ label: t.vw.zeitraum, an: w.leistungszeitraum, bei: (v) => bei("leistungszeitraum", v) }),
          id: "info-zeitraum",
          label: t.vw.zeitraum_info,
          text: t.vw.zeitraum_info_text,
          offen: info.zeitraum,
          bei: () => umschalten("zeitraum"),
          klasse: "schalterzelle",
        })
      : nothing}`;
}
