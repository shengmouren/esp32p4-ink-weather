"""Local station lookup and conversion for the public NMC forecast web site."""
import json,re,threading
from datetime import datetime, timezone, timedelta
from pathlib import Path
import requests
STATIONS=json.loads(Path(__file__).with_name('stations.json').read_text('utf8'))
TZ=timezone(timedelta(hours=8))
ROOT='https://www.nmc.cn/rest/'
def short(s):
    return s[:-1] if len(s)>2 and s[-1] in '市县区' else s
def place(s):
    return {'name':s['city'],'country':'中国','country_code':'CN','admin1':s['province'],'nmc':s['code'],'url':s['url']}
def lookup(name):
    name=''.join(name.split())
    probe=short(name)
    results=[]
    for s in STATIONS:
        city=s['city']
        if (short(city)==probe or
            (name.endswith(city) and name[:-len(city)] in (s['province'],short(s['province']))) or
            (s['province'] in name and short(name.removeprefix(s['province']))==short(city))):
            results.append(place(s))
    return sorted(results,key=lambda p:p['name']!=name)
def best(p):
    if p.get('nmc'):return p
    if p.get('country_code')=='CN':
        for candidate in lookup(p['name']):
            if short(candidate['admin1']).startswith(short(p.get('admin1','')).removesuffix('省')):
                return candidate
    return p
def value(v,low,high):
    try:x=float(v)
    except (TypeError,ValueError):return None
    return x if low<=x<=high else None
def symbol(t):
    for word,code in [('雷',95),('雪',71),('冻雨',66),('阵雨',80),('暴雨',65),('大雨',65),('中雨',63),('雨',61),('雾',45),('霾',45),('尘',45),('阴',3),('多云',2),('晴',0)]:
        if word in t:return code
    return 3
def get(url,**params):
    r=requests.get(ROOT+url,params=params,timeout=(3.5,5))
    r.raise_for_status()
    return r.json()
def weather(p):
    data=get('weather',stationid=p['nmc']).get('data')
    if not data:
        province=p['url'].split('/')[3]
        if not re.fullmatch('[A-Z]{3}',province):raise ValueError('station')
        match=next((s for s in get('province/'+province) if s['city']==p['name']),None)
        if not match:raise ValueError('station')
        p=place(match)
        data=get('weather',stationid=p['nmc'])['data']
    r=data['real']
    if r['station']['city']!=p['name']:raise ValueError('station mismatch')
    obs=r['weather']; t=datetime.fromisoformat(r['publish_time'])
    clock=datetime.now(TZ).replace(tzinfo=None)
    if not -1800<=(clock-t).total_seconds()<3*3600:raise ValueError('stale')
    h={'time':[],'weather_code':[],'text':[],'temperature_2m_min':[],'temperature_2m_max':[],
       'precipitation_probability_max':[None]*4}
    preds={x['date']:x for x in data['predict']['detail']}
    chart={x['time'].replace('/','-'):x for x in (data.get('tempchart') or [])}
    daytime=6<=clock.hour<18
    for i in range(4):
        key=(clock.date()+timedelta(days=i)).isoformat()
        rec=preds.get(key,{})
        day=rec.get('day',{}).get('weather',{}) or {}
        night=rec.get('night',{}).get('weather',{}) or {}
        alt=chart.get(key,{})
        hi=value(day.get('temperature'),-80,65)
        lo=value(night.get('temperature'),-80,65)
        if hi is None:hi=value(alt.get('max_temp'),-80,65)
        if lo is None:lo=value(alt.get('min_temp'),-80,65)
        def desc(*args):
            return next((k for k in args if isinstance(k,str) and re.search('[一-龥]',k)),'—')
        info=desc(day.get('info'),alt.get('day_text'),night.get('info'),alt.get('night_text'))
        if i==0:
            current=desc(obs.get('info'),(day if daytime else night).get('info'),info)
        if hi is not None and lo is not None:hi,lo=max(hi,lo),min(hi,lo)
        h['time'].append(key);h['weather_code'].append(symbol(info));h['text'].append(info)
        h['temperature_2m_max'].append(hi);h['temperature_2m_min'].append(lo)
    v=value(obs.get('temperature'),-80,65)
    wind=value((r.get('wind') or {}).get('speed'),0,180)
    if v is None or not any(x is not None for x in h['temperature_2m_max'][1:]):raise ValueError('missing')
    c={'time':t.isoformat(timespec='minutes'),'temperature_2m':v,'is_day':daytime,
       'relative_humidity_2m':value(obs.get('humidity'),0,100),'weather_code':symbol(current),'text':current,
       'wind_speed_10m':wind*3.6 if wind is not None else None}
    return dict(current=c,place=p,daily=h,source='nmc',wind=(r.get('wind') or {}).get('direct',''))
