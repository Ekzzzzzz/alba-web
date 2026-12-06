import { defineConfig, type Plugin } from "vite";

// el proyecto no usa los tipos de Node: basta con declarar lo que se lee de process
declare const process: { env: Record<string, string | undefined> };

/**
 * La dirección del sitio publicado (por ejemplo https://lotes.albainversiones.pe) llega en la variable SITIO_URL al
 * construir. Con ella: enlaces absolutos para Google y para la vista previa al compartir (WhatsApp, Facebook), y
 * robots.txt con su sitemap.xml. Sin ella (pruebas locales o el túnel), las etiquetas que la necesitan se quitan.
 */
function sitio(): Plugin {
  const url = (process.env.SITIO_URL ?? "").replace(/\/+$/, "");
  return {
    name: "sitio-url",
    transformIndexHtml(fuente) {
      const html = fuente.replace(/ *<!-- %SITIO%[^\n]*\n/, "");   // el comentario es para quien lee el código
      if (url) return html.replaceAll("%SITIO%", url);
      return html
        .replace(/ *<(link|meta)[^>]*"%SITIO%\/"[^>]*>\n/g, "")
        .replaceAll("%SITIO%", "");
    },
    generateBundle() {
      const robots = `User-agent: *\nAllow: /\n${url ? `\nSitemap: ${url}/sitemap.xml\n` : ""}`;
      this.emitFile({ type: "asset", fileName: "robots.txt", source: robots });
      if (url) {
        const hoy = new Date().toISOString().slice(0, 10);
        this.emitFile({ type: "asset", fileName: "sitemap.xml", source:
          `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n  <url><loc>${url}/</loc><lastmod>${hoy}</lastmod></url>\n</urlset>\n` });
      }
    },
  };
}

export default defineConfig({
  plugins: [sitio()],
  // El worker de MapLibre se empaqueta como módulo (lo carga con setWorkerUrl, ver src/mapa.ts)
  worker: { format: "es" },
  build: { chunkSizeWarningLimit: 1200 },
  // la prueba en el celular va por un túnel de Cloudflare (https://….trycloudflare.com): Vite rechaza otros nombres si no se permiten
  server: { allowedHosts: [".trycloudflare.com"] },
  preview: { allowedHosts: [".trycloudflare.com"] },
});
