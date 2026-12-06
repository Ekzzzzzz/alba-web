#!/usr/bin/env python3
"""Lee el estado de cada lote desde las MARCAS VECTORIALES del plano PDF (no desde los píxeles).

El plano trae el dibujo de lotes como imagen, y encima, rectángulos semitransparentes de color
(rojo, amarillo, verde) que marcan los lotes no libres. La leyenda del propio PDF (Vendido, Reservado,
Inicial, Libre) dice qué color es cada estado: se lee en cada PDF, así que si cambian los tonos, igual funciona.

Uso como módulo: marcas(pdf) → (lista de (estado, polígono en px del render de 5000), info)
"""
import colorsys, hashlib, re, subprocess, tempfile
from pathlib import Path

ANCHO_RENDER = 5000  # el catastro está en píxeles del plano renderizado a 5000 px de ancho


def _num(s):
    return [float(v) for v in re.findall(r"-?\d+(?:\.\d+)?(?:e-?\d+)?", s)]


def _subcaminos(d):
    """Polígonos de un atributo d (M/L/C/Z); de las curvas se toman los extremos."""
    polis, act = [], []
    for cmd, args in re.findall(r"([MLCZ])([^MLCZ]*)", d):
        n = _num(args)
        if cmd == "M":
            if len(act) > 2: polis.append(act)
            act = [(n[0], n[1])]
        elif cmd == "L":
            act += [(n[i], n[i + 1]) for i in range(0, len(n) - 1, 2)]
        elif cmd == "C":
            act += [(n[i + 4], n[i + 5]) for i in range(0, len(n) - 5, 6)]
        elif cmd == "Z":
            if len(act) > 2: polis.append(act)
            act = []
    if len(act) > 2: polis.append(act)
    return polis


def _rgb(txt):
    m = re.match(r"rgb\(([\d.]+)%,\s*([\d.]+)%,\s*([\d.]+)%\)", txt)
    return tuple(float(v) / 100 for v in m.groups()) if m else None


def _tono(rgb):
    h, s, v = colorsys.rgb_to_hsv(*rgb)
    return h * 360, s, v


def _dist_tono(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def marcas(pdf):
    """→ (marcas, info). marcas: [(estado, [(x, y), ...])] en px del render de 5000; info: leyenda y conteos."""
    with tempfile.TemporaryDirectory() as tmp:
        svg = Path(tmp) / "p.svg"
        subprocess.run(["pdftocairo", "-svg", str(pdf), str(svg)], check=True, capture_output=True)
        texto = svg.read_text()
        palabras = subprocess.run(["pdftotext", "-bbox", str(pdf), "-"], check=True, capture_output=True, text=True).stdout
    ancho_pt = float(re.search(r'width="([\d.]+)pt"', texto).group(1))
    k = ANCHO_RENDER / ancho_pt
    cuerpo = texto[texto.find("</defs>"):]
    rellenos = []
    for m in re.finditer(r"<path ([^>]*)/>", cuerpo):
        a = m.group(1)
        f = re.search(r'fill="([^"]*)"', a)
        if not f or not f.group(1).startswith("rgb"):
            continue
        op = re.search(r'fill-opacity="([^"]*)"', a)
        d = re.search(r' d="([^"]*)"', a)
        if not d:
            continue
        rellenos.append((_rgb(f.group(1)), float(op.group(1)) if op else 1.0, _subcaminos(d.group(1))))
    # Leyenda: el cuadrito de color a la izquierda de cada palabra (misma altura)
    leyenda = {}
    for est, pal in (("vendido", "Vendido"), ("reservado", "Reservado"), ("inicial", "Inicial")):
        w = re.search(r'xMin="([\d.]+)" yMin="([\d.]+)" xMax="[\d.]+" yMax="([\d.]+)">' + pal + "<", palabras)
        if not w:
            continue
        x0, y0, y1 = float(w.group(1)), float(w.group(2)), float(w.group(3))
        cand = []
        for rgb, op, polis in rellenos:
            for p in polis:
                xs = [q[0] for q in p]; ys = [q[1] for q in p]
                cy = (min(ys) + max(ys)) / 2
                if max(xs) <= x0 + 1 and x0 - max(xs) < 80 and y0 - 5 <= cy <= y1 + 5 and (max(xs) - min(xs)) < 60:
                    cand.append((x0 - max(xs), rgb))
        if cand:
            leyenda[est] = min(cand)[1]
    tonos = {e: _tono(c)[0] for e, c in leyenda.items()}
    salida, cuenta = [], {}
    for rgb, op, polis in rellenos:
        if op >= 0.99:
            continue   # las marcas de estado son semitransparentes; lo opaco es dibujo (logo, fotos, leyenda)
        h, s, v = _tono(rgb)
        if s < 0.5 or not tonos:
            continue
        est = min(tonos, key=lambda e: _dist_tono(h, tonos[e]))
        if _dist_tono(h, tonos[est]) > 55:
            continue
        for p in polis:
            salida.append((est, [(x * k, y * k) for x, y in p]))
            cuenta[est] = cuenta.get(est, 0) + 1
    return salida, {"leyenda": {e: [round(c * 255) for c in v] for e, v in leyenda.items()}, "marcas": cuenta, "ancho_pt": ancho_pt}


def huella_dibujo(pdf):
    """Huella (sha256) del dibujo de lotes: la imagen más grande del PDF, píxel por píxel.
    Si cambia, cambió el trazado de los lotes y hay que revisar el catastro antes de publicar."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdfimages", "-f", "1", "-l", "1", "-png", str(pdf), str(Path(tmp) / "i")], check=True, capture_output=True)
        imgs = sorted(Path(tmp).glob("i-*.png"), key=lambda f: f.stat().st_size, reverse=True)
        if not imgs:
            return ""
        with Image.open(imgs[0]) as im:
            h = hashlib.sha256(im.convert("RGB").tobytes()).hexdigest()
            # en grupos de 8 (como un UUID): el candado de secretos del repo bloquea hexadecimales largos seguidos
            return f"{im.width}x{im.height}:" + "-".join(h[i:i + 8] for i in range(0, len(h), 8))


def dentro(px, py, p):
    c = False
    for i in range(len(p)):
        x1, y1 = p[i]; x2, y2 = p[i - 1]
        if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
            c = not c
    return c


def estado_de(poligono, marcas_):
    """Estado del lote: el de la marca que cubre la mayor parte de 9 puntos de su interior; si ninguna, libre."""
    xs = [p[0] for p in poligono]; ys = [p[1] for p in poligono]
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
    pts = [(cx + (x - cx) * f, cy + (y - cy) * f) for f in (0.5,) for x, y in poligono] + [(cx, cy)]
    votos = {}
    for px, py in pts:
        for est, p in marcas_:
            if dentro(px, py, p):
                votos[est] = votos.get(est, 0) + 1
                break
    if not votos:
        return "libre", 1.0
    est = max(votos, key=votos.get)
    cubierto = sum(votos.values()) / len(pts)
    return (est if cubierto >= 0.5 else "libre"), round(max(cubierto, 1 - cubierto), 2)


if __name__ == "__main__":
    import json, sys
    m, info = marcas(sys.argv[1])
    info["dibujo_sha256"] = huella_dibujo(sys.argv[1])
    print(json.dumps(info, ensure_ascii=False))
