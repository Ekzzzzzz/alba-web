# Lectura del plano completo (en desarrollo): filtra las regiones con forma de lote (solidez y rectángulo mínimo)
# y calibra la escala con los lotes estándar de 120 m2.
import json, math
from PIL import Image, ImageDraw
r=json.load(open("regiones.json"))
def area_poli(p):
    return abs(sum(p[i][0]*p[(i+1)%len(p)][1]-p[(i+1)%len(p)][0]*p[i][1] for i in range(len(p))))/2
def rect_min(h):
    """rectángulo de área mínima (calibres rotantes) → (ancho, alto, ángulo, centro, 4 esquinas)"""
    mejor=None
    for i in range(len(h)):
        x1,y1=h[i]; x2,y2=h[(i+1)%len(h)]
        ang=math.atan2(y2-y1,x2-x1); c,s=math.cos(ang),math.sin(ang)
        us=[ x*c+y*s for x,y in h]; vs=[-x*s+y*c for x,y in h]
        a=(max(us)-min(us))*(max(vs)-min(vs))
        if mejor is None or a<mejor[0]: mejor=(a,ang,min(us),max(us),min(vs),max(vs))
    a,ang,u0,u1,v0,v1=mejor; c,s=math.cos(ang),math.sin(ang)
    esq=[(u*c-v*s,u*s+v*c) for u,v in ((u0,v0),(u1,v0),(u1,v1),(u0,v1))]
    return u1-u0, v1-v0, ang, esq
LW=3.0  # grosor de línea aprox. (px): el interior pierde medio grosor por lado
lotes=[]
for x in r:
    a=x["af"]
    if not (3200<a<16000) or len(x["casco"])<3: continue
    h=[tuple(p) for p in x["casco"]]
    ha=area_poli(h)
    sol=a/ha if ha else 0
    w,hh,ang,esq=rect_min(h)
    lado_c,lado_l=sorted((w+LW,hh+LW))
    rect_sol=a/(w*hh) if w*hh else 0
    if sol<0.9 or rect_sol<0.85 or lado_l/lado_c>4.2 or lado_c<28: continue
    x.update(corto=lado_c,largo=lado_l,ang=ang,esq=esq,sol=round(sol,3))
    lotes.append(x)
import statistics
std=[l for l in lotes if 4600<l["af"]<5800]
px_m2=statistics.median((l["corto"]*l["largo"]) for l in std)/120
m=1/math.sqrt(px_m2)
print("lotes",len(lotes),"· escala estimada",round(m,4),"m/px (georef del recuadro: 0.1558)")
for l in lotes: l["m"]=[round(l["corto"]*m,2),round(l["largo"]*m,2)]
import collections
print(collections.Counter(l["estado"] for l in lotes))
print("medidas típicas", collections.Counter((round(l['m'][0]*2)/2, round(l['m'][1]*2)/2) for l in lotes).most_common(8))
json.dump({"m_px":m,"lotes":lotes},open("lotes-detectados.json","w"))
im=Image.open("raw.png").convert("RGB").crop((0,440,4560,3030)); d=ImageDraw.Draw(im,"RGBA")
col={"libre":(0,120,255),"vendido":(120,120,120),"inicial":(255,140,0),"reservado":(0,160,0)}
for l in lotes: d.polygon([(px,py-440) for px,py in l["esq"]],outline=col[l["estado"]]+(255,),fill=col[l["estado"]]+(80,))
im.resize((1520,863)).save("filtrados.jpg")
