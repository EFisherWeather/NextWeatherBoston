"""Daily temperature statistics for the New England Climatology page, recalculated from every day on record.

Reads each station's full daily highs and lows from NOAA's ACIS database and writes climate-stats.json. climate-stats.js holds
the original dashboard's numbers through April 7, 2026: each city is first recalculated to that date and compared with them.
A city that cannot be loaded, or that disagrees badly, keeps the numbers already on file. Run by collect.py at every update."""
import datetime as dt,json,pathlib,re,sys,urllib.request
import numpy as np
HERE=pathlib.Path(__file__).resolve().parent.parent;OUT=HERE/'climate-stats.json';REF=HERE/'climate-stats.js';CUT=dt.date(2026,4,7)
URL='https://data.rcc-acis.org/StnData';ONE=dt.timedelta(1);BIG=-999
EXTRA={'manchester':{'label':'Manchester, NH','sid':'MHTthr','start':1885}}
ABOVE={'high':[10,20,32,40,50,60,70,80,90,100],'low':[0,10,20,32,40,50,60,70]};BELOW=[32,20,10,0]
PERIODS=[(1901,1930),(1931,1960),(1961,1990),(1991,2020)]
MON='Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()
day=lambda d:f'{MON[d.month-1]} {d.day}'

def reference():
    r=json.loads(re.search(r'const CLIMATE=(.*);\s*$',REF.read_text(encoding='utf8'),re.S).group(1))
    if 'mt_washington' in r:r['mt_washington']['sid']='USW00014755'                 # the summit, KMWN. The original file had an ID that ACIS does not know
    return r
def ask(sid,start):
    q={'sid':sid,'sdate':f'{start}-01-01','edate':f'{dt.date.today()}','elems':[{'name':'maxt'},{'name':'mint'}],'meta':['name']}
    r=urllib.request.Request(URL,json.dumps(q).encode(),{'Content-Type':'application/json','User-Agent':'NextWeatherBoston'})
    with urllib.request.urlopen(r,timeout=180) as f:j=json.load(f)
    if 'data' not in j:raise RuntimeError(f"{sid}: {j.get('error','no data')}")
    return j['data']

class Series:
    """One value a day with no holes in the calendar; BIG marks a missing day."""
    def __init__(s,first,v):
        s.first=first;s.v=np.asarray(v,int);d=np.datetime64(first)+np.arange(len(s.v));s.ok=s.v!=BIG
        s.year=d.astype('datetime64[Y]').astype(int)+1970;s.month=d.astype('datetime64[M]').astype(int)%12+1
    def date(s,i):return s.first+dt.timedelta(int(i))
    def span(s,a,b):
        """(offset, values, present) between two dates, cut to the record"""
        i=max(0,(a-s.first).days);j=min(len(s.v),(b-s.first).days+1);return i,s.v[i:max(i,j)],s.ok[i:max(i,j)]

def parse(rows,upto=None):
    first=dt.date.fromisoformat(rows[0][0]);n=(dt.date.fromisoformat(rows[-1][0])-first).days+1;out=[]
    num=lambda t:int(t) if re.fullmatch(r'-?\d+',str(t).strip()) and -60<=int(t)<=115 else BIG
    a=np.full((2,n),BIG)
    for r in rows:
        i=(dt.date.fromisoformat(r[0])-first).days;a[:,i]=num(r[1]),num(r[2])
    if upto:a=a[:,:(upto-first).days+1]
    last=np.nonzero((a!=BIG).any(0))[0]
    if len(last)<3650:raise ValueError('too few days')
    a=a[:,:last[-1]+1];return Series(first,a[0]),Series(first,a[1])

