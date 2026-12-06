#!/usr/bin/env python3
"""Genera los datos PÚBLICOS de la web a partir del plano PDF y de la lista de precios.

  public/datos/lotes.json   los 623 lotes: polígono, estado (disponible / no disponible), m², medidas y,
                            si está disponible, el precio de MOSTRADOR al contado y sus planes en cuotas
  public/datos/mapa.json    la maqueta: manzanas con su vereda, parques, óvalo, calles, palmeras, árboles y postes
  scripts/plano/informe.md  qué cambió respecto de los datos anteriores (para que ekz apruebe el commit)

Cómo funciona (ver scripts/plano/README.md):
- La geometría NO se vuelve a leer: está verificada en scripts/plano/catastro.json. Cada día solo cambia el estado,
  que el PDF trae como rectángulos de color VECTORIALES (rojo vendido, amarillo inicial, verde reservado).
- Si el dibujo de lotes del PDF cambió (otra huella), se detiene: hay que revisar el catastro antes de publicar.

Uso:
  python3 -I scripts/generar_datos.py                  # el plano vigente (~/Alba Inversiones/Agente/vigente) y el Excel
  python3 -I scripts/generar_datos.py --pdf PLANO.pdf --excel PRECIOS.xlsx [--fecha AAAA-MM-DD] [--salida public]

Reglas del negocio:
- Precio público = precio de lista + MOSTRADOR_EXTRA (S/ 2 000), al contado y en el total de cada plan en cuotas
  (la cuota se recalcula con la misma inicial). El precio de lista es el piso: nunca sale de este script.
- Vendido, inicial y reservado se publican igual: "no disponible" (decisión de ekz, 5-dic).
"""
import argparse
import datetime as dt
import json
import math
import os
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
PLANO = AQUI / "plano"
sys.path.insert(0, str(PLANO))
from estado_pdf import estado_de, huella_dibujo, marcas   # noqa: E402
from precios import leer_excel                            # noqa: E402

MOSTRADOR_EXTRA = int(os.environ.get("MOSTRADOR_EXTRA", "2000"))
BASE = Path.home() / "Alba Inversiones"
EXCEL = BASE / "Precios" / "LISTA DE PRECIO LAS PALMERAS.xlsx"


class DibujoCambiado(Exception):
    pass


def georreferencia():
    """→ función (x, y) del render de 5000 px → [lon, lat], y el rumbo del 'arriba' del plano (grados)."""
    g = json.loads((PLANO / "georef.json").read_text())
    a, b = g["a"], g["b"]
    (ax, ay), (alat, alon) = g["ancla_px"], g["ancla_latlon"]
    m_lat = 111320.0
    m_lon = 111320.0 * math.cos(math.radians(alat))

    def a_lonlat(x, y):
        dx, dy = x - ax, -(y - ay)
        este, norte = a * dx - b * dy, b * dx + a * dy
        return [round(alon + este / m_lon, 7), round(alat + norte / m_lat, 7)]

    return a_lonlat, round(math.degrees(math.atan2(-b, a)) % 360, 2)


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


def ubicacion_bonita(u):
    """'ESQ / FRENTE AL PARQUE' → 'Esquina · frente al parque'; 'AV. OVALO' → 'Óvalo'."""
    t = re.sub(r"\s*/\s*", " · ", u.strip()).title()
    t = re.sub(r"\bEsq\b\.?", "Esquina", t)
    t = re.sub(r"\bAv\b\.?", "Av.", t)
    t = t.replace("Av. Ovalo", "Óvalo").replace("Ovalo", "Óvalo")
    t = t.replace("Frente Al Parque", "frente al parque").replace("Frente A Otros Usos", "frente a Otros usos")
    t = re.sub(r"^Esquina · Calle$", "Esquina", t)
    return t[0].upper() + t[1:]


def precio_publico(fila):
    """Precio de MOSTRADOR (lista + extra) al contado y por plan: el total de cada plan sube lo mismo y la cuota se
    recalcula con la misma inicial, redondeada al sol (como en la lista, donde la de 12 meses de S/ 26 000 es 1 916,67)."""
    contado = round(fila["contado"]) + MOSTRADOR_EXTRA
    planes = []
    for meses, p in sorted(fila["planes"].items()):
        inicial, total = round(p["inicial"]), round(p["total"]) + MOSTRADOR_EXTRA
        planes.append([meses, inicial, round((total - inicial) / meses), total])
    return contado, planes


