#!/usr/bin/env python3
"""Genera la foto del ENTORNO (Sentinel-2, 10 m) que el mapa muestra de lejos.

  public/entorno/sentinel2.webp  la foto recortada (con transparencia en los huecos y el borde) a la caja de config/mapas.json (entorno.caja)
  config/mapas.json              entorno.fecha_desde / fecha_hasta / escenas (lo que se usó)

Por qué así (ver la nota "Referentes - mapa de lotes", 8-dic):
- Los datos Sentinel son libres también para uso comercial, con la atribución "Contains modified Copernicus
  Sentinel data <año>" (aviso legal de la ESA). Mosaicos "listos" de terceros (EOX) NO: traen su licencia.
- Una imagen estática (fuente "image" de MapLibre) no necesita servidor: la web sigue estática en Render.
- En esta costa casi nunca hay un día despejado sobre 15 km: en un mes, 2 de 10 pasadas salieron limpias sobre
  el proyecto. Por eso se COMBINAN varias pasadas: en cada píxel se toman solo los valores que la capa de
  clasificación (SCL) da por limpios. La pasada MÁS NÍTIDA es la base (la neblina fina que la SCL no ve sobre el
  desierto baja la nitidez: pasó con la del 18-nov) y las demás solo rellenan sus huecos.
- Fuente: Microsoft Planetary Computer (STAC y API de datos), sin cuenta ni GDAL. Solo GET/POST de lectura.

Uso:
  python3 -I scripts/sentinel.py                 # últimos 40 días
  python3 -I scripts/sentinel.py --dias 60       # ventana más larga (invierno, con neblina)
  python3 -I scripts/sentinel.py --solo-ver      # lista las pasadas y su % limpio, sin generar nada

Después: mirar public/entorno/sentinel2.webp (y la captura del mapa) ANTES de publicar. Publicar es de ekz.
"""
import argparse
import ast
import io
import json
import struct
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

RAIZ = Path(__file__).resolve().parent.parent
CONFIG = RAIZ / "config" / "mapas.json"
SALIDA = RAIZ / "public" / "entorno" / "sentinel2.webp"
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
DATOS = "https://planetarycomputer.microsoft.com/api/data/v1/item/bbox"
COLECCION = "sentinel-2-l2a"
# SCL que NO se usan: 0 sin dato, 1 saturado, 3 sombra de nube, 8 nube media, 9 nube alta, 10 cirro
SCL_MALOS = {0, 1, 3, 8, 9, 10}
METROS_PIXEL = 10          # la resolución de Sentinel-2 en color natural
MAX_KB = 400               # criterio de la ficha
MIN_LIMPIO = 0.2           # una pasada con menos del 20 % limpio no aporta: se salta


def pedir(url, cuerpo=None, intentos=3):
    for n in range(intentos):
        try:
            req = urllib.request.Request(url, data=cuerpo, headers={"Content-Type": "application/json", "User-Agent": "alba-web/sentinel"})
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except Exception as e:  # la API a veces tarda o corta: se reintenta
            if n == intentos - 1:
                raise
            print(f"  (reintento por {e})", file=sys.stderr)
            time.sleep(3 * (n + 1))


def tamano(caja):
    """Ancho y alto en píxeles para ~10 m por píxel en esta latitud."""
    oeste, sur, este, norte = caja
    lat = (sur + norte) / 2
    import math
    ancho_m = (este - oeste) * 111_320 * math.cos(math.radians(lat))
    alto_m = (norte - sur) * 110_574
    return round(ancho_m / METROS_PIXEL), round(alto_m / METROS_PIXEL)


def pasadas(caja, dias):
    hasta = datetime.now(timezone.utc)
    desde = hasta - timedelta(days=dias)
    cuerpo = {"collections": [COLECCION], "bbox": caja, "limit": 100,
              "datetime": f"{desde:%Y-%m-%dT00:00:00Z}/{hasta:%Y-%m-%dT23:59:59Z}",
              "sortby": [{"field": "datetime", "direction": "desc"}],
              "fields": {"include": ["id", "properties.datetime"], "exclude": ["assets", "links", "geometry"]}}
    return json.loads(pedir(STAC, json.dumps(cuerpo).encode()))["features"]


