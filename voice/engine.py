"""Local-only speech engine. No recording, no network, no transcript log."""
from importlib.metadata import distribution
import time, re, unicodedata, queue
from collections import deque
from pathlib import Path
import numpy as np

BASE=Path(__file__).resolve().parent
MODEL=BASE/'model'

def normalize(text):
    text=unicodedata.normalize('NFKC',text).translate(str.maketrans('詢氣廣東門鄭蘇臺慶瀋長廈蘭濟寧陽龍貴','询气广东门郑苏台庆沈长厦兰济宁阳龙贵'))
    return re.sub(r'[\s，。？！、,.!?：:]+','',text)

def parse(text):
    # Only a complete weather query may reach the geocoder. Other speech is discarded.
    match=re.fullmatch(r'(?:请|帮我|请帮我)?(?:查询|查寻|查一下)(?:一下)?([\u4e00-\u9fff]{2,10}?)(?:今天|今日)?(?:的)?天气(?:预报|情况)?',normalize(text))
    if not match:return None
    city=match[1]
    if city in {'一下','今天','明天','后天','现在','这里','一下子','今日','本地','当地','一下的','未来','实时','当前'}:return None
    if any(word in city for word in ('天气','查询','明天','昨天','后天','未来','在哪','现在','一下','今天','预报','什么','的')):return None
    return city

def same_name(a,b):
    def base(x):
        if x.endswith(('市','区','县')) and len(x)>2:return x[:-1]
        return x
    return base(a)==base(b)

def choices_for_voice(city,locations):
    """Accept exact matches only. Fall back to a unique common Chinese homophone."""
    # Local exact forms have priority. Resolve a unique common homophone
    # locally before calling a fallback network geocoder.
    import nmc
    direct=nmc.lookup(city)
    if direct:return direct
    from pypinyin import lazy_pinyin
    key=lambda s:tuple(lazy_pinyin(s))
    want=key(city.removesuffix('市'))
    names=(BASE/'cities.txt').read_text('utf8').splitlines()
    options={s for s in names if key(s)==want and s!=city}
    if len(options)==1:
        matches=nmc.lookup(next(iter(options)))
        if matches:return matches
    places=[]
    try:places=locations(city)
    except ValueError as e:
        if not str(e).startswith('没有找到地点'):raise
    matches=[p for p in places if same_name(p['name'],city)]
    if matches:return matches
    raise ValueError('没有找到这个城市，请再说一次')

class Speech:
    def __init__(self):
        import sherpa_onnx as so
        cfg=so.VadModelConfig()
        cfg.silero_vad.model=str(distribution('silero-vad').locate_file('silero_vad/data/silero_vad.onnx'))
        cfg.sample_rate=16000
        cfg.silero_vad.threshold=.34
        cfg.silero_vad.min_speech_duration=.15
        cfg.silero_vad.min_silence_duration=.32
        cfg.silero_vad.max_speech_duration=7.5
        cfg.num_threads=1
        self.vad=so.VoiceActivityDetector(cfg,buffer_size_in_seconds=16)
        self.engine=so.OfflineRecognizer.from_sense_voice(
            model=str(MODEL/'model.int8.onnx'),tokens=str(MODEL/'tokens.txt'),
            num_threads=3,language='zh',use_itn=False,provider='cpu')
    def decode(self,audio):
        stream=self.engine.create_stream()
        stream.accept_waveform(16000,audio)
        self.engine.decode_stream(stream)
        return parse(stream.result.text)
    def run(self,link,report):
        self.vad.reset()
        history=deque(maxlen=320)
        total=0;tail=b'';last=0;prev='';last_city=0
        active=False
        try:
            while not link.stop.is_set():
                try:tail+=link.audio.get(timeout=.32)
                except queue.Empty:
                    if not link.thread.is_alive():break
                    continue
                if len(tail)<1024:continue
                samples=np.frombuffer(tail[:1024],dtype='<i2').astype('float32')
                tail=tail[1024:]
                samples-=np.mean(samples)
                rms=float(np.sqrt(np.mean(samples*samples)))
                samples/=32768.
                total+=512;history.append(samples)
                self.vad.accept_waveform(np.clip(samples*10,-1.,1.))
                if not active:
                    report('listening',None);active=True
                if time.monotonic()-last>=.1:
                    report('level',min(100,round(24*np.log10(1+rms/6))))
                    last=time.monotonic()
                while not self.vad.empty():
                    seg=self.vad.front
                    size=len(seg.samples)
                    pos=seg.start
                    self.vad.pop()
                    if size<6800 or size>129000:continue
                    # Preserve up to 320 ms of the quiet prefix "查询", plus the tail of 天气.
                    window=np.concatenate(history)
                    start=max(0,pos-5120-(total-window.size))
                    audio=window[start:]
                    gain=min(28.,.86/max(.01,float(np.max(np.abs(audio)))))
                    report('decode',None)
                    city=self.decode(audio*gain)
                    if not city and audio.size>size+3200:
                        # A clipped head or a preceding noise can confuse the first pass.
                        clip=window[max(0,pos-1024-(total-window.size)):]
                        if clip.size>=6800:city=self.decode(clip*gain)
                    del window,audio
                    if link.stop.is_set():return
                    if city:
                        now=time.monotonic()
                        if city!=prev or now-last_city>4:
                            prev=city;last_city=now
                            report('city',city)
                        else:report('repeat',city)
                    else:report('miss',None)
        finally:
            self.vad.reset()
