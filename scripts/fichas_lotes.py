#!/usr/bin/env python3
"""
Ficha de cada lote para compartir por WhatsApp (public/fichas/<id>.jpg, 1200 × 630).

Cuando alguien toca "Agendar visita" o "Compartir", el mensaje lleva el enlace del lote (/lote/Z-7/) y WhatsApp
muestra esta imagen como vista previa: el plano con el lote resaltado y, al lado, la manzana, el número, el área y
las medidas. Así el cliente y la asesora ven de qué lote se habla sin tener que descifrar códigos.

No lleva precio ni estado: cambian a diario y WhatsApp guarda la vista previa por mucho tiempo. Solo cambia si cambia
el catastro (el dibujo del plano) o los datos fijos del lote: entonces se vuelve a correr.

Uso:  python3 -I scripts/fichas_lotes.py [--solo Z-7,Y-1] [--salida DIR]
Pide: Pillow y la fuente Noto Sans (en Fedora: /usr/share/fonts/google-noto-vf/NotoSans[wght].ttf).
"""
import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
FUENTE = Path("/usr/share/fonts/google-noto-vf/NotoSans[wght].ttf")
ANCHO, ALTO = 1200, 630
MAPA_ANCHO = 730                  # el plano ocupa la izquierda; el panel de Alba, la derecha
S = 2                             # se dibuja al doble y se reduce: bordes suaves
METROS_VISIBLES = 115             # ancho del plano en metros (unos 6 lotes de 8 m de frente a cada lado)

# la misma paleta de la web (src/mapa.ts)
C = {
    "fondo": "#e8e2d4", "calle": "#8f8b84", "vereda": "#ebe6dc", "sardinel": "#f2c94c", "pasto": "#6fae3e",
    "flores": "#d6496f", "otro": "#dcd6c9", "lote": "#f7f4ee", "lote_borde": "#d3ccbd", "numero": "#7a837f",
    "elegido": "#22c55e", "elegido_borde": "#0b5e2b", "arbol": "#3f8f3a", "arbol2": "#5aa646", "panel": "#0f2a29",
    "verde_claro": "#86efac", "texto_suave": "#a9c2ba", "nombre_calle": "#ffffff",
}


def fuente(tam: int, peso: str = "Regular") -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FUENTE), tam * S)
    f.set_variation_by_name(peso)
    return f


class Proyeccion:
    """lon/lat → píxeles de la imagen, con el mismo giro que la web (el rumbo del plano oficial)"""

    def __init__(self, centro, rumbo, m_px):
        self.lon0, self.lat0 = centro
        self.kx = 111320 * math.cos(math.radians(self.lat0))
        self.ky = 110574
        b = math.radians(rumbo)
        self.cos, self.sin = math.cos(b), math.sin(b)
        self.m_px = m_px

    def __call__(self, p):
        e = (p[0] - self.lon0) * self.kx
        n = (p[1] - self.lat0) * self.ky
        x = e * self.cos - n * self.sin
        y = e * self.sin + n * self.cos
        return (MAPA_ANCHO / 2 + x / self.m_px) * S, (ALTO / 2 - y / self.m_px) * S


