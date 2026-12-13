import requests, re, json
from math import *
S = requests.Session(); S.headers['User-Agent'] = 'apartment-search-probe/1.0 (private, non-commercial)'
def to3857(lat, lon):
    return lon * 20037508.34 / 180, log(tan((90 + lat) * pi / 360)) / (pi / 180) * 20037508.34 / 180
SV = {'road': 'org.223.2262a918-aa2b-4e6c-9b93-e77f5f388a08', 'rail': 'org.223.0631c9a5-1a06-4232-b45a-8983a6fd13a0', 'air': 'org.223.a14d7345-0c4a-45ab-8fa8-0f78ecb23f05'}
for key, lyr in [('road', 'envHealthDeterminantMeasure'), ('rail', 'envHealthDeterminantMeasure')]:
    lat, lon = (55.6745, 12.5700) if key == 'road' else (55.6555, 12.6330)
    x, y = to3857(lat, lon); d = 15
    for fmt in ['text/plain', 'text/xml']:
        u = (f"https://haleconnect.com/ows/services/{SV[key]}_wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetFeatureInfo&LAYERS={lyr}&QUERY_LAYERS={lyr}"
             f"&CRS=EPSG:3857&BBOX={x-d},{y-d},{x+d},{y+d}&WIDTH=3&HEIGHT=3&I=1&J=1&INFO_FORMAT={fmt}&FEATURE_COUNT=5")
        t = S.get(u, timeout=40).text
        t = re.sub(r'MULTIPOLYGON \(\(\(.*?\)\)\)', 'MULTIPOLYGON(...)', t, flags=re.S)
        t = re.sub(r'<gml:posList>.*?</gml:posList>', '<posList/>', t, flags=re.S)
        print('=====', key, fmt); print(t[:3000])
# bank loans
for tid in ['DNRNUPI', 'DNRNUPA', 'MPK3']:
    r = S.get(f'https://api.statbank.dk/v1/tableinfo/{tid}?lang=en&format=JSON', timeout=40)
    print('=====', tid, r.status_code)
    if r.ok:
        j = r.json(); print(j['text'])
        for v in j['variables']: print('  ', v['id'], v['text'], [(x['id'], x['text']) for x in v['values'][:25]])
# latest mortgage rates, households, by fixation
r = S.post('https://api.statbank.dk/v1/data', json={'table': 'DNRNURI', 'format': 'CSV', 'lang': 'en', 'variables': [
    {'code': 'DATA', 'values': ['AL51EFFR', 'AL50AAOP']}, {'code': 'INDSEK', 'values': ['1400']}, {'code': 'VALUTA', 'values': ['DKK']},
    {'code': 'LØBETID1', 'values': ['ALLE']}, {'code': 'RENTFIX', 'values': ['1M3M', '1A5A', 'S10A', 'ALLE']}, {'code': 'LAANSTR', 'values': ['ALLE']}, {'code': 'Tid', 'values': ['>=2026M01']}]}, timeout=40)
print('===== DNRNURI data', r.status_code); print(r.text[:3000])
