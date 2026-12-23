// Gemeinsame Stile des Panels, aus dem Entwurf in Abschnitte geteilt.
// Die Variablen --ccp-… stehen nur am Panel (variablen) und vererben sich an die Ansichten.
import { css } from "./vendor/lit/lit-all.min.js";

export const variablen = css`
:host {
  --ccp-akzent: var(--primary-color, #009ac7);
  --ccp-auf-akzent: var(--text-primary-color, #fff);
  --ccp-text: var(--primary-text-color, #141414);
  --ccp-leise: var(--secondary-text-color, #5e5e5e);
  --ccp-rand: var(--divider-color, rgba(0, 0, 0, 0.12));
  --ccp-flaeche: var(--card-background-color, #fff);
  --ccp-grund: var(--primary-background-color, #fafafa);
  --ccp-fehler: var(--error-color, #db4437);
  --ccp-warnung: var(--warning-color, #f2a600);
  --ccp-ton: color-mix(in srgb, var(--ccp-text) 5%, transparent);
  --ccp-akzent-ton: color-mix(in srgb, var(--ccp-akzent) 14%, transparent);
  --ccp-hoehe: 36px;
  --ccp-knauf: #fff;
  /* Gefahr-Schaltfläche: abgedunkelt, damit die helle Schrift lesbar bleibt (mindestens 4,5:1). */
  --ccp-gefahr-flaeche: color-mix(in srgb, var(--ccp-fehler) 80%, #000);
  --ccp-auf-gefahr: #fff;
  /* Rollrand der Bereichsleiste: Abdeckung in der Farbe des Untergrunds, darunter der Schatten. */
  --ccp-rollmaske: var(--ccp-grund);
  --ccp-rollschatten: rgba(128, 128, 128, 0.6);
  --ccp-abdunkeln: rgba(0, 0, 0, 0.5);
  --ccp-schatten: rgba(0, 0, 0, 0.16);
  /* Datenfarben, feste Zuordnung je Kategorie. Wertverlust, Leasing und Dienstwagen teilen sich eine
     Farbe: Sie schließen sich je Fahrzeug aus und bedeuten dasselbe (Kosten für das Auto selbst).
     Reihenfolge im Band wie hier; Nachbarn sind auf Farbfehlsichtigkeit geprüft. */
  --ccp-d-wertverlust: #257de0; --ccp-d-leasing_miete: #257de0; --ccp-d-dienstwagen: #257de0;
  --ccp-d-tanken: #f47230; --ccp-d-laden: #00b894; --ccp-d-versicherung: #6a4ce2;
  --ccp-d-behoerde: #f2a600; --ccp-d-wartung: #ee7fac; --ccp-d-pflege: #008a17; --ccp-d-sonstiges: #8a8a8a;
}
:host([dunkel]) {
  --ccp-d-wertverlust: #338ced; --ccp-d-leasing_miete: #338ced; --ccp-d-dienstwagen: #338ced;
  --ccp-d-tanken: #e76624; --ccp-d-laden: #00a888; --ccp-d-versicherung: #9887ef;
  --ccp-d-behoerde: #d28e05; --ccp-d-wartung: #e24d8b; --ccp-d-pflege: #0aac23; --ccp-d-sonstiges: #8f8f8f;
}
:host([schmal]) { --ccp-hoehe: 44px; }
/* Eigene Farben nur, wenn die Wahl vom Thema abweicht. */
:host([eigen="hell"]) {
  color-scheme: light;
  --ccp-text: #141414; --ccp-leise: #5e5e5e; --ccp-rand: rgba(0, 0, 0, 0.12); --ccp-flaeche: #fff; --ccp-grund: #fafafa;
}
:host([eigen="dunkel"]) {
  color-scheme: dark;
  --ccp-text: #e6e6e6; --ccp-leise: #a8a8a8; --ccp-rand: rgba(255, 255, 255, 0.16); --ccp-flaeche: #1e1e1e; --ccp-grund: #121212;
}
`;

