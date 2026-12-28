import sys,time,datetime as dt
sys.path.insert(0,'scripts');import update_bins as ub
today=dt.date(2026,12,28)
def down(*a,**k): raise ub.LookupFailed("test: not asked")
T=ub.get_text;ub.get_text=lambda u,*a,**k: down() if u==ub.BOROONDARA_MAP else T(u,*a,**k)
for a in ["170 Glen Iris Road, Glen Iris 3146","170 glen iris rd Glen Iris VIC","8 Inglesby Road, Camberwell 3124","2/170 Glen Iris Road, Glen Iris 3146","1 High Street","9999 Glen Iris Road, Glen Iris 3146","311 Glenferrie Road, Malvern 3144"]:
    t=time.time()
    try:
        r=ub.boroondara_zone(a,today);print(a,"->",r.strftime("%A"),[(c["date"],c["bins"]) for c in ub.boroondara_schedule(r,ub.COUNCILS["boroondara"]["interval"],today)[:3]],round(time.time()-t,1),"s")
    except ub.LookupFailed as e: print(a,"-> FAILED",e,round(time.time()-t,1),"s")
    time.sleep(2)
