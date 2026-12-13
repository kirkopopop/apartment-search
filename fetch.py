"""Fetch Copenhagen-area condo listings (Boligsiden) and recent sale prices (Boliga).

Writes data/listings.csv, data/pulse.csv and appends to data/history.csv on every run.
Writes data/comps.csv and data/months.csv when run with --sold (weekly).
Adds night-time noise per flat (Miljøstyrelsen noise maps, cached in data/noise_cache.csv)
and writes data/rates.csv (new household loan rates from Statistics Denmark) on every run.
"""
import csv, io, json, re, statistics, sys, time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import requests
from math import log, tan, pi
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (apartment-search personal tool)", "Accept-Language": "da,en;q=0.8"}
CPH = ZoneInfo("Europe/Copenhagen")
MUNIS = ["københavn", "frederiksberg", "gentofte", "gladsaxe", "lyngby-taarbæk", "herlev", "rødovre", "hvidovre", "tårnby", "dragør"]
BUSY = {"ørestads boulevard","amagerbrogade","amager boulevard","roskildevej","jagtvej","lyngbyvej","h.c. andersens boulevard","vesterbrogade","nørrebrogade","frederikssundsvej","tagensvej","strandvejen","åboulevard","ågade","borups allé","hillerødgade","ingerslevsgade","kalvebod brygge","sydhavnsgade","vasbygade","folehaven","gammel køge landevej","p. knudsens gade","ellebjergvej","vigerslevvej","toftegårds allé","valby langgade","jyllingevej","bispeengbuen","nordhavnsvej","kalkbrænderihavnsgade","center boulevard","englandsvej","lyngby hovedgade","klampenborgvej","hareskovvej","gladsaxevej","søborg hovedgade","buddingevej","gyldenløvesgade","nørre søgade","vester søgade","dag hammarskjölds allé","østerbrogade","godthåbsvej","peter bangs vej","ålholmvej","enghavevej","sjælør boulevard","falkoner allé","istedgade","gothersgade","øster voldgade","tuborgvej","hvidovrevej","avedøre havnevej","kastrupvej","røde mellemvej","kongevejen","bernstorffsvej","jægersborg allé","gammel kongevej","frederiksborgvej","utterslevvej","tomsgårdsvej","nordre fasanvej","søndre fasanvej","vigerslev allé","scandiagade"}
SOLD_QUERIES = [(2300,2300),(2450,2450),(2500,2500),(2400,2400),(1500,1799),(2100,2100),(2150,2150),(2200,2200),(1000,1499),(2720,2720),(2700,2700),(2000,2000),(2900,2900),(2860,2860),(2880,2880),(2800,2800),(2830,2830),(2730,2730),(2610,2610),(2770,2770),(2791,2791)]


def get(url, **kw):
    for attempt in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=30, **kw)
            if r.status_code == 200:
                return r
            print(f"HTTP {r.status_code} {url}", file=sys.stderr)
        except requests.RequestException as e:
            print(f"error {e} {url}", file=sys.stderr)
        time.sleep(3 * (attempt + 1))
    raise SystemExit(f"giving up on {url}")


def median(v):
    v = [x for x in v if x is not None]
    return round(statistics.median(v)) if v else ""


def area(muni, z):
    if muni != "København":
        return muni
    if z < 1500: return "Indre By"
    if z < 1800: return "Vesterbro"
    return {2100: "Østerbro", 2150: "Nordhavn", 2200: "Nørrebro", 2300: "Amager / Ørestad", 2400: "Nordvest", 2450: "Sydhavn", 2500: "Valby", 2700: "Brønshøj", 2720: "Vanløse", 2900: "Hellerup"}.get(z, f"København {z}")


def floor_door(f, d):
    s = ""
    if f not in (None, ""):
        s = "st." if str(f) == "0" else f"{f}."
    if d:
        s += (" " if s else "") + d
    return s


