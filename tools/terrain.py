"""Snowfall on real terrain. Writes terrain-NAME.json for each region in terrain-settings.json, from the same main model runs as the blend.

The page knows how high every hill is, so what it needs from here is how much snow each model puts down at ANY height over each spot.
For every 6 hours and grid point this works out the snow at a ladder of heights. Two things change with height:
1. Temperature. The HRRR gives the temperature at each height, and the ECMWF after hour 48. Each model's own snow and water show how close to melting it is at its own ground level,
   and that is carried up or down the ladder, so a hilltop can have snow while the valley has rain, and colder snow is fluffier.
2. Water. Over hills within about 20 km, the HRRR and REFS show how much more falls on the high ground in this storm (or less, where hills are sheltered).
   Where they say little, or have ended, a modest usual increase with height is used.
The HRRR, REFS and National Blend already see the larger valleys, and a storm often leaves cold air sitting in them, so they are cut only lightly below their own ground.
At the height the model itself gives the ground, the answer is exactly the model's own snow. Only the difference in height changes it.
Run by collect.py after everything else the model page needs."""
import datetime as dt,json,os,pathlib,time,urllib.parse,urllib.request
import numpy as np
import collect as c
from pack import bilinear
HERE=pathlib.Path(__file__).resolve().parent.parent;VERSION=3
WIDE=(-78.25,-69.5,40.0,44.25);FINE=dict(lon0=-77.75,lat0=40.6,d=.03,nx=255,ny=99)
DOWN=.25                                   # how much of a cut for low ground to keep from a model that already sees the valleys (3 km)
USUAL=.0004                                # with no better guide, 4% more water for each 100 m
# ---------- how snow depends on temperature ----------
def share(t):return 1/(1+np.exp(np.clip(2.2*(t-1.2),-50,50)))      # part of the water that is snow, from the air temperature near the ground in C
def fluff(t):return np.clip(np.where(t>-2,12-2*(t+2),12-(t+2)),4,20) # inches of snow per inch of water (Kuchera)
def ratio(t):return share(t)*fluff(t)
_T=np.linspace(-25,9,681);_R=ratio(_T)
def warmth(r):return np.interp(-r,-_R,_T)   # the temperature that gives this ratio
def ladder(P,S,t,h,Z,dT,beta):
    """P, S: inches of water and snow at the model's own ground height h [point]; t: its 2 m temperature in C; dT: [level, point] temperature change from h to each
    height in Z; beta: share of extra water per metre. -> snow [level, point]"""
    r=np.where(P>.002,S/np.maximum(P,.002),0);e=np.clip(warmth(r),t-2.5,t+2.5);R=ratio(e);s=np.clip(r/np.maximum(R,1e-3),.6,1.4)
    wet=np.clip(1+beta*(np.asarray(Z)[:,None]-h),.5,2);return P*wet*np.maximum(0,r+(ratio(e+dT)-R)*s)
def aloft(H,T,z):
    """temperature at heights z [n, point] from the pressure levels H, T [level, point], lowest first. Outside them, the usual 6.5 C a kilometre"""
    out=np.empty_like(z)
    for p in range(z.shape[1]):
        h,t=H[:,p],T[:,p];out[:,p]=np.where(z[:,p]<h[0],t[0]+.0065*(h[0]-z[:,p]),np.where(z[:,p]>h[-1],t[-1]-.0065*(z[:,p]-h[-1]),np.interp(z[:,p],h,t)))
    return out
def uplift(P,h,g):
    """extra water per metre of height in this storm, from a 3 km model: only hills against their own surroundings count, not coast against interior"""
    from scipy.ndimage import gaussian_filter
    s=(.2/g['d'],.27/g['d']);f=lambda a:gaussian_filter(a.reshape(g['ny'],g['nx']),s);P=P.reshape(g['ny'],g['nx']);h=h.reshape(P.shape);m=f(P);dh=h-f(h);cov=f((P-m)*dh);var=f(dh*dh);k=60.**2
    return np.where(m>.005,np.clip((cov+k*USUAL*m)/((var+k)*np.maximum(m,.005)),-.0005,.0015),USUAL).ravel()