def anillo_cerrado(pts, geo):
    r = [geo(x, y) for x, y in pts]
    return r + [r[0]]


def circulo(cx, cy, r, geo, n=72):
    return anillo_cerrado([(cx + r * math.cos(2 * math.pi * k / n), cy + r * math.sin(2 * math.pi * k / n)) for k in range(n)], geo)


def casco(pts):
    pts = sorted(set(map(tuple, pts)))
    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def centro_caja(pts):
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


# Pórtico de ingreso, armado con cajas según la foto del PDF (medidas aproximadas, en metros).
# u: a lo ancho de la avenida (+ hacia la Mz D); v: a lo largo (+ hacia afuera, la Av. El Sol). Cajas: u0, u1, v0, v1, base, alto, color.
PORTICO = [
    (-13.0, -10.4, -0.3, 0.3, 0, 2.6, "#c9c5bd"), (10.4, 13.0, -0.3, 0.3, 0, 2.6, "#c9c5bd"),        # muros bajos
    (-11.0, -8.0, -1.3, 1.3, 0, 3.8, "#bdb9b1"), (8.0, 11.0, -1.3, 1.3, 0, 3.8, "#bdb9b1"),          # casetas
    (-10.4, -8.6, -0.8, 0.8, 0, 7.6, "#b4b0a8"), (8.6, 10.4, -0.8, 0.8, 0, 7.6, "#b4b0a8"),          # torres
    (-10.4, 10.4, -0.8, 0.8, 6.6, 7.6, "#b4b0a8"),                                                    # viga
    (-1.6, 1.6, -0.5, 0.5, 0, 7.6, "#c2beb6"),                                                        # pilar central
    (-1.15, 1.15, 0.5, 0.56, 2.6, 5.8, "#2f9a43"),                                                    # logo
    (-8.0, -1.6, -0.06, 0.06, 0, 2.3, "#2a2e33"), (1.6, 8.0, -0.06, 0.06, 0, 2.3, "#2a2e33"),       # rejas
    (-2.6, 2.6, 0.6, 3.4, 0, 0.45, "#4f9a3c"),                                                       # jardinera
]


def portico(cat, geo, f):
    cx, cy = cat["portico"]["c"]
    k = 1 / cat["m_px"]   # px por metro
    for u0, u1, v0, v1, base, alto, color in PORTICO:
        pts = [(cx + u * k, cy + v * k) for u, v in ((u0, v0), (u1, v0), (u1, v1), (u0, v1))]
        f("portico", "Polygon", [anillo_cerrado(pts, geo)], base=base, alto=alto, color=color)
    for u, v in ((-14.5, 4), (14.5, 4), (-16, 12), (16, 12)):
        f("palmera", "Point", geo(cx + u * k, cy + v * k), grande=1)


