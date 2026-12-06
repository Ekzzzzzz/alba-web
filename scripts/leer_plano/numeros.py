import json, subprocess, os, tempfile
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS=None
im=Image.open("raw2x.png").convert("RGB")
d=json.load(open("lotes-detectados.json")); lotes=d["lotes"]
tmp=tempfile.mkdtemp()
def regla(estado):
    """Píxel de número (rojo o naranja) según el fondo del lote."""
    if estado=="vendido":   return lambda r,g,b: r>180 and g<95 and b<95
    if estado=="inicial":   return lambda r,g,b: r>180 and g<205 and b<100 and r-g>45
    return lambda r,g,b: r>150 and r-g>50 and r-b>50
def leer(img):
    f=os.path.join(tmp,"n.png"); img.save(f)
    for psm in ("7","8","10"):
        t=subprocess.run(["tesseract",f,"-","--psm",psm,"-c","tessedit_char_whitelist=0123456789"],capture_output=True,text=True).stdout.strip()
        if t: return t
    return ""
for n,l in enumerate(lotes):
    numero=regla(l["estado"])
    x0,y0,x1,y1=[int(v*2) for v in l["bb"]]
    c=im.crop((x0,y0,x1+1,y1+1)); w,h=c.size
    msk=Image.new("L",(w,h),0); ImageDraw.Draw(msk).polygon([(px*2-x0,py*2-y0) for px,py in l["esq"]],fill=255)
    px=c.load(); mp=msk.load()
    bn=Image.new("I",(w,h),0); bp=bn.load()
    for yy in range(h):
        for xx in range(w):
            if mp[xx,yy] and numero(*px[xx,yy]): bp[xx,yy]=1
    comps=[]; et=2
    for yy in range(h):
        for xx in range(w):
            if bp[xx,yy]==1:
                ImageDraw.floodfill(bn,(xx,yy),et)
                mnx=mny=10**9; mxx=mxy=-1; cnt=0
                for y2 in range(max(0,yy-80),min(h,yy+80)):
                    for x2 in range(w):
                        if bp[x2,y2]==et:
                            cnt+=1; mnx=min(mnx,x2); mxx=max(mxx,x2); mny=min(mny,y2); mxy=max(mxy,y2)
                comps.append([et,mnx,mny,mxx,mxy,cnt]); et+=1
    def es_uno(c_): return (c_[4]-c_[2]+1)>=16 and (c_[3]-c_[1]+1)*3<(c_[4]-c_[2]+1) and c_[5]>=8
    digs=[c_ for c_ in comps if 14<=c_[4]-c_[2]+1<=44 and (c_[5]>=25 or es_uno(c_))]
    if not digs: l["num"]=""; continue
    # agrupar dígitos de la misma línea y escoger el grupo más grande
    digs.sort(key=lambda c_:c_[1]); grupos=[]
    for c_ in digs:
        for g in grupos:
            if abs((g[2]+g[4])/2-(c_[2]+c_[4])/2)<10 and 0<=c_[1]-g[3]<=14:
                g[3]=max(g[3],c_[3]); g[2]=min(g[2],c_[2]); g[4]=max(g[4],c_[4]); g[5]+=c_[5]; g[6].append(c_[0]); break
        else: grupos.append([None,c_[1],c_[2],c_[3],c_[4],c_[5],[c_[0]]])
    g=max(grupos,key=lambda g:g[5])
    # dígitos de un número tienen la misma altura: se descartan piezas mucho más bajas
    altos={c_[0]:c_[4]-c_[2]+1 for c_ in comps}
    hmax=max(altos[e] for e in g[6]); g[6]=[e for e in g[6] if altos[e]>=0.7*hmax]
    ids=set(g[6]); out=Image.new("L",(g[3]-g[1]+31,g[4]-g[2]+31),255); op=out.load()
    for yy in range(g[2],g[4]+1):
        for xx in range(g[1],g[3]+1):
            if bp[xx,yy] in ids: op[xx-g[1]+15,yy-g[2]+15]=0
    from PIL import ImageFilter
    out=out.resize((out.size[0]*2,out.size[1]*2),Image.LANCZOS).filter(ImageFilter.MinFilter(3)).point(lambda v: 0 if v<160 else 255)
    t=leer(out)
    ndig=len(g[6])
    if len(t)!=ndig:
        # respaldo: cada dígito por separado (de izquierda a derecha)
        partes=[]
        for cid in sorted(g[6],key=lambda e: next(c_[1] for c_ in comps if c_[0]==e)):
            c_=next(c2 for c2 in comps if c2[0]==cid)
            o=Image.new("L",(c_[3]-c_[1]+31,c_[4]-c_[2]+31),255); oo=o.load()
            for yy in range(c_[2],c_[4]+1):
                for xx in range(c_[1],c_[3]+1):
                    if bp[xx,yy]==cid: oo[xx-c_[1]+15,yy-c_[2]+15]=0
            o=o.resize((o.size[0]*3,o.size[1]*3),Image.LANCZOS).filter(ImageFilter.MinFilter(3)).point(lambda v: 0 if v<160 else 255)
            ancho=c_[3]-c_[1]+1; alto=c_[4]-c_[2]+1
            if es_uno(c_): partes.append("1"); continue   # trazo vertical delgado = 1
            partes.append(leer(o)[:1])
        if all(partes): t="".join(partes)
    l["num"]=t
    if n%150==0: print(n,l["mz"],l["num"],flush=True)
json.dump(d,open("lotes-detectados.json","w"))
cajas={x.split()[0]:tuple(map(int,x.split()[1:])) for x in open('/home/ekz/src/alba-web/scripts/cajas-urbania.txt') if x.strip() and not x.startswith('#')}
ok=mal=sin=0; errores=[]
for lid,(a0,b0,a1,b1) in cajas.items():
    cx,cy=(a0+a1)/2,(b0+b1)/2
    cand=[l for l in lotes if l["bb"][0]<=cx<=l["bb"][2] and l["bb"][1]<=cy<=l["bb"][3]]
    if not cand: sin+=1; continue
    l=min(cand,key=lambda l:abs(l["cx"]-cx)+abs(l["cy"]-cy))
    if f'{l["mz"]}-{l["num"]}'==lid: ok+=1
    else: mal+=1; errores.append((lid,f'{l["mz"]}-{l["num"]}'))
print(f"Urbania: {ok} bien · {mal} mal · {sin} sin detectar"); print(errores[:30])
