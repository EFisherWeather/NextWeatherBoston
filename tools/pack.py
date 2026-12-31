"""data.json writer shared by the live job and the sample maker."""
import numpy as np,json,zlib,base64
def write(path,t0,updated,models,missing,sample=False):
    """models: [(name, run label, grid, inches[snow|precip, member, 6-hour step, point])]"""
    buf=[];at=0;out=[]
    for name,run,grid,a in models:
        v=np.where(np.isnan(a),65535,np.clip(np.nan_to_num(a)*100,0,65000).round()).astype('<u2')
        out.append(dict(name=name,run=run,n=a.shape[1],steps=a.shape[2],grid=grid,at=at));buf.append(v.ravel());at+=v.size
    b=np.concatenate(buf).view('u1').reshape(-1,2).T.tobytes()
    d=dict(t0=t0.strftime('%Y-%m-%dT%H:%M:%SZ'),updated=updated.strftime('%Y-%m-%dT%H:%M:%SZ'),lag=round((updated-t0).total_seconds()/3600,2),models=out,missing=missing,deflate=base64.b64encode(zlib.compress(b,9)).decode())
    if sample:d['sample']=True
    open(path,'w').write(json.dumps(d,separators=(',',':')))
