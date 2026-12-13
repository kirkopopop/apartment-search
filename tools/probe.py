import requests, re, io
from math import *
from PIL import Image
S = requests.Session(); S.headers['User-Agent'] = 'apartment-search-probe/1.0 (private, non-commercial)'
def merc(lat, lon): return lon * 20037508.34 / 180, log(tan((90 + lat) * pi / 360)) / (pi / 180) * 20037508.34 / 180
ROAD = ('org.223.2262a918-aa2b-4e6c-9b93-e77f5f388a08', 'envHealthDeterminantMeasure')
sid, lyr = ROAD
# 1) render 400x400 px over 1.2 km of central Copenhagen (3 m/px) and collect colours
x, y = merc(55.6745, 12.5700); h = 600
u = f"https://haleconnect.com/ows/services/{sid}_wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetMap&LAYERS={lyr}&STYLES=&CRS=EPSG:3857&BBOX={x-h},{y-h},{x+h},{y+h}&WIDTH=400&HEIGHT=400&FORMAT=image/png&TRANSPARENT=TRUE"
r = S.get(u, timeout=60); print('getmap', r.status_code, r.headers.get('content-type'), len(r.content))
im = Image.open(io.BytesIO(r.content)).convert('RGBA'); px = im.load()
from collections import Counter
cnt = Counter(px[i, j] for i in range(400) for j in range(400)); print('colours:', cnt.most_common(15))
# 2) for each frequent colour, query GetFeatureInfo at a pixel of that colour (same bbox/size) to learn its band
for col, n in cnt.most_common(12):
    if col[3] == 0: continue
    pts = [(i, j) for i in range(5, 395, 7) for j in range(5, 395, 7) if px[i, j] == col and all(px[i+a, j+b] == col for a in (-2, 2) for b in (-2, 2))][:2]
    for i, j in pts:
        g = S.get(f"https://haleconnect.com/ows/services/{sid}_wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetFeatureInfo&LAYERS={lyr}&QUERY_LAYERS={lyr}&STYLES=&CRS=EPSG:3857&BBOX={x-h},{y-h},{x+h},{y+h}&WIDTH=400&HEIGHT=400&I={i}&J={j}&INFO_FORMAT=text/xml&FEATURE_COUNT=10", timeout=60).text
        print(col, n, (i, j), [c.rsplit('/', 1)[-1] for c in re.findall(r'<hh:category[^>]*xlink:href="([^"]+)"', g)])
# 3) legend
r = S.get(f"https://haleconnect.com/ows/services/{sid}_wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetLegendGraphic&LAYER={lyr}&FORMAT=image/png", timeout=60); print('legend', r.status_code, len(r.content))
if r.ok:
    lg = Image.open(io.BytesIO(r.content)).convert('RGBA'); print('legend size', lg.size, Counter(lg.getdata()).most_common(12))
# 4) DST raw CSV
r = S.post('https://api.statbank.dk/v1/data', json={'table': 'DNRNURI', 'format': 'CSV', 'lang': 'en', 'variables': [
    {'code': 'INDSEK', 'values': ['1400']}, {'code': 'VALUTA', 'values': ['DKK']}, {'code': 'LØBETID1', 'values': ['ALLE']}, {'code': 'Tid', 'values': ['>=2025M11']},
    {'code': 'DATA', 'values': ['AL51EFFR']}, {'code': 'RENTFIX', 'values': ['S10A']}, {'code': 'LAANSTR', 'values': ['ALLE']}]}, timeout=40)
print(r.text[:700])
