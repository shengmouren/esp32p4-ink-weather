"""Paper artwork. The weather card uses exactly six solid inks."""
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageEnhance
from functools import lru_cache
from datetime import datetime, date
from pathlib import Path
import math
import numpy as np

K,W,Y,R,B,G=(0,1,2,3,5,6)
CODES=[K,W,Y,R,B,G]
RGB=[(20,25,32),(255,255,249),(255,210,31),(218,48,41),(26,72,158),(0,122,91)]
MAP=[0]*768
for i,c in zip(CODES,RGB):MAP[3*i:3*i+3]=c
def indexed(data=None):
    im=Image.new('P',(720,480),W) if data is None else Image.frombytes('P',(720,480),data)
    im.putpalette(MAP)
    return im

@lru_cache(maxsize=160)
def font(size,f='cn'):
    return ImageFont.truetype(str(Path('C:/Windows/Fonts')/dict(cn='msyhbd.ttc',reg='msyh.ttc',num='segoeuib.ttf',big='seguisb.ttf',bold='seguibl.ttf')[f]),size)

def condition(code):
    if code==0:return '晴','sun'
    if code<=2:return ('晴间多云' if code==1 else '多云'),'part'
    if code==3:return '阴','cloud'
    if code in (45,48):return '雾','fog'
    if code in (56,57,66,67):return '冻雨','rain'
    if code in (51,53,55):return '毛毛雨','rain'
    if code in (61,63,65):return {61:'小雨',63:'中雨',65:'大雨'}[code],'rain'
    if code in (71,73,75,77,85,86):return '降雪','snow'
    if code in (80,81,82):return '阵雨','rain'
    if code>=95:return '雷雨','storm'
    return '多云','part'

def weather_icon(d,x,y,code,day=True,scale=1):
    kind=condition(code)[1]
    def box(a,b,c,e):return (x+int(a*scale),y+int(b*scale),x+int(c*scale),y+int(e*scale))
    width=max(2,int(3*scale))
    if kind in ('sun','part'):
        dx,dy=(0,0) if kind=='sun' else (-6,-7)
        if day:
            for a in range(0,360,45):
                u,v=math.cos(math.radians(a)),math.sin(math.radians(a))
                d.line(box(dx+u*20,dy+v*20,dx+u*26,dy+v*26),K,width)
            d.ellipse(box(dx-15,dy-15,dx+15,dy+15),Y,K,width)
        else:
            d.ellipse(box(dx-18,dy-18,dx+18,dy+18),B,K,width)
            d.ellipse(box(dx-7,dy-24,dx+22,dy+5),W)
    if kind=='sun':return
    y+=int((7 if kind=='part' else -5 if kind in ('rain','fog','snow','storm') else 0)*scale)
    for off,fill in [(0,K),(3,W)]:
        d.rounded_rectangle(box(-23+off,-4+off,23-off,13-off),int((9-off)*scale),fill)
        d.ellipse(box(-13+off,-16+off,13-off,10-off),fill)
        d.ellipse(box(-20+off,-9+off,-1-off,9-off),fill)
    if kind=='rain':
        for i in (-12,0,12):d.line(box(i+1,18,i-3,26),B,width)
    if kind=='snow':
        for i in (-12,0,12):d.ellipse(box(i-2,19,i+2,23),B)
    if kind=='fog':
        for i in (18,25):d.line(box(-17,i,17,i),B,width)
    if kind=='storm':d.polygon([box(-3,8,8,8)[:2],box(-7,21,0,0)[:2],box(2,21,0,0)[:2],box(-4,32,0,0)[:2],box(12,16,0,0)[:2],box(3,16,0,0)[:2],box(8,8,0,0)[:2]],R)

