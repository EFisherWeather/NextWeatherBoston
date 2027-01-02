"""Offline test of the terrain snow: the physics on its own, then the whole job on the made-up model files from test_collect.py."""
import re,json,base64,zlib,datetime as dt,pathlib,sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np,terrain as t,collect as c
Z=[0,150,300,450,600,800,1000];one=np.ones(1)
dT=lambda h,rate=6.5:np.array([[-(z-h)*rate/1000] for z in Z])
def climb(P,S,T,h,rate=6.5,beta=0.):return t.ladder(P*one,S*one,T*one,h*one,Z,dT(h,rate),beta*one)[:,0]
# 1. at the model's own ground height the answer is the model's own snow, whatever the weather
for P,S,T in((.5,5,-6),(.5,1.2,1.3),(.5,0,3.5),(1,3,-2),(.3,.9,2.5),(0,0,-3),(.5,7.5,-10)):
    for h in(150,600):assert abs(np.interp(h,Z,climb(P,S,T,h))-S)<1e-6,(P,S,T)
# 2. marginal: rain in the valley, a lot of snow on the hill
a=climb(1,1.1,1.6,0);print('marginal storm, inches at',Z,'m:',a.round(1));assert a[2]>5 and a[4]>8 and (np.diff(a)>0).all()
# 3. cold: only a little more with height from fluffier snow. Warm: rain everywhere
a=climb(1,13,-5,0);print('cold storm:',a.round(1));assert 13<a[4]<20
assert climb(1,0,9,0).max()<.3
# 4. a warm layer aloft (temperature rising with height) gives less snow up high, never below zero
a=climb(1,5,.5,0,-6);assert a[3]<a[0] and a.min()>=0
# 5. extra water on hills: recovered when it is there, not confused by a coast-to-interior change, near the usual where there are no hills
g=dict(lon0=-73.7,lat0=41.8,d=.05,nx=71,ny=34);X,Y=np.meshgrid(np.arange(71),np.arange(34));h=300+200*np.sin(X/2.1)*np.cos(Y/1.9);h1=h.ravel();P=1+.0008*(h-300);b=t.uplift(P.ravel(),h1,g).reshape(34,71)[8:-8,8:-8]
print('uplift, true .0008, found',b.mean().round(5));assert .0006<b.mean()<.0008
b=t.uplift((1+.02*X).ravel(),h1,g).reshape(34,71)[8:-8,8:-8];assert abs(b.mean()-t.USUAL*3600/(3600+1e4))<.0002
b=t.uplift((1+.001*X).ravel(),(100+2*X).ravel()*1.,g).reshape(34,71)[8:-8,8:-8];assert abs(b.mean()-t.USUAL)<.0001
# 6. temperatures between levels, and beyond them
q=t.aloft(np.array([[150.],[500.],[800.]]),np.array([[1.],[-2.],[-3.]]),np.array([[0.],[150.],[325.],[650.],[1000.]]));assert np.allclose(q[:,0],[1.975,1,-.5,-2.5,-4.3])
# 7. snow reports
R=[dict(meta=dict(name='ASHBURNHAM',ll=[-71.9159,42.6178]),data=[['T'],['12.7'],['16.2'],['0.0']]),dict(meta=dict(name='GAP',ll=[0,0]),data=[['0.0'],['M'],['6.5'],['0.0']]),dict(meta=dict(name='LATE',ll=[0,0]),data=[['M'],['2.0'],['4.5A'],['M']])]
assert t.totals(R)==[['Ashburnham',42.6178,-71.9159,28.9],['Late',0,0,6.5]]
# 8. the whole job
import test_collect as T
H={1000:120,925:770,850:1470};flat=lambda v,d=None:T.G(float(v),d,flat=1);warm=lambda s,z:T.tk(s)-.0065*(z-250)
def extra(u):
    """ground height, and heights and temperatures aloft"""
    o=[(T.G(300.),'HGT:surface:x:')]
    if 'wrfsfcf' in u:s=int(u.rsplit('wrfsfcf',1)[1][:2]);o+=[(flat(H[l]),f'HGT:{l} mb:x:') for l in(1000,850)]+[(flat(warm(s,z)),f'TMP:{l} mb:x:') for l,z in H.items()]
    return o
def raw(u,rng=None,tries=0):
    assert '/gfs.' not in u,'the GFS is not used here'
    if 'github.io' in u:raise OSError('404')
    if 'ecmwf' in u:
        b=re.sub(r'\.(index|grib2)$','',u);f,i=T.file(b);s=int(re.search(r'-(\d+)h-',u)[1]);L=i.splitlines()
        for l,z in H.items():
            for p,v in(('gh',z),('t',warm(s,z))):q=flat(v,.25);L.append(json.dumps(dict(param=p,levtype='pl',levelist=str(l),_offset=len(f),_length=len(q))));f+=q
        i='\n'.join(L)
    else:
        b=u.removesuffix('.idx')
        if not('wrfsfcf' in u or 'rrfs' in u):return T.raw(u,rng)
        f,i=T.file(b);L=i.splitlines()
        for x,l in extra(b):L.append(f'{len(L)+1}:{len(f)}:d=x:{l}');f+=x
        i='\n'.join(L)
    d=i.encode() if u.endswith(('.idx','.index')) else f;return d[rng[0]:rng[1]+1] if rng else d
c.raw=raw;t.HERE=pathlib.Path(T.tempfile.mkdtemp());src=pathlib.Path(__file__).resolve().parent.parent;(t.HERE/'terrain-settings.json').write_text((src/'terrain-settings.json').read_text());t.reports=lambda *a:t.totals(R)
before=(c.BOX,dict(c.FINE),c.STEPS);done=t.main(*T.got);assert sorted(done)==['cma','mar2023','nepa'],done;assert before==(c.BOX,dict(c.FINE),c.STEPS)
for k in done:
    d=json.loads((t.HERE/f'terrain-{k}.json').read_text());u=np.frombuffer(zlib.decompress(base64.b64decode(d['deflate'])),'u1');V=(u[:len(u)//2].astype(int)|u[len(u)//2:].astype(int)<<8)/100;g=d['grid'];n=g['nx']*g['ny'];print(k,d['t0'],[(m['name'],m['run'],m['steps']) for m in d['models']],'uplift',d['uplift'],os.path.getsize(t.HERE/f'terrain-{k}.json')//1024,'KB')
    for m in d['models']:
        a=V[m['at']:m['at']+m['steps']*8*n].reshape(m['steps'],8,n);own=300;assert m['name']!='GFS'
        back=np.array([[np.interp(own,d['levels'],a[s,1:,p]) for p in range(0,n,97)] for s in range(m['steps'])]);assert abs(back-a[:,0,::97]).max()<.35,(m['name'],abs(back-a[:,0,::97]).max())
assert json.loads((t.HERE/'terrain-mar2023.json').read_text())['reports'][0][0]=='Ashburnham'
print('terrain ok')