def scl(caja, item, ancho, alto):
    """La clasificación de cada píxel (bytes) y su máscara de 'hay dato' (bytes), al tamaño pedido."""
    b = ",".join(str(v) for v in caja)
    d = pedir(f"{DATOS}/{b}/{ancho}x{alto}.npy?collection={COLECCION}&item={item}&assets=SCL&resampling=nearest")
    hl = struct.unpack("<H", d[8:10])[0]
    forma = ast.literal_eval(d[10:10 + hl].decode())["shape"]
    assert forma == (2, alto, ancho), forma
    px = d[10 + hl:]
    return px[:ancho * alto], px[ancho * alto:]


def color(caja, item, ancho, alto):
    b = ",".join(str(v) for v in caja)
    d = pedir(f"{DATOS}/{b}/{ancho}x{alto}.png?collection={COLECCION}&item={item}"
              "&assets=visual&asset_bidx=visual%7C1,2,3&nodata=0")
    return Image.open(io.BytesIO(d)).convert("RGB").tobytes()


def nitidez(rgb, malo, ancho, alto):
    """Cuánto cambia el rojo entre vecinos, solo en píxeles limpios: la neblina borra los bordes y la baja."""
    total = cuenta = 0
    for y in range(0, alto, 3):
        fila = y * ancho
        for x in range(0, ancho - 1, 3):
            p = fila + x
            if not malo[p] and not malo[p + 1]:
                total += abs(rgb[p * 3] - rgb[(p + 1) * 3])
                cuenta += 1
    return total / cuenta if cuenta else 0.0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dias", type=int, default=40)
    ap.add_argument("--solo-ver", action="store_true")
    a = ap.parse_args()

    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    caja = cfg["entorno"]["caja"]
    ancho, alto = tamano(caja)
    n = ancho * alto
    print(f"Caja {caja} → {ancho}×{alto} px (~{METROS_PIXEL} m por píxel). Pasadas de los últimos {a.dias} días:")

    elegidas = []   # (fecha, id, scl, mascara) de las que aportan, de la más nueva a la más vieja
    vistas = set()
    for f in pasadas(caja, a.dias):
        item = f["id"]
        dia = f["properties"]["datetime"][:10]
        if dia in vistas:   # el mismo día en el otro cuadrante del satélite: ya está
            continue
        clase, mascara = scl(caja, item, ancho, alto)
        cubre = sum(1 for m in mascara if m) / n
        limpio = sum(1 for c, m in zip(clase, mascara) if m and c not in SCL_MALOS) / n
        nota = ""
        if cubre < 0.99:
            nota = "no cubre toda la caja: se salta"
        elif limpio < MIN_LIMPIO:
            nota = "casi todo nube: se salta"
        else:
            elegidas.append((dia, item, clase, mascara))
            vistas.add(dia)
        print(f"  {dia}  {item.split('_')[4]}  cubre {cubre:4.0%}  limpio {limpio:4.0%}  {nota}")

    if a.solo_ver:
        return
    if not elegidas:
        sys.exit("Ninguna pasada útil en la ventana: probar con --dias más largo.")

    # 1) Cada pasada: su foto y su máscara de "malo" (nube, sombra, sin dato), agrandada 2 px para no arrastrar
    #    el borde de las nubes (la SCL tiene píxeles de 20 m y deja halos).
    print(f"Combinando {len(elegidas)} pasadas…")
    capas = []
    for dia, item, clase, mascara in elegidas:
        rgb = color(caja, item, ancho, alto)
        malo = Image.frombytes("L", (ancho, alto), bytes(0 if (m and c not in SCL_MALOS) else 255 for c, m in zip(clase, mascara)))
        malo = malo.filter(ImageFilter.MaxFilter(5)).tobytes()
        capas.append({"dia": dia, "item": item, "rgb": rgb, "malo": malo, "nitidez": nitidez(rgb, malo, ancho, alto)})
    # 2) La más nítida es la BASE; las demás solo rellenan sus huecos, en orden de nitidez. Así casi toda la foto
    #    es de un solo día (sin "parchado"). La mediana se probó y mezclaba neblina de varias fechas (8-dic).
    capas.sort(key=lambda c: c["nitidez"], reverse=True)
    for c in capas:
        print(f"  nitidez {c['nitidez']:5.2f}  {c['dia']}")
    # Se pinta de la peor a la mejor: cada pasada tapa a las anteriores solo donde está limpia, con el borde de su
    # máscara difuminado (sin escalones entre fechas). Lo que ninguna cubre queda transparente: se ve la de Esri.
    lienzo = Image.new("RGBA", (ancho, alto), (0, 0, 0, 0))
    cubierto = Image.new("L", (ancho, alto), 0)      # dónde ya pintó una pasada mejor (para contar aportes)
    aporte = {}
    for c in reversed(capas):
        limpio = ImageChops.invert(Image.frombytes("L", (ancho, alto), c["malo"]))
        capa = Image.frombytes("RGB", (ancho, alto), c["rgb"]).convert("RGBA")
        capa.putalpha(limpio.filter(ImageFilter.GaussianBlur(3)))
        lienzo = Image.alpha_composite(lienzo, capa)
    for c in capas:   # aporte: lo limpio de cada una que no tapó otra mejor
        limpio = ImageChops.invert(Image.frombytes("L", (ancho, alto), c["malo"]))
        propio = ImageChops.subtract(limpio, cubierto)
        aporte[c["dia"]] = sum(1 for v in propio.tobytes() if v > 127)
        cubierto = ImageChops.lighter(cubierto, limpio)
    huecos = sum(1 for v in cubierto.tobytes() if v < 128) / n
    # Borde del recuadro difuminado (60 px): no se nota la línea donde vuelve la foto de Esri
    F = 60
    borde = Image.new("L", (ancho, alto), 0)
    pb = borde.load()
    for y in range(alto):
        for x in range(ancho):
            pb[x, y] = min(255, 255 * min(x, y, ancho - 1 - x, alto - 1 - y) // F)
    img = lienzo
    img.putalpha(ImageChops.multiply(lienzo.getchannel("A"), borde))

    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    for calidad in (82, 76, 70, 64, 58):
        img.save(SALIDA, "WEBP", quality=calidad, alpha_quality=60, method=6)
        kb = SALIDA.stat().st_size / 1024
        if kb <= MAX_KB:
            break
    usadas = [c for c in capas if aporte[c["dia"]]]
    fechas = sorted(c["dia"] for c in usadas)
    base = capas[0]["dia"]
    print(f"Listo: {SALIDA.relative_to(RAIZ)} ({kb:.0f} KB, calidad {calidad}). Base {base} "
          f"({aporte[base] / n:.0%}); huecos transparentes {huecos:.1%}.")
    for c in usadas:
        print(f"  {c['dia']}: {aporte[c['dia']] / n:.1%} de la foto")

    ent = cfg["entorno"]
    ent.pop("fecha", None)
    ent.pop("escena", None)
    ent["imagen"] = "/entorno/sentinel2.webp"
    ent["fecha_base"] = base
    ent["fecha_desde"], ent["fecha_hasta"] = fechas[0], fechas[-1]
    ent["escenas"] = [c["item"] for c in usadas]
    # el texto oficial del aviso legal de la ESA (corto: en el celular los créditos van en 2 líneas)
    ent["atribucion"] = f"Contains modified Copernicus Sentinel data {fechas[-1][:4]}"
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"config/mapas.json: entorno del {fechas[0]} al {fechas[-1]} ({len(fechas)} pasadas).")


if __name__ == "__main__":
    main()
