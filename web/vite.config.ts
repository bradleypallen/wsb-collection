/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The built files are served by the Python service (publish/app.py), which also answers
// /sparql, /data/... and /search-index.json on the same origin. In development, point
// the app at a running service with VITE_API_BASE=http://127.0.0.1:8000.
export default defineConfig({
  plugins: [react()],
  build: { outDir: "dist", sourcemap: false },
  test: { environment: "node" },
});
