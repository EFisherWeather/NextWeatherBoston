"""Writes supply.json for the Water supply page: rain, rivers, soil, wells and the official drought levels, each as a rank from 0 (driest) to 100 (wettest) for the time of year.

Rain     ACIS daily records (NOAA), ranked against the same dates since 1950.
Rivers   USGS daily flow, 28-day average, ranked against the same 28 days since 1950.
Wells    USGS depth to water, sensor and hand readings together, at least 15 past years. Deeper water is drier.
Soil     NASA SPoRT-LIS, top 40 inches (0-100 cm), already ranked by NASA against 1981-2013.
Official Massachusetts drought levels from mass.gov, and the U.S. Drought Monitor.
Only the new USGS service is used: the old one (waterservices.usgs.gov) closes in February 2027.

Ranks: past readings are kept for the end of each month (supply-history.json). A date between two month ends gets the two ranks blended by how close it is to each.
The long history is read again once a month. A source that fails keeps its last good numbers, with their date. Reservoir numbers are kept by hand in supply-reservoirs.json."""
import base64,calendar,datetime as dt,html,io,json,pathlib,re,subprocess,sys,time,urllib.error,urllib.parse,urllib.request
import numpy as np
HERE=pathlib.Path(__file__).resolve().parent.parent;SITE='https://efisherweather.github.io/NextWeatherBoston/'
API='https://api.waterdata.usgs.gov/ogcapi/v1/collections/';BOX='-73.6,41.2,-69.8,43.4';VERSION=1
REG=dict(W='Western',CT='Connecticut Valley',C='Central',NE='Northeast',SE='Southeast',CC='Cape Cod',IS='Islands',NH='Southern New Hampshire',RI='Rhode Island')
COUNTY=dict(Berkshire='W',Franklin='CT',Hampshire='CT',Hampden='CT',Worcester='C',Essex='NE',Middlesex='NE',Suffolk='NE',Bristol='SE',Plymouth='SE',Norfolk='SE',Barnstable='CC',Dukes='IS',Nantucket='IS')
FIPS={'25003':'W','25011':'CT','25015':'CT','25013':'CT','25027':'C','25009':'NE','25017':'NE','25025':'NE','25005':'SE','25023':'SE','25021':'SE','25001':'CC','25007':'IS','25019':'IS','33005':'NH','33011':'NH','33015':'NH','33013':'NH','44001':'RI','44003':'RI','44005':'RI','44007':'RI','44009':'RI'}
POINTS=dict(W=(42.45,-73.25),CT=(42.34,-72.59),C=(42.27,-71.8),NE=(42.5,-71.15),SE=(41.9,-71.0),CC=(41.69,-70.3),Dukes=(41.39,-70.62),Nantucket=(41.28,-70.07),NH=(42.95,-71.6),RI=(41.65,-71.5))
SPORT='https://nssrgeo.ndc.nasa.gov/SPoRT/modeling/lis/conus3km/geotiff/vsm_percentiles/'
say=lambda *a:print(' ',*a,flush=True)
E0=dt.date(1970,1,1);num=lambda d:(d-E0).days;day=lambda s:num(dt.date.fromisoformat(s[:10]));iso=lambda n:(E0+dt.timedelta(n)).isoformat()
def month_end(y,m):return num(dt.date(y,m,calendar.monthrange(y,m)[1]))
def get(u,tries=3,body=None,wait=120):
    for k in range(tries):
        try:return urllib.request.urlopen(urllib.request.Request(u,body,{'User-Agent':'NextWeatherBoston (weather graphics)',**({'Content-Type':'application/json'} if body else {})}),timeout=wait).read()
        except urllib.error.HTTPError as e:
            if e.code in(403,404) or k==tries-1:raise
            time.sleep(70 if e.code==429 else 4*(k+1))
        except Exception:
            if k==tries-1:raise
            time.sleep(4*(k+1))
def usgs(kind,**q):
    """every page of one USGS question"""
    u=API+kind+'/items?'+urllib.parse.urlencode({'f':'json','limit':50000,**q},safe=',/');o=[]
    while u:
        j=json.loads(get(u));o+=j['features'];u=next((l['href'] for l in j.get('links',[]) if l.get('rel')=='next'),None)
    return o
