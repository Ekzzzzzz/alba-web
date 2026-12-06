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

`config/mapas.json`: satélite, relieve y lugares cercanos. ⚠️ El satélite de Esri es **solo para el prototipo**
(sin licencia comercial): antes de publicar va un proveedor con cuenta propia.

## Despliegue
- Render, sitio estático (`render.yaml`): `npm ci && npm run build` → `dist/`. Node 24 (`.node-version`).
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
