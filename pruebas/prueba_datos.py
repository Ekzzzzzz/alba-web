#!/usr/bin/env python3
"""Pruebas de los datos públicos de la web.

  python3 -I pruebas/prueba_datos.py            # funciones con datos inventados + los datos publicados
  python3 -I pruebas/prueba_datos.py --completo # además vuelve a leer el PDF vigente y compara (≈20 s)

Lo más importante: el precio de LISTA (el piso) nunca llega al navegador, y ningún lote del plano queda fuera.
"""
import json
import math
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "scripts"))
sys.path.insert(0, str(RAIZ / "scripts" / "plano"))
import generar_datos as g   # noqa: E402

ok = fallas = 0


def prueba(nombre, condicion):
    global ok, fallas
    ok, fallas = (ok + 1, fallas) if condicion else (ok, fallas + 1)
    print(("✅ " if condicion else "❌ ") + nombre)


def dentro(x, y, p):
    c = False
    for i in range(len(p)):
        x1, y1 = p[i]; x2, y2 = p[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


# --- 1. Reglas de precio con una fila inventada ---
fila = {"contado": 26000.0, "planes": {12: {"total": 26000.0, "inicial": 3000.0, "cuota": 1916.6667},
                                         48: {"total": 31000.0, "inicial": 3000.0, "cuota": 583.3333}}}
contado, planes = g.precio_publico(fila)
prueba("contado de mostrador = lista + 2 000", contado == 28000)
prueba("cada plan: total = lista + 2 000 (12 meses = contado de mostrador)",
       all(t == fila["planes"][m]["total"] + 2000 for m, i, c, t in planes) and planes[0][3] == contado)
prueba("cada plan: inicial + meses × cuota ≈ total (cuota redondeada al sol)", all(abs(i + m * c - t) <= m / 2 for m, i, c, t in planes))
prueba("la cuota de 48 meses sale de (33 000 − 3 000) / 48 = 625", [p for p in planes if p[0] == 48][0][2] == 625)
prueba("ubicación legible", [g.ubicacion_bonita(u) for u in ("ESQ / FRENTE AL PARQUE", "AV. OVALO", "ESQ / CALLE", "AV. LOS LIRIOS")]
       == ["Esquina · frente al parque", "Óvalo", "Esquina", "Av. Los Lirios"])
prueba("tipo por ubicación", [g.tipo_de(u) for u in ("ESQ / AV. EL SOL", "FRENTE AL PARQUE", "AV. EL SOL", "CALLE")]
       == ["Esquina", "Frente al parque", "Avenida", "Calle"])

# --- 2. Armado de lotes con un catastro y un Excel inventados ---
cat = {"lotes": {"Z-7": {"mz": "Z", "n": 7, "poly": [[0, 0], [10, 0], [10, 10], [0, 10]], "m2": 120.0, "frente": 8, "fondo": 15},
                 "Z-8": {"mz": "Z", "n": 8, "poly": [[10, 0], [20, 0], [20, 10], [10, 10]], "m2": 120.0, "frente": None, "fondo": None},
                 "Z-9": {"mz": "Z", "n": 9, "poly": [[20, 0], [30, 0], [30, 10], [20, 10]], "m2": 130.0, "frente": None, "fondo": None}}}
filas = [{"mz": "Z", "lote": 7, "ubic": "CALLE", "contado": 26000.0, "planes": fila["planes"]},
         {"mz": "Z", "lote": 8, "ubic": "ESQ / AV. CAMELIA", "contado": 30000.0, "planes": {}}]
geo = lambda x, y: [x / 1000, y / 1000]
lotes, sin_precio = g.armar_lotes(cat, {"Z-7": "libre", "Z-8": "vendido", "Z-9": "libre"}, filas, geo)
L = {l["id"]: l for l in lotes}
texto = json.dumps(lotes)
prueba("libre con lista → precio de mostrador", L["Z-7"]["precio"] == 28000 and L["Z-7"]["estado"] == "libre")
prueba("vendido → 'no-disponible' y sin precio", L["Z-8"]["estado"] == "no-disponible" and "precio" not in L["Z-8"])
prueba("libre sin fila en el Excel → sin precio y avisado", "precio" not in L["Z-9"] and sin_precio == ["Z-9"])
prueba("el precio de lista (26 000, 30 000) no aparece en los datos", "26000" not in texto and "30000" not in texto)
prueba("sin medidas inventadas: solo las que coinciden", L["Z-7"]["frente"] == 8 and "frente" not in L["Z-8"])

# --- 3. Informe de cambios ---
previo = {"lotes": [{"id": "Z-7", "estado": "no-disponible"}, {"id": "Z-8", "estado": "libre"}]}
nuevo = {"plano_fecha": "2026-12-04", "conteo": {"libre": 2, "no-disponible": 1}, "lotes": lotes}
txt, revisar = g.informe(previo, nuevo, sin_precio, {"marcas": {"vendido": 1}}, "x.pdf")
prueba("informe: Z-8 ya no disponible y Z-7 vuelve a estar disponible (se pide revisar)",
       "Ya no disponibles (1): Z-8" in txt and "Vuelven a estar disponibles (1): Z-7" in txt and revisar)

# --- 4. Los datos publicados ---
catastro = json.loads((RAIZ / "scripts/plano/catastro.json").read_text())
d = json.loads((RAIZ / "public/datos/lotes.json").read_text())
m = json.loads((RAIZ / "public/datos/mapa.json").read_text())
ids = [l["id"] for l in d["lotes"]]
prueba(f"todos los lotes del catastro están en la web ({len(catastro['lotes'])})",
       sorted(ids) == sorted(catastro["lotes"]) and len(ids) == len(set(ids)))
por_mz = {}
for l in d["lotes"]:
    por_mz.setdefault(l["mz"], []).append(int(l["lote"]))
prueba("cada manzana numerada de 1 a N, sin huecos ni repetidos", all(sorted(v) == list(range(1, len(v) + 1)) for v in por_mz.values()))
prueba("conteo coherente", d["conteo"]["libre"] == sum(1 for l in d["lotes"] if l["estado"] == "libre")
       and d["conteo"]["libre"] + d["conteo"]["no-disponible"] == len(ids))
prueba("solo dos estados públicos", {l["estado"] for l in d["lotes"]} <= {"libre", "no-disponible"})
prueba("solo los disponibles llevan precio", all(("precio" in l) == (l["estado"] == "libre") for l in d["lotes"] if "precio" in l))
prueba("planes con cuentas correctas (redondeo al sol)", all(abs(i + n * c - t) <= n / 2 for l in d["lotes"] for n, i, c, t in l.get("planes", [])))
solapados = [a["id"] for a in d["lotes"] for b in d["lotes"] if a is not b and dentro(*a["c"], b["poly"])]
prueba("ningún lote encima de otro (el centro de cada uno cae solo en el suyo)", not solapados)
prueba("cada lote tiene su centro dentro de su polígono", all(dentro(*l["c"], l["poly"]) for l in d["lotes"]))
capas = {}
for f in m["features"]:
    capas[f["properties"]["capa"]] = capas.get(f["properties"]["capa"], 0) + 1
prueba("la maqueta tiene manzanas, 6 parques, óvalo, calles con nombre y el pórtico",
       capas.get("manzana", 0) >= 34 and capas.get("parque") == 6 and capas.get("ovalo-cesped") == 1
       and capas.get("calle", 0) > 30 and capas.get("portico", 0) > 5)
fichas = RAIZ / "public" / "fichas"
indice = json.loads((fichas / "indice.json").read_text()) if (fichas / "indice.json").exists() else {"ids": []}
sin_ficha = sorted(set(ids) - set(indice["ids"]))
prueba(f"cada lote tiene su ficha para WhatsApp ({len(sin_ficha)} sin ficha: python3 -I scripts/fichas_lotes.py)", not sin_ficha)
prueba("el índice de fichas coincide con las imágenes", sorted(indice["ids"]) == sorted(f.stem for f in fichas.glob("*.jpg")))
excel = g.EXCEL
if excel.exists():
    lista = {f"{r['mz']}-{r['lote']}": r for r in g.leer_excel(excel)}
    malos = [l["id"] for l in d["lotes"] if l.get("precio") and l["precio"] != round(lista[l["id"]]["contado"]) + 2000]
    prueba("con el Excel real: todo precio publicado = lista + 2 000", not malos)
    expuestos = [l["id"] for l in d["lotes"] if l.get("precio") and (
        l["precio"] == round(lista[l["id"]]["contado"])
        or any(t == round(lista[l["id"]]["planes"][n]["total"]) for n, i, c, t in l.get("planes", [])))]
    prueba("con el Excel real: ningún lote muestra su propio precio de lista (contado ni total de plan)", not expuestos)
else:
    print("… sin el Excel de precios en este equipo: se saltan las pruebas con precios reales")

if "--completo" in sys.argv:
    pdf, _ = g.plano_vigente()
    estados, info = g.leer_estados(catastro, pdf)
    pub = {l["id"]: l["estado"] for l in d["lotes"]}
    dif = [k for k, e in estados.items() if (e == "libre") != (pub[k] == "libre")]
    prueba(f"releer el PDF vigente da los mismos estados ({len(dif)} diferencias)", not dif)

print(f"\n{ok} bien · {fallas} mal")
sys.exit(1 if fallas else 0)