def readings(kind,ids,code,when=None,n=40,**q):
    """{site: {day number: value}}"""
    H={}
    for i in range(0,len(ids),n):
        a=dict(parameter_code=code,monitoring_location_id=','.join(ids[i:i+n]),skipGeometry='true',properties='monitoring_location_id,time,value',**q)
        if when:a['time']=when
        for f in usgs(kind,**a):
            p=f['properties']
            try:v=float(p['value'])
            except (TypeError,ValueError):continue
            if v>-99:H.setdefault(p['monitoring_location_id'],{})[day(p['time'])]=v
    return H
# ---------- ranks ----------
def near(m,t,w):
    for k in range(w+1):
        if t-k in m:return m[t-k],t-k
        if t+k in m:return m[t+k],t+k
def share(past,v,eps=0.):
    """percent of past values below v, ties counted half"""
    return 100*(sum(x<v-eps for x in past)+.5*sum(abs(x-v)<=eps for x in past))/len(past)
def anchors(t):
    """the month ends on either side of a day, with how much each counts"""
    d=E0+dt.timedelta(t);b=month_end(d.year,d.month)
    if b==t:return [(d.year,d.month,1.)]
    y,m=(d.year,d.month-1) if d.month>1 else (d.year-1,12);a=month_end(y,m);f=(t-a)/(b-a);return [(y,m,1-f),(d.year,d.month,f)]
def rank(hist,t,v,least=15,eps=0.):
    """hist: {month: {year: value}}. The winter or month being ranked is never compared with itself"""
    r=w=0;n=99999
    for y,m,f in anchors(t):
        past=[x for k,x in hist.get(str(m),{}).items() if abs(month_end(int(k),m)-t)>45 and int(k)<=y]
        if len(past)<least:continue
        r+=f*share(past,v,eps);w+=f;n=min(n,len(past))
    return (r/w,n) if w>.3 else None
def tidy(m,pick):
    """day series -> {month: {year: value at the month end}}"""
    if not m:return {}
    o={}
    for y in range((E0+dt.timedelta(min(m))).year,(E0+dt.timedelta(max(m))).year+1):
        for k in range(1,13):
            v=pick(month_end(y,k))
            if v is not None:o.setdefault(str(k),{})[str(y)]=v
    return o
def flow(m):
    def f(t):
        a=[m[t-k] for k in range(28) if t-k in m];return float(np.mean(a)) if len(a)>=24 else None
    return f
def months(t):
    """the month ends in the year before day t, oldest first. Ones just before t are left out: t itself speaks for them"""
    d=E0+dt.timedelta(t);o=[]
    for k in range(14):
        y,m=divmod(d.year*12+d.month-1-k,12);e=month_end(y,m+1)
        if 12<t-e<=366:o.append(e)
    return o[::-1]
mid=lambda a:None if not a else round(float(np.median(a)),1)
def combine(rows,key,every=True):
    """rows: [(region, [rank or None at each date])] -> medians for the whole area and each region"""
    o={}
    for r in ['all',*REG]:
        a=[x for g,x in rows if r=='all' or g==r]
        if a:o[r]=dict(n=sum(x[-1] is not None for x in a),tr=[mid([x[i] for x in a if x[i] is not None]) for i in range(len(a[0]))])
    return o
# ---------- the long history, once a month ----------
def build(S,now,old):
    """old: the last history, so its soil record carries over"""
    t=time.time();a,b=iso(num(now)-75),iso(num(now));q=dict(parameter_code='72019',bbox=BOX,skipGeometry='true',properties='monitoring_location_id',time=f'{a}/{b}')
    ids=lambda L:sorted({f['properties']['monitoring_location_id'] for f in L if f['properties']['monitoring_location_id'].startswith('USGS-')})
    dly=ids(usgs('daily',statistic_id='00003',**q));act=sorted({*dly,*ids(usgs('field-measurements',**q))});say('wells read lately',len(act),'with sensors',len(dly))
    if len(act)<40:raise RuntimeError('too few wells')
    info={}
    for i in range(0,len(act),60):
        for f in usgs('monitoring-locations',id=','.join(act[i:i+60]),properties='id,monitoring_location_name,county_name,state_name,well_constructed_depth'):
            p=f['properties'];g=(f.get('geometry') or {}).get('coordinates');c=(p.get('county_name') or '').replace(' County','');st=p.get('state_name')
            r=COUNTY.get(c) if st=='Massachusetts' else {'New Hampshire':'NH','Rhode Island':'RI'}.get(st)
            if g and r:info[p['id']]=dict(name=town(p['monitoring_location_name'],c),r=r,co=c,lo=round(g[0],3),la=round(g[1],3),deep=p.get('well_constructed_depth'))
    use=[k for k in act if k in info];H=readings('field-measurements',use,'72019',n=60)
    for k,m in readings('daily',[k for k in dly if k in info],'72019',statistic_id='00003').items():H.setdefault(k,{}).update(m)
    W={}
    for k in use:
        m=H.get(k,{});h=tidy(m,lambda t:(lambda q:q and round(q[0],2))(near(m,t,12)))
        if max((len(v) for v in h.values()),default=0)>=15:W[k]=dict(info[k],s=int(k in dly),h=h)
    R={}
    for k,m in readings('daily',['USGS-'+g[0] for g in S['rivers']],'00060',f'1950-01-01/{iso(num(now))}',4,statistic_id='00003').items():
        h=tidy(m,lambda t:(lambda v:None if v is None else float(f'{v:.4g}'))(flow(m)(t)))
        if max((len(v) for v in h.values()),default=0)>=25:R[k[5:]]=h
    if len(W)<30 or len(R)<4:raise RuntimeError(f'history too thin: {len(W)} wells, {len(R)} rivers')
    say('history built',len(W),'wells',len(R),'rivers',round(time.time()-t),'s');return dict(version=VERSION,made=iso(num(now)),wells=W,rivers=R,soil=(old or {}).get('soil',{}),soilv=(old or {}).get('soilv'))
