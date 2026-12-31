"""Daily record highs and lows for the New England Climatology page, straight from NOAA's ACIS database.

ThreadEx stations (ending in thr) join each city's old and new sites into one long record, the same series the NWS uses.
Blue Hill and Mount Washington are single stations. Run by collect.py at every update; writes climate-records.json.
A city that cannot be loaded keeps the records it already had in the file."""
import datetime as dt,json,pathlib,sys,urllib.request
HERE=pathlib.Path(__file__).resolve().parent.parent;OUT=HERE/'climate-records.json'
URL='https://data.rcc-acis.org/StnData'
CITIES={'boston':'BOSthr','blue_hill':'USC00190736','worcester':'ORHthr','providence':'PVDthr','hartford':'BDLthr','manchester':'MHTthr','concord':'CONthr','burlington':'BTVthr','portland':'PWMthr','caribou':'CARthr','mt_washington':'USC00274806'}
DAYS=[(m,d) for m,n in enumerate((31,29,31,30,31,30,31,31,30,31,30,31),1) for d in range(1,n+1)]

def ask(sid):
    one=lambda name,how:{'name':name,'interval':'dly','duration':'dly','smry':{'reduce':how,'add':'date'},'smry_only':1,'groupby':['year','1-1','12-31']}
    q={'sid':sid,'sdate':'por','edate':'por','elems':[one('maxt','max'),one('mint','min')],'meta':['name','valid_daterange']}
    r=urllib.request.Request(URL,json.dumps(q).encode(),{'Content-Type':'application/json','User-Agent':'NextWeatherBoston'})
    with urllib.request.urlopen(r,timeout=90) as f:return json.load(f)

def read(j):
    """ACIS answer -> {start, through, high, low}; raises when anything about it looks wrong."""
    first=min(x[0] for x in j['meta']['valid_daterange']);last=max(x[1] for x in j['meta']['valid_daterange']);out={'start':first,'through':last}
    for key,rows in zip(('high','low'),j['smry']):
        got={}
        for t,day in rows:
            y,m,d=map(int,day.split('-'));got[m,d]=[int(t),y]
            if not -60<=int(t)<=115 or not first<=day<=last:raise ValueError(f'odd record {t} on {day}')
        if sorted(got)!=DAYS:raise ValueError(f'{len(got)} days of records instead of 366')
        out[key]=[got[k] for k in DAYS]
    if any(h[0]<=l[0] for h,l in zip(out['high'],out['low'])):raise ValueError('a record high is not above the record low')
    return out

def main(get=ask,path=OUT):
    try:old=json.loads(path.read_text(encoding='utf8'))['cities']
    except Exception:old={}
    new=dict(old);done=0
    for k,sid in CITIES.items():
        try:new[k]=read(get(sid));done+=1;print('  records',k,new[k]['start'],'to',new[k]['through'],flush=True)
        except Exception as x:print('  records skipped',k,repr(x)[:200],flush=True)
    if done:path.write_text(json.dumps({'updated':f'{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%MZ}','cities':{k:new[k] for k in CITIES if k in new}},separators=(',',':')),encoding='utf8')
    print(f'records: {done} of {len(CITIES)} cities',flush=True);return done
if __name__=='__main__':sys.exit(0 if main() else 1)
