import sys
from PIL import Image, ImageDraw
Image.MAX_IMAGE_PIXELS=None
im=Image.open("../lp/raw.png").convert("RGB")
x0,y0,x1,y1=map(int,sys.argv[1:5]); paso=int(sys.argv[6]) if len(sys.argv)>6 else 50
c=im.crop((x0,y0,x1,y1)); d=ImageDraw.Draw(c)
for x in range((x0//paso+1)*paso,x1,paso):
    d.line([(x-x0,0),(x-x0,y1-y0)],fill=(0,160,255) if x%(paso*2) else (0,0,255),width=1); d.text((x-x0+2,2),str(x),fill=(0,0,200))
for y in range((y0//paso+1)*paso,y1,paso):
    d.line([(0,y-y0),(x1-x0,y-y0)],fill=(0,160,255) if y%(paso*2) else (0,0,255),width=1); d.text((2,y-y0+2),str(y),fill=(0,0,200))
s=min(2,1600/(x1-x0)); c.resize((int((x1-x0)*s),int((y1-y0)*s))).save(sys.argv[5])
