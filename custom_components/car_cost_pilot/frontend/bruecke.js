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

/** Größe des sichtbaren Fensters. */
export function fensterMasse() {
  return { breite: window.innerWidth, hoehe: window.innerHeight };
}

/** Ruft bei jeder Größenänderung des Fensters; die Rückgabe meldet ab. */
export function beobachteFenster(rueckruf) {
  window.addEventListener("resize", rueckruf);
  return () => window.removeEventListener("resize", rueckruf);
}

/** Prüfsumme aus der Adresse eines Moduls der Oberfläche; ohne sie undefined. */
export function standAus(adresse) {
  return /-([0-9a-f]{10})\/[^/]+\.js(\?.*)?$/.exec(adresse)?.[1];
}

export function neuLaden() {
  window.location.reload();
}

/** Lädt je Stand höchstens einmal selbst neu; false, wenn nicht neu geladen wurde. */
export function einmalNeuLaden(stand) {
  const merker = "car_cost_pilot_neu_geladen";
  try {
    if (window.sessionStorage.getItem(merker) === stand) return false;
    window.sessionStorage.setItem(merker, stand);
  } catch {
    return false;
  }
  neuLaden();
  return true;
}

/** Wechselt die Adresse und meldet es Home Assistant. */
export function navigiere(adresse, ersetzen) {
  if (ersetzen) window.history.replaceState(null, "", adresse);
  else window.history.pushState(null, "", adresse);
  window.dispatchEvent(new CustomEvent("location-changed", { detail: { replace: ersetzen } }));
}
