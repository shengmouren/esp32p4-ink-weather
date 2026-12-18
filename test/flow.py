"""Exercise the real Qt voice/weather workflow with synthetic audio and a dummy serial adapter."""
import sys,threading,queue,time
from pathlib import Path
import numpy as np
BASE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE))
from speech import speak
from PyQt5.QtCore import Qt
import desk,weather,art,send,voice.link
from datetime import datetime,timedelta

class Stub(voice.link.Link):
    def run(self):
        self.ready=True;self.report('active',None)
        self.stop.wait(55)
        self.report('end','')

def mock(p):
    t=datetime.now()
    d={'current':{'time':t.isoformat(timespec='minutes'),'temperature_2m':9,'relative_humidity_2m':71,'wind_speed_10m':6.1,'weather_code':0,'is_day':1},'daily':{'time':[(t.date()+timedelta(days=i)).isoformat() for i in range(4)],'weather_code':[1,2,3,4],'temperature_2m_min':[1,2,3,4],'temperature_2m_max':[8,9,10,11],'precipitation_probability_max':[21]*4}}
    d.update(place=p);return d

voice.link.Link=Stub
weather.forecast=mock;send.find_port=lambda:'COM5'
app=desk.application()
w=desk.Window(False)
w.cfgpath=BASE/'tmp'/'voice-ui-test.json'
w.state_log=BASE/'tmp'/'voice-ui-test.log'
w.setAttribute(Qt.WA_DontShowOnScreen);w.show();w.resize(1190,784)
def until(ok):
    start=time.monotonic()
    while time.monotonic()-start<15:
        app.processEvents()
        if ok():return
        time.sleep(.02)
    raise RuntimeError((w.status.text(),w.voice_note.text(),w.city.text()))
def say(text):
    a=np.concatenate([np.zeros(12000),speak(text),np.zeros(18000)])
    a=np.int16(np.clip(a*3500,-32000,32000))
    data=a.tobytes()
    for i in range(0,len(data),640):
        w.link.audio.put(data[i:i+640].ljust(640,b'\0'))
w.voice_btn.click()
until(lambda:w.link and w.link.ready)
say('查询北京天气')
until(lambda:w.link.pending is not None)
assert w.place['name']=='北京' and w.link.pending[0]==art.pack(art.poster(mock(w.place)))
print('PASS speech -> Beijing -> 172800 bytes automatically submitted')
w.link.active=True;w.link.pending=None;w.link.report('refresh','北京')
say('查询杭州天气')
until(lambda:w.link.pending is not None)
print('pending:',w.link.pending[1])
assert w.link.pending[1]=='杭州' and w.ink_queued=='杭州'
say('查询南京天气')
until(lambda:w.ink_queued=='南京')
assert w.link.pending[1]=='南京'
print('PASS continuous recognition during refresh, queue keeps most recent query')
w.link.active=False;w.link.report('finish',('北京',4));until(lambda:not w.ink_busy)
w.switch(1);assert not w.voice_btn.isChecked()
w.close()
