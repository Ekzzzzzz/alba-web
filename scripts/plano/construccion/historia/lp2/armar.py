import json, math, collections, sys
sys.path.insert(0, "../lp2")
import estado_pdf as E
from PIL import Image, ImageDraw, ImageFont
LP = "../lp/"
L = json.load(open(LP + "lotes_v2.json"))
ESPERADO = {"H2":3,"A2":12,"G2":15,"F2":18,"I":43,"Z":20,"Y":22,"J":15,"K":22,"H":15,"G":22,"X":22,"B2":12,"W":16,"L":22,"M":16,
            "F":22,"E":22,"C2":20,"D2":10,"E2":28,"U":14,"T":15,"S":5,"V":16,"N":16,"O":22,"P":22,"Q":22,"R":14,"D":22,"C":22,"B":17,"A":19}
COR = {  # índice de celda → número (revisión visual del 5-dic)
 20:3, 12:1, 614:11, 8:9, 613:6, 30:14, 1:11, 26:16,
 89:30, 90:29, 391:10, 404:9, 421:8, 438:7, 471:6, 477:5, 485:4, 549:2, 603:1,
 136:2, 154:9, 115:13, 317:7, 313:6, 318:5,
 403:2, 437:4, 470:5, 476:6, 481:7, 486:8, 535:9, 480:15, 551:13,
 110:6, 617:6, 111:11, 201:7, 202:10, 282:9, 310:11,
 2:15, 9:16, 13:17, 15:18, 22:19, 28:20, 34:21, 40:22, 51:23, 615:24, 69:25, 74:26, 87:27, 99:28,
 7:14, 14:13, 21:12, 27:11, 29:10, 39:9, 48:8, 61:7, 616:6, 72:5, 77:4, 88:3, 102:2, 106:1,
 33:12, 50:14, 101:8, 98:17, 125:10, 163:5, 127:9, 165:11, 107:9, 128:8, 184:15, 223:1,
 224:5, 256:4, 618:3, 619:2, 264:1, 203:11, 258:9, 291:1, 308:2, 347:4, 341:10, 389:8,
 301:13, 302:14, 383:8, 384:19, 401:20, 427:22, 460:4, 359:14, 390:13, 444:9, 458:18,
 509:4, 546:3, 590:2, 607:1, 548:11, 604:12, 612:12,
}
FUERA = {484}                     # franja de calle
MZ_FIJA = {}                      # (ninguna por ahora)
celdas = []
for l in L:
    if l["i"] in FUERA: continue
    mz = MZ_FIJA.get(l["i"], l["mz"]).rstrip("?")
    n = COR.get(l["i"], int(l["guess"]) if l["guess"] else None)
    celdas.append({"mz": mz, "n": n, "poly": [tuple(p) for p in l["casco"]], "i": l["i"]})
# Partir Z-13/14 (una celda con los dos lotes) por la línea verde de y = 1450
for c in celdas:
    if c["i"] == 115:
        x0 = min(p[0] for p in c["poly"]); x1 = max(p[0] for p in c["poly"]); y0 = min(p[1] for p in c["poly"]); y1 = max(p[1] for p in c["poly"])
        c["poly"] = [(x0, 1451), (x1, 1451), (x1, y1), (x0, y1)]
        celdas.append({"mz": "Z", "n": 14, "poly": [(x0, y0), (x1, y0), (x1, 1449), (x0, 1449)], "i": "115b"})
# Lotes dibujados a mano (bordes leídos en el plano)
celdas.append({"mz": "H2", "n": 2, "poly": [(1503, 846), (1584, 821), (1584, 906), (1503, 906)], "i": "mano"})
celdas.append({"mz": "A", "n": 1, "poly": [(4452, 2788), (4482, 2788), (4534, 2909), (4452, 2909)], "i": "mano"})
def hull(pts):
    pts = sorted(set(pts))
    cr = lambda o, a, b: (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    lo = []; hi = []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], p) <= 0: hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]
def centro(p): return ((min(q[0] for q in p)+max(q[0] for q in p))/2, (min(q[1] for q in p)+max(q[1] for q in p))/2)
lotes = {}
for c in celdas:
    if c["n"] is None: print("SIN NÚMERO", c["mz"], c["i"]); continue
    k = f'{c["mz"]}-{c["n"]}'
    lotes.setdefault(k, []).append(c)
cat = {}
for k, cs in lotes.items():
    poly = hull([p for c in cs for p in c["poly"]]) if len(cs) > 1 else cs[0]["poly"]
    cat[k] = {"mz": cs[0]["mz"], "n": cs[0]["n"], "poly": poly, "piezas": len(cs)}
# Interpolados: E2-6 (entre E2-7 y E2-5), R-6 y R-5 (entre R-7 y R-4)
def mover(p, dx, dy): return [(x+dx, y+dy) for x, y in p]
def interp(nuevo, a, b, t):
    ca, cb = centro(cat[a]["poly"]), centro(cat[b]["poly"])
    mz, n = nuevo.split("-")
    cat[nuevo] = {"mz": mz, "n": int(n), "poly": mover(cat[a]["poly"], (cb[0]-ca[0])*t, (cb[1]-ca[1])*t), "piezas": 0}
interp("E2-6", "E2-7", "E2-5", 0.5); interp("R-6", "R-7", "R-4", 1/3); interp("R-5", "R-7", "R-4", 2/3)
# Validación: cada manzana con 1..N sin huecos ni repetidos
ok = True
por = collections.defaultdict(list)
for k, v in cat.items(): por[v["mz"]].append(v["n"])
for mz, N in ESPERADO.items():
    ns = sorted(por.get(mz, []))
    if ns != list(range(1, N + 1)):
        ok = False; print("ERROR", mz, "esperado 1..%d" % N, "faltan", sorted(set(range(1, N+1)) - set(ns)), "sobran", [n for n in ns if n > N or ns.count(n) > 1])
extra = set(por) - set(ESPERADO)
if extra: ok = False; print("manzanas de más", extra)
print("lotes", len(cat), "· esperado", sum(ESPERADO.values()), "· OK" if ok else "· CON ERRORES")
json.dump(cat, open(LP + "../lp2/catastro_borrador.json", "w"))