# ---------- downloads ----------
def one(u,want,read=c.crop):
    I=c.index(u);out=[]
    for v,l in want:
        q=next(x for x in I if x[0]==v and x[1]==l)
        for g in c.messages(c.raw(u,q[3:5])):out.append(read(g));break
    return out
HRRR=lambda i,s:f'https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{i:%Y%m%d}/conus/hrrr.t{i:%H}z.wrfsfcf{s:02d}.grib2'
def column(t0,used,n):
    """temperatures aloft at the ends of each 6 hours: the HRRR as far as it goes, then the ECMWF -> [time]{g, H, T}, or None where neither is there"""
    def hrrr(k):
        i=used['HRRR'];f=int((t0-i)/c.H)+6*k
        if f>48:return None
        h10,h85,t10,t92,t85=one(HRRR(i,f),[('HGT','1000 mb'),('HGT','850 mb'),('TMP','1000 mb'),('TMP','925 mb'),('TMP','850 mb')],c.fine)
        return dict(g=dict(c.FINE),H=np.stack([h10,h10+(h85-h10)*np.log(1000/925)/np.log(1000/850),h85]),T=np.stack([t10,t92,t85])-273.15)   # it has no height for 925 mb
    def ecmwf(k):
        i=used['EPS'];f=int((t0-i)/c.H)+6*k;u=f'{c.EC}/{i:%Y%m%d}/{i:%H}z/ifs/0p25/oper/{i:%Y%m%d%H}0000-{f}h-oper-fc';I=[json.loads(l) for l in c.raw(u+'.index').decode().splitlines() if l.strip()];r={};g=None
        for v in('gh','t'):
            for l in('1000','925','850'):
                x=next(x for x in I if x['param']==v and x['levtype']=='pl' and str(x['levelist'])==l)
                for m in c.messages(c.raw(u+'.grib2',(x['_offset'],x['_offset']+x['_length']-1))):g,r[v,l]=c.crop(m);break
        return dict(g=g,H=np.stack([r['gh',l] for l in('1000','925','850')]),T=np.stack([r['t',l] for l in('1000','925','850')])-273.15)
    def get(k):
        for name,key,f in(('HRRR','HRRR',hrrr),('ECMWF','EPS',ecmwf)):
            if key not in used:continue
            try:
                q=f(k)
                if q and np.isfinite(q['T']).all() and -60<q['T'].min() and q['T'].max()<45 and (np.diff(q['H'],axis=0)>200).all():return {**q,'name':name}
            except Exception as x:print('  no temperatures aloft',name,k,repr(x)[:150],flush=True)
    R=c.pool(get,range(n+1),8);print('  temperatures aloft:',' '.join(q['name'] if q else 'usual' for q in R),flush=True);return R
def models(t0,runs,n):
    """the main runs: {name: (run label, grid, snow[step, point], water, 2 m temperature in C or None)}"""
    M={};hours=lambda k:int((t0-runs[k])/c.H);lab=lambda i:f'{i:%HZ %b} {i.day}'
    def add(name,key,f):
        t=time.time()
        if key not in runs:return
        try:
            g,a,tm=f(runs[key],hours(key));M[name]=(lab(runs[key]),g,a[0].mean(0)[:n],a[1].mean(0)[:n],None if tm is None else (tm.mean(0)[:n]-32)/1.8);print('  terrain',name,a.shape,round(time.time()-t),'s',flush=True)
        except Exception as x:print('  terrain skipped',name,repr(x)[:200],flush=True)
    add('ECMWF','EPS',lambda i,o:c.ecmwf(i,o,'ifs',[('oper','fc')],n))
    add('HRRR','HRRR',c.hrrr);add('REFS','REFS',c.refs);add('NBM','NBM',c.nbm)
    if 'RRFS' in runs and (M['REFS'][2].shape[0] if 'REFS' in M else 0)<n:          # the main RRFS run carries on where the members end, as in the blend
        add('RRFS','RRFS',c.rrfs);r=M.pop('RRFS',None);a=M.get('REFS')
        if r and a:
            k=a[2].shape[0];j=lambda q:np.concatenate([a[q],r[q][k:]]) if a[q] is not None and r[q] is not None else None;M['REFS']=(a[0],a[1],j(2),j(3),j(4))
        elif r:M['REFS']=r
    return M
