// Fahrzeugfoto im Browser verkleinern: zwei JPEG-Fassungen innerhalb der Grenzen des Servers.
const ARTEN = ["image/jpeg", "image/png", "image/webp"];
const MAX_QUELLE = 20 * 1024 * 1024;
const FASSUNGEN = { gross: { seite: 960, bytes: 400 * 1024 }, klein: { seite: 320, bytes: 60 * 1024 } };
const QUALITAETEN = [0.85, 0.75, 0.65, 0.55, 0.5];

function fassung(bild, { seite, bytes }) {
  const faktor = Math.min(1, seite / Math.max(bild.width, bild.height));
  const flaeche = document.createElement("canvas");
  flaeche.width = Math.max(1, Math.round(bild.width * faktor));
  flaeche.height = Math.max(1, Math.round(bild.height * faktor));
  const stift = flaeche.getContext("2d");
  stift.fillStyle = "white";
  stift.fillRect(0, 0, flaeche.width, flaeche.height);
  stift.drawImage(bild, 0, 0, flaeche.width, flaeche.height);
  for (const q of QUALITAETEN) {
    const daten = flaeche.toDataURL("image/jpeg", q).split(",")[1];
    const laenge = (daten.length / 4) * 3 - (daten.match(/=*$/)[0].length || 0);
    if (laenge <= bytes) return daten;
  }
  return null;
}

/** Ergibt `{klein, gross}` als reines Base64 oder wirft den Grund (`art`, `quelle`, `zu_gross`). */
export async function fotoVorbereiten(datei) {
  if (!ARTEN.includes(datei.type)) throw new Error("art");
  if (datei.size > MAX_QUELLE) throw new Error("quelle");
  let bild;
  try {
    bild = await createImageBitmap(datei, { imageOrientation: "from-image" });
  } catch {
    throw new Error("art");
  }
  const gross = fassung(bild, FASSUNGEN.gross);
  const klein = fassung(bild, FASSUNGEN.klein);
  bild.close();
  if (!gross || !klein) throw new Error("zu_gross");
  return { klein, gross };
}
