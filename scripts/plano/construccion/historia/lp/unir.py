import json, math
exec(open("filtro2.py").read().split("ok=[];rech=[]")[0].replace('r=json.load(open("regiones.json"))','r=json.load(open("regiones3.json"))'))
c=json.load(open("celdas.json"))
for x in c: x.setdefault("pasada",1)
def dentro2(px,py,p): return dentro(px,py,p)
nuevas=[]
for x in r:
    h=[tuple(p) for p in x["casco"]]
    if len(h)<3: continue
    cx=(x["caja"][0]+x["caja"][2])/2; cy=(x["caja"][1]+x["caja"][3])/2
    if not dentro(cx,cy,cont): continue
    a=x["af"]; ha=area(h); w,hh=rect_min(h); c_,l_=sorted((w,hh)); sol=a/ha if ha else 0
    if not (2000<a<26000 and sol>0.85 and c_>=26 and l_/c_<7): continue
    # ¿se superpone con alguna celda ya aceptada? (centro dentro, o su centro dentro de ella)
    if any(dentro(cx,cy,y["casco"]) or dentro(y["cx"],y["cy"],h) for y in c): continue
    x.update(cx=cx,cy=cy,bb=x["caja"],pasada=2); nuevas.append(x)
print("nuevas",len(nuevas))
json.dump(c+nuevas,open("celdas.json","w"))