def anillos(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    if geom["type"] == "MultiPolygon":
        return geom["coordinates"]
    return []


def poligono(d: ImageDraw.ImageDraw, pr, geom, relleno=None, borde=None, ancho=1):
    for poli in anillos(geom):
        exterior = [pr(p) for p in poli[0]]
        if relleno:
            d.polygon(exterior, fill=relleno)
            for hueco in poli[1:]:
                d.polygon([pr(p) for p in hueco], fill=C["calle"])
        if borde:
            d.line(exterior + [exterior[0]], fill=borde, width=ancho * S, joint="curve")


def texto_girado(img: Image.Image, texto, centro, angulo, f, color):
    """Escribe texto girado (los nombres de las calles van a lo largo de la calle)"""
    caja = f.getbbox(texto)
    w, h = caja[2] - caja[0] + 8 * S, caja[3] - caja[1] + 8 * S
    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(capa).text((4 * S - caja[0], 4 * S - caja[1]), texto, font=f, fill=color,
                              stroke_width=S, stroke_fill=(90, 86, 80, 180))
    capa = capa.rotate(angulo, expand=True, resample=Image.BICUBIC)
    img.alpha_composite(capa, (int(centro[0] - capa.width / 2), int(centro[1] - capa.height / 2)))


def nombres_calles(img, pr, calles, evitar):
    """Nombre de cada calle a lo largo de ella, solo donde TODO el texto cae sobre el asfalto y fuera de `evitar`
    (el mini mapa): si no entra en un punto, se prueba otro de la misma calle; si no entra en ninguno, no se pone."""
    f = fuente(13, "SemiBold")
    base = img.convert("RGB")                       # para mirar qué hay debajo (sin los nombres ya puestos)
    asfalto = tuple(int(C["calle"][k:k + 2], 16) for k in (1, 3, 5))
    def es_asfalto(q):
        x, y = int(q[0]), int(q[1])
        if not (0 <= x < MAPA_ANCHO * S and 0 <= y < ALTO * S):
            return False
        if evitar[0] <= x <= evitar[2] and evitar[1] <= y <= evitar[3]:
            return False
        return sum(abs(a - b) for a, b in zip(base.getpixel((x, y)), asfalto)) < 40
    puestos = []
    for c in calles:
        texto = c["properties"]["nombre"].strip().upper()
        caja = f.getbbox(texto)
        largo_txt = caja[2] - caja[0] + 16 * S
        pts = [pr(p) for p in c["geometry"]["coordinates"]]
        tramos = sorted(zip(pts, pts[1:]), key=lambda ab: -math.dist(*ab))
        elegido = None
        for a, b in tramos:
            largo = math.dist(a, b)
            if largo < largo_txt:
                break
            ux, uy = (b[0] - a[0]) / largo, (b[1] - a[1]) / largo
            for t0 in (0.5, 0.4, 0.6, 0.3, 0.7, 0.2, 0.8):
                m = (a[0] + (b[0] - a[0]) * t0, a[1] + (b[1] - a[1]) * t0)
                muestras = [(m[0] + ux * d + nx, m[1] + uy * d + ny)
                            for d in [largo_txt * (k / 10 - 0.5) for k in range(11)]
                            for nx, ny in ((0, 0), (-uy * 7 * S, ux * 7 * S), (uy * 7 * S, -ux * 7 * S))]
                if all(es_asfalto(q) for q in muestras) and not any(math.dist(m, q) < 150 * S for q in puestos):
                    elegido = (m, a, b)
                    break
            if elegido:
                break
        if not elegido:
            continue
        m, a, b = elegido
        ang = -math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        if ang > 90:
            ang -= 180
        elif ang < -90:
            ang += 180
        texto_girado(img, texto, m, ang, f, C["nombre_calle"])
        puestos.append(m)


def mini_mapa(maqueta, lote, rumbo, ancho=170):
    """El proyecto entero, chiquito, con un punto donde está el lote (en una tarjeta blanca)"""
    suelo = next(f for f in maqueta["features"] if f["properties"]["capa"] == "suelo")
    lon0 = sum(p[0] for p in anillos(suelo["geometry"])[0][0]) / len(anillos(suelo["geometry"])[0][0])
    lat0 = sum(p[1] for p in anillos(suelo["geometry"])[0][0]) / len(anillos(suelo["geometry"])[0][0])
    pr0 = Proyeccion((lon0, lat0), rumbo, 1)
    xs, ys = zip(*[pr0(p) for p in anillos(suelo["geometry"])[0][0]])
    m_px = max((max(xs) - min(xs)) / S, (max(ys) - min(ys)) / S) / (ancho - 24)
    alto = int((max(ys) - min(ys)) / S / m_px) + 24
    img = Image.new("RGBA", (ancho * S, alto * S), (255, 255, 255, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, ancho * S - 1, alto * S - 1), radius=14 * S, fill=(255, 255, 255, 240))
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2

    def pr(p):
        x, y = pr0(p)
        return ((x - cx) / S / m_px + ancho / 2) * S, ((y - cy) / S / m_px + alto / 2) * S

    for f in maqueta["features"]:
        capa = f["properties"]["capa"]
        if capa == "suelo":
            poligono(d, pr, f["geometry"], "#d9d4c8")
        elif capa in ("manzana", "otro"):
            poligono(d, pr, f["geometry"], "#f3efe6")
        elif capa in ("parque", "ovalo-cesped", "berma"):
            poligono(d, pr, f["geometry"], "#a6cf8c")
    x, y = pr(lote["c"])
    for r, col in ((11, (34, 197, 94, 70)), (6, C["elegido"])):
        d.ellipse((x - r * S, y - r * S, x + r * S, y + r * S), fill=col)
    d.ellipse((x - 6 * S, y - 6 * S, x + 6 * S, y + 6 * S), outline="white", width=2 * S)
    return img


def medidas(l):
    n = lambda v: str(int(v)) if float(v).is_integer() else f"{v:.2f}".rstrip("0")
    return f"{n(l['frente'])} × {n(l['fondo'])} m" if l.get("frente") and l.get("fondo") else None


def ficha(l, lotes, maqueta, rumbo, logo) -> Image.Image:
    pr = Proyeccion(l["c"], rumbo, METROS_VISIBLES / MAPA_ANCHO)
    img = Image.new("RGBA", (ANCHO * S, ALTO * S), C["fondo"])
    d = ImageDraw.Draw(img)
    capas = {}
    for f in maqueta["features"]:
        capas.setdefault(f["properties"]["capa"], []).append(f)
    # el suelo del proyecto es la calzada; encima, veredas (manzanas), áreas verdes y los lotes
    for f in capas.get("suelo", []):
        poligono(d, pr, f["geometry"], C["calle"])
    for f in capas.get("otro", []):
        poligono(d, pr, f["geometry"], C["otro"], "#b9b2a3", 1)
    for capa, color in (("manzana", C["vereda"]), ("parque", C["pasto"]), ("ovalo-anillo", C["vereda"]),
                        ("ovalo-cesped", C["pasto"]), ("berma", C["pasto"])):
        for f in capas.get(capa, []):
            poligono(d, pr, f["geometry"], color, C["sardinel"] if capa != "ovalo-cesped" else C["flores"],
                     2 if capa != "ovalo-cesped" else 4)
    for f in capas.get("portico", []):
        poligono(d, pr, f["geometry"], f["properties"].get("color", "#c9c5bd"))
    # lotes: todos iguales (sin estado), el elegido en verde
    f_num = fuente(13, "Medium")
    for o in lotes:
        if o["id"] == l["id"]:
            continue
        poli = {"type": "Polygon", "coordinates": [o["poly"]]}
        poligono(d, pr, poli, C["lote"], C["lote_borde"], 1)
    for f in capas.get("arbol", []) + capas.get("palmera", []):
        x, y = pr(f["geometry"]["coordinates"])
        r = (1.3 if f["properties"].get("tipo") == "vereda" else 2.2) / pr.m_px * S
        d.ellipse((x - r, y - r, x + r, y + r), fill=C["arbol"], outline=C["arbol2"], width=S)
    nombres_calles(img, pr, capas.get("calle", []), (10 * S, 10 * S, 200 * S, 140 * S))   # donde va el mini mapa
    d = ImageDraw.Draw(img)
    for o in lotes:
        if o["id"] == l["id"]:
            continue
        x, y = pr(o["c"])
        if 0 < x < MAPA_ANCHO * S and 0 < y < ALTO * S:
            d.text((x, y), str(o["lote"]), font=f_num, fill=C["numero"], anchor="mm")
    # el lote elegido: sombra, relleno verde, borde oscuro y su número
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sombra).polygon([pr(p) for p in l["poly"]], fill=(0, 0, 0, 110))
    img.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(7 * S)))
    d = ImageDraw.Draw(img)
    poligono(d, pr, {"type": "Polygon", "coordinates": [l["poly"]]}, C["elegido"], C["elegido_borde"], 3)
    x, y = pr(l["c"])
    d.text((x, y), str(l["lote"]), font=fuente(22, "Bold"), fill="white", anchor="mm",
           stroke_width=S, stroke_fill=C["elegido_borde"])
    # mini mapa del proyecto, arriba a la izquierda
    mm = mini_mapa(maqueta, l, rumbo)
    sombra = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle((18 * S, 22 * S, 18 * S + mm.width, 22 * S + mm.height), radius=14 * S,
                                             fill=(0, 0, 0, 70))
    img.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(6 * S)))
    img.alpha_composite(mm, (18 * S, 18 * S))

    # --- panel de Alba (derecha) ---
    d = ImageDraw.Draw(img)
    x0 = MAPA_ANCHO * S
    d.rectangle((x0, 0, ANCHO * S, ALTO * S), fill=C["panel"])
    px = x0 + 48 * S
    lg = logo.resize((int(logo.width * 70 * S / logo.height), 70 * S), Image.LANCZOS)
    img.alpha_composite(lg, (px, 44 * S))
    d.text((px, 150 * S), "LAS PALMERAS DE HUARAL", font=fuente(17, "Bold"), fill=C["verde_claro"])
    d.text((px, 186 * S), f"Manzana {l['mz']}", font=fuente(36, "SemiBold"), fill="#d8ece4")
    d.text((px, 222 * S), f"Lote {l['lote']}", font=fuente(92, "Bold"), fill="white")
    y = 362
    linea = f"{l['m2']:g} m²" + (f"  ·  {medidas(l)}" if medidas(l) else "")
    d.text((px, y * S), linea, font=fuente(30, "SemiBold"), fill="white")
    if l.get("ubicacion") and l.get("tipo") != "Calle":
        d.text((px, (y + 48) * S), l["ubicacion"], font=fuente(22, "Medium"), fill=C["texto_suave"])
    d.line((px, 510 * S, ANCHO * S - 48 * S, 510 * S), fill="#24413f", width=S)
    d.text((px, 530 * S), "Huaral · Antigua Panamericana Norte Km 6.5", font=fuente(17), fill=C["texto_suave"])
    d.text((px, 558 * S), "Toca el enlace para verlo en el mapa", font=fuente(17, "SemiBold"), fill=C["verde_claro"])
    return img.resize((ANCHO, ALTO), Image.LANCZOS).convert("RGB")