def town(n,county):
    """'MA-BMW    21R BREWSTER, MA' -> Brewster; names without a town use the county"""
    m=re.match(r'^[A-Z]{2}-\w+\s+\S+\s+([A-Za-z .]+?),\s*[A-Z]{2}$',n or '') or re.match(r'^[A-Z]{2}-\w+\s+\S+\s+([A-Za-z .]+?),\s*[A-Z]{2}$',(n or '').replace(',',', '))
    return m[1].strip().title() if m else county+' County'
# ---------- the newest numbers ----------
def wells(H,now):
    T=num(now);ids=list(H['wells']);when=f'{iso(T-420)}/{iso(T)}';M=readings('field-measurements',ids,'72019',when,60)
    for k,m in readings('daily',[k for k in ids if H['wells'][k]['s']],'72019',when,statistic_id='00003').items():M.setdefault(k,{}).update(m)
    newest=[max(m) for m in M.values() if m]
    if len(newest)<30:raise RuntimeError('too few wells')
    D=max(t for t in newest if sum(x>=t for x in newest)>=10);at=months(D);L=[];rows=[]                     # the newest day that at least 10 wells have reached
    for k,w in H['wells'].items():
        m=M.get(k)
        if not m:continue
        last=max(m);q=rank(w['h'],last,m[last],eps=.004);tr=[]
        if not q or D-last>75:continue
        r=100-q[0]
        for e in at:
            a=near(m,e,12);z=a and rank(w['h'],e,a[0],eps=.004);tr.append(None if not z else 100-z[0])
        tr.append(r if D-last<=10 else None);rows.append((w['r'],tr));p=near(m,last-30,8)
        L.append(dict(n=w['name'],co=w['co'],r=w['r'],lo=w['lo'],la=w['la'],deep=w['deep'],d=iso(last),v=m[last],rk=round(r),yrs=q[1],ch=round(p[0]-m[last],2) if p else None,low=round(max([m[last],*[x for v in w['h'].values() for x in v.values()]]),2),id=k[5:]))
    if sum(x['d']>=iso(D-10) for x in L)<15:raise RuntimeError('too few fresh wells')
    say('wells',len(L),'through',iso(D));return dict(date=iso(D),at=[iso(e) for e in at]+[iso(D)],by=combine(rows,'wells'),list=sorted(L,key=lambda x:x['rk']))
