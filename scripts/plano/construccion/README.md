# Cómo se armó el catastro (5-dic-2026)

Se corre **solo si cambia el dibujo de lotes** del PDF (la huella de `catastro.json` deja de coincidir).

## Pasos que quedan en uso
1. `exportar_catastro.py CARPETA_DE_TRABAJO EXCEL PDF` → `../catastro.json` (lotes, manzanas y lo medido a mano: parques, óvalo, Educación, Otros usos, bermas, calles y pórtico).
2. `vegetacion.py PDF` → agrega palmeras, árboles de parque y de vereda, y postes.
3. `python3 -I scripts/generar_datos.py` y `npm run prueba`.

## De dónde salió la carpeta de trabajo (`historia/`, guardado como registro)
Todo con Pillow, sobre el render `pdftoppm -scale-to-x 5000` (`raw.png`) y otro de 10 000 px para leer números chicos.

| Paso | Script | Qué hizo | Lección |
|---|---|---|---|
| 1 | `lp/seg.py` | Celdas por inundación: un píxel es **pared** si está lejos de los colores de relleno (blanco y los rellenos de estado) | Un umbral de brillo **no sirve**: las divisorias de lotes son verde claro (132, 254, 121) |
| 2 | `lp/seg3.py`, `lp/unir.py` | Pared solo en trazos largos → recupera lotes angostos partidos por el texto girado | |
| 3 | `lp/seg4.py`, `lp/unir4.py` | El rojo puro de las **letras grandes de manzana** cuenta como relleno → recupera los lotes tapados por la letra | |
| 4 | `lp/filtro2.py`, `lp/bloques.py`, `lp/guia.py` | Filtro de forma y grupos de celdas por manzana (distancia real entre cascos ≤ 8 px) | Agrupar por cajas une manzanas diagonales vecinas |
| 5 | `lp2/armar.py` | Números por manzana con correcciones revisadas a ojo; validación **1…N por manzana** (623 lotes) | |
| 6 | `lp2/cruce.py` | Estado por vectores vs. por píxeles: 0 diferencias | |
| 7 | `lp2/medidas.py` | Escala con los 420 lotes de 120 m² (0,1425 m/px); error de área mediano 1,3 % | |
| 8 | `lp2/completar.py` | Lotes cortados por letras: celda de la pasada 3 o extrapolación desde 2 vecinos alineados | El centro como promedio de vértices está sesgado: usar el centro de la caja |
| 9 | `lp3/contornos2.py` | Contorno de cada manzana = unión de sus lotes, cerrada (9 px) y engrosada 21 px (≈ 3 m de vereda) | Inundar las calles desde la banda gris de vereda se escapa en los bordes |
| 10 | `lp3/bermas.py`, `lp3/rejilla.py` | Bermas por color; parques, óvalo y otros medidos con una rejilla de coordenadas | |

`excel.json` = salida de `precios.leer_excel`. Las áreas impresas de los 33 lotes sin fila en el Excel y con forma rara se leyeron a ojo (OCR no fue confiable) y están en `exportar_catastro.py` (`IMPRESAS`).