def fetch_listings():
    rows, seen = [], set()
    for m in MUNIS:
        for p in range(1, 41):
            j = get("https://api.boligsiden.dk/search/cases", params={"addressTypes": "condo", "municipalities": m, "priceMax": 8000000, "per_page": 50, "page": p}).json()
            cases = j.get("cases") or []
            if not cases:
                break
            for c in cases:
                if c["caseID"] in seen:
                    continue
                seen.add(c["caseID"])
                a = c.get("address") or {}
                tom = (c.get("timeOnMarket") or {}).get("total") or {}
                oh = (c.get("nextOpenHouse") or {}).get("date") or ""
                co = c.get("coordinates") or {}
                rows.append(dict(
                    id=c["caseID"], muni=(a.get("municipality") or {}).get("name"), slug=c.get("slugAddress") or c.get("slug") or "",
                    road=a.get("roadName") or "", no=a.get("houseNumber") or "", floor=a.get("floor"), door=a.get("door"),
                    zip=a.get("zipCode") or 0, city=a.get("cityName") or "", price=c.get("priceCash") or 0, m2=c.get("housingArea") or 0,
                    rooms=c.get("numberOfRooms") or 0, ppm=c.get("perAreaPrice"), days=tom.get("days", c.get("daysOnMarket")) or 0,
                    chg=c.get("priceChangePercentage") or 0, mo=c.get("monthlyExpense") or "", elev=bool(c.get("hasElevator")),
                    balc=bool(c.get("hasBalcony") or c.get("hasTerrace")), en=(c.get("energyLabel") or "").upper(), yr=c.get("yearBuilt") or 0,
                    oh=oh, lat=co.get("lat"), lon=co.get("lon")))
            time.sleep(0.3)
    return [r for r in rows if r["m2"] and r["price"]]


def write_listings(A):
    C = [r for r in A if r["rooms"] >= 3 and r["elev"] and r["yr"] >= 1990]
    def oh(d):
        if not d:
            return ""
        t = datetime.fromisoformat(d.replace("Z", "+00:00")).astimezone(CPH)
        return f"{t.day} {t.strftime('%b')}, {t.strftime('%H:%M')}"
    out = io.StringIO()
    w = csv.writer(out, delimiter=";", lineterminator="\n")
    w.writerow("id;address;area;zip;price;m2;rooms;kr_m2;days;price_change_pct;monthly;balcony;energy;built;busy_road;open_house;slug;lat;lon".split(";"))
    for r in C:
        fd = floor_door(r["floor"], r["door"])
        addr = f"{r['road']} {r['no']}{', ' + fd if fd else ''}, {r['zip']} {r['city']}".replace(";", ",")
        w.writerow([r["id"][:8], addr, area(r["muni"], r["zip"]), r["zip"], r["price"], r["m2"], r["rooms"], r["ppm"], r["days"], r["chg"], r["mo"],
                    1 if r["balc"] else 0, r["en"], r["yr"], 1 if r["road"].lower() in BUSY else 0, oh(r["oh"]), r["slug"],
                    f"{r['lat']:.5f}" if r["lat"] is not None else "", f"{r['lon']:.5f}" if r["lon"] is not None else ""])
    open("data/listings.csv", "w", encoding="utf-8").write(out.getvalue())

    def st(L):
        return [len(L), sum(r["days"] <= 7 for r in L), round(100 * sum(r["chg"] < 0 for r in L) / len(L)), median([r["days"] for r in L]), median([r["ppm"] for r in L]), median([r["price"] for r in L])]
    with open("data/pulse.csv", "w", encoding="utf-8") as f:
        f.write("scope;listings;new_7d;share_cut_pct;median_days;median_kr_m2;median_price\n")
        f.write("All condos up to 8 M kr, Copenhagen area;" + ";".join(map(str, st(A))) + "\n")
        f.write("Your segment: 3+ rooms, elevator, built 1990+, up to 8 M kr;" + ";".join(map(str, st(C))) + "\n")

    today = datetime.now(CPH).date().isoformat()
    line = ";".join(map(str, [today, len(A), sum(r["days"] <= 7 for r in A), len(C), sum(r["days"] <= 7 for r in C), round(100 * sum(r["chg"] < 0 for r in C) / len(C)), median([r["ppm"] for r in C])]))
    hdr = "date;all_listings;all_new_7d;our_segment;segment_new_7d;segment_share_cut_pct;segment_median_kr_m2"
    try:
        old = [l for l in open("data/history.csv", encoding="utf-8").read().splitlines()[1:] if l and not l.startswith(today)]
    except FileNotFoundError:
        old = []
    open("data/history.csv", "w", encoding="utf-8").write("\n".join([hdr] + old + [line]) + "\n")
    print(f"listings: {len(A)} condos, {len(C)} in segment")


