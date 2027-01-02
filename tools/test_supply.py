"""Offline test of the water supply job: ranks on known numbers, then the whole job on made-up USGS, ACIS, NASA, state and Drought Monitor answers."""
import sys,os,json,io,re,datetime as dt,tempfile,pathlib,urllib.parse,urllib.error
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np,supply as s
D=dt.date;N=s.num
# 1. ranks: ties count half, the year itself is left out, and dates between month ends blend
assert s.share([1,2,3,4],2.5)==50 and s.share([1,2,2,3],2)==50
h={'12':{str(y):float(y-1999) for y in range(2000,2026)},'1':{str(y):100.+y for y in range(2000,2027)}}
t=N(D(2026,12,31));assert s.rank(h,t,13.5)==(50.,26);h['12']['2026']=999;assert s.rank(h,t,13.5)==(50.,26)
a=s.anchors(N(D(2027,1,10)));assert a[0][:2]==(2026,12) and abs(a[0][2]-21/31)<1e-9 and a[1][:2]==(2027,1);assert abs(s.rank(h,N(D(2027,1,10)),13.5)[0]-50*21/31)<1e-9
assert s.rank({'12':{'2001':1.}},t,1.) is None
m=[s.iso(x) for x in s.months(t)];assert m[0]=='2025-12-31' and m[-1]=='2026-11-30' and len(m)==12,m
m=[s.iso(x) for x in s.months(N(D(2027,1,20)))];assert m[0]=='2026-01-31' and m[-1]=='2026-12-31',m
m=[s.iso(x) for x in s.months(N(D(2027,1,5)))];assert m[0]=='2026-01-31' and m[-1]=='2026-11-30',m
# 2. rain: trace, missing and multi-day flags
f=s.sums([['2026-01-01','1.00'],['2026-01-02','T'],['2026-01-03','S'],['2026-01-04','2.00A'],['2026-01-05','M']]);assert f(N(D(2026,1,4)),4)==3 and f(N(D(2026,1,5)),5) is None and f.bad(N(D(2026,1,5)))
assert s.same(N(D(2024,2,29)),2023)==N(D(2023,2,28))
# 3. the state's page, as it read on December 8, 2026
PAGE='''<img src="x.png" alt="Drought Status Map December 8, 2026"><p>Current levels</p><ul><li>Level 2 – Significant Drought: Cape Cod Region and Nantucket County</li><li>Level 1 – Mild Drought: <b></b>Connecticut River Valley, Northeast, and Western Regions</li></ul>'''
d,L=s.state(PAGE);assert d=='2026-12-08' and L==dict(W=1,CT=1,C=0,NE=1,SE=0,CC=2,Dukes=0,Nantucket=2),(d,L)
d,L=s.state('alt="Drought Status Map January 8, 2027"<li>Level 3 - Critical Drought: Islands Region</li>');assert L['Dukes']==L['Nantucket']==3
try:s.state('<p>checking your browser</p>');assert 0
except RuntimeError:pass
assert s.town('MA-BMW    21R BREWSTER, MA','Barnstable')=='Brewster' and s.town('MA-WNW 17R WELLFLEET,MA','x')=='Wellfleet' and s.town('RI-EXW 238','Washington')=='Washington County',s.town('MA-WNW 17R WELLFLEET,MA','x')
# 4. the whole job
NOW=dt.datetime(2027,1,1,15,tzinfo=dt.timezone.utc);rg=np.random.default_rng(3);CO=list(s.COUNTY);SITES={f'USGS-{400000+i}':dict(c=CO[i%14],lo=-73+.05*i,la=41.5+.02*i,dly=i%2) for i in range(60)};SITES['USGS-NY']=dict(c='Rensselaer',lo=-73.5,la=42.7,dly=1)
CUT=set();ASK=[]
def well(k,t):
    """deeper in late summer, a different level every year, and very shallow (wet) in December 2026"""
    y=(s.E0+dt.timedelta(int(t))).year;return 10+2*np.sin(2*np.pi*((t%365.25)/365.25-.35))+((y*7)%11)/5-(6 if t>N(D(2026,12,20)) else 0)+.3*(hash(k)%3)