export const grundstile = css`
:host {
  display: block; box-sizing: border-box; color: var(--ccp-text);
  font-size: 14px; line-height: 1.45;
}
*, *::before, *::after { box-sizing: border-box; }
h1, h2, h3, p, dl, dd, ul { margin: 0; padding: 0; }
h1 { font-size: 20px; font-weight: 500; }
h2 { font-size: 18px; font-weight: 600; line-height: 1.3; }
h3 { font-size: 14px; font-weight: 600; }
.leise { color: var(--ccp-leise); }
.klein { font-size: 12px; }
.zahl { font-variant-numeric: tabular-nums; white-space: nowrap; }
:focus-visible { outline: 2px solid var(--ccp-akzent); outline-offset: 2px; }
`;

export const knoepfe = css`
.knopf {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  height: var(--ccp-hoehe); padding: 0 14px; border-radius: 8px; border: 1px solid var(--ccp-rand);
  background: transparent; color: inherit; font: inherit; font-weight: 500; cursor: pointer;
  text-decoration: none; white-space: nowrap;
}
.knopf:hover { background: var(--ccp-ton); }
.knopf.haupt { background: var(--ccp-akzent); border-color: transparent; color: var(--ccp-auf-akzent); }
.knopf.haupt:hover { filter: brightness(1.06); }
.knopf.gefahr { color: var(--ccp-fehler); }
.knopf.haupt.gefahr { background: var(--ccp-gefahr-flaeche); color: var(--ccp-auf-gefahr); }
.knopf.ohne { border-color: transparent; }
.knopf[disabled] { opacity: 0.5; cursor: default; }
.symbolknopf {
  display: inline-grid; place-items: center; width: var(--ccp-hoehe); height: var(--ccp-hoehe);
  padding: 0; border: 0; border-radius: 8px; background: transparent; color: var(--ccp-leise); cursor: pointer;
}
.symbolknopf:hover { background: var(--ccp-ton); color: var(--ccp-text); }
.warnpunkt { width: 8px; height: 8px; border-radius: 50%; background: var(--ccp-warnung); flex: none; }
.nur-leser { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); white-space: nowrap; }
svg.symbol { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.8;
  stroke-linecap: round; stroke-linejoin: round; flex: none; }
`;

export const rahmen = css`
.kopfzeile { display: flex; align-items: center; gap: 8px; height: 56px; padding: 0 24px;
  background: var(--ccp-flaeche); border-bottom: 1px solid var(--ccp-rand); }
.reiter { display: flex; height: 100%; margin-left: 24px; gap: 4px; min-width: 0; }
.reiter a { display: inline-flex; align-items: center; gap: 8px; padding: 0 14px; color: var(--ccp-leise);
  text-decoration: none; font-weight: 500; border-bottom: 2px solid transparent; border-top: 2px solid transparent; white-space: nowrap; }
.reiter a:hover { color: var(--ccp-text); }
.reiter a[aria-current="page"] { color: var(--ccp-text); border-bottom-color: var(--ccp-akzent); }
.reiter a[aria-current="page"] svg { color: var(--ccp-akzent); }
.inhalt { padding: 24px; max-width: 1440px; margin: 0 auto; }
.leiste { display: none; }
:host([schmal]) .kopfzeile { padding: 0 8px; }
:host([schmal]) .reiter { display: none; }
:host([schmal]) .inhalt { padding: 16px 16px 88px; }
:host([schmal]) .leiste { display: grid; grid-auto-flow: column; grid-auto-columns: 1fr; position: fixed; inset: auto 0 0 0;
  z-index: 2; background: var(--ccp-flaeche); border-top: 1px solid var(--ccp-rand);
  padding-bottom: env(safe-area-inset-bottom, 0px); }
.leiste a { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px;
  height: 60px; color: var(--ccp-leise); text-decoration: none; font-size: 12px; }
.leiste a[aria-current="page"] { color: var(--ccp-text); font-weight: 600; }
.leiste a[aria-current="page"] svg { color: var(--ccp-akzent); }
.werkzeuge { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-bottom: 16px; }
.werkzeuge .luft { flex: 1; }
:host([schmal]) .werkzeuge .knopf.haupt { width: 100%; }
`;

