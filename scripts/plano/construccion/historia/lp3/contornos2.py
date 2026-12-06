# Contornos de manzanas = unión de sus lotes (cerrada) + vereda; parques = casco del verde + vereda.
import json, math, sys
from PIL import Image, ImageDraw, ImageFilter, ImageChops
Image.MAX_IMAGE_PIXELS=None
LP2="../lp2/"
cat=json.load(open(LP2+"catastro_borrador2.json"))["lotes"]
VEREDA=21   # px del render de 5000 (≈3 m): del borde del lote al borde exterior de la vereda
def dilatar(m,r):
    """Dilatación octogonal (alterna cuadrado 3x3 y cruz) ≈ disco de radio r."""
    for i in range(r):
        if i%2==0: m=m.filter(ImageFilter.MaxFilter(3))
        else:
            a=m
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)): a=ImageChops.lighter(a,ImageChops.offset(m,dx,dy))
            m=a
    return m
def trazar(mask):
    px=mask.load(); w,h=mask.size; ini=None
    for y in range(h):
        for x in range(w):
            if px[x,y]: ini=(x,y); break
        if ini: break
    if not ini: return []
    D=[(-1,0),(-1,-1),(0,-1),(1,-1),(1,0),(1,1),(0,1),(-1,1)]
    cont=[ini]; p=ini; b=(ini[0]-1,ini[1])
    for _ in range(400000):
        k=D.index((b[0]-p[0],b[1]-p[1]))
        for i in range(1,9):
            d=D[(k+i)%8]; q=(p[0]+d[0],p[1]+d[1])
            if 0<=q[0]<w and 0<=q[1]<h and px[q]:
                pd=D[(k+i-1)%8]; b=(p[0]+pd[0],p[1]+pd[1]); p=q; break
        else: break
        if p==ini: break
        cont.append(p)
    return cont
def dp(pts,eps):
    if len(pts)<3: return pts
    a,b=pts[0],pts[-1]; dx,dy=b[0]-a[0],b[1]-a[1]; L=math.hypot(dx,dy) or 1
    dmax,i=0,0
    for j in range(1,len(pts)-1):
        d=abs(dy*pts[j][0]-dx*pts[j][1]+b[0]*a[1]-b[1]*a[0])/L
        if d>dmax: dmax,i=d,j
    return dp(pts[:i+1],eps)[:-1]+dp(pts[i:],eps) if dmax>eps else [a,b]
def simplificar(c,eps):
    k=max(range(len(c)),key=lambda i:(c[i][0]-c[0][0])**2+(c[i][1]-c[0][1])**2)
    return dp(c[:k+1],eps)[:-1]+dp(c[k:]+[c[0]],eps)[:-1]
def manchas(mask):
    """Separa las manchas conexas → lista de máscaras (de mayor a menor)."""
    w,h=mask.size; m=mask.copy(); px=m.load(); out=[]
    for y in range(0,h,3):
        for x in range(0,w,3):
            if px[x,y]==255:
                ImageDraw.floodfill(m,(x,y),100)
                s=m.point(lambda v:255 if v==100 else 0); out.append(s)
                m=ImageChops.subtract(m,s.point(lambda v:100 if v else 0)); px=m.load()
    return sorted(out,key=lambda s:-sum(1 for v in s.getdata() if v))
def anillos(mask,ox,oy,eps=1.5,minimo=2000):
    res=[]
    for s in manchas(mask):
        if sum(1 for v in s.getdata() if v)<minimo: continue
        c=trazar(s); c=simplificar(c,eps)
        res.append([[x+ox,y+oy] for x,y in c])
    return res
salida={"vereda_px":VEREDA,"manzanas":{},"parques":{}}
mzs=sorted({l["mz"] for l in cat.values()})
for mz in mzs:
    ps=[l["poly"] for l in cat.values() if l["mz"]==mz]
    xs=[x for p in ps for x,y in p]; ys=[y for p in ps for x,y in p]
    m=VEREDA+12; ox,oy=min(xs)-m,min(ys)-m; W,H=max(xs)-ox+m,max(ys)-oy+m
    mk=Image.new("L",(W,H),0); d=ImageDraw.Draw(mk)
    for p in ps: d.polygon([(x-ox,y-oy) for x,y in p],fill=255)
    mk=mk.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.MinFilter(9))   # cierra las rayas entre lotes
    mk=dilatar(mk,VEREDA)
    salida["manzanas"][mz]=anillos(mk,ox,oy)
    print(mz,[len(a) for a in salida["manzanas"][mz]],flush=True)
json.dump(salida,open("contornos2.json","w"))