def rivers(S,H,now):
    T=num(now);G={g[0]:g for g in S['rivers'] if g[0] in H['rivers']};M=readings('daily',['USGS-'+g for g in G],'00060',f'{iso(T-440)}/{iso(T)}',statistic_id='00003');ends=[max(m) for m in M.values() if m]
    if len(ends)<4:raise RuntimeError('too few rivers')
    D=sorted(ends)[len(ends)//2];at=months(D);rows=[];L=[]
    for g,(_,name,r) in G.items():
        m=M.get('USGS-'+g)
        if not m or D-max(m)>5:continue
        e=min(D,max(m));f=flow(m);h=H['rivers'][g];tr=[(lambda v,t:None if v is None else (lambda q:q and q[0])(rank(h,t,v,25)))(f(t),t) for t in at+[e]]
        if tr[-1] is None:continue
        rows.append((r,tr));L.append(dict(n=name,r=r,rk=round(tr[-1]),cfs=round(f(e)),now=round(m[max(m)]),d=iso(max(m)),id=g))
    if len(L)<4:raise RuntimeError('too few rivers')
    say('rivers',len(L),'through',iso(D));return dict(date=iso(D),at=[iso(t) for t in at+[D]],by=combine(rows,'rivers'),list=L)
WIN=(30,90,365,730)
def sums(rows):
    """ACIS daily rows -> total(last day, days): inches, or None when more than 3% of the days are missing"""
    d0=day(rows[0][0]);c=[0.];b=[0]
    for _,v in rows:
        v=v.strip();miss=v in('M','');x=0. if miss or v in('T','S') else float(re.sub('[A-Z]','',v) or 0);c.append(c[-1]+x);b.append(b[-1]+miss)
    def f(t,w):
        e=t-d0+1;a=e-w
        if a<0 or e>=len(c):return None
        k=b[e]-b[a];return None if k>.03*w else (c[e]-c[a])*w/(w-k)
    f.last=d0+len(rows)-1;f.bad=lambda t:b[t-d0+1]-b[t-d0];return f
def same(t,y):
    d=E0+dt.timedelta(t)
    return num(dt.date(y,2,28) if (d.month,d.day)==(2,29) and not calendar.isleap(y) else d.replace(year=y))
def rain(S,now):
    L=[];rows=[];T=num(now)-1;at=months(T)
    for name,sid,r,la,lo in S['rain']:
        try:j=json.loads(get('https://data.rcc-acis.org/StnData',3,json.dumps(dict(sid=sid,sdate='1948-01-01',edate=iso(T),elems='pcpn',meta='name')).encode()));f=sums(j['data'])
        except Exception as x:say('no rain for',name,repr(x)[:120]);continue
        D=f.last
        while D>T-6 and f.bad(D):D-=1                                                 # a day or two late is fine
        Y=(E0+dt.timedelta(D)).year;W={}
        for w in WIN:
            v=f(D,w);past={y:f(same(D,y),w) for y in range(1950,Y)};p=[x for x in past.values() if x is not None];n=[x for y,x in past.items() if 1991<=y<=2020 and x is not None]
            if v is not None and len(p)>=25:W[w]=dict(t=round(v,2),dep=round(v-float(np.mean(n)),2) if len(n)>=15 else None,rk=round(share(p,v,.004)),yrs=len(p),first=min(y for y,x in past.items() if x is not None))
        if not W:say('too much missing at',name);continue
        L.append(dict(n=name,r=r,la=la,lo=lo,d=iso(D),w=W));tr=[]
        for e in at+[D]:
            v=f(e,90);y0=(E0+dt.timedelta(e)).year;p=[x for x in (f(same(e,y),90) for y in range(1950,y0)) if x is not None];tr.append(share(p,v,.004) if v is not None and len(p)>=25 else None)
        rows.append((r,tr))
    if len(L)<3:raise RuntimeError('too few rain stations')
    say('rain',len(L),'stations');return dict(date=max(x['d'] for x in L),at=[iso(t) for t in at+[T]],by=combine(rows,'rain'),list=L)
# ---------- soil ----------
GX=(-74.0,-69.6,.04);GY=(40.9,43.6,.03)                                               # the piece kept for the map: west, east, step
def tiff(b):
    try:import tifffile,imagecodecs  # noqa
    except ImportError:subprocess.run([sys.executable,'-m','pip','install','-q','tifffile','imagecodecs'],check=True,timeout=300);import importlib;importlib.invalidate_caches();import tifffile
    with tifffile.TiffFile(io.BytesIO(b)) as z:
        p=z.pages[0];a=np.squeeze(p.asarray()).astype('f4');t=p.tags;s=t[33550].value;k=t[33922].value;nd=t.get(42113);nd=float(nd.value.strip('\x00 ')) if nd else None
    if a.ndim!=2:raise RuntimeError(f'soil file has shape {a.shape}')
    if nd is not None and np.isfinite(nd):a[np.isclose(a,nd)]=np.nan
    a[(a<0)|(a>100.5)]=np.nan
    # row 0 is the north edge; tiepoint is the corner of its pixel
    return a,k[3]-k[0]*s[0],k[4]+k[1]*s[1],s[0],s[1]
def regions(lo,la):
    G=json.loads((HERE/'radar-map.json').read_text(encoding='utf8'));o=np.full(lo.shape,'',dtype='U2')
    for f,P in G['counties']:
        if f not in FIPS:continue
        for r in P:o[inside(r,lo,la)]=FIPS[f]
    return o
def inside(r,lo,la):
    x=np.array(r[0::2]);y=np.array(r[1::2]);c=np.zeros(lo.shape,bool);j=len(x)-1
    for i in range(len(x)):
        if y[i]!=y[j]:c^=((y[i]>la)!=(y[j]>la))&(lo<(x[j]-x[i])*(la-y[i])/(y[j]-y[i])+x[i])
        j=i
    return c
def dry_water(v):
    """NASA's map gives ponds and shorelines 0 or very low ranks. A cell far below most of the land within about 20 miles is water, not dry soil"""
    from scipy.ndimage import generic_filter
    def high(w):
        w=w[np.isfinite(w)];return np.sort(w)[int((len(w)-1)*.6)] if len(w) else np.nan
    with np.errstate(invalid='ignore'):return np.where(v<generic_filter(v,high,19,mode='constant',cval=np.nan)-35,np.nan,v)
def soil(H,now):
    names=sorted(set(re.findall(r'(\d{8})_0000_sport_lis_vsm0-100cm_percentile_conus3km_float_wgs84\.tif',get(SPORT+'?format=json').decode('utf8','replace'))))
    if not names or (now-dt.datetime.strptime(names[-1],'%Y%m%d').date()).days>12:raise RuntimeError(f'newest soil map is {names[-1:]}')
    for n in names[:-3:-1]:
        try:a,w,north,dx,dy=tiff(get(f'{SPORT}{n}_0000_sport_lis_vsm0-100cm_percentile_conus3km_float_wgs84.tif'));break
        except Exception as x:say('  soil map skipped',n,repr(x)[:200])
    else:raise RuntimeError('no soil map could be read')
    x=np.arange(GX[0],GX[1]+1e-6,GX[2]);y=np.arange(GY[0],GY[1]+1e-6,GY[2]);lo,la=np.meshgrid(x,y);i=((lo-w)/dx).astype(int);j=((north-la)/dy).astype(int)
    if i.min()<0 or j.min()<0 or i.max()>=a.shape[1] or j.max()>=a.shape[0]:raise RuntimeError('soil map does not cover New England')
    v=a[j,i].astype('f8');R=regions(lo,la);land=R!='';ok=land&np.isfinite(v)
    if ok.sum()<.6*land.sum():raise RuntimeError('soil map is mostly empty here')
    if np.nanmax(a[::7,::7])<=1.01:v=v*100                                           # some versions run 0 to 1
    v=dry_water(v);ok=land&np.isfinite(v)
    by={r:dict(n=int(k.sum()),v=round(float(np.median(v[k])),1)) for r,k in [('all',ok),*[(r,ok&(R==r)) for r in REG]] if k.sum()>=5};d=(dt.datetime.strptime(n,'%Y%m%d').date()-dt.timedelta(1)).isoformat()     # the file is for midnight UTC, the evening before here
    if H.get('soilv')!=2:H['soil']={};H['soilv']=2                                  # days saved before water was taken out
    h=H.setdefault('soil',{});h[d]={r:q['v'] for r,q in by.items()};
    for k in sorted(h)[:-450]:del h[k]
    g=np.where(np.isfinite(v),np.round(v),255).astype('u1');say('soil',d,'median',by['all']['v']);return dict(date=d,x0=GX[0],y0=GY[0],dx=GX[2],dy=GY[2],nx=len(x),ny=len(y),grid=base64.b64encode(g.tobytes()).decode(),by=by)
# ---------- official levels ----------
PLACE=(('western','W'),('connecticut','CT'),('central','C'),('northeast','NE'),('southeast','SE'),('cape','CC'),('dukes','Dukes'),('nantucket','Nantucket'))
def state(text):
    """mass.gov's drought page -> (date, {region: level}). Regions that are not listed are normal"""
    m=re.search(r'Drought Status Map[^"<]{0,20}?((?:January|February|March|April|May|June|July|August|September|October|November|December) \d{1,2}, \d{4})',text)
    if not m:raise RuntimeError('no date on the state drought page')
    t=re.sub(r'</(?:li|p|h\d|div|td|tr)>|<br[^>]*>','|',text[m.end():m.end()+9000]);t=re.sub(r'\s+',' ',html.unescape(re.sub(r'<[^>]*>',' ',t)).replace('\xa0',' '));L={p:0 for _,p in PLACE};hit=0
    for k in re.finditer(r'Level\s*(\d)\s*[–—-]\s*[A-Za-z ]{3,30}?:([^|]+?)(?=\||Level\s*\d|$)',t):
        s=k[2].lower();found=[p for w,p in PLACE if w in s]
        if 'island' in s and not{'Dukes','Nantucket'}&set(found):found+=['Dukes','Nantucket']
        for p in found:
            L[p]=max(L[p],int(k[1]));hit+=1
    if not hit and 'all regions' not in t.lower() and 'normal' not in t.lower():raise RuntimeError('no levels on the state drought page')
    return dt.datetime.strptime(m[1],'%B %d, %Y').date().isoformat(),L
def monitor(now):
    """U.S. Drought Monitor class at one place in each region: -1 none, 0 abnormally dry, 1 to 4 drought"""
    t=now-dt.timedelta((now.weekday()-1)%7)
    for k in range(4):
        d=t-dt.timedelta(7*k)
        try:j=json.loads(get(f'https://droughtmonitor.unl.edu/data/json/usdm_{d:%Y%m%d}.json',2));break
        except urllib.error.HTTPError as e:
            if e.code!=404:raise
    else:raise RuntimeError('no Drought Monitor map')
    o={p:-1 for p in POINTS}
    for f in j['features']:
        g=f['geometry'];c=int(f['properties']['DM'])
        for P in ([g['coordinates']] if g['type']=='Polygon' else g['coordinates']):
            b=np.array(P[0])[:,:2];
            for p,(la,lo) in POINTS.items():
                if b[:,0].min()<=lo<=b[:,0].max() and b[:,1].min()<=la<=b[:,1].max():
                    q=lambda r:bool(inside(np.array(r)[:,:2].ravel(),np.array([lo]),np.array([la]))[0])
                    if sum(q(r) for r in P)%2:o[p]=max(o[p],c)
    return d.isoformat(),o
# ---------- run ----------
def kept(name):
    """the last published copy"""
    try:return json.loads(get(SITE+name,1,wait=40))
    except Exception:return {}
def main(now=None,out=HERE):
    now=now or dt.datetime.now(dt.timezone.utc);today=(now-dt.timedelta(hours=5)).date();S=json.loads((HERE/'supply-settings.json').read_text(encoding='utf8'));old=kept('supply.json');H=kept('supply-history.json');fresh=[];t0=time.time()
    if H.get('version')!=VERSION or not H.get('wells') or (today-dt.date.fromisoformat(H['made'])).days>=30 or any(g[0] not in H['rivers'] for g in S['rivers']):
        try:H=build(S,today,H)
        except Exception as x:
            say('no new history',repr(x)[:300])
            if H.get('version')!=VERSION:H=dict(version=VERSION,made='2000-01-01',wells={},rivers={},soil=H.get('soil',{}))
    o=dict(updated=f'{now:%Y-%m-%dT%H:%MZ}',regions=REG)
    for k,f in(('rain',lambda:rain(S,today)),('rivers',lambda:rivers(S,H,today)),('wells',lambda:wells(H,today)),('soil',lambda:soil(H,today))):
        try:o[k]=f();fresh.append(k)
        except Exception as x:
            say('no new',k,repr(x)[:300])
            if k in old:o[k]=old[k]
    if 'soil' in o:o['soil']['past']={d:v for d,v in sorted(H['soil'].items())}
    F=S['official'];o['official']=dict(date=F['date'],levels=F['levels'],read=False);b=old.get('official',{})
    if b.get('date','')>F['date']:o['official']=b
    try:
        d,L=state(get('https://www.mass.gov/info-details/drought-status',2).decode('utf8','replace'))
        if d>=o['official']['date']:o['official']=dict(date=d,levels=L,read=True);say('state drought levels',d,L)
    except Exception as x:say('state drought page not read, using',o['official']['date'],repr(x)[:160])
    try:d,L=monitor(today);o['monitor']=dict(date=d,levels=L);say('Drought Monitor',d,L)
    except Exception as x:
        say('no Drought Monitor',repr(x)[:160])
        if 'monitor' in old:o['monitor']=old['monitor']
    if not any(k in o for k in('rain','rivers','wells','soil')):raise RuntimeError('nothing loaded')
    (out/'supply.json').write_text(json.dumps(o,separators=(',',':')),encoding='utf8');(out/'supply-history.json').write_text(json.dumps(H,separators=(',',':')),encoding='utf8')
    print('water supply',', '.join(fresh) or 'kept',round(time.time()-t0),'s',flush=True);return o
if __name__=='__main__':main()
