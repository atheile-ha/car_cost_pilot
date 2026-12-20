// Einzige Stelle mit Ereignissen von Home Assistant (nicht als Entwickler-API dokumentiert).

/** Öffnet oder schließt die Seitenleiste von Home Assistant. */
export function menueUmschalten(element) {
  element.dispatchEvent(new Event("hass-toggle-menu", { bubbles: true, composed: true }));
}

/** Meldet die Breite des Elements bei jeder Änderung; die Rückgabe meldet den Beobachter ab. */
export function beobachteBreite(element, rueckruf) {
  const beobachter = new ResizeObserver((eintraege) => rueckruf(eintraege[0].contentRect.width));
  beobachter.observe(element);
  return () => beobachter.disconnect();
}

/** Wechselt die Adresse und meldet es Home Assistant. */
export function navigiere(adresse, ersetzen) {
  if (ersetzen) window.history.replaceState(null, "", adresse);
  else window.history.pushState(null, "", adresse);
  window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: ersetzen } }));
}
