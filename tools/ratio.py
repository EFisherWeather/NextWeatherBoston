"""How fluffy the snow will be, read from modeled soundings. Writes ratio.json; terrain.py uses the same numbers.

Snow piles up fastest when flakes grow as dendrites, in cloud that is rising through air between -12 and -18 C. For every 3 hours and point this reads temperature,
humidity and upward motion from 900 to 400 mb (the HRRR to hour 48, then the ECMWF) and finds what share of the lift inside cloud happens in that layer.
CURVE turns the share into inches of snow per inch of water. It was fitted to daily observers in three New England storms (March 2023, January 2026, February 2026: 1,323 reports):
with little lift in the layer, cold snow ran about 11 to 1. With 40% or more of it there, 18 to 1. Nearly all of the evidence above 14 to 1 is the January 2026 storm in northern New England.
Snow near melting is wet whatever grew aloft, so the change fades out as the model's own ratio falls from 10 to 5 (see mix).
Tested on each storm with the curve fitted to the other two, it cut the HRRR's typical miss from 3.7 to 3.6 inches, 4.9 to 3.5 and 5.6 to 4.4.
Wind (broken flakes), riming and settling are not in it: none showed up clearly in those storms."""
import datetime as dt,json,pathlib,time
import numpy as np
import collect as c
HERE=pathlib.Path(__file__).resolve().parent.parent
CURVE=([.25,.32,.42,.55],[11,14,17.7,18.8]);USUAL=.18                   # share of the lift between -12 and -18 C -> ratio. USUAL is used where there is no lift to measure
G=dict(lon0=-78.,lat0=40.5,d=.05,nx=201,ny=103);OUT=dict(lon0=-78.,lat0=40.5,d=.1,nx=101,ny=52);N=12   # N: 6-hour steps, 72 hours
LV=np.arange(900,399,-50);EL=(925,850,700,600,500,400)
def mix(r,d):
    """the ratio to use, from the model's own ratio r and the dendrite ratio d"""
    w=np.clip((r-5)/5,0,1);return np.where(np.isfinite(d)&(r>0),np.exp((1-w)*np.log(np.maximum(r,.01))+w*np.log(np.where(np.isfinite(d),np.maximum(d,1),1))),r)
def kuchera(t):return np.clip(np.where(t>-2,12-2*(t+2),12-(t+2)),3,20)  # from the warmest air below 500 mb, in C
def growth(T,RH,W,T2,T9):
    """T in C, RH over ice in %, W in Pa/s: [level, point] on LV -> lift in the dendrite layer, all lift in cloud, warmest temperature below 500 mb"""
    p=LV[:,None]*1.;k=287*(T+273.15)/9.81;w=np.maximum(0,-W*k/(p*100))*np.clip((RH-80)/15,0,1)*k*50/p;dg=(T<=-12)&(T>=-18)
    return (w*dg).sum(0),w.sum(0),np.maximum(np.maximum(T2,T9),T[LV>=500].max(0))
water=lambda t:6.112*np.exp(17.62*t/(243.12+t))
ice=lambda t:6.112*np.exp(22.46*t/(272.62+t))
_J={}
def near(g):
    """a Lambert grid -> the nearest cell to each point of G"""
    ec=c.ec;k=(ec.codes_get(g,'Nx'),ec.codes_get(g,'Ny'),ec.codes_get(g,'latitudeOfFirstGridPointInDegrees'),ec.codes_get(g,'longitudeOfFirstGridPointInDegrees'))
    if k not in _J:
        from scipy.spatial import cKDTree
        la=ec.codes_get_array(g,'latitudes');lo=(ec.codes_get_array(g,'longitudes')+180)%360-180;q=np.where((la>G['lat0']-.3)&(la<G['lat0']+G['ny']*G['d']+.3)&(lo>G['lon0']-.4)&(lo<G['lon0']+G['nx']*G['d']+.4))[0];s=np.cos(np.radians(43))
        X,Y=np.meshgrid(G['lon0']+np.arange(G['nx'])*G['d'],G['lat0']+np.arange(G['ny'])*G['d']);_J[k]=q[cKDTree(np.c_[lo[q]*s,la[q]]).query(np.c_[X.ravel()*s,Y.ravel()])[1]]
    return ec.codes_get_values(g)[_J[k]]
def smooth(w):
    """upward motion averaged over about 20 km, so one narrow band does not set it"""
    from scipy.ndimage import uniform_filter
    return uniform_filter(w.reshape(G['ny'],G['nx']),(4,5),mode='nearest').ravel()
def hrrr(i,f):
    u=f'https://noaa-hrrr-bdp-pds.s3.amazonaws.com/hrrr.{i:%Y%m%d}/conus/hrrr.t{i:%H}z.';read={}
    for kind,want in(('wrfprsf',[(v,f'{l} mb') for l in LV for v in('TMP','RH','VVEL')]),('wrfsfcf',[('TMP','2 m above ground'),('TMP','925 mb')])):
        I=c.index(f'{u}{kind}{f:02d}.grib2')
        for v,l in want:
            q=next(x for x in I if x[0]==v and x[1]==l)
            for g in c.messages(c.raw(f'{u}{kind}{f:02d}.grib2',q[3:5])):read[v,l]=near(g);break
    a=lambda v:np.stack([read[v,f'{l} mb'] for l in LV]);T=a('TMP')-273.15
    return growth(T,a('RH')*water(T)/ice(T),np.stack([smooth(x) for x in a('VVEL')]),read['TMP','2 m above ground']-273.15,read['TMP','925 mb']-273.15)
