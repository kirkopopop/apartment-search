import requests, re, json
S = requests.Session(); S.headers['User-Agent'] = 'apartment-search-probe/1.0 (private, non-commercial)'
def get(u, **kw):
    try:
        r = S.get(u, timeout=30, **kw); print('  ->', r.status_code, r.headers.get('content-type'), len(r.content)); return r
    except Exception as e:
        print('  !!', str(e)[:200]); return None
def show(t): print('\n=====', t)
from math import *
def to3857(lat, lon):
    x = lon * 20037508.34 / 180; y = log(tan((90 + lat) * pi / 360)) / (pi / 180) * 20037508.34 / 180; return x, y
SV = {'road_night': 'org.223.2262a918-aa2b-4e6c-9b93-e77f5f388a08', 'rail_night': 'org.223.0631c9a5-1a06-4232-b45a-8983a6fd13a0',
      'air_night': 'org.223.a14d7345-0c4a-45ab-8fa8-0f78ecb23f05', 'roadmajor_night': 'org.223.a75380f9-cac1-4451-9513-3fce637340b2'}
r = get(f"https://haleconnect.com/ows/services/{SV['road_night']}_wms?SERVICE=WMS&Request=GetCapabilities")
print(r.text[:200]); 
m = re.search(r'<Layer queryable="1".*?</Layer>', r.text, re.S); print(m.group(0)[:1500] if m else 'no queryable layer')
print('CRS list:', sorted(set(re.findall(r'<CRS>(.*?)</CRS>', r.text)))[:20])
# test points: busy (H.C. Andersens Boulevard), quiet courtyard-ish (Ørestad Gertrude Steins Vej), Amager Strandvej, Valby
PTS = {'HCAndersensBlvd': (55.6745, 12.5700), 'GertrudeSteinsVej': (55.6155, 12.5745), 'AmagerStrandvej158': (55.6555, 12.6330), 'Kastrup_airport_edge': (55.6290, 12.6470), 'Valby_Ingrid_Marievej': (55.6600, 12.4940)}
show('Noise GetFeatureInfo')
for name, (lat, lon) in PTS.items():
    x, y = to3857(lat, lon); d = 15
    for key in ['road_night', 'rail_night', 'air_night']:
        lyr = 'envHealthDeterminantMeasure' if key != 'air_night' else 'EnvHealthDeterminantMeasure'
        u = (f"https://haleconnect.com/ows/services/{SV[key]}_wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetFeatureInfo&LAYERS={lyr}&QUERY_LAYERS={lyr}"
             f"&CRS=EPSG:3857&BBOX={x-d},{y-d},{x+d},{y+d}&WIDTH=3&HEIGHT=3&I=1&J=1&INFO_FORMAT=text/plain&FEATURE_COUNT=5")
        print(name, key); rr = get(u)
        if rr is not None: print('   ', rr.text[:900].replace('\n', ' | '))

show('Plandata alternatives')
for u in ['http://inspire.plandata.dk/geoserver/ows?service=wfs&version=1.0.0&request=GetCapabilities',
          'https://gisp.bpst.dk/ows?service=WFS&version=1.1.0&request=GetCapabilities',
          'https://geoserver.plandata.dk/geoserver/wfs?service=WFS&request=GetCapabilities',
          'https://kort.plandata.dk/', 'https://www.plandata.dk/', 'https://api.plandata.dk/']:
    print(u); rr = get(u)
    if rr is not None and rr.ok and 'Capabilities' in rr.text:
        names = re.findall(r'<Name>(.*?)</Name>', rr.text); print('   ', [n for n in names if re.search('lokalplan', n, re.I)][:30])

show('DST DNRNURI metadata')
rr = get('https://api.statbank.dk/v1/tableinfo/DNRNURI?lang=en&format=JSON')
if rr is not None and rr.ok:
    for v in rr.json()['variables']: print('  ', v['id'], v['text'], [ (x['id'], x['text']) for x in v['values'][:40]])
rr = get('https://api.statbank.dk/v1/tableinfo/DNRENTD?lang=en&format=JSON')
if rr is not None and rr.ok:
    for v in rr.json()['variables']: print('  ', v['id'], v['text'], [ (x['id'], x['text']) for x in v['values'][:60]])
