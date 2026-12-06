import json, colorsys
from PIL import Image, ImageDraw, ImageFont
c=json.load(open("celdas.json"))
for x in c:
    x["bb"]=x["caja"]; x["cx"]=(x["bb"][0]+x["bb"][2])/2; x["cy"]=(x["bb"][1]+x["bb"][3])/2
P=list(range(len(c)))
def R(i):
    while P[i]!=i: P[i]=P[P[i]]; i=P[i]
    return i
T=8
import math
def dps(p,a,b):
    ax,ay=a;bx,by=b;px,py=p;dx,dy=bx-ax,by-ay;L=dx*dx+dy*dy
    t=0 if L==0 else max(0,min(1,((px-ax)*dx+(py-ay)*dy)/L))
    return math.hypot(px-ax-t*dx,py-ay-t*dy)
def dist(P1,P2):
    m=1e9
    for A,B in ((P1,P2),(P2,P1)):
        for p in A:
            for i in range(len(B)):
                d=dps(p,B[i],B[i-1])
                if d<m: m=d
    return m
for i,a in enumerate(c):
    for j in range(i+1,len(c)):
        b=c[j]
        if a["bb"][0]-T<=b["bb"][2] and b["bb"][0]-T<=a["bb"][2] and a["bb"][1]-T<=b["bb"][3] and b["bb"][1]-T<=a["bb"][3]:
            if dist(a["casco"],b["casco"])<=T: P[R(i)]=R(j)
g={}
for i,x in enumerate(c): g.setdefault(R(i),[]).append(i)
gs=sorted(g.values(),key=lambda v:(min(c[i]["bb"][1] for i in v)//300,min(c[i]["bb"][0] for i in v)))
for n,v in enumerate(gs):
    for i in v: c[i]["blq"]=n
json.dump(c,open("celdas.json","w"))
im=Image.open("raw.png").convert("RGB").crop((0,350,4600,3050)); d=ImageDraw.Draw(im,"RGBA")
f=ImageFont.truetype("/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf",60)
for n,v in enumerate(gs):
    r,gg,b=[int(255*t) for t in colorsys.hsv_to_rgb((n*0.137)%1,0.9,0.9)]
    for i in v: d.polygon([(p[0],p[1]-350) for p in c[i]["casco"]],fill=(r,gg,b,110))
    cx=sum(c[i]["cx"] for i in v)/len(v); cy=sum(c[i]["cy"] for i in v)/len(v)-350
    d.text((cx-30,cy-30),f"{n}:{len(v)}",fill=(0,0,0,255),font=f,stroke_width=4,stroke_fill=(255,255,255,255))
im.resize((2300,1350)).save("bloques.jpg",quality=85)
print(len(gs),"bloques", [len(v) for v in gs])
