import urllib.request,urllib.parse,time,json
def go(n,u,**k):
    t=time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u+"?"+urllib.parse.urlencode(k),headers={"User-Agent":"family-bin-day/1.0 (one check a day)"}),timeout=45) as x: b=x.read().decode();print(n,x.status,round(time.time()-t,1),"s",b[:500].replace("\n"," "))
    except Exception as e: print(n,repr(e)[:120],round(time.time()-t,1),"s")
    time.sleep(2)
A="https://services-ap1.arcgis.com/P744lA0wf4LlBZ84/ArcGIS/rest/services/Vicmap_Address/FeatureServer/0"
go("agol info",A,f="json")
f=dict(f="json",outFields="ezi_address",returnGeometry="true",outSR=4326,resultRecordCount=100)
go("agol prefix",A+"/query",where="ezi_address LIKE '170 GLEN IRIS ROAD GLEN IRIS%'",**f)
go("agol units",A+"/query",where="ezi_address LIKE '%/170 GLEN IRIS ROAD GLEN IRIS%' AND lga_code='307'",**f)
W="https://opendata.maps.vic.gov.au/geoserver/wfs"
w=dict(service="WFS",version="2.0.0",request="GetFeature",outputFormat="application/json",typeNames="open-data-platform:address",srsName="EPSG:4326",count=3)
go("wfs first query again",W,cql_filter="ezi_address LIKE '170 GLEN IRIS ROAD GLEN IRIS%'",**w)
go("wfs equals",W,cql_filter="ezi_address='170 GLEN IRIS ROAD GLEN IRIS 3146'",**w)
