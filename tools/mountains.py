"""Hour by hour snow at the base, middle and top of each ski area in mountains-settings.json. Writes mountains.json. Same method as terrain.py, in finer steps and only at these spots.

Snow comes every hour from the HRRR (to hour 48), the REFS and RRFS, and the National Blend (to hour 48). The ECMWF comes every 3 hours and the National Blend every 6 after hour 48.
Those longer pieces are spread over their hours the way the hourly models time the storm, so they add to the totals without pretending to know the hour.
For each model and hour this gives, at 7 heights from base to top: snow, water, the share of the water falling as snow, and the temperature.
Checked against observers in four storm replays: forecasts above 1,000 feet were usually within about 30%. No single extra boost with height helped in every storm, so none is added."""
import base64,datetime as dt,json,os,pathlib,time,zlib
import numpy as np
import collect as c,ratio as fl,terrain as T
HERE=pathlib.Path(__file__).resolve().parent.parent;N=72;LV=7;VERSION=2;FT=3.28084
def sample(f,g,la,lo):
    """a field on a regular grid, read at the mountains"""
    f=np.asarray(f).reshape(g['ny'],g['nx']);x=np.clip((lo-g['lon0'])/g['d'],0,g['nx']-1.001);y=np.clip((la-g['lat0'])/g['d'],0,g['ny']-1.001);i=x.astype(int);j=y.astype(int);u=x-i;v=y-j
    return (f[j,i]*(1-u)+f[j,i+1]*u)*(1-v)+(f[j+1,i]*(1-u)+f[j+1,i+1]*u)*v
def spread(B,size,shape):
    """amounts for pieces of `size` hours [piece, point] -> hourly, timed like shape [hour, point]"""
    n=B.shape[0]*size;s=np.maximum(shape[:n],0)+1e-5;t=s.reshape(-1,size,s.shape[1]).sum(1);return s*np.repeat(B/t,size,0)
def message(u,rng,read=c.fine):
    for g in c.messages(c.raw(u,rng)):return read(g)
def hours(url,mem,off,last):
    """running totals each hour from the 3 km models -> snow and water [hour, point of FINE] in inches, the average of the members, and the first one's temperature in C [hour 0 to n]"""
    n=min(N,last-off);need=[off+k for k in range(n+1)];c.pool(lambda m:c.raw(url(m,need[-1])+'.idx',(0,9),2),mem)
    def one(a):
        m,s=a;r=[0.,0.];t=None
        if not s:                                                                      # the start of the run: nothing has fallen, and the temperature can wait an hour if it is missing
            if m==mem[0]:
                try:u=url(m,0);t=next(message(u,x[3:5]) for x in c.index(u) if x[0]=='TMP' and x[1]=='2 m above ground')
                except Exception:pass
            return s-off,r,t
        u=url(m,s);I=c.index(u);win=[f'0-{s} hour acc']+([f'0-{s//24} day acc'] if s%24==0 else [])
        r=[message(u,next(x for x in I if x[0]==v and x[1]=='surface' and any(x[2].startswith(w) for w in win))[3:5]) for v in('ASNOW','APCP')]
        if m==mem[0]:t=next((message(u,x[3:5]) for x in I if c.at_hour(x,s)),None)
        return s-off,r,t
    size=c.FINE['nx']*c.FINE['ny'];cum=np.zeros((2,n+1,size),'f4');tm=[None]*(n+1);left=[(m,s) for m in mem for s in need]
    for i in range(0,len(left),48):                                                    # a few at a time, so the fields do not pile up in memory
        for k,r,t in c.pool(one,left[i:i+48],12):
            cum[0,k]+=r[0];cum[1,k]+=r[1]
            if t is not None:tm[k]=t-273.15
    if tm[0] is None:tm[0]=tm[1]
    a=np.maximum(0,np.diff(cum,axis=1))/len(mem)*c.IN;tm=np.array(tm) if all(t is not None for t in tm) else None
    return a[0],a[1],tm
