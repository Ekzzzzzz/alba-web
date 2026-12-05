#!/usr/bin/env python3
"""Genera los datos PÚBLICOS de la web a partir del plano vigente.

Lee la versión aprobada del plano (carpeta `vigente` del lector semanal) y escribe:
  public/datos/lotes.json   estado, tipo, zona, m² y precio de MOSTRADOR de cada lote (nunca el precio de lista)
  public/plano.webp         el plano oficial en gris claro, la base del mapa

Uso:
  python3 -I scripts/generar_datos.py                       # usa ~/Alba Inversiones/Agente/vigente
  python3 -I scripts/generar_datos.py --vigente RUTA --planos RUTA --salida RUTA

Reglas del negocio:
- Precio público = precio de lista + MOSTRADOR_EXTRA (S/ 2 000). El de lista es el piso y no sale de este script.
- Solo los lotes libres llevan precio. Separado = "inicial" o "reservado" en el plano.
- El plan de 48 cuotas (inicial S/ 3 000, total S/ 31 000) se marca solo en los lotes listados en PLAN_48.
"""
import argparse
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageEnhance

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
MOSTRADOR_EXTRA = int(os.environ.get("MOSTRADOR_EXTRA", "2000"))
PLAN_48 = set()            # lotes con inicial de S/ 3 000 y 48 cuotas (los de NOVA se suman cuando se midan)
ANCHO_RENDER = 5000        # las cajas están medidas sobre el plano renderizado a 5000 px
MAPA = (0, 440, 4560, 3030)  # zona de lotes dentro del plano (lo demás es leyenda y rótulo)
ANCHO_WEB = 3200           # ancho de la imagen que baja el navegador

ZONAS = {
    "Norte": ["H2", "A2", "G2", "F2"],
    "Camelia": ["Z", "Y"],
    "Parque 6": ["X", "W"],
    "Parques 1 y 2": ["K", "F", "G", "I"],
    "Óvalo": ["N", "M", "O", "C"],
    "Este": ["U"],
}
ESTADO_PUBLICO = {"libre": "libre", "inicial": "separado", "reservado": "separado", "vendido": "vendido"}


def tipo_de(ubicacion):
    u = ubicacion.upper()
    if u.startswith("ESQ"):
        return "Esquina"
    if "PARQUE" in u:
        return "Frente al parque"
    if "OVALO" in u or "ÓVALO" in u:
        return "Óvalo"
    if u.startswith("AV"):
        return "Avenida"
    return "Calle"


def zona_de(lote):
    mz = lote.split("-")[0].upper()
    return next((z for z, mzs in ZONAS.items() if mz in mzs), "")


def leer_cajas(ruta):
    cajas = {}
    for linea in ruta.read_text().splitlines():
        if not linea.strip() or linea.startswith("#"):
            continue
        lote, *nums = linea.split()
        cajas[lote] = tuple(int(n) for n in nums)
    return cajas


def armar_lotes(estado, libres, cajas, escala):
    """→ lista de lotes públicos. escala: (dx, dy, factor) para pasar de la imagen de 5000 px a la web."""
    dx, dy, f = escala
    salida = []
    for lote, info in sorted(estado["lotes"].items()):
        if lote not in cajas:
            continue
        x0, y0, x1, y1 = cajas[lote]
        publico = ESTADO_PUBLICO.get(info.get("estado"), "vendido")
        datos = libres.get(lote, {}) if publico == "libre" else {}
        mz, _, num = lote.partition("-")
        item = {
            "id": lote, "mz": mz, "lote": num, "estado": publico, "zona": zona_de(lote),
            "caja": [round((x0 - dx) * f, 1), round((y0 - dy) * f, 1), round((x1 - x0) * f, 1), round((y1 - y0) * f, 1)],
        }
        if datos:
            item["m2"] = datos.get("m2")
            item["tipo"] = tipo_de(datos.get("ubicacion", ""))
            item["ubicacion"] = datos.get("ubicacion", "").title().replace("Esq /", "Esquina /").replace("Av.", "Av.")
            if datos.get("contado"):
                item["precio"] = int(datos["contado"]) + MOSTRADOR_EXTRA
            item["plan48"] = lote in PLAN_48
        salida.append(item)
    return salida


def imagen_base(pdf, destino):
    """El plano oficial en gris claro (los colores los pone la web). → (ancho, alto)."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "plano"
        subprocess.run(["pdftoppm", "-scale-to-x", str(ANCHO_RENDER), "-scale-to-y", "-1", "-singlefile", "-png",
                        str(pdf), str(base)], check=True)
        img = Image.open(str(base) + ".png").convert("RGB").crop(MAPA)
    gris = ImageEnhance.Color(img).enhance(0.0)
    claro = Image.blend(gris, Image.new("RGB", gris.size, "white"), 0.45)
    f = ANCHO_WEB / claro.width
    web = claro.resize((ANCHO_WEB, round(claro.height * f)), Image.LANCZOS)
    web.save(destino, "WEBP", quality=78, method=6)
    return web.width, web.height, f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vigente", default=str(Path.home() / "Alba Inversiones/Agente/vigente"))
    ap.add_argument("--planos", default=str(Path.home() / "Alba Inversiones/Planos"))
    ap.add_argument("--salida", default=str(RAIZ / "public"))
    ap.add_argument("--sin-imagen", action="store_true", help="no regenerar plano.webp (pruebas)")
    a = ap.parse_args()
    vig, salida = Path(a.vigente), Path(a.salida)
    estado = json.loads((vig / "estado.json").read_text())
    libres = json.loads((vig / "lotes-libres.json").read_text())["libres"]
    cajas = leer_cajas(AQUI / "cajas-urbania.txt")
    (salida / "datos").mkdir(parents=True, exist_ok=True)
    if a.sin_imagen:
        f = ANCHO_WEB / (MAPA[2] - MAPA[0])
        ancho, alto = ANCHO_WEB, round((MAPA[3] - MAPA[1]) * f)
    else:
        ancho, alto, f = imagen_base(Path(a.planos) / estado["plano"], salida / "plano.webp")
    lotes = armar_lotes(estado, libres, cajas, (MAPA[0], MAPA[1], f))
    conteo = {e: sum(1 for l in lotes if l["estado"] == e) for e in ("libre", "separado", "vendido")}
    datos = {"plano_fecha": estado["fecha"], "generado": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
             "imagen": {"archivo": "plano.webp", "ancho": ancho, "alto": alto}, "conteo": conteo, "lotes": lotes}
    destino = salida / "datos" / "lotes.json"
    try:   # si nada cambió (salvo la hora), no se reescribe: así no hay commits vacíos cada semana
        previo = json.loads(destino.read_text())
        if {k: v for k, v in previo.items() if k != "generado"} == {k: v for k, v in datos.items() if k != "generado"}:
            print(f"= sin cambios (plano del {estado['fecha']})")
            return 0
    except (OSError, ValueError):
        pass
    destino.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
    print(f"✅ plano del {estado['fecha']}: {len(lotes)} lotes · libres {conteo['libre']} · "
          f"separados {conteo['separado']} · vendidos {conteo['vendido']} → {salida / 'datos' / 'lotes.json'}")


if __name__ == "__main__":
    sys.exit(main())
