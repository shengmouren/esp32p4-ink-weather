"""Manual full-board acceptance run. Sends Beijing and counts microphone packets only."""
from pathlib import Path
import time,sys,queue,threading
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import art,weather
from voice.link import Link
start=time.monotonic()
live=threading.Event()
done=threading.Event()
status=[]
def event(name,val):
    print(round(time.monotonic()-start,2),name,val,flush=True)
    if name=='active':live.set()
    if name=='finish':status.append(val[1]);done.set()
    if name=='end':done.set()
l=Link(event)
page=art.pack(art.poster(weather.forecast(weather.locations('北京')[0])))
l.thread.start()
try:
    if not live.wait(9):raise RuntimeError('stream start')
    l.submit(page,'北京')
    count=0
    while not done.is_set() and time.monotonic()-start<260:
        try:buf=l.audio.get(timeout=.2);count+=1
        except queue.Empty:continue
    print('frames',count,'elapsed',round(time.monotonic()-start,2))
    assert status and status[0] in (4,5)
finally:
    l.quit();l.thread.join(4)