def skyline(d,shanghai,day):
    # Hand-drawn screen-print skyline, with all strokes on the panel pixel grid.
    ell,poly,line,rect=d.ellipse,d.polygon,d.line,d.rectangle
    ell((453,101,603,251),Y)
    if not day:ell((486,85,623,214),W)
    for i in range(3):
        y=132+i*13
        line((383-i*12,y,433+i*6,y),B,3)
    for x,y in ((601,125),(642,111),(659,128)):
        line([(x-8,y-4),(x,y),(x+7,y-6)],K,3)
    if shanghai:
        for x,top,w in [(361,246,16),(381,224,22),(410,234,16),(501,200,29),(644,194,22),(665,222,18)]:
            rect((x,top,x+w,279),B)
            for y in range(top+6,267,9):line((x+4,y,x+w-5,y),W,2)
        # World Financial Center
        poly([(588,272),(610,154),(643,146),(630,272)],K)
        poly([(595,272),(612,184),(634,177),(624,272)],B)
        poly([(612,160),(636,154),(632,173),(610,178)],W)
        line((615,190,605,268),W,2)
        # Shanghai Tower
        poly([(536,272),(546,177),(560,104),(585,96),(582,150),(593,273)],K)
        poly([(542,269),(551,177),(562,109),(580,103),(576,156),(587,269)],W)
        poly([(544,266),(554,182),(577,108),(573,167),(581,266)],B)
        for y in range(129,260,12):
            x=round(566-(y-130)*.098)
            line((x-1,y,x+9+(y-130)//15,y-4),W,2)
        # Jin Mao
        line((512,160,512,237),K,4)
        for i in range(7):
            x,y=508-2*i,179+12*i
            rect((x,y,1024-x,y+20),K)
            line((x+3,y+5,1021-x,y+5),W,2)
        # Oriental Pearl
        x=458
        line((x,90,x,181),K,4)
        line((x,104,x,155),R,3)
        for yy,r in ((119,4),(139,8)):
            ell((x-r,yy-r,x+r,yy+r),R,K,2)
        for a in (-6,0,6):line((x+a,149,x+a,263),K,4)
        for a in (-33,33):line((x,221,x+a,278),K,7)
        for yy,r in ((177,20),(234,26)):
            ell((x-r,yy-r,x+r,yy+r),R,K,4)
            line((x-r+4,yy,x+r-4,yy),K,4)
            d.arc((x-r+6,yy-r+6,x+r-6,yy+r-6),211,265,W,3)
        for i,h in enumerate([8,12,19,19,24,15,9,16,11,12,10,8,19,24,12,16,18,12,24,13,9,18,6]):
            x=348+i*15
            rect((x,279-h,x+15,279),K)
            if h>13:line((x+5,285-h,x+9,285-h),Y,3)
    else:
        poly([(340,262),(412,194),(433,209),(506,123),(609,222),(641,177),(691,248),(691,279),(340,279)],B)
        poly([(457,183),(506,123),(559,174),(516,157),(505,173),(489,160)],W)
        poly([(339,279),(395,239),(418,253),(461,232),(570,275),(637,230),(691,250),(691,279)],G)
        for x,y in ((396,218),(417,236),(641,218),(665,196),(678,235)):
            for dy in range(0,min(44,257-y),12):poly([(x,y+dy),(x-13,y+dy+23),(x+13,y+dy+23)],K)
            rect((x-2,min(y+45,278),x+2,278),K)
    rect((337,278,691,283),K)
    for i in range(3):
        y=287+i*8
        line((347+i*20,y,687-i*20,y),B,4)
        line((381+i*35,y,393+i*35,y),W,4)
        line((599-i*12,y,631-i*12,y),W,4)
    poly([(506,289),(581,289),(571,299),(516,299)],R)
    rect((522,279,564,288),W,K,2)
    for x in range(526,562,7):rect((x,282,x+3,285),K)
    line((547,273,547,281),K,4)

def poster(data):
    im=indexed()
    d=ImageDraw.Draw(im)
    d.fontmode='1'
    def label(x,y,s,size,color=K,f='cn',anchor='lm',limit=700):
        while d.textlength(s,font=font(size,f))>limit and size>12:size-=1
        d.text((x,y),s,fill=color,font=font(size,f),anchor=anchor)
    p,c,h=data['place'],data['current'],data['daily']
    t=datetime.fromisoformat(c['time'])
    number=lambda v: str(round(v)) if v is not None else '—'
    if data.get('source')=='nmc':t=datetime.combine(date.fromisoformat(h['time'][0]),t.time())
    week='一二三四五六日'
    # Date and location
    d.ellipse((29,27,53,51),R)
    d.polygon([(30,44),(52,44),(41,60)],R)
    d.ellipse((36,34,46,44),W)
    name=p['name']
    if len(name)>10:name=name[:9]+'…'
    label(65,40,name,36,limit=135)
    label(336,41,f'{t.month:02d} 月 {t.day:02d} 日    星期{week[t.weekday()]}',23,anchor='mm')
    d.rounded_rectangle((531,21,691,61),20,K)
    label(611,40,t.strftime('%H:%M')+'  更新',20,W,anchor='mm')
    d.line((28,78,691,78),K,3)
    skyline(d, (name in ('上海','上海市','Shanghai') or p.get('admin1')=='上海市'),c['is_day'])
    # Current reading, range and conditions
    temperature=str(round(c['temperature_2m']))
    sz=136
    while d.textlength(temperature,font=font(sz,'bold'))>201:sz-=2
    label(23,146,temperature,sz,K,'bold')
    x=25+int(d.textlength(temperature,font=font(sz,'bold')))
    label(x,126,'°C',48,K,'num')
    weather_icon(d,54,239,c['weather_code'],c['is_day'],.84)
    label(90,237,c.get('text') or condition(c['weather_code'])[0],26,limit=105)
    lo,hi=number(h['temperature_2m_min'][0]),number(h['temperature_2m_max'][0])
    label(306,237,f'{lo}° ~ {hi}°',24,K,'num','rm',108)
    label(28,286,'湿度',20,B)
    label(82,287,f"{number(c['relative_humidity_2m'])}%",23,K,'num')
    d.line((157,278,157,299),K,2)
    label(176,286,'风速',20,B)
    label(226,287,('—' if c['wind_speed_10m'] is None else f"{c['wind_speed_10m']/3.6:.1f} m/s"),21,K,'num')
    d.line((28,321,691,321),K,3)
    for i in range(1,4):
        dt=date.fromisoformat(h['time'][i])
        x=28+(i-1)*226
        if i>1:d.line((x-12,343,x-12,419),K,2)
        code=h['weather_code'][i]
        label(x+6,353,('明天' if i==1 else '周'+week[dt.weekday()]),22,B)
        label(x+69,353,f'{dt.month:02d}/{dt.day:02d}',20,K,'num')
        weather_icon(d,x+172,372,code,True,1.03)
        lo,hi=number(h['temperature_2m_min'][i]),number(h['temperature_2m_max'][i])
        label(x+6,396,f'{lo}° / {hi}°',29,K,'num',limit=128)
        label(x+172,413,h['text'][i] if h.get('text') else condition(code)[0],17,K,anchor='mm',limit=74)
    d.line((28,434,691,434),K,2)
    precip=h['precipitation_probability_max'][0]
    if data.get('source')=='nmc':
        wind=data.get('wind','')
        label(29,453,'风向  '+(wind if isinstance(wind,str) and '风' in wind else '—'),17)
        label(690,453,'中央气象台   /   nmc.cn',17,K,'cn','rm')
    else:
        label(29,453,'今日降水概率  '+(f'{round(precip)}%' if precip is not None else '—'),17)
        label(690,453,'Open-Meteo.com   /   GeoNames',16,K,'big','rm')
    return im

def photo(image,fit=0,mode=0,turns=0,light=100):
    src=image.rotate(-90*(turns%4),expand=True) if turns else image.copy()
    if src.mode!='RGB':src=src.convert('RGB')
    if fit:
        src=ImageOps.fit(src,(720,480),method=Image.Resampling.LANCZOS)
    else:
        src=ImageOps.contain(src,(720,480),method=Image.Resampling.LANCZOS)
    src=ImageEnhance.Brightness(src).enhance(light/100)
    if mode==2:
        vals=np.array(src.convert('L').convert('1'),dtype=np.uint8)
    else:
        # Use a nominal RGB palette for quantisation; display with the six ink swatches.
        palette=Image.new('P',(1,1))
        palette.putpalette([0,0,0, 255,255,255, 255,224,0, 230,30,22, 18,56,194, 0,145,73])
        src=ImageEnhance.Color(src).enhance(1.19)
        pal=src.quantize(palette=palette,dither=Image.Dither.NONE if mode==1 else Image.Dither.FLOYDSTEINBERG)
        vals=np.asarray(CODES,dtype=np.uint8)[np.asarray(pal)]
    canvas=np.full((480,720),W,dtype=np.uint8)
    w,h=src.size
    x,y=(720-w)//2,(480-h)//2
    canvas[y:y+h,x:x+w]=vals
    return indexed(canvas.tobytes())

def load_photo(path):
    with Image.open(path) as im:
        if im.width*im.height>60000000:raise ValueError('图片太大，请选择 6000 万像素以内的照片')
        im.draft('RGB',(2048,2048))
        im=ImageOps.exif_transpose(im)
        im.thumbnail((2400,2400),Image.Resampling.LANCZOS)
        if 'A' in im.getbands() or 'transparency' in im.info:
            layer=im.convert('RGBA')
            base=Image.new('RGB',im.size,'white')
            base.paste(layer,mask=layer.getchannel('A'))
            return base
        return im.convert('RGB')

def pack(page,rotate=False,mirror=False):
    arr=np.asarray(page)
    if arr.shape!=(480,720) or not set(page.tobytes())<=set(CODES):
        raise ValueError('无效的墨水屏页面')
    if rotate:arr=arr[::-1,::-1]
    if mirror:arr=arr[:,::-1]
    # Landscape: 480 rows of 720 consecutive pixels, high nibble first.
    # Do not transpose the raster: using a 480-pixel stride aliases every third column group.
    native=arr
    return ((native[:,::2]<<4)|native[:,1::2]).tobytes()
