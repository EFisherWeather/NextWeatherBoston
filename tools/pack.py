"""data.json writer shared by the live job and the sample maker."""
import numpy as np,json,zlib,base64,datetime as dt
def slots(t0,steps):
    """Daytime highs (7 AM to 7 PM EST) and overnight lows (7 PM to 7 AM EST, dated by the morning), from the 6-hour readings inside each.
    s is the last step used, r the readings (step numbers). One needs both later readings, so a day already half over is left out."""
    o=[]
    for s in range(1,steps):
        t=t0+dt.timedelta(hours=6*(s+1))
        if t.hour in(0,12):o.append(dict(k='lo' if t.hour else 'hi',date=str((t-dt.timedelta(hours=6)).date()),s=s,r=[x for x in(s-2,s-1,s) if x>=0]))
    return o
def bilinear(f,g,h):
    """a field on grid g, read at every point of grid h"""
    f=f.reshape(g['ny'],g['nx']);x=np.clip((h['lon0']+np.arange(h['nx'])*h['d']-g['lon0'])/g['d'],0,g['nx']-1.001);y=np.clip((h['lat0']+np.arange(h['ny'])*h['d']-g['lat0'])/g['d'],0,g['ny']-1.001);i=x.astype(int);j=y.astype(int);u=x-i;w=(y-j)[:,None]
    r=lambda a:f[a][:,i]*(1-u)+f[a][:,i+1]*u
    return (r(j)*(1-w)+r(j+1)*w).ravel()
def extremes(t,S):
    """[member, reading, point] -> [member, slot, point]"""
    return np.stack([getattr(t[:,q['r']],'max' if q['k']=='hi' else 'min')(1) for q in S],1)
def missed(peak,S):
    """how far 6-hourly readings fall short of the true high and low, averaged over the GFS run at each point"""
    if not peak:return None
    o={}
    for k,j,how in(('hi',0,'max'),('lo',1,'min')):
        d=[getattr(peak['x'][j][q['r'][-2:]],how)(0)-getattr(peak['t'][q['r']],how)(0) for q in S if q['k']==k and q['s']<len(peak['t'])];o[k]=np.clip(np.mean(d,0),*((0,6) if k=='hi' else (-6,0)))
    return o
def write(path,t0,updated,models,missing,sample=False,temps=(),peak=None):
    """models: [(name, run label, grid, inches[snow|precip, member, 6-hour step, point])]
    temps: [(name, run label, grid, degrees F[member, 6-hour reading, point])]"""
    squeeze=lambda b:base64.b64encode(zlib.compress(np.concatenate(b).view('u1').reshape(-1,2).T.tobytes(),9)).decode()
    buf=[];at=0;out=[]
    for name,run,grid,a in models:
        v=np.where(np.isnan(a),65535,np.clip(np.nan_to_num(a)*100,0,65000).round()).astype('<u2')
        out.append(dict(name=name,run=run,n=a.shape[1],steps=a.shape[2],grid=grid,at=at));buf.append(v.ravel());at+=v.size
    d=dict(t0=t0.strftime('%Y-%m-%dT%H:%M:%SZ'),updated=updated.strftime('%Y-%m-%dT%H:%M:%SZ'),lag=round((updated-t0).total_seconds()/3600,2),models=out,missing=missing,deflate=squeeze(buf))
    try:
        S=slots(t0,max((t[3].shape[1] for t in temps),default=0));buf=[];at=0;out=[];add=missed(peak,S)
        for name,run,grid,t in temps:
            q=[x for x in S if x['s']<t.shape[1]];v=extremes(t,q)
            if add:v=v+np.stack([bilinear(add[x['k']],peak['grid'],grid) for x in q])[None]
            v=((v+100)*2).round().clip(0,1000).astype('<u2');out.append(dict(name=name,run=run,n=v.shape[0],steps=t.shape[1],slots=len(q),grid=grid,at=at));buf.append(v.ravel());at+=v.size
        if out:d['temps']=dict(slots=[{k:x[k] for k in('k','date','s')} for x in S],models=out,peaks=bool(add),deflate=squeeze(buf))
    except Exception as x:print('temperatures left out',repr(x)[:300],flush=True)
    if sample:d['sample']=True
    open(path,'w').write(json.dumps(d,separators=(',',':')))
