# Las Palmeras de Huaral · mapa de lotes

Sitio de **Alba Inversiones** para el proyecto Las Palmeras de Huaral (desarrollado por Urbanikawsay):
una maqueta vectorial del proyecto sobre el satélite (los 623 lotes nítidos a cualquier zoom, calles, veredas,
parques, óvalo y pórtico, también en 3D), filtros, búsqueda, lugares, una tarjeta con el precio al contado y los
planes en cuotas de cada lote, cotización imprimible y botones para agendar la visita del domingo por WhatsApp.

## Cómo funciona
```
plano PDF diario → scripts/generar_datos.py (catastro fijo + estado vectorial del PDF + Excel de precios)
   → public/datos/lotes.json + mapa.json + scripts/plano/informe.md → commit → ekz revisa → git push → publica
```
Detalle en [`scripts/plano/README.md`](scripts/plano/README.md).
- **Datos públicos solamente:** `lotes.json` lleva estado (disponible / no disponible), m², medidas y, en los disponibles,
  el **precio de mostrador** y sus planes. El precio de lista no sale del generador (`pruebas/prueba_datos.py` lo verifica).
- **Sin base de datos ni formularios** en esta fase: las consultas van por WhatsApp, así que la página no guarda datos personales.

## Desarrollo
```bash
npm ci
npm run dev        # http://localhost:5173
npm run prueba     # pruebas de los datos (sin el precio de lista, 623 lotes, 1…N por manzana) + tipos
npm run build      # dist/ (lo que sirve Render)
npm run datos      # regenera los datos desde el plano vigente
```

## Configuración
`config/sitio.json`:
- `whatsapp`: el número del negocio con código de país (51…), sin espacios. **Sin él, los botones de WhatsApp quedan apagados.**
- `mapsUrl`, `separacion` (S/ por separar el lote en la visita), `vanPrecio`.

`config/mapas.json`: satélite, relieve y lugares cercanos.

**Satélite con licencia (ArcGIS Location Platform):** se crea un archivo `.env.local` (git lo ignora) con
`VITE_ESRI_KEY=<la clave>`. Con la clave, el mapa usa `url_con_clave` y la atribución "Powered by Esri"; sin ella,
el servicio público de Esri, que sirve **solo para probar en local**. La clave viaja dentro de la página (es normal en
los mapas web): por eso se limita a los dominios del sitio (referrers) y solo al permiso de mapas base.

**Prueba en el celular:** `npm run build && npx vite preview --port 4173` y un túnel de Cloudflare a ese puerto
(`vite.config.ts` ya acepta los nombres `*.trycloudflare.com`).

## Despliegue
- Sitio estático: `npm ci && npm run build` → `dist/`. Node 24 (`.node-version`). Plataforma por decidir: Cloudflare (recomendado) o Render (`render.yaml`).
- Variables al construir:
  - `SITIO_URL` (ej. `https://lotes.albainversiones.pe`): dirección canónica, vista previa al compartir con la imagen `compartir.jpg` (1200 × 630), `robots.txt` y `sitemap.xml`. Sin ella, esas etiquetas se quitan.
  - `VITE_ESRI_KEY`: la clave del satélite (en local va en `.env.local`; en la plataforma, como variable secreta).
- `public/compartir.jpg` es una captura de la portada: se rehace si cambian los precios "desde" o el diseño.
- **Fichas de los lotes para WhatsApp** (`public/fichas/<id>.jpg`, 1200 × 630, unos 70 KB cada una):
  - "Agendar visita" y "Compartir" mandan el enlace propio del lote (`/lote/Z-7/`), y WhatsApp lo muestra como una tarjeta con el plano y el lote resaltado;
  - las páginas `/lote/<id>/` se crean solas al construir (`vite.config.ts`) y llevan a la persona al mapa con el lote abierto;
  - las fichas no llevan precio ni estado, así que solo se rehacen si cambia el catastro: `python3 -I scripts/fichas_lotes.py` (pide Pillow y Noto Sans; tarda unos 4 min);
  - la prueba de datos avisa si falta alguna.
- UptimeRobot vigila la página principal.

## Estructura
| Ruta | Qué es |
|---|---|
| `src/mapa.ts` | MapLibre: satélite, maqueta vectorial, lotes, nombres, 3D, recorrido, lugares |
| `src/objetos3d.ts` | Palmeras, árboles y postes armados con prismas en el navegador (sin modelos que descargar) |
| `src/panel.ts` | Tarjeta del lote (contado y planes), cotización imprimible |
| `src/main.ts` | Portada, carga de datos, filtros, búsqueda, lugares y enlace directo (`#lote=Z-7`) |
| `scripts/generar_datos.py` | Datos públicos desde el plano vigente y el Excel |
| `scripts/plano/` | Catastro fijo, lector del estado del PDF, lector del Excel y georreferencia |
| `public/fuentes/` | Glifos de Noto Sans para los nombres del mapa (servidos por el propio sitio) |
