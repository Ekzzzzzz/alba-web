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
import math
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageChops

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
MOSTRADOR_EXTRA = int(os.environ.get("MOSTRADOR_EXTRA", "2000"))
# Lotes de NOVA con inicial de S/ 3 000 y 48 cuotas (base de conocimiento, 14-nov): A-16 a 19, I-21 a 28, I-30 a 38, S-1 a 4
PLAN_48 = {f"A-{n}" for n in range(16, 20)} | {f"I-{n}" for n in list(range(21, 29)) + list(range(30, 39))} | {f"S-{n}" for n in range(1, 5)}
LISTA_PLAN_48 = 26000      # contado de lista de esos lotes (3 000 + 12 × 1 917); al público va + MOSTRADOR_EXTRA
PLANO_JSON = AQUI / "leer_plano" / "lotes-plano.json"
ANCHO_RENDER = 5000        # las cajas están medidas sobre el plano renderizado a 5000 px
MAPA = (0, 440, 4560, 3030)  # zona de lotes dentro del plano (lo demás es leyenda y rótulo)
BORRAR = [(3080, 440, 4560, 820), (4140, 820, 4560, 1660), (0, 440, 960, 830)]
ANCHO_WEB = 2600           # ancho de la imagen que baja el navegador

GEO = None  # se llena en main() con la georreferencia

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


def georreferencia():
    """→ función (x, y) del render de 5000 px → (lon, lat), y el rumbo del 'arriba' del plano (grados)."""
    g = json.loads((AQUI / "geo" / "georef.json").read_text())
    a, b = g["a"], g["b"]
    (ax, ay), (alat, alon) = g["ancla_px"], g["ancla_latlon"]
    m_lat = 111320.0
    m_lon = 111320.0 * math.cos(math.radians(alat))

    def a_lonlat(x, y):
        dx, dy = x - ax, -(y - ay)
        este, norte = a * dx - b * dy, b * dx + a * dy
        return [round(alon + este / m_lon, 7), round(alat + norte / m_lat, 7)]

    rumbo = math.degrees(math.atan2(-b, a)) % 360   # dirección real del "arriba" del plano
    return a_lonlat, rumbo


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
        if GEO:
            # 1 px de margen hacia adentro, para que los lotes vecinos no se toquen
            item["poly"] = [GEO(x0 + 1, y0 + 1), GEO(x1 - 1, y0 + 1), GEO(x1 - 1, y1 - 1), GEO(x0 + 1, y1 - 1)]
            item["c"] = GEO((x0 + x1) / 2, (y0 + y1) / 2)
        if datos:
            item["m2"] = datos.get("m2")
            item["tipo"] = tipo_de(datos.get("ubicacion", ""))
            item["ubicacion"] = datos.get("ubicacion", "").title().replace("Esq /", "Esquina /").replace("Av.", "Av.")
            if datos.get("contado"):
                item["precio"] = int(datos["contado"]) + MOSTRADOR_EXTRA
            item["plan48"] = lote in PLAN_48
        salida.append(item)
    return salida


def armar_lotes_plano(plano, libres, escala):
    """Todos los lotes del PDF (leer_plano/): blanco = disponible; rojo, amarillo y verde = no disponible (gris)."""
    dx, dy, f = escala
    salida, sin_nombre = [], 0
    for x in plano["lotes"]:
        xs = [p[0] for p in x["esq"]]; ys = [p[1] for p in x["esq"]]
        cx, cy = sum(xs) / 4, sum(ys) / 4
        if any(b0 <= cx <= b2 and b1 <= cy <= b3 for b0, b1, b2, b3 in BORRAR):
            continue   # celdas del recuadro de ubicación o de las fotos: no son lotes
        if x["id"] and not x["por_confirmar"]:
            lid, nombre = x["id"], str(x["num"])
        else:
            sin_nombre += 1; lid, nombre = f"{x['mz']}-x{sin_nombre}", ""
        libre = x["estado_pdf"] == "libre"
        item = {"id": lid, "mz": x["mz"], "lote": nombre, "estado": "libre" if libre else "vendido", "zona": zona_de(lid),
                "caja": [round((min(xs) - dx) * f, 1), round((min(ys) - dy) * f, 1), round((max(xs) - min(xs)) * f, 1),
                         round((max(ys) - min(ys)) * f, 1)],
                "m2": x["area"], "frente": x["frente"], "fondo": x["fondo"], "medidas_exactas": x["exactas"]}
        if GEO:
            item["poly"] = [GEO(px, py) for px, py in x["esq"]]
            item["c"] = GEO(sum(xs) / 4, sum(ys) / 4)
        if libre:
            datos = libres.get(lid, {})
            if datos.get("contado"):
                item["precio"] = int(datos["contado"]) + MOSTRADOR_EXTRA
                item["tipo"] = tipo_de(datos.get("ubicacion", ""))
                item["ubicacion"] = datos.get("ubicacion", "").title().replace("Esq /", "Esquina /")
            elif lid in PLAN_48:
                item["precio"] = LISTA_PLAN_48 + MOSTRADOR_EXTRA
                item["tipo"] = "Calle"
            item["plan48"] = lid in PLAN_48
        salida.append(item)
    return salida


