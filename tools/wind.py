"""Peak wind gusts and peak sustained wind in 6-hour steps, for the same models and runs as the snow and rain. Writes wind.json.

Units: mph, 10 m above the ground. Every number is the strongest wind in its 6 hours.
- The ECMWF files give the strongest gust in each 3 or 6 hours. Everything else is a reading at one moment, so a peak between readings is missed.
  The GFS is read hour by hour, which shows how much higher the true peak runs at each point, and the other models are raised by that ratio.
- The AIFS and AI-GFS do not forecast gusts. Theirs are their own sustained wind times a gust factor for that place and day:
  from the ECMWF ensemble for the AIFS, from the GEFS for the AI-GFS. Past day 7 the factor is that place's average over the first 7 days.
Run by collect.py after the snow, rain and temperatures are saved, so nothing here can hold those up."""
import json,re,sys,time
import numpy as np
import collect as c
from pack import bilinear
MPH=2.236936;NOVAL=65535
def when(x,s):return x[2]=='anl' if s==0 else x[2].split(' fcst')[0] in(f'{s} hour',f'{s/24:g} day')
def clean(x):return not x[5].startswith(('ens std','prob','spread')) and '%' not in x[5]
def reading(u,s,read,gust=True):
    """(grid, sustained, gust) at one hour, in m/s"""
    I=[x for x in c.index(u) if clean(x) and when(x,s)];get=lambda q:next(read(g) for g in c.messages(c.raw(u,q[3:5])));at10=lambda v:next((x for x in I if x[0]==v and x[1]=='10 m above ground'),None)
    U,V,W=at10('UGRD'),at10('VGRD'),at10('WIND');g=next((x for x in I if x[0]=='GUST' and x[1] in('surface','10 m above ground')),None)
    if U and V:grid,a=get(U);w=np.hypot(a,get(V)[1])
    elif W:grid,w=get(W)
    else:raise RuntimeError(f'no wind at hour {s}')
    if gust and not g:raise RuntimeError(f'no gust at hour {s}')
    return grid,w,get(g)[1] if gust else w*np.nan
latlon=lambda g:c.crop(g)
fine=lambda g:(dict(c.FINE),c.fine(g))
def ends(R,steps):
    """readings [member, 0..steps, point] at the ends of each window (the first may be missing) -> the higher of the two"""
    return np.fmax(R[:,:-1],R[:,1:])
def snapshots(url,mem,off,steps,threads,read=latlon,gust=True):
    """-> grid, [gust|sustained][member][step][point], before the correction for peaks between readings"""
    def one(a):
        m,k=a
        try:return reading(url(m,off+6*k),off+6*k,read,gust)
        except Exception:
            if k:raise                                                              # only the reading that opens the first window may be missing
    R=c.pool(one,[(m,k) for m in mem for k in range(steps+1)],threads);grid=next(r[0] for r in R if r);n=len(R[-1][1])
    f=lambda j:np.array([r[j] if r else np.full(n,np.nan) for r in R]).reshape(len(mem),steps+1,-1)
    return grid,np.stack([ends(f(2),steps),ends(f(1),steps)])
BUMP={}
def gfs(i,off):
    """hour by hour to hour 120, then every 3 hours: the true peaks, and how far 6-hourly readings fall short of them"""
    url=lambda s:f'https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{i:%Y%m%d}/{i:%H}/atmos/gfs.t{i:%H}z.pgrb2.0p25.f{s:03d}';last=off+6*c.STEPS;H=[s for s in range(off,last+1) if s<=120 or s%3==0]
    R=dict(zip(H,c.pool(lambda s:reading(url(s),s,latlon),H,24)));full=[];six=[]
    for k in range(c.STEPS):
        a,b=off+6*k,off+6*k+6;q=[R[s] for s in H if a<=s<=b];e=[R[a],R[b]];full.append([np.max([r[j] for r in q],0) for j in(2,1)]);six.append([np.max([r[j] for r in e],0) for j in(2,1)])
    full=np.array(full).transpose(1,0,2);six=np.array(six).transpose(1,0,2);hourly=max(1,sum(off+6*k+6<=120 for k in range(c.STEPS)))
    grid=R[off][0];BUMP.update(grid=grid,r=np.clip(full[:,:hourly].sum(1)/np.maximum(six[:,:hourly].sum(1),.1),1,1.3));return grid,full[:,None]
