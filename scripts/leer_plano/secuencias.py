import json, math, collections
d=json.load(open("lotes-detectados.json")); lotes=d["lotes"]
for l in lotes:
    e=l["esq"]
    v1=(e[1][0]-e[0][0],e[1][1]-e[0][1]); v2=(e[3][0]-e[0][0],e[3][1]-e[0][1])
    L1,L2=math.hypot(*v1),math.hypot(*v2)
    (vl,Ll),(vs,Ls)=((v1,L1),(v2,L2)) if L1>=L2 else ((v2,L2),(v1,L1))
    l["ul"]=(vl[0]/Ll,vl[1]/Ll); l["us"]=(vs[0]/Ls,vs[1]/Ls); l["Ll"]=Ll; l["Ls"]=Ls
    try: l["n"]=int(l["num"]) if l["num"] and len(l["num"])<=2 else None
    except ValueError: l["n"]=None
padre=list(range(len(lotes)))
def raiz(i):
    while padre[i]!=i: padre[i]=padre[padre[i]]; i=padre[i]
    return i
for i,a in enumerate(lotes):
    for j,b in enumerate(lotes):
        if j<=i or a["mz"]!=b["mz"]: continue
        if abs(a["ul"][0]*b["ul"][0]+a["ul"][1]*b["ul"][1])<0.985: continue   # ejes largos paralelos
        dx,dy=b["cx"]-a["cx"],b["cy"]-a["cy"]
        ds=abs(dx*a["us"][0]+dy*a["us"][1]); dl=abs(dx*a["ul"][0]+dy*a["ul"][1])
        if 0.7*a["Ls"]<ds<1.45*a["Ls"] and dl<0.3*a["Ll"]: padre[raiz(i)]=raiz(j)   # comparten el lado largo
filas=collections.defaultdict(list)
for i,l in enumerate(lotes): filas[raiz(i)].append(l)
asignados=corregidos=0
for fila in filas.values():
    a0=fila[0]
    fila.sort(key=lambda l:(l["cx"]-a0["cx"])*a0["us"][0]+(l["cy"]-a0["cy"])*a0["us"][1])
    mejor=None
    for s in (1,-1):
        votos=collections.Counter(l["n"]-s*i for i,l in enumerate(fila) if l["n"] is not None)
        for a,v in votos.items():
            if mejor is None or v>mejor[0]: mejor=(v,a,s)
    if mejor is None or (mejor[0]<2 and len(fila)>1): 
        for l in fila: l["id_num"]=l["n"]
        continue
    v,a,s=mejor
    for i,l in enumerate(fila):
        n=a+s*i
        if l["n"]!=n: corregidos+=1
        l["id_num"]=n if n>0 else None; asignados+=1
print("filas",len(filas),"· lotes con número por secuencia",asignados,"· corregidos/completados",corregidos)
cajas={x.split()[0]:tuple(map(int,x.split()[1:])) for x in open('/home/ekz/src/alba-web/scripts/cajas-urbania.txt') if x.strip() and not x.startswith('#')}
ok=mal=sin=0; err=[]
for lid,(c0,c1,c2,c3) in cajas.items():
    cx,cy=(c0+c2)/2,(c1+c3)/2
    cand=[l for l in lotes if l["bb"][0]<=cx<=l["bb"][2] and l["bb"][1]<=cy<=l["bb"][3]]
    if not cand: sin+=1; continue
    l=min(cand,key=lambda l:abs(l["cx"]-cx)+abs(l["cy"]-cy))
    if f'{l["mz"]}-{l.get("id_num")}'==lid: ok+=1
    else: mal+=1; err.append((lid,f'{l["mz"]}-{l.get("id_num")}'))
print(f"Urbania: {ok} bien · {mal} mal · {sin} sin detectar"); print(err[:20])
dup=collections.Counter((l["mz"],l.get("id_num")) for l in lotes if l.get("id_num"))
print("duplicados:",sum(1 for v in dup.values() if v>1),"· sin número:",sum(1 for l in lotes if not l.get("id_num")))
json.dump(d,open("lotes-detectados.json","w"))
