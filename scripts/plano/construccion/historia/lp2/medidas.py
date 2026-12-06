import json, math, statistics
S="../"
cat=json.load(open(S+"lp2/catastro_borrador.json")); ex={f'{r["mz"]}-{r["lote"]}':r for r in json.load(open(S+"excel.json"))}
LW=3.0
def area(p): return abs(sum(p[i][0]*p[i-1][1]-p[i-1][0]*p[i][1] for i in range(len(p))))/2
def perim(p): return sum(math.dist(p[i],p[i-1]) for i in range(len(p)))
def rect_min(h):
    mejor=None
    for i in range(len(h)):
        x1,y1=h[i]; x2,y2=h[(i+1)%len(h)]
        ang=math.atan2(y2-y1,x2-x1); c,s=math.cos(ang),math.sin(ang)
        us=[x*c+y*s for x,y in h]; vs=[-x*s+y*c for x,y in h]
        a=(max(us)-min(us))*(max(vs)-min(vs))
        if mejor is None or a<mejor[0]: mejor=(a,max(us)-min(us),max(vs)-min(vs))
    return sorted(mejor[1:])
for k,l in cat.items():
    p=l["poly"]; l["a_px"]=area(p)+perim(p)*LW/2+LW*LW; c,g=rect_min(p); l["c_px"]=c+LW; l["g_px"]=g+LW
std=[l["a_px"] for k,l in cat.items() if k in ex and abs(ex[k]["m2"]-120)<0.01 and l["piezas"]==1]
m2px=statistics.median(std)/120; m=1/math.sqrt(m2px)
print("escala",round(m,4),"m/px con",len(std),"lotes de 120 m²")
dif=[]
for k,l in cat.items():
    l["m2_geo"]=round(l["a_px"]*m*m,1); l["frente_geo"]=round(l["c_px"]*m,2); l["fondo_geo"]=round(l["g_px"]*m,2)
    if k in ex:
        d=(l["m2_geo"]-ex[k]["m2"])/ex[k]["m2"]
        dif.append((abs(d),k,ex[k]["m2"],l["m2_geo"]))
dif.sort(reverse=True)
print("comparados",len(dif),"· error mediano",round(statistics.median(d[0] for d in dif)*100,1),"%")
print("peores:",[(k,a,b) for _,k,a,b in dif[:25]])
print("> 8 %:",sum(1 for d in dif if d[0]>0.08))
json.dump({"m_px":m,"lotes":cat},open(S+"lp2/catastro_borrador2.json","w"))