def tif(v,north=50.,west=-125.,d=.03):
    import tifffile;ny=int((north-24)/d);nx=int((-66-west)/d);a=np.full((ny,nx),-9999.,'f4');la=north-(np.arange(ny)+.5)*d;lo=west+(np.arange(nx)+.5)*d;a[:]=np.where(lo[None]>-69.9,-9999,np.clip(v+10*(la[:,None]-42),0,100));a[int((north-42.2)/d),int((-71.9-west)/d)]=0;a[int((north-42.5)/d)-1:int((north-42.5)/d)+1,int((-72.3-west)/d)]=7;b=io.BytesIO()
    tifffile.imwrite(b,a,compression='deflate',tile=(256,256),extratags=[(33550,'d',3,(d,d,0.),True),(33922,'d',6,(0.,0.,0.,west,north,0.),True),(42113,'s',0,'-9999',True)]);return b.getvalue()
TIF=tif(60)
def fake(u,tries=3,body=None,wait=0):
    ASK.append(u)
    if any(c in u for c in CUT):raise OSError('down')
    if u.startswith(s.SITE):
        if u.rsplit('/',1)[1] in LIVE:return LIVE[u.rsplit('/',1)[1]].encode()
        raise OSError('404')
    if 'waterservices' in u:raise AssertionError('old USGS service')
    if u.startswith(s.API):
        kind=u[len(s.API):].split('/')[0];q={k:v[0] for k,v in urllib.parse.parse_qs(u.split('?',1)[1]).items()};F=[]
        if kind=='monitoring-locations':return json.dumps(dict(features=[dict(properties=dict(id=k,monitoring_location_name='MA-ABW    1 '+SITES[k]['c'].upper()+', MA',county_name=SITES[k]['c']+' County',state_name='New York' if k=='USGS-NY' else 'Massachusetts',well_constructed_depth=30),geometry=dict(coordinates=[SITES[k]['lo'],SITES[k]['la']])) for k in q['id'].split(',')])).encode()
        a,b=(N(D.fromisoformat(x)) for x in q['time'].split('/')) if 'time' in q else (N(D(1990,1,1)),N(D(2026,12,31)));b=min(b,N(D(2026,12,31)))
        ids=q['monitoring_location_id'].split(',') if 'monitoring_location_id' in q else list(SITES)
        for k in ids:
            if q['parameter_code']=='00060':days=range(max(a,N(D(1985,1,1))),b+1,1);val=lambda t:100+50*((s.E0+dt.timedelta(t)).year*3%13)+(900 if t>N(D(2026,12,1)) else 0)
            elif kind=='daily':
                if not SITES[k]['dly']:continue
                days=range(max(a,N(D(2015,1,1))),b+1);val=lambda t:round(well(k,t),2)
            else:days=[s.month_end(y,m)-4 for y in range(1990,2027) for m in range(1,13) if a<=s.month_end(y,m)-4<=b and (SITES[k]['dly'] or (y,m)!=(2026,12))];val=lambda t:round(well(k,t),2)
            F+=[dict(properties=dict(monitoring_location_id=k,time=s.iso(t),value=str(val(t)))) for t in days]
        F.append(dict(properties=dict(monitoring_location_id=ids[0],time='2026-06-01',value=None)));o=int(q.get('offset',0));n=40000;j=dict(features=F[o:o+n],links=[])
        if o+n<len(F):j['links']=[dict(rel='next',href=re.sub(r'&offset=\d+','',u)+f'&offset={o+n}')]
        return json.dumps(j).encode()
    if 'rcc-acis' in u:
        q=json.loads(body);a=N(D(1948,1,1));b=N(D.fromisoformat(q['edate']));r=np.random.default_rng(len(q['sid']));return json.dumps(dict(data=[[s.iso(t),'M' if q['sid']=='190120 2' and t>b-200 else 'T' if t%5 else f'{.6+.4*r.random():.2f}'] for t in range(a,b+1)])).encode()
    if 'SPoRT' in u:return b'["20261230_0000_sport_lis_vsm0-100cm_percentile_conus3km_float_wgs84.tif","20261231_0000_sport_lis_vsm0-100cm_percentile_conus3km_float_wgs84.tif"]' if 'format=json' in u else TIF
    if 'mass.gov' in u:return PAGE.encode()
    if 'droughtmonitor' in u:
        if '20261229' not in u:raise urllib.error.HTTPError(u,404,'',{},None)
        sq=lambda x0,x1,y0,y1:[[x0,y0],[x1,y0],[x1,y1],[x0,y1],[x0,y0]]
        return json.dumps(dict(features=[dict(properties=dict(DM=0),geometry=dict(type='MultiPolygon',coordinates=[[sq(-74,-69,41,44),sq(-72,-71.7,42.2,42.4)]])),dict(properties=dict(DM=1),geometry=dict(type='Polygon',coordinates=[sq(-70.5,-69.8,41.5,42)]))])).encode()
    raise AssertionError(u)
