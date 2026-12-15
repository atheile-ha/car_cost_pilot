// Gemeinsame Stile: nur Variablen des Themas von Home Assistant mit Rückfallwert.
import { css } from "./vendor/lit/lit-all.min.js";

export const grundstile = css`
  :host {
    display: block;
    color: var(--primary-text-color, #212121);
    font-family: var(--paper-font-body1_-_font-family, sans-serif);
    box-sizing: border-box;
  }
  h1,
  h2 {
    margin: 0;
    font-weight: 500;
  }
  button,
  a.knopf,
  label.schalter {
    min-height: 44px;
    display: inline-flex;
    align-items: center;
    gap: 8px;
    box-sizing: border-box;
    font: inherit;
    color: inherit;
  }
  button {
    background: var(--primary-color, #03a9f4);
    color: var(--text-primary-color, #fff);
    border: none;
    border-radius: 8px;
    padding: 0 16px;
    cursor: pointer;
  }
  label.schalter input {
    width: 24px;
    height: 24px;
  }
  .fehler {
    color: var(--error-color, #db4437);
    border: 1px solid var(--error-color, #db4437);
    border-radius: 8px;
    padding: 12px 16px;
    margin: 8px 0;
  }
  .fehler p {
    margin: 0 0 8px;
  }
  .leise {
    color: var(--secondary-text-color, #727272);
  }
`;
