import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  build: { assetsInlineLimit: 0 }, // the security policy blocks data: URLs
  test: { environment: "jsdom", setupFiles: "./tests/setup.js" },
  server: {
    proxy: { "/api": "http://127.0.0.1:8000" },
  },
});
