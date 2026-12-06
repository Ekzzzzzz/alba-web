import json, math
# centro de cada letra de manzana (vista de 1520 px → render de 5000: x*3, y*3+440), marcados a mano sobre el plano
V={"H2":(507,143),"A2":(493,217),"G2":(607,186),"F2":(701,160),"C2":(815,287),"B2":(701,325),"E2":(980,240),
   "D2":(940,355),"Z":(283,357),"X":(472,372),"Y":(303,451),"W":(625,447),"V":(918,450),"U":(1054,427),"T":(1210,395),
   "S":(1363,484),"I":(118,522),"J":(229,553),"K":(366,602),"L":(556,546),"N":(932,556),"O":(1054,617),"P":(1160,617),
   "Q":(1255,617),"R":(1388,710),"M":(703,654),"F":(471,714),"D":(824,696),"H":(130,760),"G":(304,787),"E":(628,789),
   "C":(978,788),"B":(1220,788),"A":(1410,787)}
ETQ={k:(x*3,y*3+440) for k,(x,y) in V.items()}
d=json.load(open("lotes-detectados.json")); lotes=d["lotes"]
for i,l in enumerate(lotes):
    xs=[p[0] for p in l["esq"]]; ys=[p[1] for p in l["esq"]]
    l["bb"]=[min(xs),min(ys),max(xs),max(ys)]; l["cx"]=sum(xs)/4; l["cy"]=sum(ys)/4
# unión de lotes vecinos (comparten línea): cajas que se tocan con 9 px de holgura
padre=list(range(len(lotes)))
def raiz(i):
    while padre[i]!=i: padre[i]=padre[padre[i]]; i=padre[i]
    return i
for i,a in enumerate(lotes):
    for j in range(i+1,len(lotes)):
        b=lotes[j]
        if a["bb"][0]-9<=b["bb"][2] and b["bb"][0]-9<=a["bb"][2] and a["bb"][1]-9<=b["bb"][3] and b["bb"][1]-9<=a["bb"][3]:
            padre[raiz(i)]=raiz(j)
bloques={}
for i,l in enumerate(lotes): bloques.setdefault(raiz(i),[]).append(l)
print("bloques",len(bloques))
for b in bloques.values():
    x0=min(l["bb"][0] for l in b); y0=min(l["bb"][1] for l in b); x1=max(l["bb"][2] for l in b); y1=max(l["bb"][3] for l in b)
    dentro=[k for k,(x,y) in ETQ.items() if x0-20<=x<=x1+20 and y0-20<=y<=y1+20]
    if len(dentro)!=1:
        cx=sum(l["cx"] for l in b)/len(b); cy=sum(l["cy"] for l in b)/len(b)
        cand=dentro or list(ETQ)
        # varias letras dentro (bloques unidos): cada lote toma la letra más cercana
        for l in b: l["mz"]=min(cand,key=lambda k:math.hypot(ETQ[k][0]-l["cx"],ETQ[k][1]-l["cy"]))
    else:
        for l in b: l["mz"]=dentro[0]
import collections
print(sorted(collections.Counter(l["mz"] for l in lotes).items()))
json.dump(d,open("lotes-detectados.json","w"))
