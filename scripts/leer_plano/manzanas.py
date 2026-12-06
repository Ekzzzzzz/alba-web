import json, subprocess, os
from PIL import Image, ImageDraw
im=Image.open("raw.png").convert("RGB")
W,H=im.size; MAPA=(0,440,4560,3030)
m=Image.new("I",(W,H),0); mp=m.load()
data=im.get_flattened_data()
for i,(r,g,b) in enumerate(data):
    if r>190 and g<90 and b<90: mp[i%W,i//W]=1
etq=2; comps=[]
for y in range(MAPA[1],MAPA[3],3):
    for x in range(MAPA[0],MAPA[2],3):
        if mp[x,y]==1:
            ImageDraw.floodfill(m,(x,y),etq); etq+=1
st={}
for i,v in enumerate(m.get_flattened_data()):
    if v<2: continue
    x=i%W; y=i//W; s=st.get(v)
    if s is None: st[v]=[x,y,x,y,1]
    else:
        s[0]=min(s[0],x); s[1]=min(s[1],y); s[2]=max(s[2],x); s[3]=max(s[3],y); s[4]+=1
grandes=[s for s in st.values() if s[3]-s[1]>=45 and s[3]-s[1]<=140 and s[4]>400]
grandes.sort(key=lambda s:(s[1]//60, s[0]))
# juntar letras vecinas en la misma línea (E + 2)
grupos=[]
for s in sorted(grandes,key=lambda s:s[0]):
    for g in grupos:
        if abs(g[1]-s[1])<30 and 0<=s[0]-g[2]<45:
            g[0]=min(g[0],s[0]); g[1]=min(g[1],s[1]); g[2]=max(g[2],s[2]); g[3]=max(g[3],s[3]); break
    else: grupos.append(list(s[:4]))
res=[]
for g in grupos:
    x0,y0,x1,y1=g
    c=im.crop((x0-15,y0-15,x1+15,y1+15)).convert("RGB")
    bn=Image.new("L",c.size,255); px=c.load(); bp=bn.load()
    for yy in range(c.size[1]):
        for xx in range(c.size[0]):
            r,gg,b=px[xx,yy]
            if r>190 and gg<90 and b<90: bp[xx,yy]=0
    bn=bn.resize((bn.size[0]*2//3,bn.size[1]*2//3)); bn.save("tmp_mz.png")
    t=subprocess.run(["tesseract","tmp_mz.png","-","--psm","8","-c","tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"],capture_output=True,text=True).stdout.strip()
    res.append({"texto":t,"caja":[x0,y0,x1,y1]})
print(len(res), sorted(r["texto"] for r in res))
json.dump(res,open("manzanas.json","w"))