def armar_mapa(cat, geo):
    """La maqueta en GeoJSON (una sola colección; la propiedad 'capa' dice qué es cada cosa)."""
    F = []
    def f(capa, geom, coords, **props):
        F.append({"type": "Feature", "properties": {"capa": capa, **props}, "geometry": {"type": geom, "coordinates": coords}})
    # suelo de la urbanización: el casco de todo, con media calle de margen
    todo = [q for rs in cat["manzanas"].values() for r in rs for q in r] + [q for p in cat["parques"].values() for q in p] \
        + [q for p in cat["otros"].values() for q in p]
    m = 48
    borde = casco([(x + dx * m, y + dy * m) for x, y in todo for dx, dy in
                   ((1, 0), (-1, 0), (0, 1), (0, -1), (0.7, 0.7), (-0.7, 0.7), (0.7, -0.7), (-0.7, -0.7))])
    f("suelo", "Polygon", [anillo_cerrado(borde, geo)])
    for nombre, p in cat["otros"].items():
        f("otro", "Polygon", [anillo_cerrado(p, geo)], nombre=nombre)
    for mz, anillos in sorted(cat["manzanas"].items()):
        for r in anillos:
            f("manzana", "Polygon", [anillo_cerrado(r, geo)], mz=mz)
    for nombre, p in cat["parques"].items():
        f("parque", "Polygon", [anillo_cerrado(p, geo)], nombre=nombre)
    o = cat["ovalo"]
    f("ovalo-anillo", "Polygon", [circulo(*o["c"], o["r_sardinel"], geo)])
    f("ovalo-cesped", "Polygon", [circulo(*o["c"], o["r_cesped"], geo)])
    for x0, y0, x1, y1 in cat["bermas"]:
        f("berma", "Polygon", [anillo_cerrado([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], geo)])
    for nombre, (a, b) in cat["calles"].items():
        f("calle", "LineString", [geo(*a), geo(*b)], nombre=nombre.strip())
    # nombres: manzanas (al centro de sus lotes), parques y otros usos
    por_mz = {}
    for l in cat["lotes"].values():
        por_mz.setdefault(l["mz"], []).extend(l["poly"])
    for mz, pts in sorted(por_mz.items()):
        # al centro del lote más cercano al centro de la manzana (en manzanas en L o diagonales, el centro cae afuera)
        cx, cy = centro_caja(pts)
        centros = [centro_caja(l["poly"]) for l in cat["lotes"].values() if l["mz"] == mz]
        f("nombre-mz", "Point", geo(*min(centros, key=lambda c: (c[0] - cx) ** 2 + (c[1] - cy) ** 2)), mz=mz)
    for nombre, p in cat["parques"].items():
        xs = [q[0] for q in p]; ys = [q[1] for q in p]
        f("nombre-lugar", "Point", geo(sum(xs) / len(xs), sum(ys) / len(ys)), nombre=nombre)
    for nombre, p in cat["otros"].items():
        f("nombre-lugar", "Point", geo(*centro_caja(p)), nombre=nombre)
    # 3D: palmeras, árboles y postes (la web arma las formas)
    for x, y in cat.get("palmeras", []):
        f("palmera", "Point", geo(x, y))
    for x, y, tipo in cat.get("arboles", []):
        f("arbol", "Point", geo(x, y), tipo=tipo)
    for x, y in cat.get("postes", []):
        f("poste", "Point", geo(x, y))
    portico(cat, geo, f)
    lugares = [{"nombre": "Pórtico de ingreso", "c": geo(*cat["portico"]["c"])}, {"nombre": "Óvalo central", "c": geo(*o["c"])}]
    lugares += [{"nombre": n, "c": geo(*centro_caja(p))} for n, p in sorted(cat["parques"].items())]
    return {"type": "FeatureCollection", "features": F}, lugares, borde


def leer_estados(cat, pdf):
    huella = huella_dibujo(pdf)
    if huella != cat["dibujo_sha256"]:
        raise DibujoCambiado(f"El dibujo de lotes de {Path(pdf).name} no es el del catastro (huella distinta). "
                             "Hay que revisar scripts/plano/catastro.json antes de publicar.")
    m, info = marcas(pdf)
    if not info["leyenda"] or not m:
        raise DibujoCambiado(f"No encontré la leyenda o las marcas de color en {Path(pdf).name}.")
    return {k: estado_de(l["poly"], m)[0] for k, l in cat["lotes"].items()}, info


def armar_lotes(cat, estados, filas, geo):
    lista = {f"{r['mz']}-{r['lote']}": r for r in filas}
    lotes, sin_precio = [], []
    for k, l in cat["lotes"].items():
        libre = estados[k] == "libre"
        item = {"id": k, "mz": l["mz"], "lote": str(l["n"]), "estado": "libre" if libre else "no-disponible",
                "m2": l["m2"]}
        if l["frente"]:
            item["frente"], item["fondo"] = l["frente"], l["fondo"]
        fila = lista.get(k)
        if fila and fila.get("ubic"):
            item["tipo"] = tipo_de(fila["ubic"])
            item["ubicacion"] = ubicacion_bonita(fila["ubic"])
        if libre:
            if fila and fila.get("contado"):
                item["precio"], item["planes"] = precio_publico(fila)
            else:
                sin_precio.append(k)
        item["c"] = geo(*centro_caja(l["poly"]))
        item["poly"] = [geo(x, y) for x, y in l["poly"]]
        lotes.append(item)
    return lotes, sin_precio