def ecmwf(i,f):
    from pack import bilinear
    u=f'{c.EC}/{i:%Y%m%d}/{i:%H}z/ifs/0p25/oper/{i:%Y%m%d%H}0000-{f}h-oper-fc';I=[json.loads(l) for l in c.raw(u+'.index').decode().splitlines() if l.strip()];r={}
    for v,l in [(v,l) for v in('t','r','w') for l in EL]+[('2t',None)]:
        x=next(x for x in I if x['param']==v and (x['levtype']=='sfc' if l is None else x['levtype']=='pl' and str(x['levelist'])==str(l)))
        for g in c.messages(c.raw(u+'.grib2',(x['_offset'],x['_offset']+x['_length']-1))):m,z=c.crop(g);r[v,l]=bilinear(z,m,G);break
    def a(v):                                                            # its levels, filled in to every 50 mb
        o=[]
        for p in LV:
            k=next(k for k in range(len(EL)-1) if EL[k]>=p>=EL[k+1]);s=np.log(EL[k]/p)/np.log(EL[k]/EL[k+1]);o.append(r[v,EL[k]]*(1-s)+r[v,EL[k+1]]*s)
        return np.stack(o)
    T=a('t')-273.15;q=np.clip((T+23)/23,0,1)**2                            # its humidity is over water when warm, over ice when very cold, and a mix between
    return growth(T,a('r')*(q*water(T)+(1-q)*ice(T))/ice(T),a('w'),r['2t',None]-273.15,r['t',925]-273.15)
_MEMO={}
def soundings(t0,used,n=N):
    """-> dendrite ratio and temperature ratio [step, point] on OUT, and the model used for each step. Not a number where there is no sounding"""
    key=(t0,n,used.get('HRRR'),used.get('EPS'))
    if key in _MEMO:return _MEMO[key]
    t=time.time();box=c.BOX
    def get(j):
        for name,k,f in(('HRRR','HRRR',hrrr),('ECMWF','EPS',ecmwf)):
            if k not in used:continue
            h=int((t0-used[k])/c.H)+3*j
            if name=='HRRR' and h>48:continue
            try:
                q=f(used[k],h)
                if not all(np.isfinite(x).all() for x in q) or not -70<q[2].min()<=q[2].max()<45:raise RuntimeError('sounding out of range')
                return name,q
            except Exception as x:print('  no soundings',name,h,repr(x)[:160],flush=True)
    try:
        c.BOX=(G['lon0']-.3,G['lon0']+G['nx']*G['d']+.3,G['lat0']-.3,G['lat0']+G['ny']*G['d']+.3);R=c.pool(get,range(2*n+1),6)
    finally:c.BOX=box
    A=np.zeros((n,2,G['nx']*G['ny']));K=np.full((n,A.shape[2]),np.nan);who=[]
    for s in range(n):
        q=[(w,R[2*s+j]) for j,w in((0,.5),(1,1),(2,.5)) if R[2*s+j]];who.append(q[0][1][0] if q else None)
        if q:A[s]=sum(w*np.stack(x[1][:2]) for w,x in q);K[s]=kuchera(sum(w*x[1][2] for w,x in q)/sum(w for w,_ in q))
    B=A.copy();B[1:]+=A[:-1]/2;B[:-1]+=A[1:]/2                             # the steps on either side count too, so the ratio does not jump
    D=np.interp((B[:,0]+USUAL*3)/(B[:,1]+3),*CURVE);D[[w is None for w in who]]=np.nan
    cut=lambda a:a.reshape(n,G['ny'],G['nx'])[:,:OUT['ny']*2:2,:OUT['nx']*2:2].reshape(n,-1)
    print('snow ratio:',' '.join(w or 'none' for w in who),f'dendrite ratio {np.nanmin(D):.0f} to {np.nanmax(D):.0f}' if any(who) else '',round(time.time()-t),'s',flush=True)
    _MEMO.clear();_MEMO[key]=(cut(D),cut(K),who);return _MEMO[key]
def main(t0,now,used):
    import zlib,base64
    D,K,who=soundings(t0,used)
    if not any(who):raise RuntimeError('no soundings')
    v=(np.nan_to_num(np.stack([D,K]))*100).round().astype('<u2')
    (HERE/'ratio.json').write_text(json.dumps(dict(t0=t0.strftime('%Y-%m-%dT%H:%M:%SZ'),grid=OUT,steps=N,from_=who,deflate=base64.b64encode(zlib.compress(v.ravel().view('u1').reshape(-1,2).T.tobytes(),9)).decode()),separators=(',',':')))
    return D