s.get=fake;LIVE={};o=pathlib.Path(tempfile.mkdtemp());A=s.main(NOW,o)
w=A['wells'];assert w['date']=='2026-12-31' and len(w['at'])==13 and len(w['list'])==60 and not any(x['co']=='Rensselaer' for x in w['list'])
assert w['by']['all']['tr'][-1]>95 and w['by']['all']['tr'][-2]<80 and 25<=w['by']['all']['n']<=35,(w['by']['all']);assert all(x['ch']>3 for x in w['list'] if x['d']>'2026-12-20')
assert len(A['rivers']['list'])==12 and A['rivers']['by']['all']['tr'][-1]>95 and 'CC' not in A['rivers']['by']
R={x['n']:x for x in A['rain']['list']};assert 'Amherst' not in R and R['Boston']['w'][365]['yrs']>=70 and R['Boston']['w'][30]['dep'] is not None
q=A['soil'];g=np.frombuffer(__import__('base64').b64decode(q['grid']),'u1').reshape(q['ny'],q['nx']);la=q['y0']+q['dy']*40;assert abs(int(g[40,30])-(60+10*(la-42)))<=1 and g[40,-1]==255,(g[40,30],la);land=g[g<255];assert land.min()>40,land.min();assert q['by']['CC']['v']<q['by']['NH']['v']
assert A['official']['read'] and A['official']['levels']['CC']==2 and A['monitor']['date']=='2026-12-29' and A['monitor']['levels']=={**{p:0 for p in s.POINTS},'C':-1,'CC':1},A['monitor']
# 5. the second run reuses the history, and a source that is down keeps its last numbers
LIVE={n:(o/n).read_text() for n in('supply.json','supply-history.json')};n1=sum(s.API in u for u in ASK);ASK.clear();CUT={'SPoRT','mass.gov','rcc-acis','droughtmonitor'};B=s.main(NOW+dt.timedelta(hours=6),o)
n2=sum(s.API in u for u in ASK);assert n2<n1/2,(n1,n2);assert B['soil']['date']=='2026-12-30' and B['rain']==json.loads(json.dumps(A['rain'])) and B['official']['date']=='2026-12-08' and B['monitor']==A['monitor'] and B['wells']['by']==json.loads(json.dumps(A['wells']['by']))
CUT={'api.waterdata'};C=s.main(NOW+dt.timedelta(days=40),o);assert C['wells']['date']=='2026-12-31' and json.loads((o/'supply-history.json').read_text())['wells'],'the old history stays when USGS is down'
CUT={'http'};LIVE={}
try:s.main(NOW,o);assert 0
except RuntimeError as x:assert 'nothing' in str(x)
print('USGS requests, first run and later runs:',n1,n2);print('file sizes KB',{f.name:f.stat().st_size//1024 for f in o.iterdir()});print('all water supply tests passed')
