// AP7b Teil B4 (Pflichtprüfung 6): Baustein ccp-dialog.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { aufraeumen, ruhe, suche, text } from "./hilfen.js";
import { vorbereiten } from "./hilfen-ap7b.js";

beforeEach(vorbereiten);
afterEach(aufraeumen);

const DATEI = "../../custom_components/car_cost_pilot/frontend/bausteine/dialog.js";

/** Löser mit fokussierbarem Auslöser, geöffnetem Dialog, Inhalt und Fußzeile. */
async function oeffneDialog() {
  await import(DATEI);
  const ausloeser = document.createElement("button");
  ausloeser.textContent = "Auslöser";
  document.body.appendChild(ausloeser);
  ausloeser.focus();
  const dialog = document.createElement("ccp-dialog");
  dialog.setAttribute("titel", "Neue Tankung");
  dialog.titel = "Neue Tankung";
  const inhalt = document.createElement("p");
  inhalt.textContent = "Inhalt des Dialogs";
  const fuss = document.createElement("button");
  fuss.setAttribute("slot", "fuss");
  fuss.textContent = "Speichern";
  dialog.append(inhalt, fuss);
  const gehoert = [];
  dialog.addEventListener("ccp-schliessen", () => gehoert.push(1));
  document.body.appendChild(dialog);
  await ruhe(4);
  const nativ = suche(dialog, "dialog")[0];
  return { ausloeser, dialog, nativ, gehoert };
}

describe("ccp-dialog", () => {
  it("öffnet ein natives Dialogfeld modal und zeigt Titel und Inhalt", async () => {
    const { dialog, nativ } = await oeffneDialog();
    expect(nativ).toBeTruthy();
    expect(nativ.hasAttribute("open")).toBe(true);
    expect(text(dialog)).toContain("Neue Tankung");
    expect(dialog.textContent).toContain("Inhalt des Dialogs");
  });

  it("hat einen Einschub für die Fußzeile", async () => {
    const { dialog } = await oeffneDialog();
    expect(suche(dialog, 'slot[name="fuss"]').length).toBe(1);
  });

  it("das Schließen-Symbol löst ccp-schliessen aus und schließt nicht selbst", async () => {
    const { dialog, nativ, gehoert } = await oeffneDialog();
    const zu = suche(dialog, "button").find((b) => (b.getAttribute("aria-label") ?? "").includes("Schließen"));
    expect(zu).toBeTruthy();
    zu.click();
    await ruhe(2);
    expect(gehoert).toHaveLength(1);
    expect(nativ.hasAttribute("open")).toBe(true);
  });

  it("Esc löst ccp-schliessen aus und der Besitzer entscheidet über das Schließen", async () => {
    const { nativ, gehoert } = await oeffneDialog();
    const abbruch = new Event("cancel", { cancelable: true });
    nativ.dispatchEvent(abbruch);
    await ruhe(2);
    expect(gehoert).toHaveLength(1);
    expect(abbruch.defaultPrevented).toBe(true);
    expect(nativ.hasAttribute("open")).toBe(true);
  });

  it("ein Klick auf den Hintergrund schließt nicht", async () => {
    const { nativ, gehoert } = await oeffneDialog();
    nativ.dispatchEvent(new MouseEvent("click", { bubbles: true, composed: true }));
    await ruhe(2);
    expect(gehoert).toHaveLength(0);
    expect(nativ.hasAttribute("open")).toBe(true);
  });

  it("nach dem Schließen geht der Fokus auf das auslösende Element zurück", async () => {
    const { ausloeser, dialog } = await oeffneDialog();
    dialog.remove();
    await ruhe(4);
    expect(document.activeElement).toBe(ausloeser);
  });

  it("zweimaliges Laden des Bausteins löst keinen Fehler aus", async () => {
    await import(DATEI);
    const erste = customElements.get("ccp-dialog");
    vi.resetModules();
    await expect(import(DATEI)).resolves.toBeDefined();
    expect(customElements.get("ccp-dialog")).toBe(erste);
  });

  it("liegt der Auslöser in einer Shadow-Wurzel, geht der Fokus nach dem Schließen genau dorthin zurück", async () => {
    await import(DATEI);
    const host = document.createElement("div");
    const wurzel = host.attachShadow({ mode: "open" });
    const ausloeser = document.createElement("button");
    ausloeser.textContent = "Auslöser";
    wurzel.appendChild(ausloeser);
    document.body.appendChild(host);
    ausloeser.focus();
    const dialog = document.createElement("ccp-dialog");
    dialog.titel = "Tankung";
    document.body.appendChild(dialog);
    await ruhe(4);
    dialog.remove();
    await ruhe(4);
    expect(wurzel.activeElement).toBe(ausloeser);
  });
});
