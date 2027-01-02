"""Offline test of the surge reader, with a made-up file in NOAA's layout."""
import sys,os,io,tarfile,json,tempfile,datetime as dt
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import surge as s
def text(t0,bad=False):
    L=['        TIME,    TIDE,      OB,   SURGE,    BIAS,     TWL,SURGE90p,  TWL90p,SURGE10p,   TWL10p']
    for k in range(-240,1030):                                   # every 6 minutes from a day before the run; ensemble numbers on the hour only
        t=t0+dt.timedelta(minutes=6*k);h=k%10==0
        L.append(f'{t:%Y%m%d%H%M},   5.000,9999.000,'+('   0.500,  -0.100,   5.400,   0.200,   5.100,   1.100,   6.000' if h and not bad else '   0.5,-0.1,5.4,0.2,6.0,1.1,5.1' if h else ','.join(['9999.000']*7)))
    return '\n'.join(L).encode()
def tar(t0,bad=False):
    b=io.BytesIO()
    with tarfile.open(fileobj=b,mode='w:gz') as z:
        for n in('8443970','8454000','9414290'):
            d=text(t0,bad);i=tarfile.TarInfo(f't12z_csv/{n}.csv');i.size=len(d);z.addfile(i,io.BytesIO(d))
    return b.getvalue()
T=dt.datetime(2027,1,1,12,tzinfo=dt.timezone.utc);asked=[]
def raw(u,rng=None,tries=4):
    asked.append(u)
    if 't18z' in u:raise OSError('404')
    return tar(T)
s.raw=raw;s.time.sleep=lambda x:0;out=os.path.join(tempfile.mkdtemp(),'surge.json');s.main(dt.datetime(2027,1,1,20,30,tzinfo=dt.timezone.utc),out);d=json.load(open(out))
assert asked==['https://nomads.ncep.noaa.gov/pub/data/nccf/com/petss/prod/petss.20270101/petss.t18z.csv.tar.gz','https://nomads.ncep.noaa.gov/pub/data/nccf/com/petss/prod/petss.20270101/petss.t12z.csv.tar.gz'],asked
assert d['run']=='2027-01-01T12:00:00Z' and sorted(d['stations'])==['8443970','8454000'];r=d['stations']['8443970'];assert r[0]==[0,5.4,5.1,6.0] and r[1][0]==1 and len(r)==103,(r[0],len(r))
s.raw=lambda *a:tar(T,True)
try:s.main(T,out);raise SystemExit('swapped edges got through')
except RuntimeError as x:assert 'swapped' in str(x)
print('surge ok')
