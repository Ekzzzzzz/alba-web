#!/usr/bin/env python3
"""Pruebas del generador de datos públicos (sin imagen, con un plano inventado).
Uso: python3 -I pruebas/prueba_datos.py
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ok = fallas = 0


def prueba(nombre, condicion):
    global ok, fallas
    ok, fallas = (ok + 1, fallas) if condicion else (ok, fallas + 1)
    print(("✅ " if condicion else "❌ ") + nombre)


with tempfile.TemporaryDirectory() as tmp:
    vig, salida = Path(tmp) / "vigente", Path(tmp) / "public"
    vig.mkdir()
    (vig / "estado.json").write_text(json.dumps({"plano": "x.pdf", "fecha": "2026-11-09", "lotes": {
        "Z-7": {"estado": "libre", "pureza": 0.99}, "A2-1": {"estado": "libre", "pureza": 0.99},
        "A2-11": {"estado": "inicial", "pureza": 0.98}, "I-3": {"estado": "reservado", "pureza": 0.97},
        "G-9": {"estado": "vendido", "pureza": 0.99}, "NO-EXISTE": {"estado": "libre"}}}))
    (vig / "lotes-libres.json").write_text(json.dumps({"fecha": "2026-11-09", "libres": {
        "Z-7": {"ubicacion": "CALLE", "m2": 120.0, "contado": 26000,
                "planes": [{"meses": 12, "total": 26000, "inicial": 5000, "cuota": 1750}]},
        "A2-1": {"ubicacion": "ESQ / AV. CAMELIA", "m2": 120.0, "contado": 30000, "planes": []}}}))
    correr = lambda: subprocess.run([sys.executable, "-I", str(RAIZ / "scripts/generar_datos.py"), "--vigente", str(vig),
                                     "--salida", str(salida), "--sin-imagen", "--solo-urbania"], capture_output=True, text=True)
    r = correr()
    prueba("el generador termina bien", r.returncode == 0)
    texto = (salida / "datos" / "lotes.json").read_text()
    d = json.loads(texto)
    lotes = {l["id"]: l for l in d["lotes"]}
    prueba("precio público = lista + 2 000 (calle: 28 000; esquina: 32 000)",
           lotes["Z-7"]["precio"] == 28000 and lotes["A2-1"]["precio"] == 32000)
    prueba("el precio de lista (26 000) y la cuota del plan de 12 (1 750) NO aparecen en el JSON",
           "26000" not in texto and "1750" not in texto)
    prueba("no salen campos internos (contado, planes, pureza)",
           not any(k in texto for k in ('"contado"', '"planes"', '"pureza"')))
    prueba("inicial y reservado → separado; sin precio", lotes["A2-11"]["estado"] == "separado"
           and lotes["I-3"]["estado"] == "separado" and "precio" not in lotes["A2-11"])
    prueba("vendido sin precio", lotes["G-9"]["estado"] == "vendido" and "precio" not in lotes["G-9"])
    prueba("un lote sin caja en el plano no se publica", "NO-EXISTE" not in lotes)
    prueba("tipo y zona: Z-7 calle en Camelia; A2-1 esquina en Norte",
           (lotes["Z-7"]["tipo"], lotes["Z-7"]["zona"], lotes["A2-1"]["tipo"], lotes["A2-1"]["zona"])
           == ("Calle", "Camelia", "Esquina", "Norte"))
    ancho, alto = d["imagen"]["ancho"], d["imagen"]["alto"]
    prueba("las cajas caen dentro de la imagen", all(0 <= l["caja"][0] and l["caja"][0] + l["caja"][2] <= ancho
                                                    and 0 <= l["caja"][1] and l["caja"][1] + l["caja"][3] <= alto
                                                    for l in d["lotes"]))
    prueba("conteos correctos (2 libres, 2 separados, 1 vendido)", d["conteo"] == {"libre": 2, "separado": 2, "vendido": 1})
    r2 = correr()
    prueba("sin cambios en el plano → no reescribe (ni la hora)", "sin cambios" in r2.stdout
           and (salida / "datos" / "lotes.json").read_text() == texto)

print(f"\n{ok} bien, {fallas} mal")
sys.exit(1 if fallas else 0)