def fetch_sold():
    cut = (datetime.now(CPH).date() - timedelta(days=365)).isoformat()
    S = []
    for a, b in SOLD_QUERIES:
        for p in range(1, 13):
            r = get("https://www.boliga.dk/salg/resultater", params={"propertyType": 3, "zipcodeFrom": a, "zipcodeTo": b, "salesDateMin": int(cut[:4]), "buildYearMin": 1990, "searchTab": 1, "sort": "date-d", "page": p})
            trs = BeautifulSoup(r.text, "html.parser").select("table tr")[1:]
            if not trs:
                break
            old = False
            for tr in trs:
                td = [re.sub(r"\s+", " ", t.get_text(" ")).strip() for t in tr.find_all("td")]
                if len(td) < 7:
                    continue
                dm = re.search(r"(\d\d)-(\d\d)-(\d{4})\s*(.*)", td[2])
                if not dm:
                    continue
                d = f"{dm.group(3)}-{dm.group(2)}-{dm.group(1)}"
                if d < cut:
                    old = True
                    continue
                if not dm.group(4).strip().startswith("Alm. Salg"):
                    continue
                addr = re.sub(r"^Ejerlejlighed\s*E?\s*Ejerlejlighed\s*", "", td[0])
                zm = re.search(r"(\d{4}) [^\d]+$", addr)
                mm = re.search(r"(\d+) m²\s*([\d.]+) kr", td[3])
                if not mm:
                    continue
                ppm = int(mm.group(2).replace(".", ""))
                if ppm < 10000:
                    continue
                road = re.sub(r"\s+\d+\s?[A-Za-z]?$", "", re.sub(r"\s+\d{4}\s.*$", "", addr.split(",")[0])).strip()
                pct = float(td[6].replace("%", "").replace(",", ".").replace("−", "-")) if "%" in td[6] else None
                S.append(dict(q=a, date=d, zip=int(zm.group(1)) if zm else a, road=road, ppm=ppm, pct=pct))
            if old:
                break
            time.sleep(0.5)
    if len(S) < 200:
        raise SystemExit(f"only {len(S)} sales parsed - Boliga page layout may have changed; keeping old comps")

    def q(v, p):
        v = sorted(x for x in v if x is not None)
        if not v:
            return ""
        i = (len(v) - 1) * p
        lo, hi = int(i), min(int(i) + 1, len(v) - 1)
        return round(v[lo] + (v[hi] - v[lo]) * (i - lo))

    def mp(L):
        v = sorted(s["pct"] for s in L if s["pct"] is not None)
        return (int(v[len(v) // 2]) if v[len(v) // 2] == int(v[len(v) // 2]) else v[len(v) // 2]) if v else ""

    def agg(L):
        return [len(L), q([s["ppm"] for s in L], .5), q([s["ppm"] for s in L], .25), q([s["ppm"] for s in L], .75), mp(L)]

    def group(key):
        g = {}
        for s in S:
            g.setdefault(key(s), []).append(s)
        return g

    lines = ["level;key;sales;median_kr_m2;p25_kr_m2;p75_kr_m2;median_ask_to_sold_pct", ";".join(map(str, ["all", "all"] + agg(S)))]
    lines += [";".join(map(str, ["group", k] + agg(L))) for k, L in group(lambda s: s["q"]).items()]
    lines += [";".join(map(str, ["zip", k] + agg(L))) for k, L in group(lambda s: s["zip"]).items() if len(L) >= 3]
    lines += [";".join(map(str, ["street", k] + agg(L))) for k, L in group(lambda s: f"{s['road']}|{s['zip']}").items() if len(L) >= 2]
    open("data/comps.csv", "w", encoding="utf-8").write("\n".join(lines) + "\n")

    this_month = datetime.now(CPH).date().isoformat()[:7]
    mon = ["month;sales;median_kr_m2;median_ask_to_sold_pct"]
    for k, L in sorted(group(lambda s: s["date"][:7]).items()):
        if cut[:7] < k < this_month:
            mon.append(";".join(map(str, [k, len(L), q([s["ppm"] for s in L], .5), mp(L)])))
    open("data/months.csv", "w", encoding="utf-8").write("\n".join(mon) + "\n")
    print(f"sold: {len(S)} sales")


# --- Night-time noise (Lnight) from Miljøstyrelsen's strategic noise maps (2022, valid to 2027) ---
NOISE = {
    "road": ("org.223.2262a918-aa2b-4e6c-9b93-e77f5f388a08", "envHealthDeterminantMeasure"),   # road, Copenhagen agglomeration
    "rail": ("org.223.0631c9a5-1a06-4232-b45a-8983a6fd13a0", "envHealthDeterminantMeasure"),   # rail incl. metro, agglomeration
    "air": ("org.223.a14d7345-0c4a-45ab-8fa8-0f78ecb23f05", "EnvHealthDeterminantMeasure"),    # aircraft, agglomeration
}
NOISE_R = 25  # metres: the maps leave buildings blank, so take the loudest band within ~25 m (the noisiest facade)


def noise_at(lat, lon):
    """Lower bound (dB) of the loudest mapped Lnight band within NOISE_R of the point per source; 0 = below the 50 dB mapping threshold."""
    x = lon * 20037508.34 / 180
    y = log(tan((90 + lat) * pi / 360)) / (pi / 180) * 20037508.34 / 180
    out = {}
    for k, (sid, lyr) in NOISE.items():
        u = (f"https://haleconnect.com/ows/services/{sid}_wms?SERVICE=WMS&VERSION=1.3.0&REQUEST=GetFeatureInfo&LAYERS={lyr}&QUERY_LAYERS={lyr}"
             f"&CRS=EPSG:3857&BBOX={x - NOISE_R},{y - NOISE_R},{x + NOISE_R},{y + NOISE_R}&WIDTH=1&HEIGHT=1&I=0&J=0&INFO_FORMAT=text/xml&FEATURE_COUNT=50")
        t = get(u).text
        if "FeatureCollection" not in t:
            raise SystemExit(f"unexpected noise answer for {k}")
        bands = [int(m) for m in re.findall(r'category[^>]*xlink:href="[^"]*Lnight(\d\d)', t)]
        out[k] = max(bands) if bands else 0
    return out


def enrich_noise():
    path = "data/noise_cache.csv"
    cache = {}
    try:
        for r in csv.DictReader(open(path, encoding="utf-8"), delimiter=";"):
            cache[r["key"]] = r
    except FileNotFoundError:
        pass
    rows = list(csv.DictReader(open("data/listings.csv", encoding="utf-8"), delimiter=";"))
    new = fails = 0
    for r in rows:
        if not r["lat"]:
            continue
        key = f"{float(r['lat']):.5f},{float(r['lon']):.5f}"
        if key not in cache:
            try:
                n = noise_at(float(r["lat"]), float(r["lon"]))
                cache[key] = {"key": key, **{k: str(v) for k, v in n.items()}}
                new += 1
                time.sleep(0.2)
            except SystemExit:
                fails += 1
                if fails > 20:
                    print("noise: too many failures, stopping early", file=sys.stderr)
                    break
        c = cache.get(key)
        r["noise_road"], r["noise_rail"], r["noise_air"] = (c["road"], c["rail"], c["air"]) if c else ("", "", "")
    with open(path, "w", encoding="utf-8") as f:
        f.write("key;road;rail;air\n" + "".join(f"{c['key']};{c['road']};{c['rail']};{c['air']}\n" for c in sorted(cache.values(), key=lambda c: c["key"])))
    cols = list(rows[0].keys()) if rows else []
    with open("data/listings.csv", "w", encoding="utf-8") as f:
        f.write(";".join(cols) + "\n" + "".join(";".join(str(r[c]) for c in cols) + "\n" for r in rows))
    print(f"noise: {new} new lookups, {fails} failures, {sum(1 for r in rows if r.get('noise_road') != '')} of {len(rows)} flats have noise")


# --- Interest rates on new household loans (Statistics Denmark / Danmarks Nationalbank) ---
def fetch_rates():
    def dst(table, variables):
        r = requests.post("https://api.statbank.dk/v1/data", json={"table": table, "format": "CSV", "lang": "en", "variables": variables}, timeout=40)
        r.raise_for_status()
        out = {}
        for line in r.text.splitlines()[1:]:
            p = line.split(";")
            if p[-1] not in ("..", ""):
                out[(p[4] if table == "DNRNURI" else "bank", p[-2])] = float(p[-1])
        return out
    since = (datetime.now(CPH).date() - timedelta(days=400)).strftime("%YM%m")
    common = [{"code": "INDSEK", "values": ["1400"]}, {"code": "VALUTA", "values": ["DKK"]}, {"code": "LØBETID1", "values": ["ALLE"]}, {"code": "Tid", "values": [f">={since}"]}]
    m = dst("DNRNURI", common + [{"code": "DATA", "values": ["AL51EFFR"]}, {"code": "RENTFIX", "values": ["S10A", "1A5A", "1M3M"]}, {"code": "LAANSTR", "values": ["ALLE"]}])
    b = dst("DNRNUPI", common + [{"code": "FORMÅL", "values": ["B"]}, {"code": "DATA", "values": ["EFFR"]}, {"code": "RENTFIX", "values": ["ALLE"]}, {"code": "LAANSTRREPO", "values": ["ALLEAL00"]}])
    names = {"over 10 years": "fixed_30y", "over 1 year and up to and including 5 years": "adjustable_1_5y", "variable and up to and including 3 months": "variable"}
    months = sorted({k[1] for k in list(m) + list(b)})
    lines = ["month;fixed_30y;adjustable_1_5y;variable;bank_home"]
    for mo in months:
        v = {"bank_home": b.get(("bank", mo), "")}
        for (fx, mm), val in m.items():
            if mm == mo:
                key = next((n for t, n in names.items() if t in fx.lower().strip(" -")), None)
                if key:
                    v[key] = val
        lines.append(";".join([f"{mo[:4]}-{mo[5:]}"] + [str(v.get(c, "")) for c in ["fixed_30y", "adjustable_1_5y", "variable", "bank_home"]]))
    if len(lines) < 3:
        raise SystemExit("no rate data")
    open("data/rates.csv", "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print("rates:", lines[-1])


if __name__ == "__main__":
    status = {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        write_listings(fetch_listings())
        status["listings"] = "ok"
    except SystemExit as e:
        status["listings"] = f"failed: {e}"
    if status["listings"] == "ok":
        try:
            enrich_noise()
            status["noise"] = "ok"
        except Exception as e:  # noise is a bonus: never fail the run over it
            status["noise"] = f"failed: {e}"
    try:
        fetch_rates()
        status["rates"] = "ok"
    except Exception as e:
        status["rates"] = f"failed: {e}"
    if "--sold" in sys.argv:
        try:
            fetch_sold()
            status["sold"] = "ok"
        except SystemExit as e:
            status["sold"] = f"failed: {e}"
    json.dump(status, open("data/status.json", "w"), indent=1)
    print(status)
    if status["listings"] != "ok":
        sys.exit(1)
