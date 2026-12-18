"""Build the local list of Chinese stations, using the NMC forecast site's province directory."""
from pathlib import Path
import requests,time,json,concurrent.futures
ROOT='https://www.nmc.cn/rest/province'
def fetch(url):
    for i in range(3):
        try:
            r=requests.get(url,timeout=(4,7));r.raise_for_status()
            d=r.json()
            if isinstance(d,list) and d:return d
        except requests.RequestException:pass
        time.sleep(.25)
    raise ValueError('station list unavailable '+url)
def main():
    provinces=fetch(ROOT)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        lists=pool.map(fetch,[ROOT+'/'+p['code'] for p in provinces])
        rows=[s for region in lists for s in region if s.get('code') and s.get('city')]
    if len(rows)<260 or not all(any(s['city']==city for s in rows) for city in ['北京','上海','杭州','南京']):raise ValueError('incomplete')
    out=Path(__file__).with_name('stations.json')
    out.with_suffix('.tmp').write_text(json.dumps(rows,ensure_ascii=False,separators=(',',':')),'utf8')
    out.with_suffix('.tmp').replace(out)
    print(len(rows),'stations,',len(provinces),'regions')
if __name__=='__main__':main()
