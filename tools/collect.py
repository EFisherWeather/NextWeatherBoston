"""Builds data.json from the agencies' own public files. ECMWF open data: EPS (its control is the main ECMWF run), AIFS, AIFS ENS.
NOAA: GFS, GEFS, AI-GFS, AIGEFS, REFS members, RRFS, HRRR, NBM. DWD: ICON and its ensemble, temperature only. Snow, precipitation and 2 m temperature in 6-hour steps, out to 7 days (14 for the AIFS and AI-GFS ensembles).
Needs: pip install eccodes numpy scipy"""
import json,os,sys,time,datetime as dt,urllib.request,urllib.error
from concurrent.futures import ThreadPoolExecutor
import numpy as np,eccodes as ec
from pack import write
os.environ.setdefault('COLLECT_BEGAN',str(time.time()))      # when this whole update started, for jobs that can wait for the next one
H=dt.timedelta(hours=1);UTC=dt.timezone.utc
STEPS=28;LONG=56                        # 6-hour steps kept: 7 days, and 14 days for the AIFS and AI-GFS ensembles
BOX=(-75.0,-67.5,40.5,44.0)             # west, east, south, north
FINE=dict(lon0=-74.6,lat0=40.8,d=.05,nx=131,ny=59) # RRFS, REFS, HRRR and NBM are put on this grid
IN=1/25.4
PEAK={}                                 # what 6-hourly readings miss: the GFS's true highs and lows, filled in by gfs()
def degrees(f,*a):
    """temperatures are extra: if they are missing or odd, the snow and rain still go through"""
    try:
        t=(f(*a)-273.15)*1.8+32
        if not np.isfinite(t).all() or t.min()<-90 or t.max()>135:raise RuntimeError('temperatures out of range')
        return t
    except Exception as x:print('  no temperatures',repr(x)[:200],flush=True)
def at_hour(x,s):return x[0]=='TMP' and x[1]=='2 m above ground' and not x[5].startswith(('ens std','prob')) and '%' not in x[5] and x[2].split(' fcst')[0] in(f'{s} hour',f'{s/24:g} day')
def raw(u,rng=None,tries=4):
    for k in range(tries):
        try:
            h={'User-Agent':'sne-model-center'}
            if rng:h['Range']='bytes=%d-%d'%rng
            return urllib.request.urlopen(urllib.request.Request(u,headers=h),timeout=90).read()
        except urllib.error.HTTPError as e:
            if e.code in(403,404) or k==tries-1:raise
        except Exception:
            if k==tries-1:raise
        time.sleep(2*(k+1))
def messages(buf):
    o=0
    while True:
        i=buf.find(b'GRIB',o)
        if i<0:return
        n=int.from_bytes(buf[i+8:i+16],'big');g=ec.codes_new_from_message(buf[i:i+n]);o=i+n
        try:yield g
        finally:ec.codes_release(g)
def scale(g):
    """metres to millimetres for rain and snow. NOAA's snowfall (ASNOW) is in metres, but the reader has no name for it and calls its units unknown.
    Ground height is in metres too and has to stay that way."""
    k=lambda x:ec.codes_get(g,x)
    if k('edition')==2 and k('discipline')==0:
        if k('parameterCategory')==3:return 1.
        if (k('parameterCategory'),k('parameterNumber'))==(1,29):return 1000.
    return 1000. if k('units') in('m','m of water equivalent') else 1.
def crop(g):
    """regular lat-lon field -> (grid, values south to north inside BOX)"""
    k=lambda x:ec.codes_get(g,x);ni,nj=k('Ni'),k('Nj');d=k('iDirectionIncrementInDegrees');lo0=k('longitudeOfFirstGridPointInDegrees');la0=k('latitudeOfFirstGridPointInDegrees');up=k('jScansPositively')
    v=ec.codes_get_values(g).reshape(nj,ni);la=la0+np.arange(nj)*d*(1 if up else -1)
    if not up:v=v[::-1];la=la[::-1]
    lons=np.arange(round(BOX[0]/d),round(BOX[1]/d)+1)*d;x=np.round(((lons-lo0)%360)/d).astype(int)%ni;y=np.where((la>=BOX[2]-1e-6)&(la<=BOX[3]+1e-6))[0]
    return dict(lon0=float(lons[0]),lat0=round(float(la[y[0]]),4),d=round(d,4),nx=len(x),ny=len(y)),v[np.ix_(y,x)].ravel()*scale(g)
