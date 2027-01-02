/* Checks the CoCoRaHS math on made-up observers. Run: node tools/test_cocorahs.mjs */
import fs from 'fs';import assert from 'assert';import vm from 'vm';
globalThis.window=globalThis;vm.runInThisContext(fs.readFileSync(new URL('../cocorahs.js',import.meta.url),'utf8'));const K=globalThis.Coco;
const H='ObservationDate,ObservationTime,EntryDateTime,StationNumber,StationName,Latitude,Longitude,TotalPrecipAmt,NewSnowDepth,NewSnowSWE,TotalSnowDepth,TotalSnowSWE,DateTimeStamp',HM='StartDate,EndDateTime,EntryDateTime,StationNumber,StationName,Latitude,Longitude,TotalPrecipAmt,TotalSnowDepth,TotalSnowSWE,DateTimeStamp';
const make=()=>({st:new Map,day:new Map,multi:new Map}),near=(a,b,e=.011)=>assert(Math.abs(a-b)<=e,`${a} is not ${b}`);
let s=5;const rnd=()=>(s=(s*16807)%2147483647)/2147483647,N=120,P=Array.from({length:N},(_,i)=>({id:'MA-XX-'+i,n:`Town${i} ${(rnd()*4).toFixed(1)} NNE`,la:42+rnd()*.9,lo:-72.4+rnd()*1.3})),rain=(p,d)=>d%3?0:+(.6+.4*(p.lo+71.7)+.02*d).toFixed(2);
const D0=K.num('2026-12-01'),row=(p,d,o={})=>[K.day(d),o.t||'07:00 AM','x',p.id,p.n,p.la,p.lo,o.P??rain(p,d-D0).toFixed(2),o.S??'NA',o.W??'NA',o.D??'NA','NA','x'].join(', ');
assert.equal(K.day(D0),'2026-12-01');assert(K.morning('07:00 AM')&&!K.morning('05:00 PM')&&!K.morning('12:05 AM')&&K.morning('11:00 AM')&&!K.morning('11:59 PM'));
{const o=make(),L=[H];for(let d=D0;d<D0+30;d++)P.forEach((p,i)=>{const k=d-D0;
  if(i===0&&k>=20&&k<=24)return;                         /* away five days, one combined report */
  if(i===1&&k===12)return;                               /* one missed wet day */
  if(i===2&&k%2)return;                                  /* reports half the time */
  if(i===3&&k===21){L.push(row(p,d,{P:'0.00'}));return}  /* a zero on a wet day */
  if(i===4&&k===21){L.push(row(p,d,{P:(rain(p,k)*10).toFixed(2)}));return} /* slipped decimal */
  if(i===5&&k===1){L.push(row(p,d,{P:'T'}));return}
  if(i===6&&k===21){L.push(row(p,d,{t:'06:00 PM'}));return}
  L.push(row(p,d))});
 K.daily(L.join('\n'),o);const sum=p=>Array.from({length:30},(_,k)=>rain(p,k)).reduce((a,b)=>a+b,0),away=[20,21,22,23,24].reduce((a,k)=>a+rain(P[0],k),0);
 K.multi([HM,[K.day(D0+20),K.day(D0+24)+' 07:10 AM','x',P[0].id,P[0].n,P[0].la,P[0].lo,away.toFixed(2),'NA','NA','x'].join(', ')].join('\r\n'),o);
 const r=K.totals(o,'P',D0,D0+29),by=Object.fromEntries(r.list.map(p=>[p.id,p])),g=i=>by['MA-XX-'+i];assert.equal(r.len,30);
 for(let i=6;i<N;i++)near(g(i).v,sum(P[i]));near(g(0).v,sum(P[0]),.02);assert.equal(g(0).days,30);near(g(1).v,sum(P[1]),.12);assert.equal(g(1).days,29);assert(g(1).est>.3);assert(!g(2));near(g(3).v,sum(P[3]),.12);near(g(4).v,sum(P[4]),.15);near(g(5).v,sum(P[5]),.02);
 assert.deepEqual(r.odd.map(p=>p.id).sort(),['MA-XX-3','MA-XX-4']);const f=K.totals(o,'P',D0,D0+29,{force:new Set(['MA-XX-4|'+(D0+21)])});assert(f.list.find(p=>p.id==='MA-XX-4').v>g(4).v+3);
 /* the combined report lands on the one wet day, so a week that holds only part of it is still right */
 const w=K.totals(o,'P',D0+22,D0+28).list.find(p=>p.id===P[0].id);near(w.v,rain(P[0],24)+rain(P[0],27),.06);
 const one=K.totals(o,'P',D0+21,D0+21);assert(!one.list.some(p=>['MA-XX-3','MA-XX-4','MA-XX-6'].includes(p.id)));assert.equal(one.odd.length,2)}
/* snow ratio: the core wins, the gauge stands in, shallow snow is skipped */
{const o=make(),d=D0;K.daily([H,...P.map((p,i)=>row(p,d,i===0?{P:'0.40',S:'12.0',W:'1.00',D:'13'}:i===1?{P:'1.00',S:'10.0'}:i===2?{P:'0.05',S:'0.5'}:i===3?{P:'0.10',S:'12.0'}:{P:'1.00',S:'12.0',W:'1.00'}))].join('\n'),o);
 const r=K.totals(o,'R',d,d),g=i=>r.list.find(p=>p.id==='MA-XX-'+i);near(g(0).v,12);near(g(1).v,10);assert(!g(2)&&!g(3));assert(!K.totals(o,'R',d,d,{cores:true}).list.some(p=>p.id==='MA-XX-1'));assert.equal(K.totals(o,'D',d,d).list.length,1)}
/* shading: comes back to a smooth field between reports, never below zero, and remembers how far the nearest report is */
{const f=(la,lo)=>1+.8*Math.sin((lo+72)*2.2)+.5*(la-42.4),L=P.map(p=>({...p,v:f(p.la,p.lo)})),g={x0:-73.2,y0:41.6,dx:.035,dy:.026,nx:80,ny:68},q=K.surface(L,g);let e=0,n=0;for(let la=42.15;la<42.8;la+=.05)for(let lo=-72.25;lo<-71.25;lo+=.05){e+=Math.abs(q.at({la,lo})-f(la,lo));n++}console.log('average miss between reports',(e/n).toFixed(3));assert(e/n<.06);assert(Math.min(...q.f)>=0);assert(q.near[0]>60)}
console.log('cocorahs ok');
