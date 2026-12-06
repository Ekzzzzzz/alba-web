# Pasada 2: pared = píxel "no relleno" que forma parte de una línea recta larga (horizontal o vertical ≥ RUN px).
import json, time
from PIL import Image, ImageDraw, ImageFilter
t0=time.time()
im=Image.open("raw.png").convert("RGB"); W,H=im.size
data=im.get_flattened_data()
F=[(252,252,252),(252,124,124),(252,252,122),(130,195,138)]
nf=bytearray(W*H)
for i,(r,g,b) in enumerate(data):
    if min((r-a)**2+(g-bb)**2+(b-c)**2 for a,bb,c in F)>45*45: nf[i]=1
print("nofill",round(time.time()-t0,1))
RUN=34
wall=bytearray(W*H)
for y in range(H):
    o=y*W; x=0
    while x<W:
        if nf[o+x]:
            s=x
            while x<W and nf[o+x]: x+=1
            if x-s>=RUN: wall[o+s:o+x]=b"\x01"*(x-s)
        else: x+=1
for x in range(W):
    y=0
    while y<H:
        if nf[y*W+x]:
            s=y
            while y<H and nf[y*W+x]: y+=1
            if y-s>=RUN:
                for yy in range(s,y): wall[yy*W+x]=1
        else: y+=1
print("runs",round(time.time()-t0,1))
m=Image.frombytes("L",(W,H),bytes(wall)).point(lambda v:255 if v else 0).filter(ImageFilter.MaxFilter(3))
m.save("paredes3.png")
mask=m.point(lambda v:0 if v else 1).convert("I"); mp=mask.load()
G=json.load(open("~/src/alba-web/scripts/geo/georef.json")); cont=G["contorno_px"]
x0=min(p[0] for p in cont)-40; x1=max(p[0] for p in cont)+40; y0=min(p[1] for p in cont)-60; y1=max(p[1] for p in cont)+60
et=2
for y in range(y0,y1,4):
    for x in range(x0,x1,4):
        if mp[x,y]==1: ImageDraw.floodfill(mask,(x,y),et); et+=1
print("regiones",et-2,round(time.time()-t0,1))
st={}
for i,v in enumerate(mask.get_flattened_data()):
    if v<2: continue
    y,x=divmod(i,W); s=st.get(v)
    if s is None: st[v]=s=[0,x,y,x,y,{}]
    s[0]+=1
    if x<s[1]: s[1]=x
    if x>s[3]: s[3]=x
    if y>s[4]: s[4]=y
    f=s[5].get(y)
    if f is None: s[5][y]=[x,x]
    else:
        if x<f[0]: f[0]=x
        if x>f[1]: f[1]=x
def hull(pts):
    pts=sorted(set(pts))
    def cr(o,a,b): return (a[0]-o[0])*(b[1]-o[1])-(a[1]-o[1])*(b[0]-o[0])
    lo=[];hi=[]
    for p in pts:
        while len(lo)>=2 and cr(lo[-2],lo[-1],p)<=0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi)>=2 and cr(hi[-2],hi[-1],p)<=0: hi.pop()
        hi.append(p)
    return lo[:-1]+hi[:-1]
out=[]
for k,s in st.items():
    if s[0]<800 or s[0]>80000: continue
    fil=s[5]; af=sum(f[1]-f[0]+1 for f in fil.values())
    h=hull([(f[0],y) for y,f in fil.items()]+[(f[1]+1,y) for y,f in fil.items()]+[(f[0],y+1) for y,f in fil.items()]+[(f[1]+1,y+1) for y,f in fil.items()])
    out.append({"k":k,"a":s[0],"af":af,"caja":s[1:5],"casco":h})
json.dump(out,open("regiones3.json","w")); print("candidatas",len(out),round(time.time()-t0,1))
