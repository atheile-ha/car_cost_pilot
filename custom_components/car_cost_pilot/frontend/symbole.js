// Symbole der Oberfläche (20 px, ohne Bedeutung für Screenreader).
import { svg } from "./vendor/lit/lit-all.min.js";

const rahmen = (inhalt) =>
  svg`<svg class="symbol" viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${inhalt}</svg>`;

const PFADE = {
  auto: svg`<path d="M4 16v-4l2-5.5h12L20 12v4M4 12h16M4 16h16v2.5h-2.5V16M6.5 16v2.5H4V16"/><path d="M7.5 14h.01M16.5 14h.01"/>`,
  tanken: svg`<path d="M5 20V5a1 1 0 0 1 1-1h7a1 1 0 0 1 1 1v15M3.5 20h12M7.5 7.5h4v3h-4zM14 12h2a1.5 1.5 0 0 1 1.5 1.5V16a1.5 1.5 0 0 0 3 0V9l-3-3"/>`,
  liste: svg`<path d="M9 6h11M9 12h11M9 18h11M4.5 6h.01M4.5 12h.01M4.5 18h.01"/>`,
  energie: svg`<path d="M9 6h11M9 12h5M9 18h3.5M4.5 6h.01M4.5 12h.01M4.5 18h.01"/><path d="M20 9l-6 7.5h3.5L16 23l6-7.5h-3.5z" fill="currentColor" stroke="none"/>`,
  foto: svg`<path d="M4 8h3l1.5-2.5h7L17 8h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3.5"/>`,
  euro: svg`<path d="M18 6.5A7 7 0 1 0 18 17.5M3.5 10.5h10M3.5 13.5h9"/>`,
  mehr: svg`<path d="M5 12h.01M12 12h.01M19 12h.01" stroke-width="3"/>`,
  zahnrad: svg`<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="6.5"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>`,
  stift: svg`<path d="M4 20l1-4L16.5 4.5a1.8 1.8 0 0 1 2.5 0l.5.5a1.8 1.8 0 0 1 0 2.5L8 19z"/>`,
  korb: svg`<path d="M4.5 7h15M9.5 7V4.5h5V7M6.5 7l1 13h9l1-13M10 11v5M14 11v5"/>`,
  plus: svg`<path d="M12 5v14M5 12h14"/>`,
  zu: svg`<path d="M6 6l12 12M18 6L6 18"/>`,
  winkel: svg`<path d="M9 6l6 6-6 6"/>`,
  zurueck: svg`<path d="M15 5l-7 7 7 7"/>`,
  menue: svg`<path d="M4 7h16M4 12h16M4 17h16"/>`,
  hoch: svg`<path d="M6 14l6-6 6 6"/>`,
  runter: svg`<path d="M6 10l6 6 6-6"/>`,
  auge: svg`<path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.5"/>`,
};

/** Symbol nach Name, als Lit-Vorlage. */
export const symbol = (name) => rahmen(PFADE[name]);
