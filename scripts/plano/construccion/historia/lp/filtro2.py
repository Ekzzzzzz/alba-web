import json, math
from PIL import Image, ImageDraw
r=json.load(open("regiones.json"))
G=json.load(open("~/src/alba-web/scripts/geo/georef.json"))
cont=[tuple(p) for p in G["contorno_px"]]
def dentro(px,py,p):
    c=False
    for i in range(len(p)):
        x1,y1=p[i];x2,y2=p[i-1]
        if (y1>py)!=(y2>py) and px<(x2-x1)*(py-y1)/(y2-y1)+x1: c=not c
    return c
def area(p): return abs(sum(p[i][0]*p[i-1][1]-p[i-1][0]*p[i][1] for i in range(len(p))))/2
def rect_min(h):
    mejor=None
    for i in range(len(h)):
        x1,y1=h[i]; x2,y2=h[(i+1)%len(h)]
        ang=math.atan2(y2-y1,x2-x1); c,s=math.cos(ang),math.sin(ang)
        us=[x*c+y*s for x,y in h]; vs=[-x*s+y*c for x,y in h]
        a=(max(us)-min(us))*(max(vs)-min(vs))
        if mejor is None or a<mejor[0]: mejor=(a,ang,min(us),max(us),min(vs),max(vs))
    a,ang,u0,u1,v0,v1=mejor
    return u1-u0,v1-v0
ok=[];rech=[]
for x in r:
    h=[tuple(p) for p in x["casco"]]
    if len(h)<3: continue
    cx=(x["caja"][0]+x["caja"][2])/2; cy=(x["caja"][1]+x["caja"][3])/2
    if not dentro(cx,cy,cont): continue
    a=x["af"]; ha=area(h); w,hh=rect_min(h); c_,l_=sorted((w,hh))
    sol=a/ha if ha else 0
    x.update(sol=round(sol,3),corto=c_,largo=l_,rs=round(a/(w*hh),3))
    if 2000<a<26000 and sol>0.85 and c_>=26 and l_/c_<7: ok.append(x)
    elif 1200<a<40000: rech.append(x)
print("ok",len(ok),"rechazadas",len(rech))
json.dump(ok,open("celdas.json","w"))
im=Image.open("raw.png").convert("RGB"); d=ImageDraw.Draw(im,"RGBA")
for x in ok: d.polygon([tuple(p) for p in x["casco"]],outline=(0,140,255,255),width=3)
for x in rech:
    d.polygon([tuple(p) for p in x["casco"]],fill=(255,0,220,80),outline=(255,0,220,255),width=2)
    d.text(((x["caja"][0]+x["caja"][2])/2-30,(x["caja"][1]+x["caja"][3])/2),f'{x["af"]} s{x["sol"]} c{int(x["corto"])}',fill=(0,0,0,255))
im.save("ver3.png")
for i,(x0,y0) in enumerate([(0,440),(1500,440),(3000,440),(0,1700),(1500,1700),(3000,1700)]):
    im.crop((x0,y0,x0+1600,y0+1350)).save(f"d{i}.jpg",quality=85)
