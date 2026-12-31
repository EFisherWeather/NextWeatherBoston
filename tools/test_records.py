"""Checks the records reader without a connection."""
import json,pathlib,sys,tempfile
sys.path.insert(0,str(pathlib.Path(__file__).parent));import records as R
def answer(hi=70,lo=-5,drop=None,year=1950):
    row=lambda t,m,d:[str(t),f'{1952 if (m,d)==(2,29) else year}-{m:02}-{d:02}']
    return {'meta':{'name':'x','valid_daterange':[['1939-01-16','2026-12-29']]*2},'smry':[[row(hi,m,d) for m,d in R.DAYS if (m,d)!=drop],[row(lo,m,d) for m,d in R.DAYS]]}
a=R.read(answer());assert len(a['high'])==len(a['low'])==366 and a['high'][59]==[70,1952] and a['low'][0]==[-5,1950]
assert R.read(answer(lo='-0'))['low'][0][0]==0
for bad in (answer(hi=140),answer(drop=(7,4)),answer(year=1911),answer(hi=-9)):
    try:R.read(bad)
    except ValueError:continue
    raise AssertionError('a wrong answer was accepted')
with tempfile.TemporaryDirectory() as t:
    p=pathlib.Path(t)/'r.json';p.write_text(json.dumps({'cities':{'boston':'OLD'}}))
    def get(s):
        if s=='BOSthr':raise OSError('down')
        return answer()
    assert R.main(get,p)==10;j=json.loads(p.read_text());assert j['cities']['boston']=='OLD' and len(j['cities'])==11
    before=p.read_text()
    def down(s):raise OSError('down')
    assert R.main(down,p)==0 and p.read_text()==before
print('records ok')
