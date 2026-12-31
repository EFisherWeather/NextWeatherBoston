"""Offline test: serves made-up GRIB files under the agencies' real file names and checks the numbers that come out."""
import json,re,sys,os,datetime as dt,tempfile
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np,eccodes as ec,collect as c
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
def cumul(s):return s*.5                                       # every model: 0.5 mm of water an hour
@lru_cache(400)
def file(u):
    """whole file bytes and its index"""
    if 'ecmwf-open' in u:
        if '/12z/' not in u:raise OSError('404')
        s=int(re.search(r'-(\d+)h-',u)[1]);n=[0] if u.endswith(('fc','cf')) else range(1,4);b=b'';L=[]
        for m in n:
            for p,k in(('tp',1),('sf',.5)):q=G(cumul(s)*k,.25);L.append(json.dumps(dict(param=p,levtype='sfc',number=str(m) if m else None,_offset=len(b),_length=len(q))));b+=q
        return b,'\n'.join(L)
    if '/12/' not in u and '/conus/' not in u or '.t18z' in u:raise OSError('404')
    s=int(re.search(r'f(\d{2,3})(\.|$)',u.rsplit('/',1)[1].replace('wrfsfcf','.f').replace('0p25.','').split('t12z')[1])[1])
    def pack(*R):
        b=b'';L=[]
        for n,(x,l) in enumerate(R):L.append(f'{n+1}:{len(b)}:d=x:{l}');b+=x
        return b,'\n'.join(L)
    if 'aig' in u:
        if 'nomads' in u:raise OSError('blocked')
        if 'pres' in u:return pack((G(260.,.25,flat=1),'TMP:925 mb:x fcst:'),(G(262.,.25,flat=1),'TMP:850 mb:x fcst:'))
        return pack((G(270.,.25,flat=1),'TMP:2 m above ground:x fcst:'),(G(3.,.25),f'APCP:surface:{s-6}-{s} hour acc fcst:'))
    if '/gfs.' in u or 'gefs-pds' in u:return pack((G(9.,.25),f'CSNOW:surface:{s} hour fcst:'),(G(3.,.25),f'APCP:surface:{s-6}-{s} hour acc fcst:'),(G(.5,.25),f'CSNOW:surface:{s-6}-{s} hour ave fcst:'))
    if 'nbm' in u:return pack((G(9.),f'APCP:surface:{s-6}-{s} hour acc fcst:prob >1.27:'),(G(3.),f'APCP:surface:{s-6}-{s} hour acc fcst:'),(G(9.),f'ASNOW:surface:{s-6}-{s} hour acc fcst:10% level'),(G(18.),f'ASNOW:surface:{s-6}-{s} hour acc fcst:'))
    w=f'0-{s//24} day' if s%24==0 else f'0-{s} hour';return pack((G(9.),f'APCP:surface:{s-1}-{s} hour acc fcst:'),(G(cumul(s)),f'APCP:surface:{w} acc fcst:'),(G(s*3.),f'ASNOW:surface:{w} acc fcst:'))
def raw(u,rng=None,tries=0):
    idx=u.endswith(('.idx','.index'));f,i=file(re.sub(r'\.(idx|index|grib2)$','',u) if 'ecmwf' in u else re.sub(r'\.idx$','',u));b=i.encode() if idx else f
    return b[rng[0]:rng[1]+1] if rng else b
c.raw=raw;out=os.path.join(tempfile.mkdtemp(),'data.json');c.main(NOW,out)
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
