import { defineConfig } from "vite";

export default defineConfig({
  // El worker de MapLibre se empaqueta como módulo (lo carga con setWorkerUrl, ver src/mapa.ts)
  worker: { format: "es" },
  build: { chunkSizeWarningLimit: 1200 },
  // la prueba en el celular va por un túnel de Cloudflare (https://….trycloudflare.com): Vite rechaza otros nombres si no se permiten
  server: { allowedHosts: [".trycloudflare.com"] },
  preview: { allowedHosts: [".trycloudflare.com"] },
});
