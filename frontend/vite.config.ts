import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  // Relative base so the built demo works from GitHub Pages (/docs).
  base: "./",
  server: {
    proxy: { "/api": "http://localhost:8000" },
  },
});