def nbm(i,off):
    """-> [(piece length, snow, water)] hourly as far as it goes, then every 6 hours, and temperatures {hour: field}"""
    url=lambda s:f'https://noaa-nbm-grib2-pds.s3.amazonaws.com/blend.{i:%Y%m%d}/{i:%H}/core/blend.t{i:%H}z.core.f{s:03d}.co.grib2';h=max(0,48-off)
    if h and off+h>36:                                                                 # older runs are hourly only to hour 36
        try:c.raw(url(37)+'.idx',(0,9),1)
        except Exception:h=max(0,36-off)
    a=[(off+k,1) for k in range(1,h+1)]+[(off+k,6) for k in range(h+6,N+1,6)];c.raw(url(a[-1][0])+'.idx',(0,9),2)
    def one(q):
        s,w=q;u=url(s);I=c.index(u);r=[message(u,next(x for x in I if x[0]==v and x[1]=='surface' and x[2]==f'{s-w}-{s} hour acc fcst' and not x[5])[3:5])*c.IN for v in('ASNOW','APCP')];t=next((message(u,x[3:5]) for x in I if c.at_hour(x,s)),None);return r,t
    R=c.pool(one,a,12);return [(w,[np.array([r[v] for (_,x),(r,_) in zip(a,R) if x==w]) for v in(0,1)]) for w in(1,6)],{s-off:t-273.15 for (s,_),(_,t) in zip(a,R) if t is not None}