def ecmwf(i,off,model,parts,steps=c.STEPS,gusts=False):
    def url(s,st,kind):return f'{c.EC}/{i:%Y%m%d}/{i:%H}z/{model}/0p25/{st}/{i:%Y%m%d%H}0000-{s}h-{st}-{kind}'
    need=[off+6*k for k in range(steps+1)];mid=[s-3 for s in need[1:] if s<=144] if gusts else []
    def idx(a):
        s,p=a
        try:return s,url(s,*p),[json.loads(l) for l in c.raw(url(s,*p)+'.index').decode().splitlines() if l.strip()]
        except Exception:
            if s==off:return s,'',[]
            raise
    isg=lambda x:re.fullmatch(r'(max_)?10fg\d*',x['param']);jobs=[(s,u,x) for s,u,I in c.pool(idx,[(s,p) for s in need+mid for p in parts]) for x in I if x['levtype']=='sfc' and (x['param'] in('10u','10v') and s not in mid or gusts and s>off and isg(x))]
    def one(a):
        s,u,x=a
        for g in c.messages(c.raw(u+'.grib2',(x['_offset'],x['_offset']+x['_length']-1))):return 'g' if isg(x) else x['param'],s,int(x.get('number') or 0),c.crop(g)
    got={};grid=None
    for p,s,m,(grid,v) in c.pool(one,jobs,32):got.setdefault(p,{}).setdefault(s,{})[m]=v
    mem=sorted(set.intersection(*(set(got[p][s]) for p in('10u','10v') for s in need[1:]),*([set(got['g'][s]) for s in need[1:]] if gusts else [])));none=np.full(grid['nx']*grid['ny'],np.nan)
    look=lambda p,s,m:got.get(p,{}).get(s,{}).get(m,none);w=ends(np.stack([[np.hypot(look('10u',s,m),look('10v',s,m)) for s in need] for m in mem]),steps)
    g=np.stack([[np.fmax(look('g',s,m),look('g',s-3,m)) if s<=144 else look('g',s,m) for s in need[1:]] for m in mem]) if gusts else w*np.nan
    return grid,np.stack([g,w])
def eps(i,off):return ecmwf(i,off,'ifs',[('oper','fc'),('enfo','ef')],gusts=True)
def aifs1(i,off):return ecmwf(i,off,'aifs-single',[('oper','fc')])
def aifs(i,off):return ecmwf(i,off,'aifs-ens',[('enfo','cf'),('enfo','pf')],c.LONG)
def gefs(i,off):return snapshots(lambda m,s:f'https://noaa-gefs-pds.s3.amazonaws.com/gefs.{i:%Y%m%d}/{i:%H}/atmos/pgrb2sp25/{m}.t{i:%H}z.pgrb2s.0p25.f{s:03d}',['gec00']+[f'gep{m:02d}' for m in range(1,31)],off,c.STEPS,32)
def aigfs(i,off):
    D=f'aigfs.{i:%Y%m%d}/{i:%H}/model/atmos/grib2/aigfs.t{i:%H}z';err=None
    for b,n in(('https://nomads.ncep.noaa.gov/pub/data/nccf/com/aigfs/prod',2),('https://noaa-nws-graphcastgfs-pds.s3.amazonaws.com',16)):
        try:return snapshots(lambda m,s:f'{b}/{D}.sfc.f{s:03d}.grib2',[0],off,c.STEPS,n,gust=False)
        except Exception as x:err=x
    raise err
