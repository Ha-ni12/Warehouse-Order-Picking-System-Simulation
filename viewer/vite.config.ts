import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// base "./" lets the production build be served from any folder or static host.
export default defineConfig({
  base: "./",
  plugins: [react()],
  server: { port: 5173, open: false },
  preview: { port: 4173 },
  build: { chunkSizeWarningLimit: 1200 },
});
