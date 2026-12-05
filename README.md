# Las Palmeras de Huaral · mapa de lotes

Sitio de **Alba Inversiones** para el proyecto Las Palmeras de Huaral (desarrollado por Urbanikawsay):
el plano oficial con cada lote pintado según su estado, filtros, búsqueda, un panel con el precio al contado
y en cuotas, y botones para agendar la visita del domingo por WhatsApp.

## Cómo funciona
```
plano PDF semanal → lector de colores (estado de cada lote) → scripts/generar_datos.py
   → public/datos/lotes.json + public/plano.webp → git push → Render compila y publica
```
- **Datos públicos solamente:** `lotes.json` lleva estado, tipo, zona, m² y el **precio de mostrador** de los lotes libres.
  El precio de lista no sale del generador (`pruebas/prueba_datos.py` lo verifica).
- **Sin base de datos ni formularios** en esta fase: las consultas van por WhatsApp, así que la página no guarda datos personales.

## Desarrollo
```bash
npm ci
npm run dev        # http://localhost:5173
npm run prueba     # pruebas del generador + chequeo de tipos
npm run build      # dist/ (lo que sirve Render)
npm run datos      # regenera los datos desde el plano vigente
```

## Configuración
`config/sitio.json`:
- `whatsapp`: el número del negocio con código de país (51…), sin espacios. **Sin él, los botones de WhatsApp quedan apagados.**
- `mapsUrl`, `separacion`, `vanPrecio`, `plan48` (inicial, cuotas, cuota y total del plan de 48 cuotas).

## Despliegue
- Render, sitio estático (`render.yaml`): `npm ci && npm run build` → `dist/`. Node 24 (`.node-version`).
- UptimeRobot vigila la página principal.

## Estructura
| Ruta | Qué es |
|---|---|
| `src/mapa.ts` | Plano con zoom y arrastre (mouse, rueda, pellizco) y los lotes en SVG |
| `src/panel.ts` | Detalle del lote y botones |
| `src/main.ts` | Carga de datos, leyenda, filtros, búsqueda y enlace directo (`#lote=Z-7`) |
| `scripts/generar_datos.py` | Datos públicos e imagen base desde el plano vigente |
| `scripts/cajas-urbania.txt` | Posición de cada lote sobre el plano (render de 5000 px) |
