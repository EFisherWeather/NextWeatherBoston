"""Offline test: serves made-up GRIB files under the agencies' real file names and checks the numbers that come out."""
import json,re,sys,os,datetime as dt,tempfile
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np,eccodes as ec,collect as c
NOTEMP=[];NODWD=[]                                                     # filled in later, to test a model that has no temperatures
NOW=dt.datetime(2026,12,30,22,40,tzinfo=dt.timezone.utc)      # first step 18Z; newest finished runs 12Z
def grib(val,d=None,flat=0):
    g=ec.codes_grib_new_from_samples('regular_ll_sfc_grib2')
    if d:
        ni,nj=round(360/d),round(180/d)+1
        for k,v in dict(Ni=ni,Nj=nj,latitudeOfFirstGridPointInDegrees=90,latitudeOfLastGridPointInDegrees=-90,longitudeOfFirstGridPointInDegrees=180 if d==.25 else 0,longitudeOfLastGridPointInDegrees=180-d if d==.25 else 360-d,iDirectionIncrementInDegrees=d,jDirectionIncrementInDegrees=d).items():ec.codes_set(g,k,v)
        lo=(180 if d==.25 else 0)+np.arange(ni)*d;f=1+((lo+180)%360-180+71)*.1*(not flat);v=np.tile(f*val,(nj,1)).ravel()   # rises 10% a degree going east
    else:
        g=ec.codes_grib_new_from_samples('regular_ll_sfc_grib2')
        for k,v in dict(gridType='lambert',Nx=400,Ny=300,LaDInDegrees=38.5,LoVInDegrees=262.5,Latin1InDegrees=38.5,Latin2InDegrees=38.5,DxInMetres=3000,DyInMetres=3000,latitudeOfFirstGridPointInDegrees=38.,longitudeOfFirstGridPointInDegrees=282.,jScansPositively=1).items():ec.codes_set(g,k,v)
        v=np.full(120000,float(val))
    ec.codes_set(g,'bitsPerValue',24)
   
    ec.codes_set_values(g,np.maximum(v,0));m=ec.codes_get_message(g);ec.codes_release(g);return m
