import json, sys, collections
sys.path.insert(0, "../lp2")
import estado_pdf as E
from PIL import Image
P = "~/Alba Inversiones/Planos/PLANO ACTUALIZADO LAS PALMERAS 4-12-2026.pdf"
cat = json.load(open("../lp2/catastro_borrador.json"))
m, info = E.marcas(P)
im = Image.open("../lp/raw.png").convert("RGB")
REF = {"libre": (252,252,252), "vendido": (252,124,124), "inicial": (252,252,122), "reservado": (130,195,138)}
def raster(poly):
    xs=[p[0] for p in poly]; ys=[p[1] for p in poly]; cx=sum(xs)/len(xs); cy=sum(ys)/len(ys)
    v=collections.Counter()
    for fx in (-.3,-.15,0,.15,.3):
        for fy in (-.3,-.15,0,.15,.3):
            x=cx+fx*(max(xs)-min(xs)); y=cy+fy*(max(ys)-min(ys))
            r,g,b=im.getpixel((int(x),int(y)))
            e=min(REF,key=lambda k:sum((a-c)**2 for a,c in zip((r,g,b),REF[k])))
            if sum((a-c)**2 for a,c in zip((r,g,b),REF[e]))<60*60: v[e]+=1
    return v.most_common(1)[0][0] if v else "?"
dif=[]; cnt=collections.Counter(); conf=[]
for k,l in cat.items():
    ev,c=E.estado_de(l["poly"],m); er=raster(l["poly"]); l["estado"]=ev; cnt[ev]+=1
    if c<1: conf.append((k,ev,c))
    if ev!=er: dif.append((k,ev,er))
print(info["marcas"], dict(cnt))
print("difieren vector vs color:",len(dif), dif[:40])
print("cobertura parcial:",conf)
json.dump(cat,open("../lp2/catastro_borrador.json","w"))