def escribir_indice(salida: Path) -> dict:
    """indice.json: qué lotes tienen ficha y una versión (huella de todas las imágenes). La web la agrega a la
    dirección de la imagen (?v=…): si las fichas cambian, WhatsApp no muestra la vista previa vieja guardada."""
    h = hashlib.sha256()
    ids = []
    for f in sorted(salida.glob("*.jpg")):
        h.update(f.name.encode() + f.read_bytes())
        ids.append(f.stem)
    indice = {"version": h.hexdigest()[:10], "ids": ids}
    (salida / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, separators=(",", ":")) + "\n")
    return indice


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--solo", help="ids separados por coma (por defecto, todos)")
    ap.add_argument("--salida", default=str(RAIZ / "public" / "fichas"))
    ap.add_argument("--indice", action="store_true", help="solo rehacer indice.json con las fichas que ya hay")
    a = ap.parse_args()
    if not FUENTE.exists():
        print(f"Falta la fuente {FUENTE}", file=sys.stderr)
        return 1
    datos = json.loads((RAIZ / "public/datos/lotes.json").read_text())
    maqueta = json.loads((RAIZ / "public/datos/mapa.json").read_text())
    logo = Image.open(RAIZ / "public/marca/alba-blanco.png").convert("RGBA")
    salida = Path(a.salida)
    salida.mkdir(parents=True, exist_ok=True)
    if a.indice:
        print(f"índice: {len(escribir_indice(salida)['ids'])} fichas")
        return 0
    elegidos = set(a.solo.split(",")) if a.solo else None
    total = 0
    for l in datos["lotes"]:
        if elegidos and l["id"] not in elegidos:
            continue
        ficha(l, datos["lotes"], maqueta, datos["geo"]["rumbo"], logo).save(
            salida / f"{l['id']}.jpg", quality=82, optimize=True, progressive=True)
        total += 1
    indice = escribir_indice(salida)
    print(f"{total} fichas nuevas; {len(indice['ids'])} en {salida} (versión {indice['version']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