def aigefs(i,off):return snapshots(lambda m,s:f'https://noaa-nws-graphcastgfs-pds.s3.amazonaws.com/EAGLE_ensemble/aigefs.{i:%Y%m%d}/{i:%H}/mem{m:03d}/model/atmos/grib2/aigefs.t{i:%H}z.sfc.f{s:03d}.grib2',range(31),off,c.LONG,32,gust=False)
def refs(i,off):return snapshots(c.rrfs_url(i),range(6),off,(60-off)//6,12,fine)
def rrfs(i,off):return snapshots(c.rrfs_url(i),[0],off,(84-off)//6,12,fine)
def hrrr(i,off):return snapshots(lambda m,s:f'https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{i:%Y%m%d}/conus/hrrr.t{i:%H}z.wrfsfcf{s:02d}.grib2',[0],off,(48-off)//6,12,fine)
def nbm(i,off):return snapshots(lambda m,s:f'https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.{i:%Y%m%d}/{i:%H}/core/blend.t{i:%H}z.core.f{s:03d}.co.grib2',[0],off,c.STEPS,12,fine)
READ=dict(GFS=gfs,EPS=eps,GEFS=gefs,AIFS=aifs1,AIFSENS=aifs,AIGFS=aigfs,AIGEFS=aigefs,REFS=refs,RRFS=rrfs,HRRR=hrrr,NBM=nbm)
def factor(a):
    """gust per unit of sustained wind at each step and point, weighted to the windier members. a: [gust|sustained][member][step][point]"""
    g,w=a;n=(g*w).sum(0);d=(w*w).sum(0);S=n.shape[0];near=lambda x:np.stack([x[max(0,s-1):s+2].sum(0) for s in range(S)]);f=lambda x,y:np.clip(x/np.maximum(y,1e-6),1.1,2.6)
    return f(near(n),near(d)),f(n.sum(0),d.sum(0))
def finish(name,grid,a,F):
    if name!='GFS' and BUMP:
        r=np.stack([bilinear(x,BUMP['grid'],grid) for x in BUMP['r']])
        if name=='EPS':r[0]=1                                                       # already the strongest gust
        a=a*r[:,None,None]
    if name in('EPS','GEFS'):F[name]=(grid,*factor(a))
    est=name.startswith('AI')
    if est:
        q=F.get('EPS' if name.startswith('AIFS') else 'GEFS') or F.get('EPS') or F.get('GEFS')
        if not q:raise RuntimeError('no gust factor to go with it')
        g0,day,avg=q;f=np.stack([bilinear(day[s] if s<len(day) else avg,g0,grid) for s in range(a.shape[2])]);a=np.stack([a[1]*f,a[1]])
    a=a*MPH
    if not np.isfinite(a).all() or a.max()>230 or a.min()<0 or a[1].max()<.5:raise RuntimeError('winds out of range')
    a[0]=np.maximum(a[0],a[1]);return a,est
def save(path,t0,now,M,skipped=None,sample=False):
    """M: [(name, run label, grid, mph[gust|sustained][member][step][point], estimated)]"""
    import zlib,base64
    buf=[];at=0;out=[]
    for name,run,grid,a,est in M:
        v=np.clip(a.round(),0,300).astype('<u2');out.append(dict(name=name,run=run,n=v.shape[1],steps=v.shape[2],grid=grid,at=at,**({'est':1} if est else {})));buf.append(v.ravel());at+=v.size
    z=base64.b64encode(zlib.compress(np.concatenate(buf).view('u1').reshape(-1,2).T.tobytes(),9)).decode()
    d=dict(t0=t0.strftime('%Y-%m-%dT%H:%M:%SZ'),updated=now.strftime('%Y-%m-%dT%H:%M:%SZ'),lag=round((now-t0).total_seconds()/3600,2),bump=[round(float(x.mean()),3) for x in BUMP['r']] if BUMP else None,skipped=skipped or {},models=out,deflate=z)
    if sample:d['sample']=True
    open(path,'w').write(json.dumps(d,separators=(',',':')))
def main(t0,now,runs,out='wind.json'):
    """runs: {model name: run time} as used for the snow and rain"""
    M=[];bad={};F={};BUMP.clear();order=list(runs)
    for name in sorted(order,key=lambda n:list(READ).index(n)):
        i=runs[name];t=time.time()
        try:
            grid,a=READ[name](i,int((t0-i)/c.H));a,est=finish(name,grid,a,F);M.append((name,f'{i:%HZ %b} {i.day}',grid,a,est));print('  wind',name,a.shape,f'strongest gust {a[0].max():.0f} mph, sustained {a[1].max():.0f}',round(time.time()-t),'s',flush=True)
        except Exception as x:bad[name]=repr(x)[:200];print('  wind skipped',name,repr(x)[:300],flush=True)
    M.sort(key=lambda m:order.index(m[0]));have={m[0] for m in M}
    if 'EPS' not in have or not have&{'AIFS','AIFSENS'}:raise RuntimeError(f'too few models with wind: {bad}')
    save(out,t0,now,M,bad);print('wind saved',sorted(have),flush=True)
