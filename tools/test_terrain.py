"""Offline test of the terrain snow: the physics on its own, then the whole job on the made-up model files from test_collect.py."""
import re,json,base64,zlib,datetime as dt,pathlib,sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np,terrain as t,collect as c,ratio as fl
Z=[0,150,300,450,600,800,1000];one=np.ones(1)
dT=lambda h,rate=6.5:np.array([[-(z-h)*rate/1000] for z in Z])
def climb(P,S,T,h,rate=6.5,beta=0.):return t.ladder(P*one,S*one,T*one,h*one,Z,dT(h,rate),beta*one)[0][:,0]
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
# 8. the snow ratio: lift in the dendrite layer makes cold snow fluffier, wet snow keeps its own ratio, and no lift or no sounding changes nothing much
L=fl.LV;T0=np.linspace(-4,-34,11)[:,None]*np.ones((1,3));up=np.zeros((11,3));up[(T0[:,0]>-18)&(T0[:,0]<-12),0]=-1;up[T0[:,0]>-10,1]=-1;dg,al,tm=fl.growth(T0,np.full((11,3),100.),up,np.full(3,-3.),np.full(3,-5.))
assert dg[0]==al[0]>5 and dg[1]==0<al[1] and al[2]==0 and np.allclose(tm,-3);assert fl.growth(T0,np.full((11,3),60.),up,np.zeros(3),np.zeros(3))[1].max()==0   # dry air does not count
assert np.allclose(fl.mix(np.array([3.,5,10,20,0,12]),np.array([18.,18,18,11,18,np.nan])),[3,5,18,11,0,12]);assert 9<fl.mix(np.array([8.]),np.array([11.]))[0]<11
assert np.allclose(fl.kuchera(np.array([-10.,-2,1,5])),[20,12,6,3])
# 9. the whole job
import test_collect as T
H={1000:120,925:770,850:1470,700:3000,600:4200,500:5600,400:7200};flat=lambda v,d=None:T.G(float(v),d,flat=1);warm=lambda s,z:T.tk(s)-.0065*(z-250)
def extra(u):
    """ground height, and heights and temperatures aloft"""
    o=[(T.G(300.),'HGT:surface:x:')]
    if 'wrfsfcf' in u:s=int(u.rsplit('wrfsfcf',1)[1][:2]);o+=[(flat(H[l]),f'HGT:{l} mb:x:') for l in(1000,850,700)]+[(flat(warm(s,z)),f'TMP:{l} mb:x:') for l,z in H.items() if l>=700]
    return o
def pressure(u):
    """the HRRR's pressure-level file: all the lift is in the dendrite layer"""
    f=b'';L=[]
    for l in fl.LV:
        tc=-4-3*(900-l)/50
        for v,x in(('TMP',tc+273.15),('RH',100.),('VVEL',-1. if -18<=tc<=-12 else 0.)):
            q=T.G(x+5,None,flat=1) if v=='VVEL' else T.G(x);L.append(f'{len(L)+1}:{len(f)}:d=x:{v}:{l} mb:x:');f+=q
    return f,'\n'.join(L)
_near=fl.near
def near(g):
    v=_near(g);return v-5 if 3<v.mean()<6 else v                        # the made-up files cannot hold negative numbers
fl.near=near
def raw(u,rng=None,tries=0):
    assert '/gfs.' not in u,'the GFS is not used here'
    if 'github.io' in u:raise OSError('404')
    if 'ecmwf' in u:
        b=re.sub(r'\.(index|grib2)$','',u);f,i=T.file(b);s=int(re.search(r'-(\d+)h-',u)[1]);L=i.splitlines()
        for l,z in H.items():
            for p,v in(('gh',z),('t',warm(s,z)),('r',100.),('w',0.)):q=flat(v,.25);L.append(json.dumps(dict(param=p,levtype='pl',levelist=str(l),_offset=len(f),_length=len(q))));f+=q
        i='\n'.join(L)
    else:
        b=u.removesuffix('.idx')
        if not('wrf' in u or 'rrfs' in u):return T.raw(u,rng)
        f,i=pressure(b) if 'wrfprsf' in u else T.file(b);L=i.splitlines()
        for x,l in extra(b) if 'wrfprsf' not in u else ():L.append(f'{len(L)+1}:{len(f)}:d=x:{l}');f+=x
        i='\n'.join(L)
    d=i.encode() if u.endswith(('.idx','.index')) else f;return d[rng[0]:rng[1]+1] if rng else d
