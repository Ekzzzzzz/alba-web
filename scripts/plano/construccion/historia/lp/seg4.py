# Lectura del plano completo (en desarrollo): segmenta las celdas de lote del render de 5000 px del PDF
# y clasifica su estado por el color de relleno (blanco libre, salmón vendido, amarillo inicial, verde reservado).
import time, json, sys
from PIL import Image, ImageDraw
t0=time.time()
im=Image.open("raw.png").convert("RGB")
W,H=im.size
MAPA=(0,440,4560,3030)
# pared = oscuro y poco saturado (líneas y textos negros/grises)
px=im.load()
mask=Image.new("I",(W,H),1)
mp=mask.load()
data=im.get_flattened_data()
w=0
for i,(r,g,b) in enumerate(data):
    # pared = todo lo que no se parece a un color de relleno (blanco, salmón, amarillo, verde claro)
    d=min((r-252)**2+(g-252)**2+(b-252)**2, (r-252)**2+(g-124)**2+(b-124)**2,
          (r-252)**2+(g-252)**2+(b-122)**2, (r-130)**2+(g-195)**2+(b-138)**2, (r-250)**2+(g-15)**2+(b-15)**2)
    if d>45*45:
        mp[i%W,i//W]=0; w+=1
print("paredes",w, round(time.time()-t0,1),"s")
# rellenar regiones desde semillas en una grilla
d=ImageDraw.Draw(mask)
etiqueta=2
for y in range(MAPA[1],MAPA[3],5):
    for x in range(MAPA[0],MAPA[2],5):
        if mp[x,y]==1:
            ImageDraw.floodfill(mask,(x,y),etiqueta); etiqueta+=1
print("regiones",etiqueta-2, round(time.time()-t0,1),"s")
# estadísticas por región: área, caja, extensión por fila, color medio
st={}
md=mask.get_flattened_data()
for i,v in enumerate(md):
    if v<2: continue
    x=i%W; y=i//W
    s=st.get(v)
    if s is None:
        st[v]=s=[0,x,y,x,y,0,0,0,{}]
    s[0]+=1
    if x<s[1]: s[1]=x
    if x>s[3]: s[3]=x
    if y<s[2]: s[2]=y
    if y>s[4]: s[4]=y
    r,g,b=data[i]; s[5]+=r; s[6]+=g; s[7]+=b
    f=s[8].get(y)
    if f is None: s[8][y]=[x,x]
    else:
        if x<f[0]: f[0]=x
        if x>f[1]: f[1]=x
print("estadísticas", round(time.time()-t0,1),"s")
out=[]
for k,s in st.items():
    a=s[0]
    if not (600<a<80000): continue
    filas=s[8]
    # casco convexo desde los extremos de cada fila
    pts=[(f[0],y) for y,f in filas.items()]+[(f[1],y) for y,f in filas.items()]
    pts=sorted(set(pts))
    def cross(o,a_,b_): return (a_[0]-o[0])*(b_[1]-o[1])-(a_[1]-o[1])*(b_[0]-o[0])
    lo=[];hi=[]
    for p in pts:
        while len(lo)>=2 and cross(lo[-2],lo[-1],p)<=0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi)>=2 and cross(hi[-2],hi[-1],p)<=0: hi.pop()
        hi.append(p)
    casco=lo[:-1]+hi[:-1]
    a_fila=sum(f[1]-f[0]+1 for f in filas.values())   # área con los huecos (textos) rellenos
    out.append({"k":k,"a":a,"af":a_fila,"caja":s[1:5],"rgb":[round(s[5]/a),round(s[6]/a),round(s[7]/a)],"casco":casco})
json.dump(out,open("regiones4.json","w"))
print("candidatas",len(out), round(time.time()-t0,1),"s")
