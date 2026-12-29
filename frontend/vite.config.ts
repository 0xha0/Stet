import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The service the development server hands its requests to; never the one in daily use by default.
const service = process.env.STET_URL ?? "http://127.0.0.1:6282";

export default defineConfig({
  plugins: [react()],
  build: { outDir: "../src/stet/web/dist", emptyOutDir: true },
  server: {
    host: "127.0.0.1",
    proxy: { "^/(api/|strings\\.js|p/[^/]+/[^/]+)": { target: service, changeOrigin: true } },
  },
  // the tests see the class names as they are written
  test: {
    environment: "jsdom",
    setupFiles: "./src/test-setup.ts",
    restoreMocks: true,
    css: { modules: { classNameStrategy: "non-scoped" } },
  },
});
