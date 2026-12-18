import copy
import sys
from pathlib import Path
from datetime import date,timedelta
from PIL import Image
import numpy as np
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
import art
import desk
def dummy():
    start=date(2026,1,31)
    return dict(place=dict(name='上海'),current=dict(time='2026-01-31T12:15',temperature_2m=-10.9,relative_humidity_2m=88,wind_speed_10m=35.6,is_day=1,weather_code=51),
        daily=dict(time=[str(start+timedelta(days=i)) for i in range(4)],weather_code=[0,95,1,0],temperature_2m_min=[-13,-10,-7,-4],temperature_2m_max=[2,4,5,9],precipitation_probability_max=[85]*4))
def check(page):
    for r,m in [(False,False),(True,False),(False,True),(True,True)]:
        b=art.pack(page,r,m)
        assert len(b)==172800
        v=np.frombuffer(b,dtype=np.uint8)
        assert set(v>>4)<=set(art.CODES) and set(v&15)<=set(art.CODES)
        im=np.column_stack([v>>4,v&15]).reshape(480,720)
        if m:im=im[:,::-1]
        if r:im=im[::-1,::-1]
        assert (im==np.array(page)).all()
d=dummy()
for code in [0,1,2,3,45,51,61,66,71,80,95]:
    d['current']['weather_code']=code
    d['current']['is_day']=code%2
    d['daily']['weather_code'][1]=code
    d['place']['name']='上海' if code%2 else 'Westminster'
    check(art.poster(d))
src=art.load_photo(root/'北京横屏预览.png')
for mode in range(3):
    for fit in (0,1):check(art.photo(src,fit,mode,fit,95))
app=desk.application()
w=desk.Window(False);w.cfgpath=root/'tmp/inktest.json'
w.got_weather(([d['place']],d,art.poster(d)))
assert w.tab==0
w.load(root/'北京横屏预览.png')
assert w.tab==1 and w.ready[1] is not None
w.fit.setCurrentIndex(1);w.mode.setCurrentIndex(2);w.turn_pic()
assert set(w.ready[1].tobytes())<=set([0,1])
w.switch(0);w.city.setText('上海');w.edit_city()
assert not w.pushbtn.isEnabled()
w.close()
print('OK: 11 weather cases, 6 image modes, 4 orientations, page switch and stale city guard')