def ground(runs,t0):
    """ground height on FINE, as the 3 km models see it"""
    read=lambda g:c.fine(g);out={}
    for k,u in(('HRRR',lambda:HRRR(runs['HRRR'],0)),('REFS',lambda:c.rrfs_url(runs.get('REFS') or runs['RRFS'])(0,int((t0-(runs.get('REFS') or runs['RRFS']))/c.H) or 6))):
        try:out[k]=one(u(),[('HGT','surface')],read)[0]
        except Exception as x:print('  no ground height',k,repr(x)[:150],flush=True)
    h=out.get('HRRR',out.get('REFS'))
    if h is None:raise RuntimeError('no ground height from a 3 km model')
    return {k:out.get(k,h) for k in('HRRR','REFS','NBM')}
# ---------- putting it together ----------
def grid(box,d=.03):return dict(lon0=box[0],lat0=box[2],d=d,nx=round((box[1]-box[0])/d)+1,ny=round((box[3]-box[2])/d)+1)
def climb(M,hf,col,box,Z,n):
    """-> region grid, {name: (run, [step][own snow, then each height][point])}, average extra water per 100 m"""
    from scipy.ndimage import gaussian_filter
    g=grid(box);to=lambda a,f:bilinear(a,f,g);C=[q and dict(H=np.stack([to(x,q['g']) for x in q['H']]),T=np.stack([to(x,q['g']) for x in q['T']])) for q in col]
    h0=to(gaussian_filter(hf['HRRR'].reshape(FINE['ny'],FINE['nx']),.11/FINE['d']).ravel(),FINE)   # the ground as a coarser model sees it
    lift=[]
    for s in range(n):                                                               # smoothed over neighboring 6 hours, so one shower cannot set it
        b=[]
        for k in('HRRR','REFS'):
            if k in M and s<M[k][3].shape[0]:
                w=M[k][3][max(0,s-1):s+2].sum(0);b.append(to(uplift(w,hf[k],M[k][1]),M[k][1]))
        lift.append(np.mean(b,0) if b else np.full(g['nx']*g['ny'],USUAL))
    out={};names=list(M);hm={k:to(hf[k],FINE) if k in hf else h0 for k in names};levels=[[float(z)]*len(h0) for z in Z]
    for s in range(n):
        zz=np.array([hm[k] for k in names]+levels);q=[aloft(x['H'],x['T'],zz) for x in C[s:s+2] if x];a=np.mean(q,0) if q else 5-.0065*zz
        for j,k in enumerate(names):
            run,mg,S,P,t=M[k]
            if s>=S.shape[0]:continue
            S1=to(S[s],mg);P1=np.maximum(to(P[s],mg),0);t1=a[j] if t is None else to((t[s]+t[max(0,s-1)])/2,mg)
            L=ladder(P1,S1,t1,hm[k],Z,a[len(names):]-a[j],lift[s])
            if k in hf:L=np.where(np.asarray(Z)[:,None]<hm[k],S1+(L-S1)*DOWN,L)
            out.setdefault(k,[]).append(np.vstack([S1[None],L]))
    return g,{k:(M[k][0],np.array(v)) for k,v in out.items()},float(np.mean(lift))*100
def save(path,t0,now,g,out,Z,extra=None):
    import zlib,base64
    buf=[];at=0;L=[]
    for k,(run,a) in out.items():
        if not np.isfinite(a).all() or a.min()<0 or a.max()>60:raise RuntimeError(f'{k} snow out of range')
        v=(a*100).round().clip(0,65000).astype('<u2');L.append(dict(name=k,run=run,steps=v.shape[0],at=at));buf.append(v.ravel());at+=v.size
    z=base64.b64encode(zlib.compress(np.concatenate(buf).view('u1').reshape(-1,2).T.tobytes(),9)).decode()
    d=dict(v=VERSION,t0=t0.strftime('%Y-%m-%dT%H:%M:%SZ'),updated=now.strftime('%Y-%m-%dT%H:%M:%SZ'),lag=round((now-t0).total_seconds()/3600,2),grid=g,levels=list(Z),models=L,**(extra or {}),deflate=z)
    pathlib.Path(path).write_text(json.dumps(d,separators=(',',':')))