def month(s,m,kind):
    v=np.sort(s.v[s.ok&(s.month==m)]);n=len(v);pc=lambda k:round(float(k)/n*100,1)
    lo,hi=5*(v[0]//5),5*(v[-1]//5);hl=list(range(lo,hi+5,5));hv=[pc(((v>=b)&(v<b+5)).sum()) for b in hl]
    while len(hv)>1 and hv[0]==0:hv.pop(0);hl.pop(0)
    while len(hv)>1 and hv[-1]==0:hv.pop();hl.pop()
    groups=[('<0',v<0)]+[(f'{b}s',(v>=b)&(v<b+10)) for b in range(0,100,10)]+[('100+',v>=100)];pie=[(k,pc(x.sum())) for k,x in groups];pie=[x for x in pie if x[1]>0]
    p=lambda q:int(round(float(np.percentile(v,q))))
    return {'n':n,'mean':round(float(v.mean()),1),'median':p(50),'min':int(v[0]),'max':int(v[-1]),'pct10':p(10),'pct25':p(25),'pct75':p(75),'pct90':p(90),
        'above':[pc((v>=t).sum()) for t in ABOVE[kind]],'below':[pc((v<t).sum()) for t in BELOW],'hv':hv,'hl':[str(b) for b in hl],'pv':[x[1] for x in pie],'pk':[x[0] for x in pie]}

def normals(s):
    out={}
    for a,b in PERIODS:
        w=s.ok&(s.year>=a)&(s.year<=b)
        if len(set(s.year[w]))>=20:out[f'{a}\u2013{b}']={str(m):round(float(s.v[w&(s.month==m)].mean()),1) for m in range(1,13)}
    return out
def annual(s):
    # a year missing more than about three weeks is left out: a year without its January reads too warm
    out={}
    for y in range(int(s.year[0]),s.date(len(s.v)-1+1).year):
        w=s.ok&(s.year==y)
        if w.sum()>=345:out[str(y)]=round(float(s.v[w].mean()),2)
    return out

def runs(hit):
    e=np.diff(np.r_[0,hit.astype(int),0]);return list(zip(np.nonzero(e==1)[0],np.nonzero(e==-1)[0]-1))
def streaks(s,keys):
    """Longest run ending in each month. A missing day ends a run; one still going counts through the last day on file."""
    hold={}
    def best(side,t,m):
        if (side,t) not in hold:
            top={}
            for a,b in runs(s.ok&(s.v>=t if side=='above' else s.v<t)):top.setdefault(s.date(b).month,[]).append((int(b-a+1),a,b))
            hold[side,t]=top
        R=hold[side,t].get(m)
        if not R:return None
        n=max(r[0] for r in R);show=lambda a,b:day(s.date(a))+(f', {s.date(a).year}' if n>365 else '')
        return {'days':n,'years':[[s.date(b).year,show(a,b),day(s.date(b))] for q,a,b in sorted(R,key=lambda r:-r[2]) if q==n]}
    return {m:{side:{t:best(side,int(t),int(m)) for t in ts} for side,ts in d.items()} for m,d in keys.items()}

def summary(dates,season):
    """Dates across the years -> earliest, percentiles, latest. season: the year is counted from August 1."""
    if len(dates)<5:return {}
    key=lambda d:((d.month-8)%12 if season else d.month-1)*40+d.day
    D=sorted(dates,key=key);n=len(D);f=lambda d:f'{MON[d.month-1]} {d.day:02}'
    return dict(earliest=f(D[0]),**{k:f(D[min(n-1,int(n*q))]) for k,q in (('p10',.1),('p25',.25),('median',.5),('p75',.75),('p90',.9))},latest=f(D[-1]))
def events(s,test,last=False,season=False):
    """First or last date each year. A last date counts only once its year (or August to July season) is over."""
    end=s.date(len(s.v)-1);out=[]
    for y in range(s.first.year-1,end.year+1):
        a,b=(dt.date(y,8,1),dt.date(y+1,7,31)) if season else (dt.date(y,1,1),dt.date(y,12,31));i,v,ok=s.span(a,b);done=end>=b
        if done and ok.sum()<300 or last and not done:continue
        if not done and ok.sum()<.8*max(1,(end-a).days+1):continue
        h=np.nonzero(ok&test(v))[0]
        if len(h):out.append(s.date(i+h[-1 if last else 0]))
    return summary(out,season)
def milestones(H,L):
    hi={}
    for t in (60,70,80,90):
        hi[f'first{t}']=events(H,lambda v:v>=t)
        if t<90:hi[f'last{t}']=events(H,lambda v:v>=t,True)
    lo={}
    for n,t in (('freeze',32),('sub20',20)):lo[f'first_{n}']=events(L,lambda v:v<t,False,True);lo[f'last_{n}']=events(L,lambda v:v<t,True,True)
    lo['first_70night']=events(L,lambda v:v>=70);lo['last_70night']=events(L,lambda v:v>=70,True)
    return hi,lo

def build(rows,c,keys,upto=None):
    H,L=parse(rows,upto);h,l=milestones(H,L);last=H.date(len(H.v)-1)
    return {'label':c['label'],'sid':c['sid'],'start':c['start'],'through':f'{last}','high':{str(m):month(H,m,'high') for m in range(1,13)},'low':{str(m):month(L,m,'low') for m in range(1,13)},
        'high_normals':normals(H),'low_normals':normals(L),'high_annual':annual(H),'low_annual':annual(L),'high_streaks':streaks(H,keys['high_streaks']),'low_streaks':streaks(L,keys['low_streaks']),'milestones_high':h,'milestones_low':l}

def compare(a,r):
    """How far a recalculation to April 7, 2026 is from the original dashboard; the largest gap of each kind."""
    g={};note=[]
    def put(k,x,what=''):
        if x>g.get(k,-1):g[k]=round(float(x),2)
        if x and len(note)<12 and k in ('extremes','streaks'):note.append(what)
    for k in ('high','low'):
        for m in r[k]:
            x,y=a[k][m],r[k][m];put('days %',abs(x['n']/y['n']-1)*100);put('means',abs(x['mean']-y['mean']))
            for q in ('min','max'):put('extremes',abs(x[q]-y[q]),f'{k} {m} {q} {y[q]} to {x[q]}')
            for q in ('median','pct10','pct25','pct75','pct90'):put('percentiles',abs(x[q]-y[q]))
            for q in ('above','below'):put('odds',max(abs(i-j) for i,j in zip(x[q],y[q])))
        for p,y in r[k+'_normals'].items():
            for m in y:
                if p in a[k+'_normals']:put('normals',abs(a[k+'_normals'][p][m]-y[m]))
        for y,v in r[k+'_annual'].items():
            if y in a[k+'_annual']:put('annual',abs(a[k+'_annual'][y]-v))
        for m,d in r[k+'_streaks'].items():
            for side in d:
                for t,v in d[side].items():
                    w=a[k+'_streaks'][m][side][t];put('streaks',abs((w or {'days':0})['days']-(v or {'days':0})['days']),f"{k} {m} {side} {t}: {(v or {}).get('days')} to {(w or {}).get('days')}")
    N=lambda s:MON.index(s[:3])*30.4+int(s[4:]);gaps=[]
    for k in ('milestones_high','milestones_low'):
        for q,d in r[k].items():
            for p,v in d.items():
                w=a[k].get(q,{}).get(p)
                if w:x=abs(N(w)-N(v));gaps.append((min(x,365-x),f'{q} {p} {v} to {w}'))
    gaps.sort(reverse=True);g['milestone days']=round(gaps[0][0],1) if gaps else 0;g['milestones over 2 days']=sum(x>2 for x,_ in gaps);note+=[t for x,t in gaps[:8] if x>2]
    return g,note

def main(get=ask,path=OUT):
    ref=reference()
    try:old=json.loads(path.read_text(encoding='utf8'))['cities']
    except Exception:old={}
    new={**{k:{**v,'through':f'{CUT}'} for k,v in ref.items()},**old};check={};done=0
    for k,c in {**ref,**EXTRA}.items():
        try:
            keys=ref.get(k,ref['concord']);rows=get(c['sid'],c['start'])
            if k in ref:
                g,note=compare(build(rows,c,keys,CUT),c);check[k]={'gaps':g,'notes':note}
                if g['days %']>4 or g['means']>.7 or g['normals']>.7:raise ValueError(f'does not match the original: {g}')
            new[k]=build(rows,c,keys);done+=1;print('  statistics',k,'through',new[k]['through'],check.get(k,{}).get('gaps',''),flush=True)
        except Exception as x:check.setdefault(k,{})['skipped']=repr(x)[:200];print('  statistics skipped',k,repr(x)[:300],flush=True)
    if done:path.write_text(json.dumps({'updated':f'{dt.datetime.now(dt.timezone.utc):%Y-%m-%dT%H:%MZ}','cities':new,'check':check},separators=(',',':')),encoding='utf8')
    print(f'statistics: {done} of {len(ref)+len(EXTRA)} cities',flush=True);return done
if __name__=='__main__':sys.exit(0 if main() else 1)