c.raw=raw;t.HERE=pathlib.Path(T.tempfile.mkdtemp());src=pathlib.Path(__file__).resolve().parent.parent;(t.HERE/'terrain-settings.json').write_text((src/'terrain-settings.json').read_text());t.reports=lambda *a:t.totals(R)
S=json.loads((src/'terrain-settings.json').read_text());fl.HERE=t.HERE;fl.main(*T.got);q=json.loads((t.HERE/'ratio.json').read_text());u=np.frombuffer(zlib.decompress(base64.b64decode(q['deflate'])),'u1');v=((u[:len(u)//2].astype(int)|u[len(u)//2:].astype(int)<<8)/100).reshape(2,q['steps'],-1)
print('ratio.json',q['from_'],'dendrite',v[0].min(1),'temperature',v[1].min(1));assert q['from_'][0]=='HRRR' and q['from_'][-1]=='ECMWF' and v[0,0].min()>18 and v[0,-1].max()<12 and v.shape[2]==q['grid']['nx']*q['grid']['ny']
before=(c.BOX,dict(c.FINE),c.STEPS);done=t.main(*T.got);assert sorted(done)==sorted(S['regions']),done;assert before==(c.BOX,dict(c.FINE),c.STEPS)
def read(k):
    d=json.loads((t.HERE/f'terrain-{k}.json').read_text());u=np.frombuffer(zlib.decompress(base64.b64decode(d['deflate'])),'u1');return d,(u[:len(u)//2].astype(int)|u[len(u)//2:].astype(int)<<8)/100
for k in done:
    (d,V),(e,W)=read(k),read(k+'-more');g=d['grid'];n=g['nx']*g['ny'];z=len(d['levels']);print(k,d['t0'],[(m['name'],m['run'],m['steps']) for m in d['models']],'uplift',d['uplift'],d['ratio'] and d['ratio'][0],os.path.getsize(t.HERE/f'terrain-{k}.json')//1024,'KB');assert d['levels']==e['levels'] and d['t0']==e['t0']
    b=S['regions'][k];b={**S['regions'].get(b.get('like'),{}),**b}['box'];assert abs(g['lon0']+(g['nx']-1)*g['d']-b[1])<.02 and t.FINE['lon0']<=b[0]+.0 or k=='nepa' or b[0]>=-77.75;assert t.FINE['lon0']+(t.FINE['nx']-1)*t.FINE['d']>=b[1]-.15 and t.FINE['lat0']+(t.FINE['ny']-1)*t.FINE['d']>=b[3]-.01,k
    for m,x in zip(d['models'],e['models']):
        assert m['name']!='GFS' and m['name']==x['name'];a=V[m['at']:m['at']+m['steps']*(z+1)*n].reshape(m['steps'],z+1,n);r=W[x['at']:x['at']+m['steps']*2*z*n].reshape(m['steps'],2,z,n);own=300
        back=np.array([[np.interp(own,d['levels'],r[s,0,:,p]) for p in range(0,n,97)] for s in range(m['steps'])]);assert abs(back-a[:,0,::97]).max()<.35,(m['name'],abs(back-a[:,0,::97]).max())   # without the ratio step, the model's own snow at its own height
        q=(a[:,1:]/np.maximum(r[:,1],.01))[r[:,1]>.05];assert q.max()<24,(k,m['name'],q.max())
# 10. without soundings everything still goes out, with the models' own ratios
fl._MEMO.clear();fl.soundings=lambda *a:1/0;done=t.main(*T.got);assert sorted(done)==sorted(S['regions']);d,V=read('cma');e,W=read('cma-more');g=d['grid'];n=g['nx']*g['ny'];assert d['ratio'] is None
for m,x in zip(d['models'],e['models']):assert abs(V[m['at']+n:m['at']+2*n]-W[x['at']:x['at']+n]).max()<.011
assert json.loads((t.HERE/'terrain-mar2023.json').read_text())['reports'][0][0]=='Ashburnham'
print('terrain ok')