export const auswahl = css`
.gruppe { display: inline-flex; padding: 3px; gap: 2px; border-radius: 10px; background: var(--ccp-ton); max-width: 100%; flex-wrap: wrap; }
.gruppe button { height: calc(var(--ccp-hoehe) - 6px); padding: 0 14px; border: 0; border-radius: 8px; background: transparent;
  color: var(--ccp-leise); font: inherit; font-weight: 500; cursor: pointer; white-space: nowrap; }
.gruppe button[aria-pressed="true"] { background: var(--ccp-flaeche); color: var(--ccp-text); box-shadow: 0 0 0 1px var(--ccp-rand); }
/* Im Formular so hoch wie ein Eingabefeld und nur so breit wie nötig. */
.feld .gruppe { align-self: flex-start; }
.feld .gruppe button { height: 38px; }
:host([schmal]) .feld .gruppe button { padding: 0 9px; }
/* Viele Fahrzeuge am Handy: zwei Spalten statt seitlichem Rollen. */
:host([schmal]) .gruppe.fahrzeuge { display: grid; grid-template-columns: 1fr 1fr; width: 100%; }
.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip { display: inline-flex; align-items: center; gap: 4px; height: calc(var(--ccp-hoehe) - 4px); padding: 0 12px; border-radius: 999px;
  border: 1px solid var(--ccp-rand); background: transparent; color: inherit; font: inherit; cursor: pointer; }
.chip[aria-pressed="true"] { background: var(--ccp-akzent-ton); border-color: var(--ccp-akzent); }
.marke { display: inline-block; padding: 1px 8px; border-radius: 999px; background: var(--ccp-ton); font-size: 12px; white-space: nowrap; }
`;

export const karten = css`
.karte { background: var(--ccp-flaeche); border: 1px solid var(--ccp-rand); border-radius: 12px; padding: 20px; min-width: 0; }
.karten { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr)); gap: 16px; }
a.karte { display: block; color: inherit; text-decoration: none; }
a.karte:hover { border-color: color-mix(in srgb, var(--ccp-text) 35%, transparent); }
.titelzeile { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
/* Am Handy bricht die Titelzeile um, statt Inhalte abzuschneiden. */
:host([schmal]) .titelzeile { flex-wrap: wrap; }
.kennzeichen { margin-top: 2px; font-weight: 500; font-variant-numeric: tabular-nums; }
/* Foto: rechts oben auf der Kachel oder blass im Hintergrund der ganzen Kachel */
img.foto, .leerfoto { width: 128px; aspect-ratio: 16 / 10; object-fit: cover; border-radius: 8px; flex: none; }
.fahrzeug .titelzeile { flex-wrap: nowrap; }
:host([schmal]) .fahrzeug img.foto { width: 112px; }
.werkzeuge > img.foto { width: 72px; }
.fahrzeug.hintergrund { position: relative; overflow: hidden; }
.fahrzeug.hintergrund > * { position: relative; }
.fahrzeug.hintergrund > img.foto { position: absolute; inset: 0; width: 100%; height: 100%; border-radius: 0; opacity: 0.16; }
.feld.fotofeld { flex-direction: row; align-items: center; gap: 16px; }
.leerfoto { display: grid; place-items: center; background: var(--ccp-ton); color: var(--ccp-leise); }
.jekm { margin: 16px 0 4px; display: flex; align-items: baseline; gap: 6px; }
.jekm b { font-size: 36px; font-weight: 600; letter-spacing: -0.02em; line-height: 1.1; }
.werte { display: grid; grid-template-columns: 1fr 1fr; gap: 12px 16px; margin-top: 16px; padding-top: 16px; border-top: 1px solid var(--ccp-rand); }
.werte dt { color: var(--ccp-leise); font-size: 12px; }
.werte dd { font-size: 16px; font-weight: 500; }
.werte .breit { grid-column: 1 / -1; }
`;