def informe(previo, nuevo, sin_precio, info, pdf):
    """Qué cambió respecto de la versión anterior (texto para el commit y para ekz)."""
    antes = {l["id"]: l for l in (previo or {}).get("lotes", [])}
    vendidos = sorted(l["id"] for l in nuevo["lotes"]
                      if l["estado"] != "libre" and antes.get(l["id"], {}).get("estado") == "libre")
    liberados = sorted(l["id"] for l in nuevo["lotes"]
                       if l["estado"] == "libre" and l["id"] in antes and antes[l["id"]]["estado"] != "libre")
    precio = sorted(l["id"] for l in nuevo["lotes"] if l.get("precio") and antes.get(l["id"], {}).get("precio")
                    and antes[l["id"]]["precio"] != l["precio"])
    c = nuevo["conteo"]
    lineas = [f"# Plano del {nuevo['plano_fecha']}", "",
              f"- Archivo: {Path(pdf).name}",
              f"- Lotes: {len(nuevo['lotes'])} · disponibles {c['libre']} · no disponibles {c['no-disponible']}",
              f"- Marcas leídas del PDF: {', '.join(f'{k} {v}' for k, v in sorted(info['marcas'].items()))}",
              "", "## Cambios desde los datos anteriores" + ("" if previo else " (no había datos anteriores)"),
              f"- Ya no disponibles ({len(vendidos)}): {', '.join(vendidos) or 'ninguno'}",
              f"- ⚠️ Vuelven a estar disponibles ({len(liberados)}): {', '.join(liberados) or 'ninguno'}",
              f"- ⚠️ Precio distinto ({len(precio)}): {', '.join(precio) or 'ninguno'}",
              f"- ⚠️ Disponibles sin precio en el Excel ({len(sin_precio)}): {', '.join(sin_precio) or 'ninguno'}"]
    return "\n".join(lineas) + "\n", bool(liberados or precio or sin_precio)


def plano_vigente():
    e = json.loads((BASE / "Agente" / "vigente" / "estado.json").read_text())
    return BASE / "Planos" / e["plano"], e["fecha"]


def fecha_de(nombre):
    m = re.search(r"(\d{1,2})-(\d{1,2})-(\d{4})", nombre)
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else dt.date.today().isoformat()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf")
    ap.add_argument("--excel", default=str(EXCEL))
    ap.add_argument("--fecha")
    ap.add_argument("--salida", default=str(RAIZ / "public"))
    a = ap.parse_args()
    if a.pdf:
        pdf, fecha = Path(a.pdf), a.fecha or fecha_de(Path(a.pdf).name)
    else:
        pdf, fecha = plano_vigente()
    cat = json.loads((PLANO / "catastro.json").read_text())
    geo, rumbo = georreferencia()
    try:
        estados, info = leer_estados(cat, pdf)
    except DibujoCambiado as e:
        print(f"❌ {e}")
        return 3
    lotes, sin_precio = armar_lotes(cat, estados, leer_excel(a.excel), geo)
    mapa, lugares, borde = armar_mapa(cat, geo)
    xs = [p[0] for p in borde]; ys = [p[1] for p in borde]
    datos = {
        "plano_fecha": fecha,
        "generado": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "geo": {"rumbo": rumbo, "centro": geo(*cat["ovalo"]["c"]),
                # esquinas del rectángulo del proyecto (en el sentido del plano), para encuadrar la vista
                "caja": [geo(min(xs), min(ys)), geo(max(xs), min(ys)), geo(max(xs), max(ys)), geo(min(xs), max(ys))]},
        "conteo": {"libre": sum(1 for l in lotes if l["estado"] == "libre"),
                   "no-disponible": sum(1 for l in lotes if l["estado"] != "libre")},
        "lugares": lugares,
        "lotes": lotes,
    }
    salida = Path(a.salida) / "datos"
    salida.mkdir(parents=True, exist_ok=True)
    destino = salida / "lotes.json"
    try:
        previo = json.loads(destino.read_text())
    except (OSError, ValueError):
        previo = None
    texto, revisar = informe(previo, datos, sin_precio, info, pdf)
    (salida / "mapa.json").write_text(json.dumps(mapa, ensure_ascii=False, separators=(",", ":")))
    if previo and {k: v for k, v in previo.items() if k != "generado"} == {k: v for k, v in datos.items() if k != "generado"}:
        print(f"= sin cambios (plano del {fecha})")
        return 0
    destino.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
    (PLANO / "informe.md").write_text(texto)
    print(texto + ("\n⚠️ Hay cambios que conviene revisar antes de publicar." if revisar else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
