#!/usr/bin/env python3
"""Agrega a catastro.json dónde van las palmeras, los árboles y los postes del 3D (se corre una vez).

- Palmeras: a lo largo de las bermas de la Av. Las Palmeras (cada ~10 m) y en el óvalo (una al centro y un anillo).
- Árboles de parque: muestreo uniforme sobre el pasto verde de cada parque (separados ~9 m).
- Postes y árboles de vereda: a lo largo del contorno de cada manzana (postes cada ~30 m; árboles entre ellos),
  un poco hacia adentro del borde, sobre la vereda (como en el video del avance de obra del 2-oct).

Uso: python3 -I vegetacion.py "PLANO.pdf"
"""
import json, math, random, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw

AQUI = Path(__file__).resolve().parent
CAT = AQUI.parent / "catastro.json"
random.seed(7)   # siempre el mismo resultado


def render(pdf):
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "r"
        subprocess.run(["pdftoppm", "-scale-to-x", "5000", "-scale-to-y", "-1", "-singlefile", "-png", str(pdf), str(base)], check=True)
        return Image.open(str(base) + ".png").convert("RGB")


def dentro(x, y, p):
    c = False
    for i in range(len(p)):
        x1, y1 = p[i]; x2, y2 = p[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def dist_borde(x, y, p):
    d = 1e9
    for i in range(len(p)):
        (x1, y1), (x2, y2) = p[i - 1], p[i]
        dx, dy = x2 - x1, y2 - y1
        t = max(0, min(1, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy or 1)))
        d = min(d, math.hypot(x - x1 - t * dx, y - y1 - t * dy))
    return d


def a_lo_largo(anillo, paso, desfase, adentro):
    """Puntos cada `paso` px sobre el contorno (cerrado), corridos `adentro` px hacia el interior."""
    pts, resto = [], desfase
    n = len(anillo)
    area = sum(anillo[i - 1][0] * anillo[i][1] - anillo[i][0] * anillo[i - 1][1] for i in range(n)) / 2
    signo = 1 if area > 0 else -1
    for i in range(n):
        (x1, y1), (x2, y2) = anillo[i - 1], anillo[i]
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 1:
            continue
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        nx, ny = -uy * signo, ux * signo      # normal hacia adentro
        s = resto
        while s < L:
            if s > 18 and L - s > 18:          # no en las esquinas (curvas de la vereda)
                pts.append([round(x1 + ux * s + nx * adentro), round(y1 + uy * s + ny * adentro)])
            s += paso
        resto = s - L
    return pts


def main():
    cat = json.loads(CAT.read_text())
    im = render(sys.argv[1])
    px = im.load()
    palmeras, arboles, postes = [], [], []
    # palmeras de las bermas
    for x0, y0, x1, y1 in cat["bermas"]:
        y = y0 + 22
        while y < y1 - 15:
            palmeras.append([(x0 + x1) // 2, y]); y += 70
    # óvalo: una palmera grande al centro y un anillo de 8
    cx, cy = cat["ovalo"]["c"]
    palmeras.append([cx, cy])
    for k in range(8):
        a = math.radians(22.5 + 45 * k)
        palmeras.append([round(cx + 112 * math.cos(a)), round(cy + 112 * math.sin(a))])
    # árboles de parque sobre el pasto
    for nombre, p in cat["parques"].items():
        xs = [q[0] for q in p]; ys = [q[1] for q in p]
        cand = []
        for y in range(min(ys), max(ys), 8):
            for x in range(min(xs), max(xs), 8):
                r, g, b = px[x, y]
                if g > r + 30 and g > b + 30 and dentro(x, y, p) and dist_borde(x, y, p) > 34:
                    cand.append((x + random.randint(-3, 3), y + random.randint(-3, 3)))
        random.shuffle(cand)
        elegidos = []
        for x, y in cand:
            if all((x - a) ** 2 + (y - b) ** 2 >= 62 ** 2 for a, b in elegidos):
                elegidos.append((x, y))
        arboles += [[x, y, "parque"] for x, y in elegidos]
    # postes y árboles de vereda en el contorno de cada manzana
    for anillos in cat["manzanas"].values():
        for anillo in anillos:
            postes += a_lo_largo(anillo, 215, 60, 5)
            arboles += [[x, y, "vereda"] for x, y in a_lo_largo(anillo, 215, 165, 9)]
    cat["palmeras"], cat["arboles"], cat["postes"] = palmeras, arboles, postes
    CAT.write_text(json.dumps(cat, ensure_ascii=False, separators=(",", ":")))
    print(f"✅ {len(palmeras)} palmeras · {sum(1 for a in arboles if a[2] == 'parque')} árboles de parque · "
          f"{sum(1 for a in arboles if a[2] == 'vereda')} de vereda · {len(postes)} postes")


if __name__ == "__main__":
    main()
