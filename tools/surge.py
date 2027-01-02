"""Writes surge.json: NOAA's P-ETSS storm surge ensemble (US GEFS and Canadian GEPS runs) at New England tide gauges, for the water page.
Each station file is hourly water level in feet above MLLW. TWL is the ensemble mean. TWL90p is topped 90% of the time, so it is the LOW edge; TWL10p is the high edge."""
import io,csv,json,tarfile,time,datetime as dt
from collect import raw,UTC,H
BASE='https://nomads.ncep.noaa.gov/pub/data/nccf/com/petss/prod'
# NOAA station numbers, the same list as COAST in water.js
WANT='8410140 8411060 8413320 8416828 8417227 8418150 8419870 8423745 8429489 8441841 8443970 8445138 8446009 8446121 8447180 8447241 8447386 8447435 8447605 8447636 8447930 8448558 8449130 8452660 8452944 8454000 8458694 8461490 8465705 8467150 8469198'.split()
def num(r,k):
    try:v=float(r[k])
    except (KeyError,TypeError,ValueError):return None
    return v if -30<v<50 else None                                                 # 9999 means no number
def station(text,start):
    """one station's csv -> [[hours after start, mean, low edge, high edge]]"""
    o=[]
    for r in csv.DictReader(io.StringIO(text),skipinitialspace=True):
        r={(k or '').strip():v for k,v in r.items()}
        try:t=dt.datetime.strptime(r['TIME'].strip(),'%Y%m%d%H%M').replace(tzinfo=UTC)
        except (KeyError,ValueError):continue
        m,lo,hi=num(r,'TWL'),num(r,'TWL90p'),num(r,'TWL10p')
        if t<start or None in(m,lo,hi):continue
        if lo>hi+.01:raise RuntimeError('high and low edges are swapped')
        o.append([round((t-start)/H,2),round(m,2),round(lo,2),round(hi,2)])
    return o
def main(now=None,out='surge.json'):
    now=now or dt.datetime.now(UTC);c=now.replace(hour=now.hour//6*6,minute=0,second=0,microsecond=0)
    for k in range(6):
        i=c-6*k*H
        try:b=raw(f'{BASE}/petss.{i:%Y%m%d}/petss.t{i:%H}z.csv.tar.gz',None,2)
        except Exception as x:print('  no surge run',f'{i:%HZ %b %d}',repr(x)[:120],flush=True);time.sleep(1);continue
        S={}
        with tarfile.open(fileobj=io.BytesIO(b)) as z:
            for f in z.getmembers():
                n=f.name.rsplit('/',1)[-1].split('.')[0]
                if f.isfile() and n in WANT:
                    r=station(z.extractfile(f).read().decode('utf8','replace'),i)
                    if len(r)>=24:S[n]=r
        if not S:raise RuntimeError('no New England stations in the surge file')
        json.dump(dict(run=i.strftime('%Y-%m-%dT%H:%M:%SZ'),stations=S),open(out,'w'),separators=(',',':'));print('surge',f'{i:%HZ %b %d}',len(S),'stations',max(len(r) for r in S.values()),'hours',flush=True);return S
    raise RuntimeError('no surge run found')
if __name__=='__main__':main()
