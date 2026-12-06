#!/usr/bin/env python3
"""Arma scripts/plano/catastro.json: la geometría FIJA del plano (se corrió una vez, el 5-dic-2026).

Junta lo que dejaron los pasos anteriores en la carpeta de trabajo (ver README.md de esta carpeta):
  catastro_borrador2.json  623 lotes verificados (polígono en px del render de 5000, medidas del dibujo)
  contornos2.json          contorno de cada manzana con su vereda
y le agrega lo medido a mano sobre el plano con una rejilla de coordenadas: parques, óvalo, Educación,
Otros usos, bermas de la Av. Las Palmeras y el eje de cada calle (para los nombres).

Uso: python3 -I exportar_catastro.py CARPETA_DE_TRABAJO EXCEL PDF
"""
import hashlib, json, math, subprocess, sys, tempfile, zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent))
from precios import leer_excel          # noqa: E402
from estado_pdf import huella_dibujo    # noqa: E402

# Áreas impresas en el plano (leídas a ojo en el render de 10 000 px) de los lotes que no están en el Excel
# y cuyo dibujo no da 120 m² (letras encima, formas irregulares o piezas partidas)
IMPRESAS = {"C2-12": 138.11, "I-29": 177.29, "S-5": 170.0, "J-10": 150.0, "N-10": 146.7, "N-9": 130.0, "J-9": 166.64,
            "M-10": 130.0, "M-12": 130.0, "R-14": 178.0, "W-9": 130.0, "B-10": 140.0, "B-11": 140.0, "B-12": 140.0,
            "I-1": 150.0}
for k in ("B2-11 D2-10 D2-5 W-8 W-6 N-6 Q-8 Q-9 Q-18 Q-19 O-8 D-17 D-18 B-7 B-8 A-15 B-15 B-14").split():
    IMPRESAS[k] = 120.0
# Medidas frente × fondo que se repiten en el plano. Se usan solo si el área y el dibujo coinciden.
MEDIDAS = [(8, 15), (7.5, 16), (10.67, 11.25), (10, 14), (10, 13), (10, 15), (8.74, 13.72), (11.13, 16)]

# Medido a mano (px del render de 5000 px), con rejilla de 50 px. Bordes EXTERIORES de la vereda.
def rect(x0, y0, x1, y1):
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
PARQUES = {
    "Parque 1": rect(557, 2267, 932, 2642),
    "Parque 2": rect(1575, 2268, 1949, 2642),
    "Parque 3": rect(2628, 2267, 3004, 2642),
    "Parque 4": [[3355, 1612], [3378, 1612], [3745, 1860], [3745, 1912], [3355, 1912]],
    "Parque 5": [[2627, 1124], [2645, 1124], [2985, 1345], [2985, 1356], [2627, 1356]],
    "Parque 6": rect(1575, 1249, 1949, 1624),
}
OVALO = {"c": [2289, 1945], "r_cesped": 142, "r_sardinel": 163, "r_carril": 221}   # césped: 1 256,64 m² (r = 20 m)
OTROS = {
    "Educación N° 1": [[538, 1052], [1200, 872], [1200, 1045], [1045, 1045], [1045, 1215], [679, 1215], [679, 1257], [482, 1257]],
    "Otros usos": [[3947, 1870], [4157, 2005], [4220, 1915], [4387, 2022], [4442, 2510], [4061, 2510], [4061, 2220], [3947, 2220]],
}
# Entrada: en la foto del pórtico (PDF) la vía va recta al óvalo y el letrero de la Mz D queda a la derecha
PORTICO = {"c": [2288, 2950], "nota": "Av. Las Palmeras con Av. El Sol (deducido de la foto del pórtico del PDF)"}
BERMAS = [[2280, 636, 2296, 826], [2280, 917, 2296, 1166], [2280, 1268, 2296, 1615], [2280, 2243, 2296, 2628],
          [2280, 2700, 2296, 2910]]   # cajas de las bermas verdes (detectadas por color)
CALLES = {   # eje aproximado de cada calle, para poner su nombre
    "Av. Camelia": [[1242, 1052], [1242, 2915]],
    "Calle Las Gardenias": [[1559, 1259], [1559, 1903]],
    "Calle Los Rojos": [[1559, 2271], [1559, 2915]],
    "Calle Campanillas": [[1966, 684], [1966, 1615]],
    "Calle Crisantemo": [[1966, 1995], [1966, 2639]],
    "Av. Las Palmeras": [[2306, 640], [2306, 1650]],
    "Av. Las Palmeras ": [[2306, 2248], [2306, 2915]],
    "Calle El Clavel": [[2606, 960], [2606, 1627]],
    "Calle Los Tulipanes": [[2606, 2271], [2606, 2915]],
    "Calle Los Cocos": [[3020, 1420], [3020, 1880]],
    "Calle Los Cocos ": [[3020, 1990], [3020, 2915]],
    "Av. Los Girasoles": [[3319, 1420], [3319, 2915]],
    "Calle Los Cerezos": [[3622, 1995], [3622, 2639]],
    "Calle Los Geranios": [[3910, 1995], [3910, 2915]],
    "Calle Malefi": [[534, 2271], [534, 2915]],
    "Calle Roseli": [[950, 1995], [950, 2639]],
    "Calle Azalea": [[575, 1397], [253, 2891]],
    "Calle Los Diamantes": [[1686, 776], [1686, 1190]],
    "Av. Los Lirios": [[529, 1931], [2070, 1931]],
    "Av. Los Lirios ": [[2484, 1931], [3910, 1931]],
    "Calle Rumbo": [[575, 1356], [1219, 1356]],
    "Calle Rosales": [[575, 1638], [1219, 1638]],
    "Calle La Roca": [[425, 2253], [931, 2253]],
    "Calle La Piedra": [[552, 2657], [1219, 2657]],
    "Calle Selenio": [[1288, 2243], [1955, 2243]],
    "Calle Boro": [[1587, 2657], [2231, 2657]],
    "Calle El Oro": [[1288, 1231], [2231, 1231]],
    "Calle La Plata": [[1288, 948], [1656, 948]],
    "Calle Las Azucenas": [[1587, 1641], [2231, 1641]],
    "Calle Las Azucenas ": [[2633, 1641], [2990, 1641]],
    "Calle Anthurium": [[2633, 1369], [2990, 1369]],
    "Calle Las Flores": [[2369, 2248], [2990, 2248]],
    "Calle Los Anturios": [[2633, 2657], [4462, 2657]],
    "Av. El Sol": [[92, 2979], [4462, 2979]],
    "Av. Hipérico": [[529, 1020], [2277, 560]],
    "Av. Hipérico ": [[2346, 560], [4485, 2060]],
    "Calle Las Margaritas": [[2438, 983], [3312, 1443]],
    "Calle Las Margaritas ": [[3404, 1650], [3887, 1880]],
}


