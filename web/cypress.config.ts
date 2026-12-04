import { defineConfig } from "cypress";

// Runs against the full stack started with `docker compose up`, using the
// built-in scripted model so results are deterministic.
export default defineConfig({
  e2e: {
    baseUrl: "http://127.0.0.1:8080",
    supportFile: false,
    video: false,
    defaultCommandTimeout: 15000,
  },
});
