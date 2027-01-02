import fs from 'fs';import assert from 'assert';import vm from 'vm';
globalThis.window=globalThis;for(const f of['config.js','blend.js'])vm.runInThisContext(fs.readFileSync(new URL('../'+f,import.meta.url),'utf8'));
const B=globalThis.Blend,C=globalThis.CONFIG,g={lon0:-72,lat0:41,d:1,nx:2,ny:2},mk=(name,n,steps)=>({name,n,steps,grid:g,at:0});
const D={lag:2,models:[mk('EPS',51,28),mk('AIFS',1,28),mk('AIFSENS',51,56),mk('GFS',1,28),mk('GEFS',31,28),mk('AIGFS',1,28),mk('AIGEFS',31,56),mk('REFS',6,9),mk('RRFS',1,13),mk('HRRR',1,7),mk('NBM',1,28)]};
const w=r=>Object.fromEntries(r.list.map(l=>[l.k,Math.round(l.w*1000)/10])),P=B.pieces(D,C,0,27);
assert.deepEqual(w(B.row(D,C,5,'amount')),{ECMWF:30,REFS:30,AIFS:20,HRRR:10,NBM:10});      // ends at hour 34
assert.deepEqual(w(B.row(D,C,6,'amount')),{ECMWF:30,AIFS:30,GFS:20,REFS:20});              // hour 40
assert.deepEqual(w(B.row(D,C,11,'amount')),{ECMWF:30,AIFS:30,GFS:20,REFS:20});             // hour 70
assert.deepEqual(w(B.row(D,C,12,'amount')),{AIFS:50,AIGFS:30,EPS:20});                     // hour 76
assert.equal(B.row(D,C,8,'amount').list[3].r.m.name,'REFS');assert.equal(B.row(D,C,9,'amount').list[3].r.m.name,'RRFS'); // the RRFS takes over where the REFS ends
assert.deepEqual(w(B.row(D,C,27,'amount')),{AIFS:50,AIGFS:30,EPS:20});assert.equal(B.row(D,C,27,'amount').list[0].r.m.name,'AIFS');  // hour 166, still the single run
assert.deepEqual(w(B.row(D,C,28,'amount')),{AIFSENS:60,AIGEFS:40});assert.deepEqual(w(B.row(D,C,55,'odds')),{AIFSENS:60,AIGEFS:40}); // hours 172 and 334
assert.deepEqual(P.map(p=>[p.a,p.b,p.t]),[[0,5,0],[6,8,1],[9,11,1],[12,27,2]]);
assert.equal(B.row(D,C,3,'amount').list[0].r.e,0);assert.equal(B.row(D,C,3,'odds').list[0].r.e,null); // ECMWF: main run for amounts, ensemble for odds
assert.deepEqual(w(B.row({...D,models:D.models.filter(m=>m.name!=='HRRR'&&m.name!=='NBM')},C,3,'amount')),{ECMWF:37.5,REFS:37.5,AIFS:25});
const sn=(s,u='amount',cu)=>w(B.row(D,C,s,u,cu,true));                                     // snowfall: no GFS
assert.deepEqual(sn(3),{ECMWF:30,REFS:30,AIFS:20,HRRR:10,NBM:10});assert.deepEqual(sn(6),{ECMWF:30,AIFS:30,HRRR:20,REFS:20}); // the HRRR takes the GFS's share
assert.deepEqual(sn(8),{ECMWF:30,AIFS:30,REFS:20,NBM:20});
assert.deepEqual(sn(6,'amount',{1:{ECMWF:0,AIFS:0,GFS:50,REFS:50}}),{HRRR:50,REFS:50});assert.deepEqual(sn(20),{AIFS:50,AIGFS:30,EPS:20});
for(let s=0;s<56;s++)for(const u of['amount','odds'])assert(!B.row(D,C,s,u,null,true).list.some(l=>/^G(E?)FS$/.test(l.r.m.name)),'GFS in snow at '+s);
assert(B.row(D,C,6,'amount').list.some(l=>l.k==='GFS'));
// temperature: its own weights
const TD={lag:2,models:[...D.models,mk('ICON',1,28),mk('ICONEPS',20,28)]},CT={...C,tiers:C.tiers.map(t=>({...t,w:t.t||t.w}))},tw=(s,u='amount',d=TD)=>w(B.row(d,CT,s,u));
for(const u of['amount','odds'])for(let s=0;s<56;s++)assert.deepEqual(tw(s,u),s<6?{ECMWF:30,ICON:30,REFS:20,NBM:20}:s<12?{ECMWF:40,ICON:40,NBM:20}:s<28?{AIFS:40,ICON:40,ECMWF:20}:{AIFSENS:60,AIGEFS:40},u+s);
assert.equal(B.row(TD,CT,3,'amount').list[1].r.m.name,'ICON');assert.equal(B.row(TD,CT,3,'odds').list[1].r.m.name,'ICONEPS');
assert.deepEqual(tw(7,'amount',D),{ECMWF:66.7,NBM:33.3});                                 // no ICON: the others share its part
const V=Uint16Array.from([100,100,100,100, 200,200,200,200, 300,300,300,300, 0,0,0,0]),m={n:2,steps:1,at:0,grid:g};
const T=B.totals(V,m,0,0,0);assert(Math.abs(B.mean(T)[0]-1.5)<1e-6);assert(Math.abs(B.mean(B.totals(V,m,0,0,0,1))[0]-2)<1e-6);assert.equal(B.odds(T,2)[0],50);assert.equal(B.pct([[1,.75],[9,.25]],.5),1);
assert(Math.abs(B.at(Float32Array.from([0,1,0,1]),g,-71.25,41.5)-.75)<1e-6);console.log('blend ok');
