import sys,re,json,subprocess,os,datetime as dt
sys.path.insert(0,'scripts');import update_bins as ub
from collections import Counter
import urllib.request,time
for h in ({"User-Agent":"family-bin-day/1.0 (one check a day)"},{"User-Agent":"family-bin-day/1.0 (one check a day)","Accept":"application/json, */*"}):
    try:
        with urllib.request.urlopen(urllib.request.Request(ub.BOROONDARA_MAP,headers=h),timeout=30) as x: print("try",len(h),x.status,len(x.read()))
    except Exception as e: print("try",len(h),repr(e)[:200])
    time.sleep(5)
js=ub.get_text(ub.BOROONDARA_MAP,None,"zone map")
i=js.index("function getWasteBinCollectionDates");j=js.index("function checkHoliday",i);k=js.index("function getPlacePredictions",j)
bad=0;n=0
# Compare with the council's own function on 60 different days, for all 10 zones.
prog=js[i:k]+r'''
const R=Date;const out=[];
for(let q=0;q<60;q++){const now=new R(2026,11,28+q*6,9).getTime();
 globalThis.Date=class extends R{constructor(...a){a.length?super(...a):super(now)}};
 for(const d of ["Monday","Tuesday","Wednesday","Thursday","Friday"])for(const w of ["A","B"]){const r=getWasteBinCollectionDates(d,w);out.push([new R(now).toLocaleDateString("en-CA"),d,w,r.firstDay,r.secondDay,r.thirdDay])}}
console.log(JSON.stringify(out))'''
o=json.loads(subprocess.run(["node","-e",prog],capture_output=True,text=True,env={**os.environ,"TZ":"Australia/Melbourne"}).stdout)
print(o[4])
for now,d,w,*theirs in o:
    t=dt.date.fromisoformat(now);red=ub.WEEK_A_SUNDAY+dt.timedelta(1+ub.WEEKDAYS.index(d.lower())+(7 if w=="B" else 0))
    mine=[];x=red+dt.timedelta(((t-red).days//14)*14)
    while len(mine)<3:
        if x>t: mine.append(x.strftime("%d %B"))
        x+=dt.timedelta(14)
    n+=1
    if mine!=theirs:
        bad+=1
        if bad<6: print("DIFF",now,d,w,mine,theirs)
print("compared",n,"different",bad)
today=dt.date(2026,12,28)
for a in ["170 Glen Iris Road, Glen Iris 3146","170 glen iris rd Glen Iris VIC","8 Inglesby Road, Camberwell 3124","1 High Street","9999 Glen Iris Road, Glen Iris 3146","311 Glenferrie Road, Malvern 3144"]:
    try:
        r=ub.boroondara_zone(a);print(a,"->",r.strftime("%A"),[(c["date"],c["bins"]) for c in ub.boroondara_schedule(r,ub.COUNCILS["boroondara"]["interval"],today)[:3]])
    except ub.LookupFailed as e: print(a,"-> FAILED",e)
