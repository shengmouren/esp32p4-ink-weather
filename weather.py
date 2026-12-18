"""Open-Meteo data for one city. No key and no location from the OS."""
from datetime import datetime, timedelta, timezone, date
from math import isfinite
import requests
import nmc

GEOCODE='https://geocoding-api.open-meteo.com/v1/search'
FORECAST='https://api.open-meteo.com/v1/forecast'
CURRENT='temperature_2m,relative_humidity_2m,is_day,weather_code,wind_speed_10m'
DAILY='weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max'
SHANGHAI=dict(name='上海',country='中国',country_code='CN',admin1='上海市',latitude=31.22222,longitude=121.45806)

def get(url,params):
    try:
        for attempt in range(2):
            try:
                reply=requests.get(url,params=params,timeout=(7,12))
                break
            except (requests.Timeout,requests.ConnectionError):
                if attempt:raise
        reply.raise_for_status()
        return reply.json()
    except requests.RequestException as e:
        raise ValueError('天气服务暂时不可用，请检查网络后重试') from e

def global_locations(name):
    name=name.strip()
    if len(name)<2:raise ValueError('请输入至少两个字，例如上海')
    if name in ('上海','上海市'):return [SHANGHAI]
    for query in dict.fromkeys([name, name[:-1] if len(name)>2 and name[-1] in '市区县' else name]):
        found=get(GEOCODE,dict(name=query,count=15,language='zh',format='json')).get('results',[])
        if found:break
    if not found:raise ValueError('没有找到地点，试试城市名或拼音')
    def priority(p):
        return (p['name'].rstrip('市')!=name.rstrip('市'),p.get('country_code')!='CN',
                not p.get('feature_code','').startswith('PPL'),-p.get('population',0))
    return sorted(found,key=priority)

def address(p):
    parts=[p.get(k,'') for k in ['country','admin1','admin2','name']]
    return ' · '.join(dict.fromkeys(v for v in parts if v))

def global_forecast(p):
    d=get(FORECAST,dict(latitude=p['latitude'],longitude=p['longitude'],current=CURRENT,
                daily=DAILY,timezone='auto',forecast_days=4))
    now=d['current']
    days=d['daily']
    t=datetime.fromisoformat(now['time'])
    clock=datetime.now(timezone(timedelta(seconds=d['utc_offset_seconds']))).replace(tzinfo=None)
    if abs((clock-t).total_seconds())>7200 or t.date().isoformat()!=days['time'][0]:
        raise ValueError('气象数据时间异常，请稍后重试')
    if any(not isfinite(float(now[k])) for k in CURRENT.split(',')):raise ValueError('当前天气数据不完整')
    for i in range(4):
        if date.fromisoformat(days['time'][i])!=t.date()+timedelta(days=i):
            raise ValueError('预报日期不完整')
        for k in DAILY.split(',')[:3]:
            if not isfinite(float(days[k][i])):raise ValueError('预报数据不完整')
    return dict(place=p,current=now,daily=days)

def locations(name):
    return nmc.lookup(name) or global_locations(name)

def forecast(p):
    p=nmc.best(p)
    if p.get("nmc"):
        for attempt in range(2):
            try:return nmc.weather(p)
            except (requests.RequestException,KeyError,TypeError,ValueError,AttributeError,IndexError):pass
        matches=[s for s in global_locations(p['name']) if s['name'].rstrip('市')==p['name'].rstrip('市') and s.get('country_code')=='CN' and p['admin1'].startswith(s.get('admin1','').rstrip('省市'))]
        if not matches:raise ValueError('天气服务暂时不可用，请稍后重试')
        data=global_forecast(matches[0]);data['place']=p
        return data
    return global_forecast(p)