def reports(box,a,b):
    """storm totals from daily snow observers (CoCoRaHS, cooperative and airport stations) in NOAA's ACIS database: [name, lat, lon, inches]"""
    q=urllib.parse.urlencode({'params':json.dumps(dict(bbox=f'{box[0]},{box[2]},{box[1]},{box[3]}',sdate=a,edate=b,elems='snow',meta='name,ll'))})
    with urllib.request.urlopen(urllib.request.Request('https://data.rcc-acis.org/MultiStnData?'+q,headers={'User-Agent':'NextWeatherBoston'}),timeout=90) as f:return totals(json.load(f)['data'])
def totals(rows):
    out=[]
    for r in rows:
        v=[x[0] for x in r['data']];mid=v[1:-1]
        # the first and last days may be blank, but a gap in the middle of the storm would make the total too low
        if any(x in('M','S') for x in mid) or not v:continue
        try:t=sum(0 if x in('T','M','S') else float(x.rstrip('A')) for x in v)
        except ValueError:continue
        lo,la=r['meta']['ll'];out.append([r['meta']['name'].title(),round(la,4),round(lo,4),round(t,1)])
    return out
def published(name):
    """a replay never changes, so the copy already on the website is used again"""
    r=os.environ.get('GITHUB_REPOSITORY','')
    if '/' not in r:return None
    try:
        o,p=r.split('/');b=c.raw(f'https://{o.lower()}.github.io/{p}/terrain-{name}.json',None,1);return b if json.loads(b).get('v')==VERSION else None
    except Exception:return None
def main(t0,now,used):
    cfg=json.loads((HERE/'terrain-settings.json').read_text(encoding='utf8'));R=cfg['regions'];Z=cfg['levels'];old=(c.BOX,dict(c.FINE),c.STEPS);done=[]
    def region(k):return {**R.get(R[k].get('like'),{}),**R[k]}
    def build(t0,now,used,names,hours):
        n=c.STEPS=hours//6;M=models(t0,used,n)
        for k in M:print('   ',k,'most snow on its own grid',round(float(M[k][2].sum(0).max()),1),'in, water',round(float(M[k][3].sum(0).max()),2),'in',flush=True)
        if not M:raise RuntimeError('no models')
        col=column(t0,used,n);hf=ground(used,t0)
        for k in names:
            q=region(k);g,out,up=climb(M,hf,col,q['box'],Z,n);x=dict(uplift=round(up,3))
            if 'reports' in q:
                try:x['reports']=reports(q['box'],*q['reports'])
                except Exception as e:print('  no snow reports',repr(e)[:200],flush=True)
            save(HERE/f'terrain-{k}.json',t0,now,g,out,Z,x);done.append(k);print('terrain saved',k,sorted(out),f"most {max(a[:,0].sum(0).max() for _,a in out.values()):.1f} in on the models' own ground, {up*100:.1f}% more water per 100 m",len(x.get('reports',[])),'reports',flush=True)
    try:
        c.BOX=WIDE;c.FINE.clear();c.FINE.update(FINE);c._NEAR.clear()
        try:build(t0,now,used,[k for k in R if 'storm' not in R[k]],cfg['hours'])
        except Exception as x:print('terrain: no live regions',repr(x)[:300],flush=True)
        for k in R:
            if 'storm' not in R[k]:continue
            try:
                b=published(k)
                if b:(HERE/f'terrain-{k}.json').write_bytes(b);done.append(k);print('terrain kept',k,flush=True);continue
                i=dt.datetime.fromisoformat(R[k]['storm']).replace(tzinfo=c.UTC);build(i,i,dict(HRRR=i,NBM=i),[k],R[k]['hours'])
            except Exception as x:print('terrain: no replay',k,repr(x)[:300],flush=True)
    finally:
        c.BOX,_,c.STEPS=old;c.FINE.clear();c.FINE.update(old[1]);c._NEAR.clear()
    return done
