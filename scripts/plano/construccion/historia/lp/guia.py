import json, collections, math
from PIL import Image, ImageDraw, ImageFont
c=json.load(open("celdas.json"))
old=json.load(open("~/src/alba-web/scripts/leer_plano/lotes-plano.json"))["lotes"]
MZ={0:"H2",1:"H2",2:"G2",4:"F2",5:"E2",6:"I",7:"A2",8:"C2",9:"Z",10:"X",12:"B2",13:"D2",14:"U",15:"T",16:"Y",17:"W",18:"V",19:"S",20:"J",21:"K",22:"L",23:"M",24:"N",25:"O",26:"P",27:"Q",28:"H",30:"F",32:"D",35:"R",36:"G",38:"E",39:"C",42:"B",43:"A",44:"R",45:"A?"}
def dentro(px,py,p):
    k=False
    for i in range(len(p)):
        x1,y1=p[i];x2,y2=p[i-1]
        if (y1>py)!=(y2>py) and px<(x2-x1)*(py-y1)/(y2-y1)+x1: k=not k
    return k
lotes=[]
for x in c:
    if x["blq"] not in MZ or MZ[x["blq"]]=="X_": continue
    o=[l for l in old if dentro(x["cx"],x["cy"],l["esq"])]
    g=o[0] if o else None
    lotes.append({"i":len(lotes),"mz":MZ[x["blq"]],"casco":x["casco"],"cx":x["cx"],"cy":x["cy"],"af":x["af"],
                  "guess":(g["num"] if g and g["num"] and not g["por_confirmar"] else None),"gmz":g["mz"] if g else None,"fuente":g["fuente"] if g else None})
json.dump(lotes,open("lotes_v2.json","w"))
print(len(lotes), collections.Counter(l["mz"] for l in lotes))
f=ImageFont.truetype("/usr/share/fonts/liberation-sans-fonts/LiberationSans-Bold.ttf",17)
im=Image.open("raw.png").convert("RGB")
d=ImageDraw.Draw(im,"RGBA")
for l in lotes:
    d.polygon([tuple(p) for p in l["casco"]],outline=(0,200,255,255),width=2)
    t=f'{l["guess"] if l["guess"] else "?"}·{l["i"]}'
    x0=min(p[0] for p in l["casco"])+3; y0=max(p[1] for p in l["casco"])-21
    d.rectangle((x0,y0,x0+9*len(t)+8,y0+19),fill=(0,0,0,200))
    d.text((x0+3,y0),t,fill=(0,255,255),font=f)
im.save("guia.png")
