"""Writes a made-up nor'easter to data.json in the real file format, for testing the page without live data."""
import numpy as np,json,sys,datetime as dt
sys.path.insert(0,__file__.rsplit('/',1)[0])
from pack import write
rng=np.random.default_rng(7);t0=dt.datetime(2026,12,31,0,tzinfo=dt.timezone.utc);M=[]
def run(n,g,steps,bias,sd):
    lo=g['lon0']+np.arange(g['nx'])*g['d'];la=g['lat0']+np.arange(g['ny'])*g['d'];X,Y=np.meshgrid(lo,la);O=np.zeros((2,n,steps,g['ny'],g['nx']))
    for e in range(n):
        amp=max(.2,1.25*bias+rng.normal(0,sd));dx=rng.normal(0,.35);rs=rng.normal(0,.25)
        for s in range(steps):
            q=amp*np.exp(-((s-3.2-rng.normal(0,.15))/1.5)**2)*.62*np.exp(-((X*.74-Y*.35+67.75+dx)/1.5)**2)
            q=q*(1+.12*np.sin(3*X+e)*np.cos(4*Y))+(.18*np.exp(-((s-17)/1.6)**2)*max(0,rng.normal(1,.6)))+(.17*np.exp(-((s-41-rng.normal(0,3))/2.)**2)*max(0,rng.normal(.8,.9)))
            line=(X+71.1)*.8-(Y-42.1)*.75+rs-.12*min(s-3,5)   # rain-snow line near the coast
            hill=.18*np.exp(-((X+71.95)/.3)**2);sf=1/(1+np.exp(line*4.5))
            O[1,e,s]=q;O[0,e,s]=q*sf*(10+8*hill)
    return O.reshape(2,n,steps,-1)
C=dict(lon0=-75.0,lat0=40.5,d=.25,nx=30,ny=15);F=dict(lon0=-74.6,lat0=40.8,d=.05,nx=131,ny=59)
for nm,n,g,st,b,sd in(('EPS',51,C,28,1.05,.3),('AIFS',1,C,28,.98,.01),('AIFSENS',51,C,56,.95,.22),('GFS',1,C,28,.9,.01),('GEFS',31,C,28,.85,.35),('AIGFS',1,C,28,.9,.01),('AIGEFS',31,C,56,.92,.25),
  ('REFS',6,F,9,1.15,.2),('RRFS',1,F,13,1.15,.01),('HRRR',1,F,7,1.2,.01),('NBM',1,F,28,1.,.01)):
    M.append((nm,'sample run',g,run(n,g,st,b,sd)))
def warm(n,g,steps,seed):
    lo=g['lon0']+np.arange(g['nx'])*g['d'];la=g['lat0']+np.arange(g['ny'])*g['d'];X,Y=np.meshgrid(lo,la);O=np.zeros((n,steps,g['ny'],g['nx']));r=np.random.default_rng(seed)
    base=34-3.4*(Y-42.1)+3*(X+71.6)-5*np.exp(-((X+71.95)/.3)**2-((Y-42.4)/.6)**2)
    for e in range(n):
        ph=r.normal(0,.5) if n>1 else 0;w=0
        for s in range(steps):
            w+=r.normal(0,.55) if n>1 else 0;h=(6*(s+1)-5)%24;O[e,s]=base+6*np.cos((h-14.5)/24*2*np.pi)+8*np.sin((s-6+ph)/6.5)+w
    return O.reshape(n,steps,-1)
T=[(nm,run_,g,warm(a.shape[1],g,a.shape[2],k)) for k,(nm,run_,g,a) in enumerate(M)]
T+=[('ICON','sample run',dict(lon0=-75.,lat0=40.5,d=.125,nx=61,ny=29)),('ICONEPS','sample run',C)];T[-2]+=(warm(1,T[-2][2],28,40)+1,);T[-1]+=(warm(20,C,28,41)+1,)
write('data.json',t0,t0+dt.timedelta(minutes=30),M,[],sample=True,temps=T)
# wind for the same made-up storm. wind.json is for testing only: do not upload it
def blow(n,g,steps,seed):
    lo=g['lon0']+np.arange(g['nx'])*g['d'];la=g['lat0']+np.arange(g['ny'])*g['d'];X,Y=np.meshgrid(lo,la);r=np.random.default_rng(seed+50);W=np.zeros((n,steps,g['ny'],g['nx']))
    for e in range(n):
        q=r.normal(1,.16) if n>1 else 1;p=r.normal(0,.5) if n>1 else 0;late=max(0,r.normal(.5,.5))
        for s in range(steps):W[e,s]=8+(15*np.exp(-((s-3.4-p)/1.7)**2)*q+7*np.exp(-((s-17-p)/2)**2)*q+12*np.exp(-((s-40-4*p)/2.5)**2)*late)*(1+.42*(X+71.6)-.10*(Y-42))+r.normal(0,.8)
    W=W.reshape(n,steps,-1).clip(1);return np.stack([W*(1.62+.1*np.sin(np.arange(W.shape[2]))),W])
import wind
wind.save('wind.json',t0,t0+dt.timedelta(minutes=30),[(nm,run_,g,blow(a.shape[1],g,a.shape[2],k),nm.startswith('AI')) for k,(nm,run_,g,a) in enumerate(M)],sample=True)