def imagen_base(pdf, destino):
    """El plano oficial en gris claro (los colores los pone la web). → (ancho, alto)."""
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "plano"
        subprocess.run(["pdftoppm", "-scale-to-x", str(ANCHO_RENDER), "-scale-to-y", "-1", "-singlefile", "-png",
                        str(pdf), str(base)], check=True)
        img = Image.open(str(base) + ".png").convert("RGB").crop(MAPA)
    # Sobre el satélite solo se dejan las líneas y los textos: lo claro (fondos, lotes) se vuelve transparente
    gris = img.convert("L")
    alfa = gris.point(lambda v: max(0, min(255, int((232 - v) * 2.4))))
    # los rellenos de color del PDF (estados de NOVA, parques) se dejan apenas insinuados; líneas y textos, firmes
    r, g, b = img.split()
    sat = ImageChops.subtract(ImageChops.lighter(ImageChops.lighter(r, g), b), ImageChops.darker(ImageChops.darker(r, g), b))
    suave = sat.point(lambda v: 64 if v > 55 else 255)   # 25 % de opacidad donde hay color
    alfa = ImageChops.multiply(alfa, suave)
    # fuera del mapa: las fotos del pórtico y del óvalo, el recuadro de ubicación y el logo (coordenadas del render)
    for x0, y0, x1, y1 in BORRAR:
        alfa.paste(0, (x0 - MAPA[0], y0 - MAPA[1], x1 - MAPA[0], y1 - MAPA[1]))
    capa = Image.new("RGBA", img.size, (24, 40, 40, 0))
    capa.putalpha(alfa)
    f = ANCHO_WEB / capa.width
    web = capa.resize((ANCHO_WEB, round(capa.height * f)), Image.LANCZOS)
    web.save(destino, "WEBP", quality=68, alpha_quality=60, method=6)
    return web.width, web.height, f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vigente", default=str(Path.home() / "Alba Inversiones/Agente/vigente"))
    ap.add_argument("--planos", default=str(Path.home() / "Alba Inversiones/Planos"))
    ap.add_argument("--salida", default=str(RAIZ / "public"))
    ap.add_argument("--sin-imagen", action="store_true", help="no regenerar plano.webp (pruebas)")
    ap.add_argument("--solo-urbania", action="store_true", help="solo los 170 lotes de Urbania (cajas), sin leer_plano")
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
    global GEO
    GEO, rumbo = georreferencia()
    if PLANO_JSON.exists() and not a.solo_urbania:
        lotes = armar_lotes_plano(json.loads(PLANO_JSON.read_text()), libres, (MAPA[0], MAPA[1], f))
    else:
        lotes = armar_lotes(estado, libres, cajas, (MAPA[0], MAPA[1], f))
    x0, y0, x1, y1 = MAPA
    geo = {"plano": [GEO(x0, y0), GEO(x1, y0), GEO(x1, y1), GEO(x0, y1)], "rumbo": round(rumbo, 1),
           "centro": GEO(*json.loads((AQUI / "geo" / "georef.json").read_text())["ancla_px"])}
    conteo = {e: sum(1 for l in lotes if l["estado"] == e) for e in ("libre", "separado", "vendido")}
    datos = {"plano_fecha": estado["fecha"], "generado": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
             "imagen": {"archivo": "plano.webp", "ancho": ancho, "alto": alto}, "geo": geo, "conteo": conteo, "lotes": lotes}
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