def pool(f,a,n=24):
    with ThreadPoolExecutor(n) as p:return list(p.map(f,a))
def blocks(cum,off,steps):
    """running totals {hour: [member, point]} -> 6-hour amounts [member, step, point] in inches"""
    zero=np.zeros_like(next(iter(cum.values())));return np.stack([np.maximum(0,cum[off+6*(s+1)]-(cum[off+6*s] if off+6*s else zero)) for s in range(steps)],1)*IN
def runs(t0,hours,back):
    """newest first, never newer than the first step on the page"""
    return [i for i in(t0-6*k*H for k in range(back//6+1)) if i.hour in hours]
# ---------- ECMWF ----------
EC='https://storage.googleapis.com/ecmwf-open-data'
def ecmwf(i,off,model,parts,steps=STEPS):
    def url(s,st,kind):return f'{EC}/{i:%Y%m%d}/{i:%H}z/{model}/0p25/{st}/{i:%Y%m%d%H}0000-{s}h-{st}-{kind}'
    need=[off+6*s for s in range(steps+1) if off+6*s]
    raw(url(need[-1],*parts[-1])+'.index',(0,9),2)                                    # is the run finished?
    idx=pool(lambda a:(a[0],url(*a),[json.loads(l) for l in raw(url(*a)+'.index').decode().splitlines() if l.strip()]),[(s,*p) for s in need for p in parts])
    jobs=[(s,u,x) for s,u,I in idx for x in I if x['param'] in('tp','sf','2t') and x['levtype']=='sfc']
    def one(a):
        s,u,x=a
        for g in messages(raw(u+'.grib2',(x['_offset'],x['_offset']+x['_length']-1))):return x['param'],s,int(x.get('number') or 0),crop(g)
    got={};grid=None
    for p,s,m,(grid,v) in pool(one,jobs,32):got.setdefault(p,{}).setdefault(s,{})[m]=v
    wet=[got['sf'],got['tp']];mem=sorted(set.intersection(*(set(q) for p in wet for q in p.values())))
    cum={p:{s:np.stack([q[m] for m in mem]) for s,q in got[p].items()} for p in('sf','tp')}
    a=np.stack([blocks(cum['sf'],off,steps)*10,blocks(cum['tp'],off,steps)]);return grid,a,degrees(lambda:np.stack([[got['2t'][off+6*(s+1)][m] for s in range(steps)] for m in mem]))
def aifs1(i,off):return ecmwf(i,off,'aifs-single',[('oper','fc')])
def aifs(i,off):return ecmwf(i,off,'aifs-ens',[('enfo','cf'),('enfo','pf')],LONG)
def ens(i,off):return ecmwf(i,off,'ifs',[('oper','fc'),('enfo','ef')])
# ---------- NOAA ----------
def index(u):
    L=[x.split(':') for x in raw(u+'.idx').decode().splitlines() if x];return [(x[3],x[4],x[5],int(x[1]),int(L[k+1][1])-1 if k+1<len(L) else int(x[1])+9000000,''.join(x[6:]).strip()) for k,x in enumerate(L)]
def snowy(u,s):
    """6-hour water, the share of the time it falls as snow, and the temperature"""
    I=index(u);r=[]
    for v,w in(('APCP',f'{s-6}-{s} hour acc'),('CSNOW',f'{s-6}-{s} hour ave')):
        for g in messages(raw(u,next(x for x in I if x[0]==v and x[1]=='surface' and x[2].startswith(w))[3:5])):r.append(crop(g));break
    try:
        for g in messages(raw(u,next(x for x in I if at_hour(x,s))[3:5])):t=crop(g)[1];break
    except StopIteration:t=np.nan*r[0][1]
    return r[0][0],r[0][1]*IN,r[1][1],t
def gefs(i,off):
    mem=['gec00']+[f'gep{m:02d}' for m in range(1,31)];url=lambda m,s:f'https://noaa-gefs-pds.s3.amazonaws.com/gefs.{i:%Y%m%d}/{i:%H}/atmos/pgrb2sp25/{m}.t{i:%H}z.pgrb2s.0p25.f{s:03d}'
    pool(lambda m:raw(url(m,off+6*STEPS)+'.idx',(0,9),2),mem)
    return physics(lambda a:snowy(url(*a),a[1]),mem,off)
def gfs(i,off):
    url=lambda s:f'https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{i:%Y%m%d}/{i:%H}/atmos/gfs.t{i:%H}z.pgrb2.0p25.f{s:03d}';raw(url(off+6*STEPS)+'.idx',(0,9),2)
    out=physics(lambda a:snowy(url(a[1]),a[1]),[0],off)
    def peak(s):
        u=url(s);I=index(u);r=[]
        for v,w in(('TMAX','max'),('TMIN','min')):
            for g in messages(raw(u,next(x for x in I if x[0]==v and x[1]=='2 m above ground' and x[2].startswith(f'{s-6}-{s} hour {w}'))[3:5])):r.append(crop(g)[1]);break
        return r
    try:PEAK.update(grid=out[0],t=out[2][0],x=(np.array(pool(peak,[off+6*(s+1) for s in range(STEPS)],12)).transpose(1,0,2)-273.15)*1.8+32)
    except Exception as x:print('  no GFS highs and lows',repr(x)[:200],flush=True)
    return out
def physics(one,mem,off):
    R=pool(one,[(m,off+6*(s+1)) for m in mem for s in range(STEPS)],32);P=np.array([x[1] for x in R]).reshape(len(mem),STEPS,-1);S=np.array([x[2] for x in R]).reshape(len(mem),STEPS,-1)
    return R[0][0],np.stack([P*np.clip(S,0,1)*10,P]),degrees(lambda:np.array([x[3] for x in R]).reshape(len(mem),STEPS,-1))
# AI-GFS and AIGEFS have no snow field. Water counts as snow when the warmest of 850 mb, 925 mb and near-ground air is near or below freezing.
def snowshare(t2,t925,t850):return 1/(1+np.exp(np.clip(2.2*(np.maximum(np.maximum(t850,t925),t2-1.5)-273.15-.5),-50,50)))
def ai(url,mem,off,threads,steps=STEPS):
    need=[off+6*s for s in range(steps+1)]                                          # hour 0 is needed for temperatures at the start
    pool(lambda m:raw(url(m,'pres',need[-1])+'.idx',(0,9),2),mem,threads)
    def one(a):
        m,s=a;r={}
        for kind,want in(('sfc',[('TMP','2 m above ground'),('APCP','surface')]),('pres',[('TMP','925 mb'),('TMP','850 mb')])):
            u=url(m,kind,s);I=index(u)
            for v,lev in want:
                if v=='APCP' and s==off:continue
                q=next(x for x in I if x[0]==v and x[1]==lev and (v!='APCP' or x[2].startswith(f'{s-6}-{s} hour acc')))
                for g in messages(raw(u,q[3:5])):r[lev]=crop(g);break
        return r
    R=pool(one,[(m,s) for m in mem for s in need],threads);n=len(need);grid=R[0]['925 mb'][0];P=[];S=[]
    for k in range(len(mem)):
        q=R[k*n:(k+1)*n];f=[snowshare(x['2 m above ground'][1],x['925 mb'][1],x['850 mb'][1]) for x in q];w=np.stack([x['surface'][1] for x in q[1:]])*IN;P.append(w);S.append(w*10*np.stack([(f[j]+f[j+1])/2 for j in range(n-1)]))
    return grid,np.stack([np.stack(S),np.stack(P)]),degrees(lambda:np.stack([[x['2 m above ground'][1] for x in R[k*n+1:(k+1)*n]] for k in range(len(mem))]))
def aigfs(i,off):
    D=f'aigfs.{i:%Y%m%d}/{i:%H}/model/atmos/grib2/aigfs.t{i:%H}z';err=None
    # NOAA's own server is hours ahead of the archive but limits how fast it can be read, so two at a time there
    for b,n in(('https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod',2),('https://noaa-nws-graphcastgfs-pds.s3.amazonaws.com',16)):
        try:return ai(lambda m,k,s:f'{b}/{D}.{k}.f{s:03d}.grib2',[0],off,n)
        except Exception as x:err=x
    raise err
def aigefs(i,off):return ai(lambda m,k,s:f'https://noaa-nws-graphcastgfs-pds.s3.amazonaws.com/EAGLE_ensemble/aigefs.{i:%Y%m%d}/{i:%H}/mem{m:03d}/model/atmos/grib2/aigefs.t{i:%H}z.{k}.f{s:03d}.grib2',range(31),off,32,LONG)
_NEAR={}
def fine(g):
    """a Lambert grid -> FINE, average of the four nearest cells by distance"""
    k=lambda x:ec.codes_get(g,x);v=ec.codes_get_values(g);bad=k('missingValue')
    if k('alternativeRowScanning'):v=v.reshape(k('Ny'),k('Nx'));v[1::2]=v[1::2,::-1].copy();v=v.ravel()   # NBM stores every other row backwards
    v=np.where(v==bad,0,v)*scale(g);key=(k('Nx'),k('Ny'),k('latitudeOfFirstGridPointInDegrees'),k('longitudeOfFirstGridPointInDegrees'),*FINE.values())
    if key not in _NEAR:
        from scipy.spatial import cKDTree
        la=ec.codes_get_array(g,'latitudes');lo=(ec.codes_get_array(g,'longitudes')+180)%360-180;q=np.where((la>FINE['lat0']-.5)&(la<FINE['lat0']+FINE['ny']*FINE['d']+.5)&(lo>FINE['lon0']-.6)&(lo<FINE['lon0']+FINE['nx']*FINE['d']+.6))[0];c=np.cos(np.radians(42.2))
        X,Y=np.meshgrid(FINE['lon0']+np.arange(FINE['nx'])*FINE['d'],FINE['lat0']+np.arange(FINE['ny'])*FINE['d']);d,j=cKDTree(np.c_[lo[q]*c,la[q]]).query(np.c_[X.ravel()*c,Y.ravel()],k=4);w=1/(d+1e-4);_NEAR[key]=(q[j],w/w.sum(1,keepdims=True))
    j,w=_NEAR[key];return (v[j]*w).sum(1)
def lambert(url,mem,off,steps,threads=12):
    """running totals from hour 0 (RRFS, REFS, HRRR)"""
    need=[off+6*s for s in range(steps+1) if off+6*s];pool(lambda m:raw(url(m,need[-1])+'.idx',(0,9),2),mem)
    def one(a):
        m,s=a;u=url(m,s);I=index(u);win=[f'0-{s} hour acc']+([f'0-{s//24} day acc'] if s%24==0 else [])
        return m,s,[raw(u,next(x for x in I if x[0]==v and x[1]=='surface' and any(x[2].startswith(w) for w in win))[3:5]) for v in('ASNOW','APCP')],next((raw(u,x[3:5]) for x in I if at_hour(x,s)),None)
    got={};T={}
    for m,s,r,t in pool(one,[(m,s) for m in mem for s in need],threads):
        for g in messages(t or b''):T[m,s]=fine(g);break
        for v,b in zip('sp',r):
            for g in messages(b):got.setdefault(v,{}).setdefault(s,{})[m]=fine(g);break
    c=lambda v:blocks({s:np.stack([q[m] for m in mem]) for s,q in got[v].items()},off,steps)
    return dict(FINE),np.stack([c('s'),c('p')]),degrees(lambda:np.stack([[T[m,off+6*(s+1)] for s in range(steps)] for m in mem]))
RB='https://noaa-rrfs-ops-pds.s3.amazonaws.com'
def rrfs_url(i):return lambda m,s:f'{RB}/rrfs.{i:%Y%m%d}/{i:%H}/rrfs.t{i:%H}z.2dfld.3km.f{s:03d}.conus.grib2' if m==0 else f'{RB}/rrfsens.{i:%Y%m%d}/{i:%H}/m{m:03d}/rrfs.t{i:%H}z.m{m:03d}.2dfldnomads.3km.f{s:03d}.conus.grib2'
def refs(i,off):return lambert(rrfs_url(i),range(6),off,(60-off)//6)                # the main run and five members, to 60 hours
def rrfs(i,off):return lambert(rrfs_url(i),[0],off,(84-off)//6)                     # the main run alone goes to 84 hours
def hrrr(i,off):return lambert(lambda m,s:f'https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{i:%Y%m%d}/conus/hrrr.t{i:%H}z.wrfsfcf{s:02d}.grib2',[0],off,(48-off)//6)
def nbm(i,off):
    url=lambda s:f'https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.{i:%Y%m%d}/{i:%H}/core/blend.t{i:%H}z.core.f{s:03d}.co.grib2';need=[off+6*(s+1) for s in range(STEPS)];raw(url(need[-1])+'.idx',(0,9),2)
    def one(s):
        u=url(s);I=index(u);r=[]
        for v in('ASNOW','APCP'):
            for g in messages(raw(u,next(x for x in I if x[0]==v and x[1]=='surface' and x[2]==f'{s-6}-{s} hour acc fcst' and not x[5])[3:5])):r.append(fine(g)*IN);break
        t=None
        for x in I:
            if at_hour(x,s):
                for g in messages(raw(u,x[3:5])):t=fine(g);break
                break
        return r,t
    R=pool(one,need,12);return dict(FINE),np.array([x[0] for x in R]).transpose(1,0,2)[:,None],degrees(lambda:np.stack([x[1] for x in R])[None])
# ---------- DWD (Germany), temperature only ----------
DWD='https://opendata.dwd.de/weather/nwp/v1/m'
LATE={}                                 # when to give up on DWD, so a slow server cannot hold up the page
def triangles(la,lo,g):
    """ICON's cells are triangles in no grid order, so each comes with its own latitude and longitude. Picks the three nearest cells for every point of grid g"""
    from scipy.spatial import cKDTree
    if np.abs(la).max()<2:la,lo=np.degrees(la),np.degrees(lo)
    lo=(lo+180)%360-180;q=np.where((la>BOX[2]-1)&(la<BOX[3]+1)&(lo>BOX[0]-1)&(lo<BOX[1]+1))[0]
    if len(q)<50:raise RuntimeError('ICON cell positions look wrong')
    c=np.cos(np.radians(42.2));X,Y=np.meshgrid(g['lon0']+np.arange(g['nx'])*g['d'],g['lat0']+np.arange(g['ny'])*g['d'])
    d,j=cKDTree(np.c_[lo[q]*c,la[q]]).query(np.c_[X.ravel()*c,Y.ravel()],k=3)
    if d[:,0].max()>.5:raise RuntimeError('ICON cells do not cover the map')
    w=1/(d+1e-4)**2;return q[j],w/w.sum(1,keepdims=True)
def dwd(model,i,off,mem,g):
    """2 m temperature, [member, step, point] in kelvin. mem: folder names of the ensemble members, [''] for the main run"""
    url=lambda p,m,s:f'{DWD}/{model}/p/{p}/r/{i:%Y-%m-%d}T{i:%H}%3A00/{m and "e/"+m+"/"}s/PT{s:03d}H00M.grib2'
    steps=min(STEPS,(180-off)//6);need=[off+6*(s+1) for s in range(steps)]
    pool(lambda m:raw(url('T_2M',m,need[-1]),(0,9),2),mem,12)                          # is the run finished?
    def read(u):
        if time.time()>LATE.get(model,1e12):raise RuntimeError('DWD is too slow right now')
        for x in messages(raw(u,None,2)):return ec.codes_get_values(x)
    la,lo=(read(url(p,mem[0],0)) for p in('CLAT','CLON'));j,w=triangles(la,lo,g)
    def one(a):
        v=read(url('T_2M',*a))
        if len(v)!=len(la):raise RuntimeError('ICON cell count changed')
        return (v[j]*w).sum(1)
    return np.array(pool(one,[(m,s) for m in mem for s in need],12)).reshape(len(mem),steps,-1)
def icon(i,off):g=dict(lon0=-75.,lat0=40.5,d=.125,nx=61,ny=29);return g,degrees(lambda:dwd('icon',i,off,[''],g))
# 20 of the 40 members: all of them would be 1.7 GB at each update
def iconeps(i,off):g=dict(lon0=-75.,lat0=40.5,d=.25,nx=31,ny=15);return g,degrees(lambda:dwd('icon-eps',i,off,[f'{m:02d}' for m in range(1,21)],g))
# ---------- run ----------
def main(now=None,out='data.json'):
    now=now or dt.datetime.now(UTC);t0=now.replace(hour=now.hour//6*6,minute=0,second=0,microsecond=0);M=[];miss=[];used={}
    A=(0,6,12,18)                                                                   # name, reader, run times, oldest run to accept (hours)
    for name,f,hours,back in(('EPS',ens,(0,12),24),('AIFS',aifs1,A,24),('AIFSENS',aifs,A,24),('GFS',gfs,A,18),('GEFS',gefs,A,24),('AIGFS',aigfs,A,30),('AIGEFS',aigefs,A,48),('REFS',refs,A,18),('RRFS',rrfs,A,18),('HRRR',hrrr,A,12),('NBM',nbm,A,18)):
        t=time.time()
        for i in runs(t0,hours,back):
            try:
                g,a,tm=f(i,int((t0-i)/H))
                if not np.isfinite(a).all() or a.max()>150 or a[1].max()>25:raise RuntimeError('numbers out of range')
                M.append((name,f'{i:%HZ %b} {i.day}',g,a,tm));used[name]=i;print(name,f'{i:%HZ %b %d}',a.shape,'temperatures' if tm is not None else 'NO TEMPERATURES',round(time.time()-t),'s',flush=True);break
            except Exception as x:print('  skipped',name,f'{i:%HZ %b %d}',repr(x)[:200],flush=True)
        else:miss.append(name)
    T=[(m[0],m[1],m[2],m[4]) for m in M if m[4] is not None]
    for name,f,model in(('ICON',icon,'icon'),('ICONEPS',iconeps,'icon-eps')):                               # temperature only, so they stay out of the snow, rain and wind lists. 00Z and 12Z reach 180 hours
        t=time.time();LATE[model]=t+600
        for i in runs(t0,(0,12),24):
            g,tm=f(i,int((t0-i)/H))
            if tm is not None and T and T[0][0]=='EPS':                             # cells read in the wrong order would still look like temperatures, so check against the ECMWF
                n=min(tm.shape[1],T[0][3].shape[1]);gap=np.abs(tm[:,:n].mean((0,2))-T[0][3][:,:n].mean((0,2))).mean()
                if gap>12:print(f'  {name} is {gap:.0f} degrees from the ECMWF, left out',flush=True);tm=None
            if tm is not None:T.append((name,f'{i:%HZ %b} {i.day}',g,tm));print(name,f'{i:%HZ %b %d}',tm.shape,f'temperatures {tm.min():.0f} to {tm.max():.0f}',round(time.time()-t),'s',flush=True);break
            print('  skipped',name,f'{i:%HZ %b %d}',flush=True)
        else:miss.append(name)
    have={m[0] for m in M}
    if 'EPS' not in have or not have&{'AIFS','AIFSENS'}:sys.exit('ECMWF or AIFS did not load: keeping the old page up')
    write(out,t0,now,[m[:4] for m in M],miss,temps=T,peak=PEAK);print('missing',miss);return t0,now,used
if __name__=='__main__':
    got=main()
    # how fluffy the snow will be, from the modeled soundings. Without it the pages use each model's own snow
    try:
        import ratio;ratio.main(*got)
    except BaseException as x:print('no snow ratio',repr(x)[:300],flush=True)
    # wind has its own file, so a missing gust field cannot hold up the snow and rain
    try:
        import wind;wind.main(*got)
    except BaseException as x:print('no wind',repr(x)[:300],flush=True)
    # hour by hour snow at the ski areas
    try:
        import mountains;mountains.main(*got)
    except BaseException as x:print('no mountain snow',repr(x)[:300],flush=True)
    # snow on real terrain has its own files too
    try:
        import terrain;terrain.main(*got)
    except BaseException as x:print('no terrain snow',repr(x)[:300],flush=True)
    # the storm surge ensemble for the water page
    try:
        import surge;surge.main()
    except BaseException as x:print('no surge forecast',repr(x)[:300],flush=True)
    # rain, rivers, soil and wells for the water supply page
    try:
        import supply;supply.main()
    except BaseException as x:print('no water supply',repr(x)[:300],flush=True)
    # the ski page is separate: if WPC's files are missing or odd, the model page still goes out
    try:
        import ski;ski.main()
    except BaseException as x:print('no ski data',repr(x)[:300],flush=True)
    # daily records for the climatology page; if NOAA's database is down the last ones stay
    try:
        import records;records.main()
    except BaseException as x:print('no records',repr(x)[:300],flush=True)
    # the climatology statistics, recalculated from every day on record
    try:
        import stats;stats.main()
    except BaseException as x:print('no statistics',repr(x)[:300],flush=True)
