import { defineConfig } from "vite";

export default defineConfig({
  // El worker de MapLibre se empaqueta como módulo (lo carga con setWorkerUrl, ver src/mapa.ts)
  worker: { format: "es" },
  build: { chunkSizeWarningLimit: 1200 },
});
