"""One-off exploration of public data services (run in GitHub Actions)."""
import requests, re, json, sys
S = requests.Session(); S.headers['User-Agent'] = 'apartment-search-probe/1.0 (private, non-commercial)'
def get(u, **kw):
    try:
        r = S.get(u, timeout=40, **kw); print('  ->', r.status_code, r.headers.get('content-type'), len(r.content)); return r
    except Exception as e:
        print('  !!', e); return None
def show(title): print('\n=====', title)

# 1. Noise: find the WMS for road noise in the Copenhagen agglomeration via the INSPIRE catalogue
show('INSPIRE catalogue search: noise road agglomeration')
for q in ['DK INSPIRE HH Noise Road - Agglomeration (Lden)', 'DK INSPIRE HH Noise Road - Agglomeration (Lnight)', 'DK INSPIRE HH Noise Rail - Agglomeration (Lden)']:
    u = 'https://inspire-geoportal.ec.europa.eu/srv/eng/csw?service=CSW&version=2.0.2&request=GetRecords&typeNames=csw:Record&resultType=results&elementSetName=full&constraintLanguage=CQL_TEXT&constraint_language_version=1.1.0&maxRecords=10&constraint=' + requests.utils.quote(f"AnyText LIKE '%{q}%'")
    print(q); r = get(u)
    if r is not None:
        txt = r.text
        for t in re.findall(r'<dc:title>(.*?)</dc:title>', txt)[:10]: print('   title:', t)
        for l in sorted(set(re.findall(r'https://haleconnect\.com/ows/services/[^<"\s?]+', txt)))[:10]: print('   wms:', l)
# also try known road major ones
show('Known haleconnect WMS capabilities')
for sid in ['org.223.a75380f9-cac1-4451-9513-3fce637340b2', 'org.223.71b8fc85-f97b-482a-ba0e-76ee6e10ad8c', 'org.223.a14d7345-0c4a-45ab-8fa8-0f78ecb23f05', 'org.223.0631c9a5-1a06-4232-b45a-8983a6fd13a0', 'org.223.2262a918-aa2b-4e6c-9b93-e77f5f388a08']:
    u = f'https://haleconnect.com/ows/services/{sid}_wms?SERVICE=WMS&Request=GetCapabilities'
    print(sid); r = get(u)
    if r is not None and r.ok:
        print('   service title:', (re.findall(r'<Title>(.*?)</Title>', r.text) or ['?'])[:4])
        print('   layers:', re.findall(r'<Name>(.*?)</Name>', r.text)[:12])
        print('   queryable:', re.findall(r'<Layer queryable="(\d)"', r.text)[:5], 'infoformats:', re.findall(r'<GetFeatureInfo>.*?</GetFeatureInfo>', r.text, re.S)[0][:400] if '<GetFeatureInfo>' in r.text else '')

# Miljøportal arealinfo noise layers (alternative)
show('Miljøportal geoserver capabilities (noise)')
for u in ['https://arealeditering-dist-geo.miljoeportal.dk/geoserver/ows?service=WMS&request=GetCapabilities',
          'https://geoserver.plandata.dk/geoserver/ows?service=WMS&request=GetCapabilities']:
    print(u); r = get(u)
    if r is not None and r.ok:
        names = re.findall(r'<Name>(.*?)</Name>', r.text)
        print('   n layers', len(names)); print('   noise-ish:', [n for n in names if re.search(r'st(ø|o)j|noise|lden|lnight', n, re.I)][:40])

# 2. Plandata WFS
show('Plandata WFS')
r = get('https://geoserver.plandata.dk/geoserver/wfs?service=WFS&version=2.0.0&request=GetCapabilities')
if r is not None and r.ok:
    names = re.findall(r'<Name>(.*?)</Name>', r.text)
    print('   layers:', [n for n in names if re.search(r'lokalplan|kommuneplan', n, re.I)][:40])
# sample: local plans near Gertrude Steins Vej (Ørestad) 55.617, 12.574 in EPSG:4326 -> bbox small
for layer in ['pdk:theme_pdk_lokalplan_vedtaget_v', 'pdk:theme_pdk_lokalplan_forslag_v', 'pdk:theme_pdk_lokalplan_vedtaget', 'pdk:theme_pdk_lokalplan_forslag']:
    u = ('https://geoserver.plandata.dk/geoserver/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=' + layer +
         '&outputFormat=application/json&count=3&srsName=EPSG:4326&bbox=55.612,12.566,55.622,12.582,urn:ogc:def:crs:EPSG::4326')
    print(layer); r = get(u)
    if r is not None and r.ok and r.text.startswith('{'):
        j = r.json(); print('   n:', j.get('numberMatched'), j.get('totalFeatures'))
        for f in j.get('features', [])[:3]: print('   props:', json.dumps(f['properties'], ensure_ascii=False)[:700])
    elif r is not None: print('   ', r.text[:300])

# 3. Mortgage rates: Statistics Denmark API — find tables about interest rates on mortgage loans
show('DST tables about rates')
r = get('https://api.statbank.dk/v1/tables?lang=en&format=JSON')
if r is not None and r.ok:
    for t in r.json():
        if re.search(r'mortgage|interest rate|lending', t['text'], re.I) and re.search(r'DNR|DNM|MPK|RENT', t['id']):
            print('  ', t['id'], t['text'], t['latestPeriod'])
