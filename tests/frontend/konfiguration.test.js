// Konfiguration der Frontend-Tests (AP0, Umsetzungsplan §3.1 und §3.6):
// Abdeckungsschwelle 100 % für Zeilen und Zweige, eingebettete Fremdbibliotheken ausgenommen.
import { readdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { describe, expect, it } from "vitest";

const wurzel = join(dirname(fileURLToPath(import.meta.url)), "..", "..");

async function ladeKonfiguration() {
  const namen = readdirSync(wurzel).filter((name) => /^vitest\.config\.m?js$/.test(name));
  expect(namen).toHaveLength(1);
  const modul = await import(pathToFileURL(join(wurzel, namen[0])).href);
  return modul.default;
}

describe("vitest-Konfiguration", () => {
  it("verlangt 100 % Zeilen- und Zweigabdeckung", async () => {
    const abdeckung = (await ladeKonfiguration()).test.coverage;
    const schwellen = abdeckung.thresholds;
    const alle = schwellen[100] === true;
    expect(alle || schwellen.lines === 100).toBe(true);
    expect(alle || schwellen.branches === 100).toBe(true);
  });

  it("misst die Abdeckung mit v8", async () => {
    const abdeckung = (await ladeKonfiguration()).test.coverage;
    expect(abdeckung.provider).toBe("v8");
  });

  it("nimmt eingebettete Fremdbibliotheken von der Abdeckung aus", async () => {
    const abdeckung = (await ladeKonfiguration()).test.coverage;
    const ausnahmen = (abdeckung.exclude ?? []).join(" ");
    expect(ausnahmen).toMatch(/vendor/);
  });

  it("verwendet eine simulierte Browserumgebung", async () => {
    const test = (await ladeKonfiguration()).test;
    const umgebungen = [test.environment, ...(test.projects ?? []).map((p) => p.test?.environment)];
    expect(umgebungen).toContain("jsdom");
  });
});
