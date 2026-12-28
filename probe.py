import sys,re,json,subprocess,os,datetime as dt
sys.path.insert(0,'scripts');import update_bins as ub
from collections import Counter
import base64,zlib
from pathlib import Path
today=dt.date(2026,12,28)
try: js=ub.get_text(ub.BOROONDARA_MAP,None,"zone map",tries=1)
except ub.LookupFailed as e: print("NOMAP",e);js=None
if js:
    T=ub.get_text;ub.get_text=lambda u,*a,**k: js if u==ub.BOROONDARA_MAP else T(u,*a,**k)
    ub.current_zones(today);b=base64.b64encode(zlib.compress(Path(ub.ZONES).read_bytes(),9)).decode()
    for q in range(0,len(b),4000): print("ZONES",b[q:q+4000])
else:
    for a in ["170 Glen Iris Road, Glen Iris 3146","170 glen iris rd Glen Iris VIC","9999 Glen Iris Road, Glen Iris 3146"]:
        try: print(a,ub.find_points(a))
        except ub.LookupFailed as e: print(a,e)
    sys.exit()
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
for a in ["170 Glen Iris Road, Glen Iris 3146","170 glen iris rd Glen Iris VIC","8 Inglesby Road, Camberwell 3124","1 High Street","9999 Glen Iris Road, Glen Iris 3146","311 Glenferrie Road, Malvern 3144"]:
    try:
        r=ub.boroondara_zone(a,today);print(a,"->",r.strftime("%A"),[(c["date"],c["bins"]) for c in ub.boroondara_schedule(r,ub.COUNCILS["boroondara"]["interval"],today)[:3]])
    except ub.LookupFailed as e: print(a,"-> FAILED",e)
