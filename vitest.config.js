import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "jsdom",
    include: ["tests/frontend/**/*.test.js"],
    coverage: {
      provider: "v8",
      include: ["custom_components/car_cost_pilot/frontend/**/*.js"],
      // Eingebettete Fremdbibliotheken werden nicht gemessen.
      exclude: ["**/vendor/**"],
      thresholds: { lines: 100, branches: 100, functions: 100, statements: 100 },
    },
  },
});
