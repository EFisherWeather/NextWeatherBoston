"""Checks the statistics against slow, plain counting on made-up daily data. No connection needed."""
import datetime as dt,json,pathlib,sys,tempfile
import numpy as np
sys.path.insert(0,str(pathlib.Path(__file__).parent));import stats as S
ref=S.reference();r=np.random.default_rng(4);D=[dt.date(1930,1,1)+dt.timedelta(i) for i in range((dt.date(2026,12,29)-dt.date(1930,1,1)).days+1)]
rows=[];noise=0
for d in D:
    noise=.7*noise+r.normal(0,5);h=round(55-24*np.cos((d.timetuple().tm_yday-20)/365.25*2*np.pi)+noise);l=h-round(abs(r.normal(15,4)))-1
    rows.append([str(d),'M' if r.random()<.002 else str(h),'M' if r.random()<.002 else str(l)])
rows[5000][1]='71A';assert max(int(x[1]) for x in rows if x[1].lstrip('-').isdigit())<=115
a=S.build(rows,ref['boston'],ref['boston']);V={'high':{d:int(x[1]) for d,x in zip(D,rows) if x[1].lstrip('-').isdigit()},'low':{d:int(x[2]) for d,x in zip(D,rows) if x[2].lstrip('-').isdigit()}}
for k in V:
    for m in range(1,13):
        v=[t for d,t in V[k].items() if d.month==m];g=a[k][str(m)];assert g['n']==len(v) and g['min']==min(v) and g['max']==max(v) and abs(g['mean']-sum(v)/len(v))<.051
        for t,p in zip(S.ABOVE[k],g['above']):assert abs(p-100*sum(x>=t for x in v)/len(v))<.051
        for t,p in zip(S.BELOW,g['below']):assert abs(p-100*sum(x<t for x in v)/len(v))<.051
        assert abs(sum(g['hv'])-100)<1 and abs(sum(g['pv'])-100)<1 and len(g['hv'])==len(g['hl'])
    n=a[k+'_normals'];assert list(n)==['1931–1960','1961–1990','1991–2020'];v=[t for d,t in V[k].items() if d.month==7 and 1991<=d.year<=2020];assert abs(n['1991–2020']['7']-sum(v)/len(v))<.051
    y=a[k+'_annual'];assert '2026' not in y and '2025' in y
    best={}
    for side,t in (('above',50),('above',70),('below',32),('below',20)):  # walk the days one at a time
        run=0
        for i,d in enumerate(D+[D[-1]+S.ONE]):
            x=V[k].get(d);hit=x is not None and (x>=t if side=='above' else x<t)
            if hit:run+=1
            elif run:e=D[i-1];best[side,t,e.month]=max(best.get((side,t,e.month),0),run);run=0
    for (side,t,m),n in best.items():
        q=a[k+'_streaks'][str(m)][side].get(str(t))
        if q is not None:assert q['days']==n,(k,side,t,m,q,n)
first=lambda y,t:min((d for d,x in V['high'].items() if d.year==y and x>=t),default=None);F=sorted((d for d in (first(y,80) for y in range(1930,2027)) if d),key=lambda d:(d.month,d.day))
g=a['milestones_high']['first80'];assert g['earliest']==f'{F[0]:%b %d}' and g['latest']==f'{F[-1]:%b %d}'
W=[]
for y in range(1930,2026):
    e=[d for d,x in V['low'].items() if dt.date(y,8,1)<=d<=dt.date(y+1,7,31) and x<32]
    if e:W.append(max(e))
g=a['milestones_low']['last_freeze'];late=max(W,key=lambda d:((d.month-8)%12,d.day));assert g['latest']==f'{late:%b %d}'
# mid-summer data must not count this year's "last 70" or last freeze early
b=S.build(rows,ref['boston'],ref['boston'],dt.date(2026,7,15));c=S.build(rows,ref['boston'],ref['boston'],dt.date(2025,12,31));assert b['milestones_high']['last70']==c['milestones_high']['last70']
# a new record appears by itself
x=[q[:] for q in rows];x[-1][1]='99';n=S.build(x,ref['boston'],ref['boston']);assert n['high']['12']['max']==99 and n['through']=='2026-12-29'
with tempfile.TemporaryDirectory() as t:
    p=pathlib.Path(t)/'s.json';assert S.main(lambda s,y:rows,p)==1;j=json.loads(p.read_text());assert j['cities']['boston']==json.loads(json.dumps({**ref['boston'],'through':'2026-04-07'})) and 'manchester' in j['cities'] and len(j['cities'])==11
    q=p.read_text()
    def down(s,y):raise OSError('down')
    assert S.main(down,p)==0 and p.read_text()==q
g,note=S.compare(ref['boston'],ref['boston']);assert not any(g.values()) and not note
print('stats ok')
