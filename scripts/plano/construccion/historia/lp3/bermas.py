# Bermas verdes de la Av. Las Palmeras: manchas verdes alargadas en la franja central.
import json
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS=None
im=Image.open("../lp/raw.png").convert("RGB")
x0,x1=2230,2340
c=im.crop((x0,500,x1,3100)); px=c.load(); w,h=c.size
m=Image.new("L",(w,h),0); mp=m.load()
for y in range(h):
    for x in range(w):
        r,g,b=px[x,y]
        if g>r+25 and g>b+25: mp[x,y]=255
from PIL import ImageFilter
m=m.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.MinFilter(5))
res=[]
mp=m.load()
for y in range(h):
    for x in range(w):
        if mp[x,y]==255:
            ImageDraw.floodfill(m,(x,y),100)
            xs=[];ys=[]
            for yy in range(max(0,y),min(h,y+1200)):
                for xx in range(w):
                    if mp[xx,yy]==100: xs.append(xx); ys.append(yy); mp[xx,yy]=50
            if max(ys)-min(ys)>80: res.append([min(xs)+x0,min(ys)+500,max(xs)+x0,max(ys)+500])
print(res)
json.dump(res,open("bermas.json","w"))
