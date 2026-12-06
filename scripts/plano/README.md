# El plano de Las Palmeras → los datos de la web

## Idea: un catastro fijo y un estado que cambia cada día
El PDF del plano (Adobe Illustrator) trae **dos capas**:
1. **El dibujo de los lotes**: una imagen de 4967 × 3509 px que **no cambia** entre versiones (la del 9-nov y la del 4-dic son idénticas píxel por píxel).
2. **El estado**: rectángulos de color **vectoriales y semitransparentes** encima (rojo = vendido, amarillo = inicial, verde oscuro = reservado), con su leyenda también vectorial.

Por eso la geometría se leyó **una sola vez**, se verificó y quedó en `catastro.json` (623 lotes). Cada día solo se lee el estado, que en el PDF es exacto (vectores, no píxeles).

| Archivo | Qué es |
|---|---|
| `catastro.json` | Geometría fija en px del render de 5000 px: lotes (polígono, m² impreso o del Excel, frente × fondo), contornos de manzana con vereda, parques, óvalo, Educación, Otros usos, bermas, ejes de calles, pórtico, palmeras, árboles y postes. Incluye la **huella** del dibujo (`dibujo_sha256`). |
| `estado_pdf.py` | Lee las marcas vectoriales y la leyenda del PDF (`pdftocairo -svg`, `pdftotext -bbox`); `huella_dibujo()` compara el dibujo con el catastro (`pdfimages`). |
| `precios.py` | Lee la lista de precios (Excel) sin librerías externas: contado y planes de 12, 24, 36 y 48 meses (precios de **lista**). |
| `georef.json` | Del render de 5000 px a coordenadas (escala 0,1423 m/px, giro de −151,4°). ⚠️ Puede estar corrida 20–50 m: falta medir el centro del óvalo con GPS. |
| `informe.md` | Lo escribe `../generar_datos.py`: qué cambió respecto de los datos anteriores. Va en el mensaje del commit. |
| `construccion/` | Cómo se armó el catastro (se corre solo si cambia el dibujo). |

## Cada día (automático)
```
PDF nuevo en ~/Alba Inversiones/Planos/ → alba-plano (agente-whatsapp) lo aprueba o espera a ekz
  → scripts/generar_datos.py: huella del dibujo = catastro? → estado por lote (vectores) + precios (Excel)
  → public/datos/lotes.json + mapa.json + informe.md → commit (sin push) → aviso a ekz
  → ekz revisa el informe: git push (se publica) o git reset --hard HEAD~1 (se descarta)
```
- Si **la huella no coincide** (cambiaron el trazado de lotes), el generador sale con código 3 y no escribe nada: hay que rehacer el catastro (ver `construccion/README.md`).
- Si un lote **vuelve a estar disponible**, cambia un **precio** o hay un disponible **sin precio** en el Excel, el informe lo marca con ⚠️.

## Reglas de negocio
- Precio público = lista + S/ 2 000 (contado y total de cada plan; la cuota se recalcula con la misma inicial y se redondea al sol). El precio de lista no sale del generador: `pruebas/prueba_datos.py` lo verifica con el Excel real.
- Vendido, inicial y reservado se publican igual: **no disponible** (gris).