def ecmwf(i,off,la,lo):
    """-> snow at 10 to 1 and water in 3-hour pieces, temperature [every 3 hours], and heights and temperatures aloft [every 3 hours][level, mountain]"""
    def one(k):
        h=off+3*k;u=f'{c.EC}/{i:%Y%m%d}/{i:%H}z/ifs/0p25/oper/{i:%Y%m%d%H}0000-{h}h-oper-fc';I=[json.loads(l) for l in c.raw(u+'.index').decode().splitlines() if l.strip()];r={}
        for v,l in [('sf',None),('tp',None),('2t',None)]+[(v,l) for v in('gh','t') for l in(1000,925,850,700)]:
            x=next((x for x in I if x['param']==v and (x['levtype']=='sfc' if l is None else x['levtype']=='pl' and str(x['levelist'])==str(l))),None)
            if x is None:
                if h==0 and v in('sf','tp'):r[v,l]=np.zeros(len(la));continue            # nothing has fallen yet at hour 0
                raise RuntimeError(f'no {v} {l} at {h}')
            g,f=message(u+'.grib2',(x['_offset'],x['_offset']+x['_length']-1),c.crop);r[v,l]=sample(f,g,la,lo)
        return r
    R=c.pool(one,range(N//3+1),12);d=lambda v:np.maximum(0,np.diff([r[v,None] for r in R],axis=0))*c.IN;L=(1000,925,850,700)
    return d('sf')*10,d('tp'),np.array([r['2t',None] for r in R])-273.15,np.array([[r['gh',l] for l in L] for r in R]),np.array([[r['t',l] for l in L] for r in R])-273.15
def aloft(i,off,la,lo):
    """the HRRR's heights and temperatures aloft and its ice flags each hour -> H, T [hour, level, mountain], ice [hour, mountain]"""
    n=min(N,48-off);at=lambda f:sample(f,c.FINE,la,lo)
    def one(k):
        u=T.HRRR(i,off+k);I=c.index(u);get=lambda v,l:at(message(u,next(x for x in I if x[0]==v and x[1]==l)[3:5]));h=None
        if k%3==0 or k==n:a,b,d=(get('HGT',l+' mb') for l in('1000','850','700'));h=np.stack([a,a+(b-a)*np.log(1000/925)/np.log(1000/850),b,d])   # it has no height for 925 mb
        try:ice=np.maximum(get('CFRZR','surface'),get('CICEP','surface'))
        except Exception:ice=np.full(len(la),np.nan)
        return h,np.stack([get('TMP',l+' mb') for l in('1000','925','850','700')])-273.15,ice
    R=c.pool(one,range(n+1),12);k=[j for j,r in enumerate(R) if r[0] is not None];H=np.array([R[j][0] for j in k])
    return over(H,k,n),np.array([r[1] for r in R]),np.array([r[2] for r in R])
def over(a,at,n):
    """values at some hours -> every hour 0 to n"""
    a=np.asarray(a);f=a.reshape(len(a),-1);return np.stack([np.interp(np.arange(n+1),at,f[:,j]) for j in range(f.shape[1])],1).reshape((n+1,)+a.shape[1:])
def climb(P,S,t,h,Z,dT,beta,fine,kr,dr):
    """one model at one mountain. P, S [hour]; t: temperature at its own ground h; Z: heights; dT [height, hour]; beta [hour]; fine: does it see the valleys (3 km);
    kr: starting ratio for a model that only counts snow at 10 to 1, or None; dr: dendrite ratio [hour] -> snow, water, share as snow, temperature [hour, height]"""
    w=lambda a:np.convolve(np.pad(a,1),[.5,1,.5],'valid');own=S*kr/10 if kr is not None else S;r3=w(own)/np.maximum(w(P),1e-4);own=np.where(P>1e-4,P*r3,0)   # the ratio over 3 hours, as one hour's is noisy
    L,W=T.ladder(P,own,t,h,Z,dT,beta);k=(np.asarray(Z)[:,None]<h)&fine;L=np.where(k,own+(L-own)*T.DOWN,L);W=np.where(k,P+(W-P)*T.DOWN,W)
    r=L/np.maximum(W,1e-5);L=np.where(W>1e-4,W*fl.mix(r,np.broadcast_to(dr,r.shape)),0);R=np.where(P>.002,own/np.maximum(P,.002),np.nan);e=np.where(np.isfinite(R),np.clip(T.warmth(np.nan_to_num(R)),t-2.5,t+2.5),t);q=np.where(k,dT*T.DOWN,dT)
    return L.T,W.T,T.share(e+q).T,(t+dT).T
def build(t0,used,M):
    la=np.array([m['lat'] for m in M]);lo=np.array([m['lon'] for m in M]);np_=len(M);off=lambda k:int((t0-used[k])/c.H);lab=lambda i:f'{i:%HZ %b} {i.day}';at=lambda f:sample(f,c.FINE,la,lo);Zs=[np.linspace(m['base'],m['top'],LV)/FT for m in M]
    X={};full={};hourly={}                                                             # X: name -> run, snow, water, temperature [hour, mountain]
    def t2(a,n):return (a[:n]+a[1:n+1])/2
    def go(name,f):
        t=time.time()
        try:f();print('  mountains',name,X[name][1].shape[0] if name in X else '',round(time.time()-t),'s',flush=True)
        except Exception as x:print('  mountains skipped',name,repr(x)[:250],flush=True)
    def small(a):return np.array([at(x) for x in a])
    def hrrr():
        i=used['HRRR'];S,P,t=hours(lambda m,s:T.HRRR(i,s),[0],off('HRRR'),48);X['HRRR']=[lab(i),small(S),small(P),t2(small(t),len(S)) if t is not None else None];full['HRRR']=P;hourly['HRRR']=len(S)
    def refs():
        parts=[]
        if 'REFS' in used:parts.append((used['REFS'],*hours(c.rrfs_url(used['REFS']),list(range(6)),off('REFS'),60)))
        n=len(parts[0][1]) if parts else 0
        if 'RRFS' in used and n<N:                                                     # the main run alone carries on where the members end
            try:
                i=used['RRFS'];o=off('RRFS');S,P,t=hours(c.rrfs_url(i),[0],o+n,84) if n else hours(c.rrfs_url(i),[0],o,84);parts.append((i,S,P,t))
            except Exception as x:
                if not parts:raise
                print('  no RRFS past the REFS',repr(x)[:150],flush=True)
        S,P=(np.concatenate([p[j] for p in parts])[:N] for j in(1,2));t=None
        if all(p[3] is not None for p in parts):t=np.concatenate([t2(small(p[3]),len(p[1])) for p in parts])[:N]
        X['REFS']=[lab(parts[0][0]),small(S),small(P),t];full['REFS']=P;hourly['REFS']=len(S)
    go('HRRR',hrrr);go('REFS',refs)
    def timing(*names):
        s=np.zeros((N,np_));w=np.zeros((N,1))
        for k in names:
            if k in X:n=len(X[k][2]);s[:n]+=X[k][2];w[:n]+=1
        return np.where(w>0,s/np.maximum(w,1),0)
    keep={}
    def nb():
        i=used['NBM'];A,t=nbm(i,off('NBM'));S=[];P=[];n=0
        for w,(s,p) in A:
            if not len(s):continue
            s,p=small(s),small(p)
            if w>1:q=timing('REFS','HRRR')[n:n+len(p)*w];s,p=spread(s,w,q),spread(p,w,q)
            S.append(s);P.append(p);n+=len(s)
            if w==1:hourly['NBM']=n
        k=sorted(t);X['NBM']=[lab(i),np.concatenate(S),np.concatenate(P),t2(over([at(t[j]) for j in k],k,N),n) if len(k)>6 else None]
    def ec():
        i=used['EPS'];S,P,t,H,Ta=ecmwf(i,off('EPS'),la,lo);k=list(range(0,N+1,3));q=timing('REFS','HRRR','NBM');X['ECMWF']=[lab(i),spread(S,3,q),spread(P,3,q),t2(over(t,k,N),N)];keep['aloft']=(over(H,k,N),over(Ta,k,N))
    go('NBM',nb);go('ECMWF',ec)
    if not X:raise RuntimeError('no models')
    Ha=Ta=None;ice=np.full((N,np_),np.nan)
    if 'aloft' in keep:Ha,Ta=(a.copy() for a in keep['aloft'])
    try:
        h,t,q=aloft(used['HRRR'],off('HRRR'),la,lo);n=len(h)
        if Ha is None:Ha,Ta=(np.concatenate([a,np.repeat(a[-1:],N+1-n,0)]) for a in(h,t))   # nothing later to read, so the last hour stands
        else:Ha[:n],Ta[:n]=h,t
        ice[:n-1]=np.fmax(q[:-1],q[1:])
    except Exception as x:print('  no hourly temperatures aloft',repr(x)[:200],flush=True)
    if Ha is None or not np.isfinite(Ta).all() or Ta.min()<-65 or Ta.max()>45 or not (np.diff(Ha,axis=1)>200).all():raise RuntimeError('no temperatures aloft')
    Ha,Ta=t2(Ha,N),t2(Ta,N);hf=T.ground(used,t0);hp={k:at(v) for k,v in hf.items()}
    from scipy.ndimage import gaussian_filter
    hp['ECMWF']=at(gaussian_filter(hf['HRRR'].reshape(c.FINE['ny'],c.FINE['nx']),.11/c.FINE['d']))
    beta=np.zeros((N//3,np_));cnt=np.zeros((N//3,1))                                   # extra water with height, from 18 hours around each time
    for k,P in full.items():
        for j in range(N//3):
            w=P[max(0,3*j-8):3*j+11]
            if len(w)>=6:beta[j]+=at(T.uplift(w.sum(0).astype(float),hf[k],c.FINE));cnt[j]+=1
    beta=np.repeat(np.where(cnt>0,beta/np.maximum(cnt,1),T.USUAL),3,0)
    DR=np.full((N,np_),np.nan);KR=DR.copy()
    try:
        F=fl.soundings(t0,used,N//6);mid=np.arange(N//6)*6+3.
        for o,f in((DR,F[0]),(KR,F[1])):
            a=np.array([sample(x,fl.OUT,la,lo) for x in f]);ok=np.isfinite(a).all(1)
            if ok.any():o[:]=np.stack([np.interp(np.arange(N)+.5,mid[ok],a[ok,p]) for p in range(np_)],1)
    except Exception as x:print('  no snow ratio',repr(x)[:200],flush=True)
    out={}
    for k,(run,S,P,t) in X.items():
        n=len(S);V=np.zeros((4,n,np_,LV))
        for p in range(np_):
            z=np.vstack([np.full(n,hp[k][p]),np.repeat(Zs[p][:,None],n,1)]);a=T.aloft(Ha[:n,:,p].T,Ta[:n,:,p].T,z);V[:,:,p]=climb(P[:n,p],S[:n,p],a[0] if t is None else t[:n,p],hp[k][p],Zs[p],a[1:]-a[0],beta[:n,p],k!='ECMWF',KR[:n,p] if k=='ECMWF' and np.isfinite(KR[:n,p]).all() else None,DR[:n,p])
        if not np.isfinite(V).all() or V[0].min()<0 or V[0].max()>12 or V[1].max()>5:print('  mountains: left out, numbers out of range',k,flush=True);continue
        out[k]=(run,V)
    return out,min(48,max([hourly.get(k,0) for k in('HRRR','NBM','REFS')])),ice,float(beta.mean()*100)
def save(path,t0,now,M,out,fine,ice,up):
    buf=[];at=0;L=[]
    for k,(run,V) in out.items():
        v=(np.stack([V[0]*1000,V[1]*1000,V[2]*1000,(V[3]+60)*100])).round().clip(0,65000).astype('<u2');L.append(dict(name=k,run=run,hours=V.shape[1],at=at));buf.append(v.ravel());at+=v.size
    iced=[[h for h in range(len(ice)) if ice[h,p]>.3] for p in range(len(M))]
    d=dict(v=VERSION,t0=t0.strftime('%Y-%m-%dT%H:%M:%SZ'),updated=now.strftime('%Y-%m-%dT%H:%M:%SZ'),lag=round((now-t0).total_seconds()/3600,2),hours=N,fine=int(fine),levels=LV,ids=[m['id'] for m in M],feet=[[m['base'],m['top']] for m in M],ice=iced,uplift=round(up,3),models=L,deflate=base64.b64encode(zlib.compress(np.concatenate(buf).view('u1').reshape(-1,2).T.tobytes(),9)).decode())
    pathlib.Path(path).write_text(json.dumps(d,separators=(',',':')))
def published(k):
    """a replay never changes, so the copy already on the website is used again"""
    r=os.environ.get('GITHUB_REPOSITORY','')
    if '/' not in r:return None
    try:
        o,p=r.split('/');b=c.raw(f'https://{o.lower()}.github.io/{p}/mountains-{k}.json',None,1);return b if json.loads(b).get('v')==VERSION else None
    except Exception:return None
def main(t0,now,used):
    S=json.loads((HERE/'mountains-settings.json').read_text(encoding='utf8'));M=S['mountains'];old=(c.BOX,dict(c.FINE))
    def make(name,t0,now,used):
        t=time.time();out,fine,ice,up=build(t0,used,M)
        if not out:raise RuntimeError('nothing usable')
        save(HERE/name,t0,now,M,out,fine,ice,up);print(name,'saved:',', '.join(f'{k} {v.shape[1]} h' for k,(_,v) in out.items()),f'hourly to {fine},',f'most at a top {max(v[0][:,:,-1].sum(0).max() for _,v in out.values()):.1f} in,',round(time.time()-t),'s',flush=True)
    try:
        c.BOX=T.WIDE;c.FINE.clear();c.FINE.update(T.FINE);c._NEAR.clear()
        try:make('mountains.json',t0,now,used)
        except Exception as x:print('no live mountain snow',repr(x)[:300],flush=True)
        for q in S.get('replays',[]):
            k=q['id'];b=published(k)
            if b:(HERE/f'mountains-{k}.json').write_bytes(b);print('mountain replay kept',k,flush=True);continue
            i=dt.datetime.fromisoformat(q['storm']).replace(tzinfo=c.UTC)
            try:
                if time.time()-T.BEGAN>T.LATEST:raise RuntimeError('out of time, left for the next run')
                make(f'mountains-{k}.json',i,i,dict(HRRR=i,NBM=i,EPS=i))
            except Exception as x:print('no mountain replay',k,repr(x)[:300],flush=True)
    finally:c.BOX=old[0];c.FINE.clear();c.FINE.update(old[1]);c._NEAR.clear()
