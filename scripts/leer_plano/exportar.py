#!/usr/bin/env python3
"""Exporta los lotes leídos del plano a scripts/leer_plano/lotes-plano.json (lo usa generar_datos.py).

Nombres: los 170 de Urbania usan sus nombres verificados (cajas-urbania.txt, 170/170 desde el 13-nov);
el resto, manzana por grupo de lotes y número por OCR + secuencia de fila. Los dudosos quedan "por_confirmar".
Medidas: rectángulo mínimo de la celda × escala calibrada con los lotes de 120 m²; se ajustan a 8 × 15 y 7,5 × 16
cuando están a menos de 0,3 m (son las medidas impresas en casi todos los lotes).
"""
import collections, json, sys
from pathlib import Path
AQUI = Path(__file__).resolve().parent
origen = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("lotes-detectados.json")
d = json.loads(origen.read_text()); lotes = d["lotes"]; m = d["m_px"]
cajas = {x.split()[0]: tuple(map(int, x.split()[1:])) for x in (AQUI.parent / "cajas-urbania.txt").read_text().splitlines()
         if x.strip() and not x.startswith("#")}
ESTANDAR = [(8.0, 15.0), (7.5, 16.0)]
salida = []
for l in lotes:
    mz, num = l["mz"], l.get("id_num")
    urb = [lid for lid, (a0, b0, a1, b1) in cajas.items() if l["bb"][0] <= (a0 + a1) / 2 <= l["bb"][2] and l["bb"][1] <= (b0 + b1) / 2 <= l["bb"][3]]
    fuente = "ocr"
    if urb:
        mz, num = urb[0].split("-")[0], int(urb[0].split("-")[1]); fuente = "urbania"
    corto, largo = l["corto"] * m, l["largo"] * m
    est = next(((c, g) for c, g in ESTANDAR if abs(corto - c) < 0.3 and abs(largo - g) < 0.4), None)
    medidas = {"frente": est[0], "fondo": est[1], "area": 120.0, "exactas": True} if est else \
              {"frente": round(corto * 20) / 20, "fondo": round(largo * 20) / 20, "area": round(corto * largo, 1), "exactas": False}
    salida.append({"id": f"{mz}-{num}" if num else None, "mz": mz, "num": num, "estado_pdf": l["estado"], "fuente": fuente,
                   "esq": [[round(x, 1), round(y, 1)] for x, y in l["esq"]], **medidas})
cuenta = collections.Counter(x["id"] for x in salida if x["id"])
for x in salida:
    x["por_confirmar"] = x["id"] is None or (x["fuente"] == "ocr" and cuenta[x["id"]] > 1)
json.dump({"plano": d.get("plano", ""), "m_px": m, "lotes": salida}, open(AQUI / "lotes-plano.json", "w"), ensure_ascii=False)
c = collections.Counter(x["estado_pdf"] for x in salida)
print(f"{len(salida)} lotes · {dict(c)} · Urbania {sum(x['fuente']=='urbania' for x in salida)} · "
      f"por confirmar {sum(x['por_confirmar'] for x in salida)} · medidas estándar {sum(x['exactas'] for x in salida)}")