def dp(pts, eps):
    if len(pts) < 3:
        return pts
    a, b = pts[0], pts[-1]
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1
    dmax, i = 0, 0
    for j in range(1, len(pts) - 1):
        d = abs(dy * pts[j][0] - dx * pts[j][1] + b[0] * a[1] - b[1] * a[0]) / L
        if d > dmax:
            dmax, i = d, j
    return dp(pts[:i + 1], eps)[:-1] + dp(pts[i:], eps) if dmax > eps else [a, b]


def simplificar(c, eps=1.2):
    if len(c) <= 4:
        return c
    k = max(range(len(c)), key=lambda i: (c[i][0] - c[0][0]) ** 2 + (c[i][1] - c[0][1]) ** 2)
    return dp(c[:k + 1], eps)[:-1] + dp(c[k:] + [c[0]], eps)[:-1]


def area(p):
    return abs(sum(p[i - 1][0] * p[i][1] - p[i][0] * p[i - 1][1] for i in range(len(p)))) / 2


def sin_mordida(poly, m2, m_px):
    """Lotes que quedaron 'mordidos' por las letras grandes de manzana: si su caja tiene el área que les toca
    (las celdas miden ~91 % del lote, por las líneas del dibujo), se usa la caja completa."""
    xs = [q[0] for q in poly]; ys = [q[1] for q in poly]
    caja = (max(xs) - min(xs)) * (max(ys) - min(ys))
    esperado = m2 / m_px ** 2
    if area(poly) / caja < 0.95 and 0.86 <= caja / esperado <= 0.97:
        return [[min(xs), min(ys)], [max(xs), min(ys)], [max(xs), max(ys)], [min(xs), max(ys)]], True
    return poly, False


def medidas(m2, frente_geo, fondo_geo):
    for a, b in MEDIDAS:
        if abs(a * b - m2) / m2 > 0.02:
            continue
        for f, g in ((a, b), (b, a)):
            if abs(f - frente_geo) < 0.9 and abs(g - fondo_geo) < 0.9:
                return min(a, b), max(a, b)
    return None, None


def main():
    trabajo, excel, pdf = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
    borr = json.loads((trabajo / "catastro_borrador2.json").read_text())
    cont = json.loads((trabajo / "contornos2.json").read_text())
    lista = {f"{r['mz']}-{r['lote']}": r for r in leer_excel(excel)}
    lotes, reparados = {}, 0
    for k, l in sorted(borr["lotes"].items(), key=lambda kv: (kv[1]["mz"], kv[1]["n"])):
        if k in lista:
            m2, fuente = lista[k]["m2"], "excel"
        elif k in IMPRESAS:
            m2, fuente = IMPRESAS[k], "plano"
        elif abs(l["m2_geo"] - 120) < 8:
            m2, fuente = 120.0, "plano"
        else:
            raise SystemExit(f"❌ {k}: área {l['m2_geo']} m² sin dato impreso")
        fr, fo = medidas(m2, l["frente_geo"], l["fondo_geo"])
        poly, reparado = sin_mordida([[round(x), round(y)] for x, y in simplificar(l["poly"])], m2, borr["m_px"])
        reparados += reparado
        lotes[k] = {"mz": l["mz"], "n": l["n"], "poly": poly, "m2": round(m2, 2), "m2_fuente": fuente, "frente": fr, "fondo": fo}
    salida = {
        "nota": "Geometría fija del plano de Las Palmeras (px del render de 5000 px de ancho). La arma "
                "construccion/exportar_catastro.py; el estado de cada lote NO está aquí: se lee cada día del PDF.",
        "dibujo_sha256": huella_dibujo(pdf),
        "m_px": borr["m_px"],
        "vereda_px": cont["vereda_px"],
        "lotes": lotes,
        "manzanas": cont["manzanas"],
        "parques": PARQUES, "ovalo": OVALO, "otros": OTROS, "bermas": BERMAS, "calles": CALLES, "portico": PORTICO,
    }
    destino = AQUI.parent / "catastro.json"
    destino.write_text(json.dumps(salida, ensure_ascii=False, separators=(",", ":")))
    irregulares = sum(1 for l in lotes.values() if not l["frente"])
    print(f"✅ {len(lotes)} lotes ({reparados} sin la mordida de las letras) · {len(cont['manzanas'])} manzanas · "
          f"{irregulares} con medidas irregulares → {destino}")


if __name__ == "__main__":
    main()