export const tabellen = css`
.tabelle { background: var(--ccp-flaeche); border: 1px solid var(--ccp-rand); border-radius: 12px; overflow: clip; }
table { width: 100%; border-collapse: collapse; }
th { text-align: left; font-size: 12px; font-weight: 500; color: var(--ccp-leise); padding: 10px 12px;
  background: var(--ccp-flaeche); border-bottom: 1px solid var(--ccp-rand); position: sticky; top: 0; }
td { padding: 8px 12px; border-bottom: 1px solid var(--ccp-rand); vertical-align: middle; }
tr:last-child td { border-bottom: 0; }
tbody tr:hover { background: var(--ccp-ton); }
th.r, td.r { text-align: right; font-variant-numeric: tabular-nums; }
td.r { white-space: nowrap; }
th .einheit { display: block; font-weight: 400; white-space: nowrap; }
.rollt { overflow-x: auto; }
th.fest, td.fest { position: sticky; left: 0; background: var(--ccp-flaeche); }
tr.summe td { font-weight: 600; }
td small { display: block; color: var(--ccp-leise); font-size: 12px; }
td .marke + .marke { margin-left: 4px; }
td.aktionen { width: 1%; white-space: nowrap; padding: 4px 8px; text-align: right; }
td.aktionen .symbolknopf { width: 32px; height: 32px; }
.eintraege { display: grid; background: var(--ccp-flaeche); border: 1px solid var(--ccp-rand); border-radius: 12px; overflow: clip; }
.eintrag { display: grid; grid-template-columns: 1fr auto; gap: 2px 12px; padding: 12px 16px; border: 0; border-bottom: 1px solid var(--ccp-rand);
  background: transparent; color: inherit; font: inherit; text-align: left; cursor: pointer; width: 100%; }
.eintrag:last-child { border-bottom: 0; }
.eintrag b { font-size: 16px; font-weight: 600; }
.eintrag .r { text-align: right; }
.eintrag .ganz { grid-column: 1 / -1; }
.eintrag span, .eintrag b { min-width: 0; overflow-wrap: anywhere; }
div.eintrag { cursor: auto; }
.eintrag small { color: var(--ccp-leise); }
.eintrag .ganz small { display: block; }
`;

