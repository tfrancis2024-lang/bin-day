import urllib.request,urllib.parse,json,re
from collections import Counter
def get(u):
    r=urllib.request.Request(u,headers={"User-Agent":"family-bin-day/1.0 (one check a day)"})
    try:
        with urllib.request.urlopen(r,timeout=40) as x: return x.status,x.read().decode('utf-8','replace')
    except Exception as e: return repr(e)[:200],''
s,t=get("https://cdn.boroondara.vic.gov.au/binday/js/main-v2.min.js");print("JS",s,len(t))
i=t.find("polygonData=");print("marker",i,t[max(0,i-60):i+300])
m=re.search(r'week:"[AB]"\}\}\]\}',t)
if i>=0 and m:
    d=json.loads(re.sub(r'(?<!["\w])([a-zA-Z_]\w*):',r'"\1":',t[i+12:m.end()]))
    F=d["features"];print(len(F),Counter((f["properties"].get("day"),f["properties"].get("week")) for f in F),F[0]["geometry"]["type"],[len(f["geometry"]["coordinates"]) for f in F][:20],F[0]["properties"])
    rest=t[:i]+t[m.end():]
    for k in ("2023","getDay","week","Week","holiday","Friday","geocode","arcgis","maps."):
        for x in list(re.finditer(k,rest))[:5]: print("CODE",k,"::",rest[max(0,x.start()-120):x.end()+180].replace("\n"," "))
B="https://opendata.maps.vic.gov.au/geoserver/wfs?"
q=lambda **k:B+urllib.parse.urlencode(dict(service="WFS",version="2.0.0",**k))
s,t=get(q(request="DescribeFeatureType",typeNames="open-data-platform:address",outputFormat="application/json"));print("VIC describe",s,t[:200]);
try: print([p["name"] for p in json.loads(t)["featureTypes"][0]["properties"]])
except Exception as e: print(e)
s,t=get(q(request="GetFeature",typeNames="open-data-platform:address",outputFormat="application/json",srsName="EPSG:4326",count=3,cql_filter="ezi_address LIKE '170 GLEN IRIS ROAD GLEN IRIS%'"));print("VIC get",s,t[:2500])
