"""Offline test of the hour by hour mountain snow: the physics on its own, then the whole job on made-up model files."""
import re,json,base64,zlib,pathlib,sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np,terrain as t,collect as c,ratio as fl,mountains as m
from functools import lru_cache
Z=np.linspace(300,1200,7);dT=-(Z[:,None]-300)*.0065*np.ones((1,12));o=np.ones(12)
def one(P,S,T,h=300.,dt=dT,fine=True,kr=None,dr=np.nan,beta=0.):return m.climb(P*o,S*o,T*o,h,Z,dt,beta*o,fine,kr,dr*o)
# 1. at the model's own ground the snow is the model's own, and water does not change without extra lift
for P,S,T in((.05,.5,-6),(.05,.12,1.3),(.05,0,3.5),(.08,.24,-2)):
    L,W,q,T1=one(P,S,T);assert np.allclose(L[:,0],S,atol=1e-3),(L[0,0],S);assert np.allclose(W,P);assert np.allclose(T1[:,0],T)
# 2. marginal: rain at the base, snow at the top, and the line between them drops when a front comes through
temp=np.array([4,4,4,4,4,4,0,0,-4,-4,-4,-4.]);snow=.05*t.ratio(temp);L,W,q,_=m.climb(.05*o,snow,temp,300.,Z,dT,0*o,True,None,np.nan*o)
line=[float(np.interp(.5,x,Z)) if x[0]<.5<x[-1] else (300 if x[0]>=.5 else 1200) for x in q];print('rain/snow line, m:',np.round(line));assert line[0]>600 and line[-1]==300 and (np.diff(line)<=1).all() and L[0,-1]>.2>L[0,0]
# 3. spreading: totals hold, and the timing follows the hourly models
B=np.array([[.6],[.3]]);s=np.array([0,1,2,0,0,0.])[:,None];x=m.spread(B,3,s);assert np.allclose(x.reshape(2,3).sum(1),[.6,.3],atol=1e-6) and np.allclose(x[:,0],[0,.2,.4,.1,.1,.1],atol=1e-4)
# 4. the dendrite ratio makes cold snow fluffier and leaves wet snow alone
assert one(.05,.55,-8,dr=18)[0][5,0]>.85 and abs(one(.05,.1,1.5,dr=18)[0][5,0]-.1)<1e-3
# 5. the whole job
import test_collect as T
H={1000:120,925:770,850:1470,700:3000,600:4200,500:5600,400:7200};flat=lambda v,d=None:T.G(float(v),d,flat=1);warm=lambda s,z:T.tk(s)-.0065*(z-250)
def pack(R):
    b=b'';L=[]
    for n,(x,l) in enumerate(R):L.append(f'{n+1}:{len(b)}:d=x:{l}');b+=x
    return b,'\n'.join(L)
@lru_cache(300)
def files(u):
    if 'nbm' in u:
        s=int(u[-10:-7] if u.endswith('.grib2') and not u.endswith('.co.grib2') else re.search(r'\.f(\d{3})\.co',u)[1]);R=[(T.G(3.*w/6),f'APCP:surface:{s-w}-{s} hour acc fcst:') for w in(1,6) if (w==1 and s<=48) or s%6==0]+[(T.G(18.*w/6),f'ASNOW:surface:{s-w}-{s} hour acc fcst:') for w in(1,6) if (w==1 and s<=48) or s%6==0]
        if s%6==0 or s<=48:R.append((T.G(T.tk(s)),f'TMP:2 m above ground:{s} hour fcst:'))
        return pack(R)
    b,i=T.file(u);R=[(T.G(300.),'HGT:surface:x:')]
    if 'wrfsfcf' in u:s=int(u.rsplit('wrfsfcf',1)[1][:2]);R+=[(flat(H[l]),f'HGT:{l} mb:x:') for l in(1000,850,700)]+[(flat(warm(s,z)),f'TMP:{l} mb:x:') for l,z in H.items() if l>=700]+[(flat(1. if 20<=s<=22 else 0.),'CFRZR:surface:x:'),(flat(0.),'CICEP:surface:x:')]
    L=i.splitlines()
    for x,l in R:L.append(f'{len(L)+1}:{len(b)}:d=x:{l}');b+=x
    return b,'\n'.join(L)