from functools import lru_cache
G=lru_cache(None)(grib)
KT={0:274.,6:271.,12:270.,18:275.}                            # kelvin at each hour of the day (UTC), every model
def tk(s):return KT[(12+s)%24//6*6]
def spd(s):h=(12+s)%24;return 12. if h==6 else 15. if h==3 else 10.             # sustained m/s by hour of the day; 15 falls between the 6-hourly readings
def cumul(s):return s*.5                                       # every model: 0.5 mm of water an hour
@lru_cache(400)
def file(u):
    """whole file bytes and its index"""
    if 'ecmwf-open' in u:
        if '/12z/' not in u:raise OSError('404')
        s=int(re.search(r'-(\d+)h-',u)[1]);n=[0] if u.endswith(('fc','cf')) else range(1,4);b=b'';L=[]
        for m in n:
            for p,k in(('tp',1),('sf',.5)):q=G(cumul(s)*k,.25);L.append(json.dumps(dict(param=p,levtype='sfc',number=str(m) if m else None,_offset=len(b),_length=len(q))));b+=q
            for p,v in(('10u',.6*spd(s)),('10v',.8*spd(s)))+((('10fg',2*max(spd(s-j) for j in range(3 if s<=144 else 6))),) if '/ifs/' in u else ()):q=G(v,.25,flat=1);L.append(json.dumps(dict(param=p,levtype='sfc',number=str(m) if m else None,_offset=len(b),_length=len(q))));b+=q
            q=G(tk(s),.25,flat=1);L.append(json.dumps(dict(param='2t',levtype='sfc',number=str(m) if m else None,_offset=len(b),_length=len(q))));b+=q
        return b,'\n'.join(L)
    if '/12/' not in u and '/conus/' not in u or '.t18z' in u:raise OSError('404')
    s=int(re.search(r'f(\d{2,3})(\.|$)',u.rsplit('/',1)[1].replace('wrfsfcf','.f').replace('0p25.','').split('t12z')[1])[1])
    now=f'{s} hour fcst' if s else 'anl'
    def blow(d,g='surface',k=1.5):return ((G(.6*spd(s),d,flat=1),f'UGRD:10 m above ground:{now}:'),(G(.8*spd(s),d,flat=1),f'VGRD:10 m above ground:{now}:'))+(((G(k*spd(s),d,flat=1),f'GUST:{g}:{now}:'),) if g else ())
    def pack(*R):
        b=b'';L=[]
        for n,(x,l) in enumerate(R):L.append(f'{n+1}:{len(b)}:d=x:{l}');b+=x
        return b,'\n'.join(L)
    if 'aig' in u:
        if 'nomads' in u:raise OSError('blocked')
        if 'pres' in u:return pack((G(260.,.25,flat=1),'TMP:925 mb:x fcst:'),(G(262.,.25,flat=1),'TMP:850 mb:x fcst:'))
        return pack((G(270.,.25,flat=1),'TMP:2 m above ground:x fcst:'),(G(3.,.25),f'APCP:surface:{s-6}-{s} hour acc fcst:'),*blow(.25,None))
    if '/gfs.' in u or 'gefs-pds' in u:return pack((G(9.,.25),f'CSNOW:surface:{s} hour fcst:'),(G(3.,.25),f'APCP:surface:{s-6}-{s} hour acc fcst:'),(G(.5,.25),f'CSNOW:surface:{s-6}-{s} hour ave fcst:'),(G(tk(s),.25,flat=1),f'TMP:2 m above ground:{s} hour fcst:'),
        (G(max(tk(s),tk(s-6))+1,.25,flat=1),f'TMAX:2 m above ground:{s-6}-{s} hour max fcst:'),(G(min(tk(s),tk(s-6))-.5,.25,flat=1),f'TMIN:2 m above ground:{s-6}-{s} hour min fcst:'),*blow(.25))
    if 'nbm' in u:return pack((G(9.),f'APCP:surface:{s-6}-{s} hour acc fcst:prob >1.27:'),(G(3.),f'APCP:surface:{s-6}-{s} hour acc fcst:'),(G(9.),f'ASNOW:surface:{s-6}-{s} hour acc fcst:10% level'),(G(18.),f'ASNOW:surface:{s-6}-{s} hour acc fcst:'),(G(2.),f'TMP:2 m above ground:{s} hour fcst:ens std dev'),(G(tk(s)),f'TMP:2 m above ground:{s} hour fcst:'),(G(99.),f'WIND:10 m above ground:{now}:ens std dev'),(G(spd(s)),f'WIND:10 m above ground:{now}:'),(G(1.5*spd(s)),f'GUST:10 m above ground:{now}:'))
    w=f'0-{s//24} day' if s%24==0 else f'0-{s} hour';return pack((G(9.),f'APCP:surface:{s-1}-{s} hour acc fcst:'),(G(cumul(s)),f'APCP:surface:{w} acc fcst:'),(G(s*3.),f'ASNOW:surface:{w} acc fcst:'),*(() if 'rrfs' in u and '.m003' in u and NOTEMP else ((G(tk(s)),f'TMP:2 m above ground:{s} hour fcst:'),)),*blow(None))
# ICON: triangles in no order, over a wide area, each with its own latitude and longitude. The ensemble has fewer
_r=np.random.default_rng(3);CELL={'icon':(_r.uniform(35,50,30000),_r.uniform(-80,-60,30000)),'icon-eps':(_r.uniform(35,50,9000),_r.uniform(280,300,9000))}
def tri(v):
    g=ec.codes_grib_new_from_samples('GRIB2')
    for k,x in(('gridDefinitionTemplateNumber',101),('numberOfDataPoints',len(v)),('bitsPerValue',24)):ec.codes_set(g,k,x)
    ec.codes_set_values(g,v);m=ec.codes_get_message(g);ec.codes_release(g);return m
@lru_cache(None)
def dwd(u):
    m=re.fullmatch(r'https://opendata\.dwd\.de/weather/nwp/v1/m/(icon|icon-eps)/p/(CLAT|CLON|T_2M)/r/2026-12-30T12%3A00/(e/(\d\d)/)?s/PT(\d{3})H00M\.grib2',u)
    if not m or NODWD or (m[1]=='icon-eps')!=bool(m[3]) or m[3] and not 1<=int(m[4])<=40:raise OSError('404')
    s=int(m[5]);la,lo=CELL[m[1]]
    if s>180 or s>78 and s%3 or m[2]!='T_2M' and s:raise OSError('404')
    return tri(la if m[2]=='CLAT' else lo if m[2]=='CLON' else tk(s)+2*(la-42)+(int(m[4])-10)*.1 if m[3] else tk(s)+2*(la-42))      # 2 degrees warmer per degree north, so a mixed-up map shows
def raw(u,rng=None,tries=0):
    if 'dwd.de' in u:b=dwd(u);return b[rng[0]:rng[1]+1] if rng else b
    idx=u.endswith(('.idx','.index'));f,i=file(re.sub(r'\.(idx|index|grib2)$','',u) if 'ecmwf' in u else re.sub(r'\.idx$','',u));b=i.encode() if idx else f
    return b[rng[0]:rng[1]+1] if rng else b
c.raw=raw;out=os.path.join(tempfile.mkdtemp(),'data.json');got=c.main(NOW,out)
import zlib,base64
d=json.load(open(out));u=np.frombuffer(zlib.decompress(base64.b64decode(d['deflate'])),'u1');V=u[:len(u)//2].astype(int)|u[len(u)//2:].astype(int)<<8
assert d['t0']=='2026-12-30T18:00:00Z' and d['missing']==[] and [m['name'] for m in d['models']]==['EPS','AIFS','AIFSENS','GFS','GEFS','AIGFS','AIGEFS','REFS','RRFS','HRRR','NBM']
want=3/25.4                                                    # inches of water per 6 hours at 71 W
for m in d['models']:
    assert m['steps']==(56 if m['name'] in('AIFSENS','AIGEFS') else m['steps'])
    g=m['grid'];np_=g['nx']*g['ny'];a=V[m['at']:m['at']+2*m['n']*m['steps']*np_].reshape(2,m['n'],m['steps'],g['ny'],g['nx'])/100;i=round((-71-g['lon0'])/g['d']);e=round((-70-g['lon0'])/g['d'])
    fi=m['name'] in('REFS','RRFS','HRRR','NBM');sn=18/25.4 if fi else want*10 if m['name'].startswith('AIG') else want*5
    assert abs(a[1,:,:,2,i]-want).max()<.011,(m['name'],a[1,0,:3,2,i]);assert abs(a[0,:,:,2,i]-sn).max()<.011,(m['name'],a[0,0,:3,2,i],sn)
    if not fi:assert a[0,0,0,2,e]>a[0,0,0,2,i]      # east is east
    
assert c.snowshare(np.array(275.),np.array(277.),np.array(272.))<.01 and c.snowshare(np.array(273.),np.array(270.),np.array(269.))>.95
for m in d['models']:print('ok',m['name'],m['run'],m['n'],'members',m['steps'],'steps')
# temperatures: 270 K at 12Z, 275 at 18Z, 274 at 00Z, 271 at 06Z; the GFS's true highs are 1 K above its readings and its lows .5 K below
def temps(d):
    t=d['temps'];u=np.frombuffer(zlib.decompress(base64.b64decode(t['deflate'])),'u1');return t,(u[:len(u)//2].astype(int)|u[len(u)//2:].astype(int)<<8)/2-100
t,W=temps(d);F=lambda k:(k-273.15)*1.8+32
assert len(t['models'])==13 and t['peaks'] and [(m['name'],m['n'],m['steps']) for m in t['models'][-2:]]==[('ICON',1,28),('ICONEPS',20,28)],[m['name'] for m in t['models']]
assert t['slots'][0]==dict(k='lo',date='2026-12-31',s=2) and t['slots'][1]==dict(k='hi',date='2026-12-31',s=4),t['slots'][:2]
for m in t['models']:
    g=m['grid'];a=W[m['at']:m['at']+m['n']*m['slots']*g['nx']*g['ny']].reshape(m['n'],m['slots'],-1)
    for i in range(m['slots']):
        want=F(276.) if t['slots'][i]['k']=='hi' else F(269.5)
        if m['name'].startswith('ICON'):
            y=np.repeat(g['lat0']+np.arange(g['ny'])*g['d'],g['nx']);w=want+1.8*(2*(y-42))+(np.arange(1,21)[:,None]-10)*.18*(m['n']>1);assert abs(a[:,i]-w).max()<1.6 and abs(a[:,i]-w).mean()<.35,(m['name'],abs(a[:,i]-w).max(),abs(a[:,i]-w).mean());continue
        if m['name'].startswith('AIG'):want=F(271.) if t['slots'][i]['k']=='hi' else F(269.5)     # these files are a flat 270 K
        assert abs(a[:,i]-want).max()<=.3,(m['name'],i,a[0,i,0],want)
    print('ok temperatures',m['name'],m['n'],'members',m['slots'],'highs and lows')
NOTEMP.append(1);file.cache_clear();c.main(NOW,out);e=json.load(open(out));assert len(e['models'])==11 and 'REFS' not in [m['name'] for m in e['temps']['models']] and len(e['temps']['models'])==12;print('ok a model without temperatures keeps its snow and rain')
NODWD.append(1);dwd.cache_clear();c.main(NOW,out);e=json.load(open(out));assert e['missing']==['ICON','ICONEPS'] and len(e['temps']['models'])==10;print('ok without the ICON the page still goes out');NODWD.clear()
_t=CELL['icon'];CELL['icon']=(np.radians(_t[0]),np.radians(_t[1]));dwd.cache_clear();z=c.triangles(*CELL['icon'],c.icon.__globals__['FINE']);assert abs(_t[0][z[0]]-np.repeat(40.8+np.arange(59)*.05,131)[:,None]).max()<1;CELL['icon']=_t;print('ok positions in radians')
_i=c.icon;c.icon=lambda i,o:(lambda q:(q[0],None if q[1] is None else q[1]+30))(_i(i,o));c.main(NOW,out);e=json.load(open(out));assert e['missing']==['ICON'] and [m['name'] for m in e['temps']['models']][-1]=='ICONEPS';c.icon=_i;print('ok an ICON that is far off is left out')
c.LATE.clear();c.LATE['icon']=0
try:c.dwd('icon',dt.datetime(2026,12,30,12),6,[''],dict(lon0=-75.,lat0=40.5,d=.125,nx=61,ny=29));raise SystemExit('no time limit')
except RuntimeError as x:print('ok time limit:',x)
assert 'ICON' not in got[2] and 'ICONEPS' not in got[2]
# ---------- wind ----------
import wind as w;sys.modules['collect']=c;w.c=c;NOTEMP.clear();file.cache_clear();wo=os.path.join(os.path.dirname(out),'wind.json');w.main(*got,wo)
d=json.load(open(wo));u=np.frombuffer(zlib.decompress(base64.b64decode(d['deflate'])),'u1');V=u[:len(u)//2].astype(int)|u[len(u)//2:].astype(int)<<8
assert d['skipped']=={} and len(d['models'])==11,d['skipped'];K=w.MPH;U=dt.timedelta(hours=1);T0=dt.datetime(2026,12,30,18)
def truth(k):return [spd(6+6*k+j) for j in range(7)]                               # run hours 6 on: the first step starts at 18Z
full=[max(truth(k)) for k in range(28)];six=[max(truth(k)[0],truth(k)[6]) for k in range(28)];n=19;bump=min(1.3,sum(full[:n])/sum(six[:n]));assert abs(d['bump'][1]-bump)<.01,(d['bump'],bump)
for m in d['models']:
    g=m['grid'];a=V[m['at']:m['at']+2*m['n']*m['steps']*g['nx']*g['ny']].reshape(2,m['n'],m['steps'],-1);nm=m['name'];assert m['steps']==(56 if nm in('AIFSENS','AIGEFS') else m['steps']) and bool(m.get('est'))==nm.startswith('AI')
    for k in range(min(m['steps'],28)):
        base=full[k] if nm=='GFS' else six[k]*bump;assert abs(a[1,:,k]-base*K).max()<1.2,(nm,k,a[1,0,k,:3],base*K)
        if nm in('GFS','GEFS','REFS','RRFS','HRRR','NBM'):assert abs(a[0,:,k]-1.5*base*K).max()<1.6,(nm,k,a[0,0,k,:3],1.5*base*K)
        if nm=='EPS':assert abs(a[0,:,k]-2*max(truth(k)[1:])*K).max()<1.2,(nm,k,a[0,0,k,:3],2*full[k]*K)
    if nm.startswith('AIGE'):assert abs(a[0]/a[1]-1.5).max()<.06
    if nm.startswith('AIFS'):assert (a[0]/a[1]).min()>1.4 and (a[0]/a[1]).max()<2.3
    print('ok wind',nm,m['n'],'members',m['steps'],'steps, gust',a[0].max(),'sustained',a[1].max())
# a model whose gusts are missing is left out, and the rest still go through
old=w.READ['HRRR'];w.READ['HRRR']=lambda i,off:(_ for _ in ()).throw(RuntimeError('no gust'));w.main(*got,wo);w.READ['HRRR']=old;e=json.load(open(wo));assert len(e['models'])==10 and 'HRRR' in e['skipped'];print('ok a model without wind is skipped')