export const formular = css`
.formular { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.mit-info { display: flex; align-items: flex-start; gap: 4px; }
.mit-info > :first-child { flex: 1; min-width: 0; }
.mit-info .symbolknopf { margin-top: 20px; }
.schalterzelle .mit-info .symbolknopf { margin-top: 0; }
.formular > .ganz { grid-column: 1 / -1; }
:host([schmal]) .formular { gap: 14px 12px; }
:host([schmal]) .formular .modus { grid-column: 1 / -1; }
.feld { display: flex; flex-direction: column; gap: 4px; min-width: 0; }
.feld > label, .feld > .beschriftung { font-size: 13px; font-weight: 600; }
.feldfuss { display: block; min-height: 16px; font-size: 12px; line-height: 16px; }
.eingabe { display: flex; align-items: center; height: 44px; border: 1px solid color-mix(in srgb, var(--ccp-text) 30%, transparent); border-radius: 8px; background: var(--ccp-flaeche); }
.eingabe:focus-within { border-color: var(--ccp-akzent); box-shadow: 0 0 0 1px var(--ccp-akzent); }
.eingabe input, .eingabe select { flex: 1; min-width: 0; width: 100%; height: 100%; border: 0; outline: 0; background: transparent; color: inherit;
  font: inherit; font-size: 16px; padding: 0 12px; }
.eingabe select option { background: var(--ccp-flaeche); color: var(--ccp-text); }
.eingabe .einheit { color: var(--ccp-leise); padding-right: 12px; white-space: nowrap; }
.eingabe.berechnet { border-style: dashed; }
.feld textarea { font: inherit; font-size: 16px; padding: 10px 12px; min-height: 72px; border-radius: 8px; color: inherit;
  border: 1px solid color-mix(in srgb, var(--ccp-text) 30%, transparent); background: var(--ccp-flaeche); resize: vertical; }
.feld.falsch .eingabe { border-color: var(--ccp-fehler); }
.formular[hidden] { display: none; }
.abschnitt { margin: 20px 0 4px; font-size: 14px; }
.formular > .abschnitt { margin: 8px 0 0; }
.hinweis { font-size: 12px; color: var(--ccp-leise); }
.fehlertext { font-size: 12px; color: var(--ccp-fehler); }
.schalter { display: flex; align-items: center; gap: 12px; min-height: 44px; cursor: pointer; font-weight: 500; }
.schalter input { appearance: none; width: 40px; height: 24px; margin: 0; border-radius: 12px; background: color-mix(in srgb, var(--ccp-text) 30%, transparent); position: relative; cursor: pointer; flex: none; }
.schalter input::after { content: ""; position: absolute; top: 3px; left: 3px; width: 18px; height: 18px; border-radius: 50%; background: var(--ccp-knauf); transition: left 0.15s; }
.schalter input:checked { background: var(--ccp-akzent); }
.schalter input:checked::after { left: 19px; }
/* Alle Aufklappbereiche: Dreieck vorangestellt (display:flex entfernt das Standardzeichen), dreht sich beim Öffnen. */
details > summary { display: flex; align-items: center; gap: 6px; min-height: var(--ccp-hoehe); cursor: pointer; font-weight: 500; list-style: none; border-radius: 8px; }
details > summary::-webkit-details-marker { display: none; }
details > summary:focus-visible { outline: 2px solid var(--ccp-akzent); outline-offset: 2px; }
details > summary svg { transition: transform 0.15s; }
details[open] > summary svg { transform: rotate(90deg); }
`;

export const dialog = css`
dialog { border: 0; padding: 0; width: min(640px, calc(100% - 48px)); max-height: calc(100% - 48px); border-radius: 16px;
  background: var(--ccp-flaeche); color: var(--ccp-text); overflow: hidden; }
dialog[open] { display: flex; flex-direction: column; }
/* Dialoge mit Tabellen: feste Breite, weil eingebettete Ansichten ihre Spaltenbreite nicht nach außen melden. */
:host([breit]) dialog { width: min(1200px, calc(100% - 48px)); }
:host([klein]) dialog { width: min(420px, calc(100% - 32px)); }
dialog::backdrop { background: var(--ccp-abdunkeln); }
.dialogkopf, .dialogfuss { display: flex; align-items: center; gap: 8px; padding: 12px 16px 12px 24px; flex: none; }
.dialogkopf h2 { flex: 1; }
.dialogkoerper { padding: 8px 24px 16px; overflow-y: auto; flex: 1; }
.dialogfuss { border-top: 1px solid var(--ccp-rand); padding: 12px 24px; justify-content: flex-end; }
.dialogfuss .links { margin-right: auto; }
:host([schmal]) dialog { width: 100%; min-width: 0; max-width: none; height: 100%; max-height: none; border-radius: 0; margin: 0; }
:host([schmal]) .dialogkopf { padding: 4px 8px 4px 16px; }
:host([schmal]) .dialogkoerper { padding: 8px 16px 16px; }
:host([schmal]) .dialogfuss { padding: 12px 16px calc(12px + env(safe-area-inset-bottom, 0px)); }
`;