OUT=set()
def raw(u,rng=None,tries=0):
    assert '/gfs.' not in u,'the GFS is not used here'
    if any(k in u for k in OUT):raise OSError('404')
    if 'ecmwf' in u:
        b=re.sub(r'\.(index|grib2)$','',u);f,i=T.file(b);s=int(re.search(r'-(\d+)h-',u)[1]);L=i.splitlines()
        for l,z in H.items():
            for p,v in(('gh',z),('t',warm(s,z)),('r',100.),('w',0.)):q=flat(v,.25);L.append(json.dumps(dict(param=p,levtype='pl',levelist=str(l),_offset=len(f),_length=len(q))));f+=q
        i='\n'.join(L)
    else:f,i=files(u.removesuffix('.idx'))
    d=i.encode() if u.endswith(('.idx','.index')) else f;return d[rng[0]:rng[1]+1] if rng else d
c.raw=raw;fl.soundings=lambda t0,used,n:(np.full((n,fl.OUT['nx']*fl.OUT['ny']),15.),np.full((n,fl.OUT['nx']*fl.OUT['ny']),12.),['HRRR']*n)
m.HERE=pathlib.Path(T.tempfile.mkdtemp());src=pathlib.Path(__file__).resolve().parent.parent;(m.HERE/'mountains-settings.json').write_text(json.dumps({**json.loads((src/'mountains-settings.json').read_text()),'replays':[dict(id='past',storm='2026-12-30T12:00')]}))
def read():
    d=json.loads((m.HERE/'mountains.json').read_text());u=np.frombuffer(zlib.decompress(base64.b64decode(d['deflate'])),'u1');v=u[:len(u)//2].astype(int)|u[len(u)//2:].astype(int)<<8;n=len(d['ids']);return d,{x['name']:v[x['at']:x['at']+4*x['hours']*n*d['levels']].reshape(4,x['hours'],n,d['levels']) for x in d['models']}
fl.soundings=lambda t0,used,n:(np.full((n,fl.OUT['nx']*fl.OUT['ny']),15.),np.full((n,fl.OUT['nx']*fl.OUT['ny']),12.),['HRRR']*n)
before=(c.BOX,dict(c.FINE));m.main(*T.got);assert before==(c.BOX,dict(c.FINE));d,V=read()
print(d['t0'],d['fine'],[(x['name'],x['run'],x['hours']) for x in d['models']],'ice',d['ice'][0],os.path.getsize(m.HERE/'mountains.json')//1024,'KB')
assert [x['name'] for x in d['models']]==['HRRR','REFS','NBM','ECMWF'] and d['fine']==48 and {x['name']:x['hours'] for x in d['models']}=={'HRRR':42,'REFS':72,'NBM':72,'ECMWF':72}
for k,v in V.items():
    h=300*m.FT;w=v[1]/1000;b=np.array(d['feet']);own=np.array([np.interp(h,np.linspace(*b[p],7),w[:,p].sum(0)) for p in range(14)]);hrs=v.shape[1]
    print(k,'water in the model at its own ground, first mountains',own.round(2)[:3],'expected',round(hrs*.5/25.4,2),'top snow',(v[0]/1000).sum(0)[:3,-1].round(1))
    assert (w>0).all() and (v[0]/1000).max()<3 and v[3].min()>3000
    if k!='ECMWF':assert abs(own[7]-hrs*.5/25.4)<.05*hrs*.5/25.4+.02
assert d['ice'][0]==[13,14,15,16]                               # run hours 20 to 22 of the 12Z run, for the hours that touch them
p=json.loads((m.HERE/'mountains-past.json').read_text());assert [x['name'] for x in p['models']]==['HRRR','NBM','ECMWF'] and p['t0']=='2026-12-30T12:00:00Z'
# 6. any one source can be missing
for gone,left in(({'hrrr'},['REFS','NBM','ECMWF']),({'rrfs'},['HRRR','NBM','ECMWF']),({'nbm'},['HRRR','REFS','ECMWF']),({'ecmwf'},['HRRR','REFS','NBM'])):
    OUT.clear();OUT.update(gone);(m.HERE/'mountains.json').unlink()
    try:m.main(*T.got);d,V=read();print('without',gone,[x['name'] for x in d['models']],d['fine']);assert [x['name'] for x in d['models']]==left
    except RuntimeError as x:print('without',gone,'nothing made:',x);raise
# 7. older National Blend runs skip some hours after 36, so they are read 6 hours at a time from there
OUT.clear();OUT.update(f'core.f{h:03d}' for h in range(37,48) if h%3);(m.HERE/'mountains.json').unlink();m.main(*T.got);d,V=read();x={x['name']:x['hours'] for x in d['models']};print('older National Blend',x,d['fine']);assert x['NBM']==72 and d['fine']==48-6*(x['HRRR']==42)*(d['fine']==42)
w=V['NBM'][1].sum(0)/1000;assert abs(np.interp(300*m.FT,np.linspace(*d['feet'][7],7),w[7])-72*.5/25.4)<.1,w[7]
print('mountains ok')
