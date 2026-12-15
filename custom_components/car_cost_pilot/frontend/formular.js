// Gemeinsame Bausteine für Eingabefelder: Beschriftung umschließt das Steuerelement,
// der Fehlertext steht außerhalb der Beschriftung und wird über aria-describedby verbunden.
import { html, nothing } from "./vendor/lit/lit-all.min.js";

/** Ganze Zahl (Cent, Milliliter) als Text mit `stellen` Nachkommastellen. */
export function festText(n, stellen, trenner, kuerzen = false) {
  if (!Number.isInteger(n)) return "";
  const teiler = 10 ** stellen;
  const ganz = Math.trunc(n / teiler);
  let bruch = String(n % teiler).padStart(stellen, "0");
  if (kuerzen) bruch = bruch.replace(/0+$/, "");
  return bruch ? `${ganz}${trenner}${bruch}` : String(ganz);
}

function attribute(f) {
  return {
    pflicht: f.pflicht ? "true" : nothing,
    ungueltig: f.fehler ? "true" : nothing,
    beschrieben: f.fehler ? `${f.id}-fehler` : nothing,
  };
}

function rahmen(f, steuer) {
  return html`<div class="feld">
    <label>${f.label}${f.pflicht ? " *" : nothing}${steuer}</label>
    ${f.fehler ? html`<span class="fehlertext" id=${`${f.id}-fehler`}>${f.fehler}</span>` : nothing}
    ${f.hinweis ? html`<span class="hinweis">${f.hinweis}</span>` : nothing}
  </div>`;
}

/** Einzeiliges Eingabefeld oder, mit `zeilen`, ein mehrzeiliges. */
export function eingabefeld(f) {
  const a = attribute(f);
  if (f.zeilen) {
    return rahmen(
      f,
      html`<textarea
        id=${f.id}
        rows=${f.zeilen}
        .value=${f.wert}
        ?required=${f.pflicht}
        aria-required=${a.pflicht}
        aria-invalid=${a.ungueltig}
        aria-describedby=${a.beschrieben}
        @input=${(e) => f.bei(e.target.value)}
      ></textarea>`,
    );
  }
  return rahmen(
    f,
    html`<input
      id=${f.id}
      type=${f.art ?? "text"}
      inputmode=${f.modus ?? nothing}
      autocomplete="off"
      .value=${f.wert}
      ?required=${f.pflicht}
      ?readonly=${f.nurLesen}
      aria-required=${a.pflicht}
      aria-invalid=${a.ungueltig}
      aria-describedby=${a.beschrieben}
      @input=${(e) => f.bei(e.target.value)}
    />`,
  );
}

/** Auswahlfeld mit Schlüssel und Text je Option (`optionen`: `{wert, text}`); `leer` setzt eine leere erste Option. */
export function schluesselfeld(f) {
  const a = attribute(f);
  return rahmen(
    f,
    html`<select
      id=${f.id}
      ?required=${f.pflicht}
      aria-required=${a.pflicht}
      aria-invalid=${a.ungueltig}
      aria-describedby=${a.beschrieben}
      @change=${(e) => f.bei(e.target.value)}
    >
      ${f.leer === false ? nothing : html`<option value="" .selected=${f.wert === ""}></option>`}
      ${f.optionen.map((o) => html`<option value=${o.wert} .selected=${o.wert === f.wert}>${o.text}</option>`)}
    </select>`,
  );
}

/** Auswahlfeld mit einem Wert; `leer` ergibt eine leere erste Option. */
export function auswahlfeld(f) {
  const a = attribute(f);
  return rahmen(
    f,
    html`<select
      id=${f.id}
      ?required=${f.pflicht}
      aria-required=${a.pflicht}
      aria-invalid=${a.ungueltig}
      aria-describedby=${a.beschrieben}
      @change=${(e) => f.bei(e.target.value)}
    >
      <option value="" .selected=${f.wert === ""}></option>
      ${f.optionen.map((o) => html`<option value=${o} .selected=${o === f.wert}>${o}</option>`)}
    </select>`,
  );
}

/** Mehrfachauswahl; jede Option trägt ihren Namen als aria-label. */
export function mehrfachfeld(f) {
  const a = attribute(f);
  return rahmen(
    f,
    html`<select
      id=${f.id}
      multiple
      ?required=${f.pflicht}
      aria-required=${a.pflicht}
      aria-invalid=${a.ungueltig}
      aria-describedby=${a.beschrieben}
      @change=${(e) => f.bei([...e.target.selectedOptions].map((o) => o.value))}
    >
      ${f.optionen.map(
        (o) => html`<option value=${o} aria-label=${o} .selected=${f.gewaehlt.includes(o)}>${o}</option>`,
      )}
    </select>`,
  );
}

/** Schalter mit Beschriftung. */
export function schalterfeld({ label, an, bei }) {
  return html`<label class="schalter">
    <input type="checkbox" role="switch" .checked=${an} @change=${(e) => bei(e.target.checked)} />
    ${label}
  </label>`;
}
