import { defineConfig, type Plugin } from "vite";

import datos from "./public/datos/lotes.json";
import fichas from "./public/fichas/indice.json";

// el proyecto no usa los tipos de Node: basta con declarar lo que se lee de process
declare const process: { env: Record<string, string | undefined> };

type LoteFicha = { id: string; mz: string; lote: string; m2: number; frente?: number; fondo?: number; tipo?: string; ubicacion?: string };
const num = (v: number) => (Number.isInteger(v) ? String(v) : v.toFixed(2).replace(/0$/, ""));

/**
 * Una página mínima por lote (/lote/Z-7/) para la vista previa de WhatsApp: el mensaje de "Agendar visita" y
 * "Compartir" lleva ese enlace, y WhatsApp lee de aquí el título y la ficha del lote (public/fichas/Z-7.jpg).
 * Las personas no la ven: el script las lleva al instante al mapa con el lote abierto (/#lote=Z-7).
 * Los lectores de vista previa no ejecutan JavaScript, así que ven las etiquetas; por eso no se usa <meta refresh>.
 */
function paginaLote(l: LoteFicha, url: string): string {
  const nombre = `Mz ${l.mz} · Lote ${l.lote}`;
  const medidas = l.frente && l.fondo ? ` (${num(l.frente)} × ${num(l.fondo)} m)` : "";
  const lugar = l.ubicacion && l.tipo !== "Calle" ? ` ${l.ubicacion}.` : "";
  const desc = `Lote de ${num(l.m2)} m²${medidas} en Las Palmeras de Huaral.${lugar} Míralo en el mapa y agenda tu visita.`;
  const imagen = fichas.ids.includes(l.id) ? `/fichas/${l.id}.jpg?v=${fichas.version}` : "/compartir.jpg";
  const destino = `/#lote=${l.id}`;
  return `<!doctype html>
<html lang="es-PE">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>${nombre} · Las Palmeras de Huaral</title>
<meta name="description" content="${desc}" />
<meta name="robots" content="noindex" />
<meta name="theme-color" content="#0f2a29" />
<meta property="og:url" content="${url}/lote/${l.id}/" />
<meta property="og:site_name" content="Alba Inversiones" />
<meta property="og:locale" content="es_PE" />
<meta property="og:type" content="website" />
<meta property="og:title" content="${nombre} · Las Palmeras de Huaral" />
<meta property="og:description" content="${desc}" />
<meta property="og:image" content="${url}${imagen}" />
<meta property="og:image:width" content="1200" />
<meta property="og:image:height" content="630" />
<meta property="og:image:alt" content="Plano de Las Palmeras de Huaral con el ${nombre} resaltado" />
<meta name="twitter:card" content="summary_large_image" />
<link rel="icon" type="image/png" href="/favicon.png" />
<script>location.replace(${JSON.stringify(destino)});</script>
<style>body{font-family:system-ui,sans-serif;background:#0f2a29;color:#fff;display:grid;place-items:center;min-height:100vh;margin:0}a{color:#86efac;font-weight:700}</style>
</head>
<body><p><a href="${destino}">Ver el ${nombre} en el mapa</a></p></body>
</html>
`;
}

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
      for (const l of (datos as { lotes: LoteFicha[] }).lotes)
        this.emitFile({ type: "asset", fileName: `lote/${l.id}/index.html`, source: paginaLote(l, url) });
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
