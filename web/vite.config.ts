/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // React + MUI in one chunk is ~160 kB gzipped, which is fine for a local tool.
  build: { chunkSizeWarningLimit: 600 },
  server: {
    // During `npm run dev`, forward api calls to a locally running api.
    proxy: { "/api": { target: "http://localhost:8000", changeOrigin: true } },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
