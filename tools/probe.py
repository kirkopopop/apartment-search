import requests, re
from math import *
S = requests.Session(); S.headers['User-Agent'] = 'apartment-search-probe/1.0 (private, non-commercial)'
def to3857(lat, lon): return lon * 20037508.34 / 180, log(tan((90 + lat) * pi / 360)) / (pi / 180) * 20037508.34 / 180
SV = {'road': ('org.223.2262a918-aa2b-4e6c-9b93-e77f5f388a08', 'envHealthDeterminantMeasure'), 'rail': ('org.223.0631c9a5-1a06-4232-b45a-8983a6fd13a0', 'envHealthDeterminantMeasure'), 'air': ('org.223.a14d7345-0c4a-45ab-8fa8-0f78ecb23f05', 'EnvHealthDeterminantMeasure')}
PTS = {'HCAndersensBlvd': (55.6745, 12.5700), 'GertrudeSteinsVej7': (55.6155, 12.5745), 'AmagerStrandvej158': (55.6555, 12.6330), 'Kastrup_village': (55.6330, 12.6390), 'Valby_IngridMarievej': (55.6600, 12.4940), 'Hummeltoftevej_Virum': (55.7920, 12.4800), 'Ørestad_Boulevard': (55.6290, 12.5790)}
for name, (lat, lon) in PTS.items():
    x, y = to3857(lat, lon); d = 1
    out = []
    for k, (sid, lyr) in SV.items():
        u = (f"https://haleconnect.com/ows/services/{sid}_wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetFeatureInfo&LAYERS={lyr}&QUERY_LAYERS={lyr}"
             f"&CRS=EPSG:3857&BBOX={x-d},{y-d},{x+d},{y+d}&WIDTH=3&HEIGHT=3&I=1&J=1&INFO_FORMAT=text/xml&FEATURE_COUNT=10")
        t = S.get(u, timeout=40).text
        cats = re.findall(r'<hh:category[^>]*xlink:href="([^"]+)"', t)
        out.append(f"{k}={[c.rsplit('/',1)[-1] for c in cats]}")
    print(name, ' '.join(out))
def dst(table, vars_):
    r = S.post('https://api.statbank.dk/v1/data', json={'table': table, 'format': 'CSV', 'lang': 'en', 'variables': vars_}, timeout=40)
    print(table, r.status_code); print('\n'.join(l.split(';', 3)[-1] for l in r.text.splitlines()[-8:]))
dst('DNRNURI', [{'code': 'DATA', 'values': ['AL51EFFR']}, {'code': 'INDSEK', 'values': ['1400']}, {'code': 'VALUTA', 'values': ['DKK']}, {'code': 'LØBETID1', 'values': ['ALLE']}, {'code': 'RENTFIX', 'values': ['S10A', '1A5A', '1M3M']}, {'code': 'LAANSTR', 'values': ['ALLE']}, {'code': 'Tid', 'values': ['>=2026M08']}])
dst('DNRNUPI', [{'code': 'FORMÅL', 'values': ['B']}, {'code': 'DATA', 'values': ['EFFR']}, {'code': 'INDSEK', 'values': ['1400']}, {'code': 'VALUTA', 'values': ['DKK']}, {'code': 'LØBETID1', 'values': ['ALLE']}, {'code': 'RENTFIX', 'values': ['ALLE']}, {'code': 'LAANSTRREPO', 'values': ['ALLEAL00']}, {'code': 'Tid', 'values': ['>=2026M06']}])
