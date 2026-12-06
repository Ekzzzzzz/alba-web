import json, math, statistics, sys
S="../"
sys.path.insert(0,S+"lp2"); import estado_pdf as E
d=json.load(open(S+"lp2/catastro_borrador2.json")); cat=d["lotes"]; m=d["m_px"]
ex={f'{r["mz"]}-{r["lote"]}':r for r in json.load(open(S+"excel.json"))}
r4=json.load(open(S+"lp/regiones4.json"))
LW=3.0
def area(p): return abs(sum(p[i][0]*p[i-1][1]-p[i-1][0]*p[i][1] for i in range(len(p))))/2
def perim(p): return sum(math.dist(p[i],p[i-1]) for i in range(len(p)))
def a_m2(p): return (area(p)+perim(p)*LW/2+LW*LW)*m*m
def centro(p): return ((min(q[0] for q in p)+max(q[0] for q in p))/2, (min(q[1] for q in p)+max(q[1] for q in p))/2)
cambios=[]
for k,l in cat.items():
    esp=ex[k]["m2"] if k in ex else None
    act=a_m2(l["poly"])
    ref=esp or 120.0
    if act>=0.92*ref: continue
    cx,cy=centro(l["poly"])
    cand=[x for x in r4 if len(x["casco"])>2 and E.dentro(cx,cy,x["casco"])]
    for x in cand:
        a=a_m2(x["casco"])
        if act*1.05<a<=ref*1.12:
            # no debe tragarse el centro de otro lote
            if any(E.dentro(*centro(o["poly"]),x["casco"]) for kk,o in cat.items() if kk!=k): continue
            l["poly"]=[tuple(p) for p in x["casco"]]; cambios.append((k,round(act,1),round(a,1),esp)); break
print(len(cambios),cambios)
quedan=[(k,round(a_m2(l["poly"]),1),ex[k]["m2"] if k in ex else None) for k,l in cat.items() if a_m2(l["poly"])<0.92*(ex[k]["m2"] if k in ex else 120)]
print("aún chicos:",quedan)
json.dump(d,open(S+"lp2/catastro_borrador2.json","w"))
# Extrapolar desde dos vecinos alineados: lote = vecino + (vecino − segundo vecino)
EXT={"Q-8":("Q-7","Q-6"),"Q-9":("Q-10","Q-11"),"Q-19":("Q-20","Q-21"),"Q-18":("Q-17","Q-16"),
     "C2-8":("C2-7","C2-6"),"C2-17":("C2-18","C2-19"),"F2-16":("F2-17","F2-18"),"D2-10":("D2-9","D2-8"),
     "D2-5":("D2-6","D2-7"),"W-7":("W-6","W-5"),"W-8":("W-7","W-6"),"U-14":("U-13","U-12"),"M-10":("M-9","M-8"),"B-14":("B-15","B-16")}
for k,(a,b) in EXT.items():
    ca,cb=centro(cat[a]["poly"]),centro(cat[b]["poly"])
    nuevo=[(x+ca[0]-cb[0],y+ca[1]-cb[1]) for x,y in cat[a]["poly"]]
    antes=a_m2(cat[k]["poly"]); c0=centro(cat[k]["poly"]); c1=centro(nuevo)
    print(k,"antes",round(antes,1),"→",round(a_m2(nuevo),1),"desplazamiento del centro",round(math.dist(c0,c1),1),"px")
    cat[k]["poly"]=nuevo; cat[k]["extrapolado"]=True
json.dump(d,open(S+"lp2/catastro_borrador2.json","w"))
