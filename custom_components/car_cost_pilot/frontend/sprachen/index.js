// Sprachwahl: genaue Übereinstimmung, dann Basissprache, dann Englisch. Eine neue Sprache braucht nur `<code>.js`.

const CODE = /^[a-z]{2,3}(-[a-z0-9]{2,8})*$/;

async function lade(code) {
  if (!CODE.test(code)) return null;
  try {
    const modul = await import(/* @vite-ignore */ new URL(`./${code}.js`, import.meta.url).href);
    return modul.default;
  } catch {
    return null;
  }
}

/** Liefert `{code, tabelle}` zu `hass.language`. */
export async function ladeSprache(language) {
  const voll = String(language ?? "").toLowerCase();
  const kandidaten = [voll, voll.split("-")[0]].filter((c, i, a) => c && a.indexOf(c) === i);
  for (const code of kandidaten) {
    const tabelle = await lade(code);
    if (tabelle) return { code, tabelle };
  }
  return { code: "en", tabelle: await lade("en") };
}
