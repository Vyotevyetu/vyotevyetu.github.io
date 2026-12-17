import sys,glob
from PIL import Image,ImageDraw
out=sys.argv[1]; fs=sys.argv[2:]
H=260; ims=[]
for f in fs:
    try: im=Image.open(f).convert('RGB')
    except Exception: continue
    im.thumbnail((300,H)); ims.append((f,im))
cols=6; rows=(len(ims)+cols-1)//cols
o=Image.new('RGB',(cols*305,rows*(H+16)),'white'); d=ImageDraw.Draw(o)
for k,(f,im) in enumerate(ims):
    x,y=(k%cols)*305,(k//cols)*(H+16); o.paste(im,(x,y)); d.text((x+2,y+H+2),f[-28:]+f' {im.size}',fill='red')
o.save(out,quality=82)
