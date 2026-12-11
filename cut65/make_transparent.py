"""Re-mask the existing application logo, with no rectangular backing."""
from pathlib import Path
from PIL import Image
import base64

basis=[((34,50,73),(218,230,242)),((20,107,169),(59,176,240)),((89,145,185),(122,196,239))]
for name in ('logo_header','logo_header_small','logo_canvas'):
 p=Path(name+'.png')
 src=Image.open(p).convert('RGB')
 result=Image.new('RGBA',src.size)
 for y in range(src.height):
  for x in range(src.width):
   deficit=[255-v for v in src.getpixel((x,y))]
   fits=[]
   for ink,dark in basis:
    d=[255-v for v in ink]
    weight=max(0.,min(1.0,sum(a*b for a,b in zip(deficit,d))/sum(a*a for a in d)))
    error=sum((a-weight*b)**2 for a,b in zip(deficit,d))
    fits.append((error,weight,dark))
   _,t,rgb=min(fits)
   t=0 if t<.082 else min(1.,(t-.045)*1.12)
   result.putpixel((x,y),(*rgb,round(255*t)) if t else (0,0,0,0))
 seen=set()
 for y in range(result.height):
  for x in range(result.width):
   xy=(x,y)
   if xy in seen or result.getpixel(xy)[3]==0:continue
   region=[xy];seen.add(xy)
   for a,b in region:
    for m in range(max(0,a-1),min(result.width,a+2)):
     for n in range(max(0,b-1),min(result.height,b+2)):
      q=(m,n)
      if q not in seen and result.getpixel(q)[3]>0:region.append(q);seen.add(q)
   if len(region)<4:
    for q in region:result.putpixel(q,(0,0,0,0))
 alpha=result.getchannel('A')
 assert all(alpha.getpixel(p)==0 for p in [(0,0),(0,result.height-1),(result.width-1,0),(result.width-1,result.height-1)])
 assert .38 < alpha.histogram()[0]/(result.width*result.height) < .85
 assert alpha.getextrema()==(0,255)
 result.save(name+'_alpha.png',optimize=True)
 Path(name+'.png.b64').write_text(base64.b64encode(Path(name+'_alpha.png').read_bytes()).decode('ascii'),encoding='ascii')
 bg=Image.new('RGBA',result.size,(22,25,30,255));bg.alpha_composite(result)
 bg.save(name+'_dark_preview.png')
