/** @vitest-environment node */
// AP7c Teil B7, Pflichtprüfung 25: eine neue Sprache braucht nur `sprachen/<code>.js` (und `translations/<code>.json`).
// Das Frontend wird in ein temporäres Verzeichnis kopiert; im Projekt wird nichts geschrieben.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { afterAll, describe, expect, it } from "vitest";

const FRONTEND = fileURLToPath(new URL("../../custom_components/car_cost_pilot/frontend/", import.meta.url));
const wurzel = fs.mkdtempSync(path.join(os.tmpdir(), "ccp-sprache-"));
afterAll(() => fs.rmSync(wurzel, { recursive: true, force: true }));

describe("P25 Testsprache", () => {
  it("P25 eine Sprachdatei zz.js wird ohne Codeänderung erkannt, zz-YY fällt auf zz zurück", async () => {
    const kopie = path.join(wurzel, "frontend");
    fs.cpSync(FRONTEND, kopie, { recursive: true });
    fs.writeFileSync(path.join(wurzel, "package.json"), '{"type":"module"}');
    const en = await import(/* @vite-ignore */ pathToFileURL(path.join(kopie, "sprachen", "en.js")).href);
    const tabelle = en.default ?? Object.values(en).find((v) => v && typeof v === "object");
    const zz = Object.fromEntries(Object.entries(tabelle).map(([k, v]) => [k, `zz ${v}`]));
    fs.writeFileSync(path.join(kopie, "sprachen", "zz.js"), `export default ${JSON.stringify(zz)};\n`);
    const index = await import(/* @vite-ignore */ pathToFileURL(path.join(kopie, "sprachen", "index.js")).href);
    for (const language of ["zz", "zz-YY"]) {
      const wahl = await index.ladeSprache(language);
      expect(wahl.code).toBe("zz");
      expect(Object.values(wahl.tabelle)[0]).toMatch(/^zz /);
    }
    expect((await index.ladeSprache("fr")).code).toBe("en");
  });
});