export const detail = css`
.raster { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 16px; }
.raster > .ganz { grid-column: 1 / -1; }
:host([schmal]) .raster { grid-template-columns: minmax(0, 1fr); }
.kennzahlen { display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 16px 24px; }
.kennzahlen .breit { grid-column: span 2; }
.kennzahlen dt { font-size: 12px; color: var(--ccp-leise); }
.kennzahlen dd { font-size: 20px; font-weight: 600; }
.kennzahlen dd small { font-size: 13px; font-weight: 400; color: var(--ccp-leise); }
:host([schmal]) .kennzahlen { grid-template-columns: 1fr 1fr; }
.punkt { width: 10px; height: 10px; border-radius: 3px; flex: none; }
.legende { display: flex; gap: 16px; font-size: 12px; color: var(--ccp-leise); }
.legende span { display: inline-flex; align-items: center; gap: 6px; }
.diagramm { position: relative; margin-top: 12px; }
.diagramm svg { display: block; width: 100%; height: auto; overflow: visible; }
.diagramm text { font-size: 12px; fill: var(--ccp-leise); font-variant-numeric: tabular-nums; }
.diagramm .gitter { stroke: var(--ccp-rand); stroke-width: 1; }
.diagramm .linie { fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; }
.diagramm .ende { stroke: var(--ccp-flaeche); stroke-width: 2; }
.diagramm .zeiger { stroke: var(--ccp-leise); stroke-width: 1; }
.tipp { position: absolute; pointer-events: none; background: var(--ccp-flaeche); border: 1px solid var(--ccp-rand); border-radius: 8px;
  padding: 6px 10px; font-size: 12px; white-space: nowrap; box-shadow: 0 4px 12px var(--ccp-schatten); }
.steckbrief { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 0 32px; }
.steckbrief div { display: flex; justify-content: space-between; gap: 16px; padding: 8px 0; border-bottom: 1px solid var(--ccp-rand); }
.steckbrief dt { color: var(--ccp-leise); }
.steckbrief dd { text-align: right; }
`;

export const einstellungen = css`
.einstellungen { display: grid; grid-template-columns: 220px minmax(0, 1fr); gap: 24px; align-items: start; }
:host([schmal]) .einstellungen { grid-template-columns: minmax(0, 1fr); }
.abschnitte { display: grid; gap: 2px; }
.abschnitte button { text-align: left; height: var(--ccp-hoehe); padding: 0 12px; border: 0; border-radius: 8px; background: transparent; color: var(--ccp-leise); font: inherit; font-weight: 500; cursor: pointer; }
.abschnitte button[aria-pressed="true"] { background: var(--ccp-akzent-ton); color: var(--ccp-text); }
:host([schmal]) .abschnitte { display: flex; overflow-x: auto; }
:host([schmal]) .abschnitte button { white-space: nowrap; flex: none; }
.zeile { display: flex; align-items: center; gap: 4px; min-height: 48px; border-bottom: 1px solid var(--ccp-rand); padding-left: 4px; }
.zeile > span:first-child { flex: 1; min-width: 0; }
.zeile.aus > span:first-child { color: var(--ccp-leise); }
`;

export const rueckmeldung = css`
.meldung { display: flex; gap: 12px; align-items: center; padding: 12px 16px; border-radius: 8px; background: var(--ccp-ton); margin-bottom: 16px; }
.meldung.fehler { border: 1px solid var(--ccp-fehler); background: transparent; }
.leer { text-align: center; padding: 48px 16px; color: var(--ccp-leise); }
.leer .knopf { margin-top: 16px; color: var(--ccp-auf-akzent); }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
`;

export const aktuellerWert = css`
/* Höchstens sechs Zeilen sichtbar (je 44 px), darunter scrollt die Tabelle. */
.wertverlauf { margin-top: 16px; max-height: 264px; overflow-y: auto; }
.wertverlauf table { width: 100%; border-collapse: collapse; }
.wertverlauf td { height: 44px; padding: 0 8px 0 4px; border-bottom: 1px solid var(--ccp-rand); vertical-align: middle; }
.wertverlauf .r { text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; }
.wertverlauf .stift { width: 44px; padding: 0; text-align: center; }
.wertverlauf .symbolknopf { vertical-align: middle; }
`;

/** Stile für Eingabeformulare. */
export const formularstile = formular;
