/* Live radar: NOAA's MRMS mosaic, read straight from NOAA by this page and recolored here.
   Rain is green, yellow and red. Snow is blue, white and pink. Views and towns live in radar-settings.json. */
{
const $=i=>document.getElementById(i),C=window.CONFIG,MO=window.Motion,TZ={timeZone:'America/New_York'},FF='NextGraphics,Montserrat,sans-serif';
const HOST='https://opengeo.ncep.noaa.gov/geoserver/conus/',LAY={ref:'conus_bref_qcd',typ:'conus_pcpn_typ'},M=111319.4908,CELL=.01;
const SIZE={tv:{w:1920,h:1080,name:'TV',m:[0,150,1650,862]},feed:{w:1080,h:1350,name:'Feed',m:[0,190,1080,950]},story:{w:1080,h:1920,name:'Story',m:[0,440,1080,1080]}};
/* NOAA's color for each step of echo strength, one per dBZ, starting at -24.5. Checked against NOAA's raw MRMS numbers on Dec 30, 2026 */
const PAL='8e837c90867392896a948c619590589995589e9b61a4a26baaa875b0af7fb5b588bcbc92c2c39cc9caa6cfd1afcfd1b4c8cbb4c1c5b4babfb4b4b9b4adb3b4a8aeb5a2a9b59da3b5979eb58f98b48590b17c89af7281ac687aaa6074a75a6fa6536aa44d66a24660a04666a44b76ae5186b75695c15ca5cb5db1cb5bbac258c2b956cab053d2a74cd6943ed67730d65b22d63f15d6230ece140dbf130daf120ca0110b90100b840f0a7b0d0a730c0a6b0b09620a226b0853860784a005b5bb03e7d501fdde05f9d40ef5cb17f0c120ecb82aecb329f1b321f5b217f9b20efdb105f60202e30505d10809be0b0cac0f10a40e0fa70c0caa0809ad0505b00202fdf1fff7d5fef1bafeeb9efde682fde674fcec75fdf175fef775fefc75ffa400f89300ef8300e77200df6200d6'.match(/../g).map(h=>parseInt(h,16));
/* precipitation type colors: snow is gray. Hail (purple) and thunderstorms (red) count as rain */
const SNOW=[200,200,200];
/* the station's colors, by echo strength */
const RAINC=[[5,'#b7e8a6'],[15,'#6fd066'],[24,'#27a243'],[34,'#0f7433'],[36,'#f7e244'],[44,'#f5a22c'],[49,'#ea5a26'],[54,'#d3202a'],[62,'#86101a'],[72,'#4c060d']],SNOWC=[[5,'#3b78cf'],[13,'#6fabea'],[21,'#b5d8f8'],[27,'#ffffff'],[33,'#ffc3e0'],[39,'#f27db9'],[46,'#cf3a93'],[56,'#8f1f73']];
const MAPC={everyday:{sea:'#0a1a33',land:'#2c3d57',near:'#1f2d44',line:'rgba(255,255,255,.26)',st:'#fff'},storm:{sea:'#0c0a0c',land:'#3a3536',near:'#262122',line:'rgba(255,255,255,.24)',st:'#fff'}};
let S,G,view='ne',size='tv',look='everyday',names=true,mins=60,fmtA='mp4',logos={},LK=C.looks.everyday;
let list={ref:[],typ:[]},at=null,playing=null,busy=null,job=0;const store=new Map(),pics=new Map(),bases=new Map(),failed=new Map();
try{const l=localStorage.getItem('mc-look');if(C.looks[l])look=l}catch(e){}
const say=s=>{$('msg').textContent=s},cv=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c};
const hhmm=t=>new Date(t).toLocaleTimeString('en-US',{...TZ,hour:'numeric',minute:'2-digit'}),stamp=t=>new Date(t).toLocaleString('en-US',{...TZ,weekday:'short',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});
const ago=t=>{const m=Math.max(0,Math.round((Date.now()-t)/6e4));return m<1?'less than a minute ago':m===1?'1 minute ago':m<120?`${m} minutes ago`:`${Math.round(m/60)} hours ago`};
const txt=(x,s,X,Y,z,c,o={})=>{s=String(s).toUpperCase();const f=()=>x.font=`${o.w||500} ${z}px ${FF}`;f();while(o.max&&z>12&&x.measureText(s).width>o.max){z--;f()}x.textAlign=o.a||'left';x.textBaseline='middle';if(o.halo){x.lineJoin='round';x.lineWidth=o.halo;x.strokeStyle='rgba(6,12,24,.88)';x.strokeText(s,X,Y+z*.05)}x.fillStyle=c;x.fillText(s,X,Y+z*.05)};
/* ---------- map math: everything in Mercator degrees, the same projection NOAA draws in ---------- */
const my=l=>180/Math.PI*Math.log(Math.tan(Math.PI/4+l*Math.PI/360));
const win=(v,n)=>{const q=S.views[v],[lo,la]=q.center[n],s=q.span[n],[,,w,h]=SIZE[n].m,a=my(la-s/2),b=my(la+s/2),k=h/(b-a);return {k,x0:lo-w/2/k,x1:lo+w/2/k,y0:a,y1:b}};
/* one box per view that covers all three sizes, so changing size does not download again */
const box=v=>{const W=Object.keys(SIZE).map(n=>win(v,n)),f=(g,k)=>Math.round(g(...W.map(q=>q[k]))/CELL),x0=f(Math.min,'x0')-2,x1=Math.min(-6001,f(Math.max,'x1')+2),y0=f(Math.min,'y0')-2,y1=f(Math.max,'y1')+2;return {x0:x0*CELL,y1:y1*CELL,w:x1-x0,h:y1-y0,bbox:[x0,y0,x1,y1].map(q=>(q*CELL*M).toFixed(2)).join()}};
/* ---------- reading NOAA ---------- */
const pause=ms=>new Promise(r=>setTimeout(r,ms));
async function times(l){const c=new AbortController,t=setTimeout(()=>c.abort(),2e4);try{const r=await fetch(`${HOST}${l}/ows?service=wms&version=1.3.0&request=GetCapabilities`,{cache:'no-store',signal:c.signal});if(!r.ok)throw Error(r.status);const m=(await r.text()).match(/<Dimension[^>]*name="time"[^>]*>([^<]*)</);const T=m?m[1].split(',').map(s=>s.trim()).filter(s=>!isNaN(Date.parse(s))).sort():[];if(!T.length)throw Error('no times');return T}finally{clearTimeout(t)}}
function grab(l,t,b){return new Promise((q,n)=>{const i=new Image,k=setTimeout(()=>{i.src='';n(Error('slow'))},3e4);i.crossOrigin='anonymous';i.onload=()=>{clearTimeout(k);try{const c=cv(b.w,b.h),x=c.getContext('2d',{willReadFrequently:true});x.drawImage(i,0,0);q(x.getImageData(0,0,b.w,b.h).data)}catch(e){n(e)}};i.onerror=()=>{clearTimeout(k);n(Error('picture'))};
 i.src=`${HOST}${l}/ows?service=WMS&version=1.1.1&request=GetMap&layers=${l}&styles=&format=image/png&transparent=true&srs=EPSG:3857&bbox=${b.bbox}&width=${b.w}&height=${b.h}&time=${t}`})}
/* color back to echo strength. Colors between two steps go to the nearer one */
const seen=new Map(),strength=(r,g,b)=>{const k=r<<16|g<<8|b;let v=seen.get(k);if(v===undefined){let m=1e9;for(let i=0;i<PAL.length/3;i++){const d=(PAL[i*3]-r)**2+(PAL[i*3+1]-g)**2+(PAL[i*3+2]-b)**2;if(d<m){m=d;v=i-24.5}}seen.set(k,v)}return v};
/* one byte per grid cell: echo strength in dBZ, plus 128 where it is snow. 0 is no echo */
function decode(R,T,b){const n=b.w*b.h,W=b.w,o=new Uint8Array(n),ty=new Uint8Array(n),odd=[],bare=[];let sn=0,ra=0;
 for(let i=0,q=0;i<n;i++,q+=4){if(T[q+3]>127)ty[i]=Math.abs(T[q]-SNOW[0])+Math.abs(T[q+1]-SNOW[1])+Math.abs(T[q+2]-SNOW[2])<24?2:1;if(R[q+3]<128)continue;const v=strength(R[q],R[q+1],R[q+2]);if(v<-4)odd.push(i);if(v<5)continue;o[i]=Math.min(90,Math.round(v));if(ty[i]===2)sn++;else if(ty[i])ra++;else bare.push(i)}
 /* NOAA's colors just under 60 dBZ look like its colors for almost nothing. Inside a strong core they are the strong ones */
 for(const i of odd)if((o[i-1]&127)>47||(o[i+1]&127)>47||(o[i-W]&127)>47||(o[i+W]&127)>47)o[i]=58;
 /* echo with no type: take the nearest type, or drop it when it is faint, since it is likely not reaching the ground */
 for(const i of bare){if(o[i]<12){o[i]=0;continue}const X=i%W,Y=i/W|0;let f=0;for(let r=1;r<=24&&!f;r++)for(const[a,c]of[[1,0],[-1,0],[0,1],[0,-1],[1,1],[1,-1],[-1,1],[-1,-1]]){const x=X+a*r,y=Y+c*r;if(x>=0&&y>=0&&x<W&&y<b.h&&(f=ty[y*W+x]))break}if(!f){if(o[i]<20){o[i]=0;continue}f=sn>ra?2:1}ty[i]=f}
 for(let i=0;i<n;i++)if(o[i]&&ty[i]===2)o[i]|=128;return o}
const key=(v,t)=>v+t,near=t=>{const a=Date.parse(t);let b=null,d=6.1*6e4;for(const s of list.typ){const e=Math.abs(Date.parse(s)-a);if(e<d){d=e;b=s}}return b};
/* newest first, then back through the loop at even steps */
function wanted(){const L=list.ref;if(!L.length)return [];const end=Date.parse(L.at(-1)),out=[L.at(-1)],gap=(S.minutes_between_loop_frames||4)*6e4;for(let k=1;k*gap<=mins*6e4+1;k++){let b=null,d=gap/2+1;for(const s of L){const e=Math.abs(Date.parse(s)-(end-k*gap));if(e<d){d=e;b=s}}if(b&&!out.includes(b))out.push(b)}return out}
const have=()=>wanted().filter(t=>store.has(key(view,t))).sort();
async function load(){const me=++job,v=view,b=box(v),W=wanted().filter(t=>!store.has(key(v,t))&&(failed.get(key(v,t))||0)<3);let i=0,bad=0;note();
 const one=async()=>{while(i<W.length&&me===job){const t=W[i++],k=key(v,t),ty=near(t);try{if(!ty)throw Error('no type');const get=l=>grab(LAY[l],l==='ref'?t:ty,b).catch(async()=>{await pause(900);return grab(LAY[l],l==='ref'?t:ty,b)});const[R,T]=await Promise.all([get('ref'),get('typ')]);store.set(k,decode(R,T,b));if(me!==job)return;show()}catch(e){bad++;failed.set(k,(failed.get(k)||0)+1);console.warn('radar frame skipped',t,e)}note()}};
 await Promise.all([one(),one(),one()]);if(me!==job)return;tidy();note();if(!have().length)down()}
/* forget frames that have dropped out of the last two hours */
function tidy(){const keep=new Set(list.ref);for(const m of[store,failed])for(const k of m.keys())if(!keep.has(k.replace(/^[a-z]+/,'')))m.delete(k);for(const k of pics.keys())if(!keep.has(k.split('|')[2]))pics.delete(k)}
async function refresh(first){if(busy)return busy;busy=(async()=>{try{const[r,t]=await Promise.all([times(LAY.ref),times(LAY.typ)]);list={ref:r,typ:t};$('down').hidden=true;await load()}catch(e){console.warn(e);if(!have().length)down();else{$('down').textContent='NOAA did not answer the last check. The newest picture here may be out of date. Trying again every 2 minutes.';$('down').hidden=false}note()}})();try{await busy}finally{busy=null}}
function down(){$('down').textContent='NOAA\u2019s radar server is not answering right now. This page tries again every 2 minutes.';$('down').hidden=false;$('upd').textContent='Radar not available'}
/* ---------- drawing ---------- */
const ramp=L=>{const o=new Uint8Array(91*3),h=L.map(([v,c])=>[v,[1,3,5].map(i=>parseInt(c.slice(i,i+2),16))]);for(let v=0;v<=90;v++){let i=0;while(i<h.length-2&&v>=h[i+1][0])i++;const u=Math.max(0,Math.min(1,(v-h[i][0])/(h[i+1][0]-h[i][0])));for(let c=0;c<3;c++)o[v*3+c]=Math.round(h[i][1][c]+(h[i+1][1][c]-h[i][1][c])*u)}return o},RC=ramp(RAINC),SC=ramp(SNOWC);
/* the radar layer for one time, smoothed between grid cells */
function echo(v,n,t){const k=[v,n,t].join('|');if(pics.has(k))return pics.get(k);const d=store.get(key(v,t)),b=box(v),w=win(v,n),[,,mw,mh]=SIZE[n].m,R=v==='ne'?1.5:2,W=Math.round(mw/R),H=Math.round(mh/R),c=cv(W,H),x=c.getContext('2d'),I=x.createImageData(W,H),p=I.data,U=new Float32Array(W);
 for(let i=0;i<W;i++)U[i]=(w.x0+(i+.5)*mw/W/w.k-b.x0)/CELL-.5;
 for(let j=0;j<H;j++){const y=(b.y1-(w.y1-(j+.5)*mh/H/w.k))/CELL-.5,J=Math.max(0,Math.min(b.h-2,Math.floor(y))),f=y-J;for(let i=0;i<W;i++){const u=U[i],A=Math.floor(u);if(A<0||A>=b.w-1)continue;const g=u-A,o=J*b.w+A,q0=d[o],q1=d[o+1],q2=d[o+b.w],q3=d[o+b.w+1];if(!(q0|q1|q2|q3))continue;
  const a0=(1-g)*(1-f),a1=g*(1-f),a2=(1-g)*f,a3=g*f,z=(q0&127)*a0+(q1&127)*a1+(q2&127)*a2+(q3&127)*a3;if(z<5)continue;const s=(q0>>7)*a0+(q1>>7)*a1+(q2>>7)*a2+(q3>>7)*a3,r=(q0?a0:0)+(q1?a1:0)+(q2?a2:0)+(q3?a3:0),L=s>r/2?SC:RC,m=Math.round(z)*3,e=(j*W+i)*4;p[e]=L[m];p[e+1]=L[m+1];p[e+2]=L[m+2];p[e+3]=Math.min(255,150+(z-5)*21)}}
 x.putImageData(I,0,0);while(pics.size>45)pics.delete(pics.keys().next().value);pics.set(k,c);return c}
/* town names, most important first. A name that would crowd one already on the map is left off, so a long list still looks clean */
const PAD=[26,20];function labels(x,T,P,[X,Y,W,H],f){const L=[];x.font=`500 ${f}px ${FF}`;for(const[t,la,lo,dx=0,dy=0]of T){const q=P(lo,la);if(q[0]<X||q[0]>X+W||q[1]<Y||q[1]>Y+H)continue;const w=x.measureText(t.toUpperCase()).width,h=f*.75,l={t,f,w,h,x:Math.max(X+w/2+18,Math.min(X+W-w/2-18,q[0]+dx)),y:Math.max(Y+26,Math.min(Y+H-26,q[1]+dy))};if(!L.some(p=>Math.abs(p.x-l.x)<(p.w+w)/2+PAD[0]&&Math.abs(p.y-l.y)<(p.h+h)/2+PAD[1]))L.push(l)}window.radarLabels=L;return L}
/* land under the radar, then borders, names, header and key over it. Both are drawn once and reused */
function base(v,n){const k=[v,n,look,names,$('t1').value].join('|');if(bases.has(k))return bases.get(k);const z=SIZE[n],[X,Y,W,H]=z.m,w=win(v,n),K=MAPC[look],Q=S.views[v],A=cv(z.w,z.h),B=cv(z.w,z.h),a=A.getContext('2d'),x=B.getContext('2d'),P=(lo,la)=>[X+(lo-w.x0)*w.k,Y+(w.y1-my(la))*w.k];
 const path=L=>{const p=new Path2D;for(const r of L){for(let i=0;i<r.length;i+=2){const q=P(r[i],r[i+1]);i?p.lineTo(q[0],q[1]):p.moveTo(q[0],q[1])}p.closePath()}return p},clip=c=>{c.save();c.beginPath();c.rect(X,Y,W,H);c.clip();c.lineJoin='round'};
 const near=path(G.near),ny=path(G.states.filter(s=>s[0]==='36').flatMap(s=>s[1])),ne=path(G.states.filter(s=>s[0]!=='36').flatMap(s=>s[1])),co=path(G.counties.flatMap(c=>c[1]));
 clip(a);a.fillStyle=K.sea;a.fillRect(X,Y,W,H);a.fillStyle=K.near;a.fill(near);a.fill(ny);a.fillStyle=K.land;a.fill(ne);a.restore();
 clip(x);if(Q.county_lines){x.strokeStyle=K.line;x.lineWidth=1.3;x.stroke(co)}x.strokeStyle='rgba(255,255,255,.4)';x.lineWidth=1.5;x.stroke(near);x.stroke(ny);x.strokeStyle='rgba(6,12,24,.7)';x.lineWidth=5.5;x.stroke(ne);x.strokeStyle=K.st;x.lineWidth=2.4;x.stroke(ne);
 if(names)for(const l of labels(x,Q.towns,P,z.m,n==='tv'?24:25))txt(x,l.t,l.x,l.y,l.f,'#fff',{a:'center',halo:5});x.restore();
 frame(a,x,z,n);const o={A,B};while(bases.size>8)bases.delete(bases.keys().next().value);bases.set(k,o);return o}
const autoT=()=>S.views[view].title,title=()=>$('t1').value.trim()||autoT();
function frame(a,x,z,n){const tv=n==='tv',[y0,X]=tv?[1012,1200]:n==='feed'?[1262,800]:[1660,800],h=n==='story'?260:z.h-y0,[mx,m1,mw,mh]=z.m,out=new Path2D;out.rect(0,0,z.w,z.h);out.rect(mx,m1,mw,mh);x.fillStyle=LK.field;x.fill(out,'evenodd');
 x.fillStyle=LK.second;x.beginPath();x.moveTo(X+h*.8,y0);x.lineTo(z.w,y0);x.lineTo(z.w,y0+h);x.lineTo(X,y0+h);x.fill();x.fillStyle='#fff';x.beginPath();x.moveTo(X-26+h*.8,y0);x.lineTo(X+h*.8,y0);x.lineTo(X,y0+h);x.lineTo(X-26,y0+h);x.fill();
 const y=n==='story'?250:0,hh=tv?150:190,im=logos[look],lh=tv?118:112,lw=lh*im.width/im.height;x.fillStyle='#fff';x.fillRect(0,y,z.w,hh);
 if(tv){x.drawImage(im,48,16,lw,lh);const q=48+lw+44;txt(x,title(),q,56,74,LK.title,{max:1872-q})}else{x.drawImage(im,z.w-44-lw,y+(hh-lh)/2,lw,lh);txt(x,title(),44,y+76,74,LK.title,{max:z.w-118-lw})}
 const l1='Rain or snow at the ground is estimated',l2='Data: NOAA MRMS, modified';if(tv){txt(x,l1,48,1046,27,'#fff',{max:1090});txt(x,l2,1872,1046,27,'#fff',{a:'right',max:600})}else{const q=n==='feed'?1292:1690;txt(x,l1,44,q,26,'#fff',{max:n==='feed'?750:860});txt(x,l2,44,q+34,24,'#fff',{max:720})}
 /* key */
 const bar=(L,X,Y,W,H,up)=>{const g=up?x.createLinearGradient(0,Y+H,0,Y):x.createLinearGradient(X,0,X+W,0);for(let i=0;i<=60;i++){const v=Math.round(5+i/60*(L===RC?60:45));g.addColorStop(i/60,`rgb(${L[v*3]},${L[v*3+1]},${L[v*3+2]})`)}x.fillStyle=g;x.fillRect(X,Y,W,H)};
 if(tv){const T=250,H=640;txt(x,'Rain',1716,208,28,'#fff',{a:'center'});txt(x,'Snow',1854,208,28,'#fff',{a:'center'});bar(RC,1684,T,64,H,1);bar(SC,1822,T,64,H,1);txt(x,'Heavy',1785,T+14,21,'#fff',{a:'center',max:68});txt(x,'Light',1785,T+H-14,21,'#fff',{a:'center',max:68})}
 else{const y=m1+mh,H=y0-y,c=y+H/2-14;[['Rain',RC,44],['Snow',SC,560]].forEach(([t,L,q])=>{txt(x,t,q,c,28,'#fff');bar(L,q+104,c-15,372,30);txt(x,'Light',q+104,c+34,20,'#fff');txt(x,'Heavy',q+476,c+34,20,'#fff',{a:'right'})})}}
function clockLine(x,n,t){const tv=n==='tv',s=stamp(t);if(tv){const im=logos[look],q=48+118*im.width/im.height+44;txt(x,s,q,115,40,'#3c4557')}else txt(x,s,44,(n==='story'?250:0)+138,38,'#3c4557',{max:640})}
function paint(x,v,n,t){const o=base(v,n),z=SIZE[n],m=z.m;x.globalAlpha=1;x.imageSmoothingEnabled=true;x.drawImage(o.A,0,0);x.drawImage(echo(v,n,t),...m);x.drawImage(o.B,0,0);clockLine(x,n,t)}
const still=(n,t=now())=>{const z=SIZE[n],c=cv(z.w,z.h);paint(c.getContext('2d'),view,n,t);return c};
/* ---------- the page ---------- */
const now=()=>{const H=have();return at&&H.includes(at)?at:H.at(-1)};
function show(){const H=have(),t=now(),c=$('pic');if(!t)return;$('wait').hidden=true;c.hidden=false;if(c.width!==SIZE[size].w||c.height!==SIZE[size].h){c.width=SIZE[size].w;c.height=SIZE[size].h}paint(c.getContext('2d'),view,size,t);c.setAttribute('aria-label',`${title()}, ${stamp(t)}`);
 const i=H.indexOf(t);$('at').max=H.length-1;$('at').value=i;$('at').disabled=H.length<2;$('at').setAttribute('aria-valuetext',hhmm(t));$('span').textContent=stamp(t);$('len').textContent=t===list.ref.at(-1)?'Latest scan':ago(Date.parse(t));$('go').disabled=H.length<2}
function note(){const W=wanted(),n=have().length,L=list.ref.at(-1);$('prog').textContent=W.length&&n<W.length?`${n} of ${W.length} loop frames loaded`:'';$('vid').disabled=n<2;if(!L)return;const a=(Date.now()-Date.parse(L))/6e4;$('upd').textContent=`Latest scan ${hhmm(L)}, ${ago(Date.parse(L))}`;const o=a>15;$('old').hidden=!o;if(o)$('old').textContent=`NOAA\u2019s radar feed is running behind. The latest scan is from ${stamp(L)}, ${ago(Date.parse(L))}.`}
const press=(id,v)=>{for(const b of $(id).querySelectorAll('button'))b.setAttribute('aria-pressed',b.dataset.v===v)},pick=(id,f)=>{$(id).onclick=e=>{const b=e.target.closest('button');if(b&&b.dataset.v)f(b.dataset.v)}};
function stop(){if(playing){clearTimeout(playing);playing=null}$('go').textContent='Play loop'}
/* seconds each scan stays up, and how long the newest one holds before the loop starts over. Whole video frames, so a saved loop runs at the same speed */
const SPEED={slow:[6/30,1.6],normal:[4/30,1.2],fast:[3/30,1],fastest:[2/30,.8]};let speed='normal';try{const v=localStorage.getItem('radar-speed');if(SPEED[v])speed=v}catch(e){}
function play(){const H=have();if(H.length<2)return;$('go').textContent='Pause';const cur=now();let i=H.indexOf(cur);i=i>=H.length-1?0:i+1;const go=()=>{const L=have();if(i>=L.length)i=0;at=L[i];const t0=performance.now();show();const last=i===L.length-1;i++;playing=setTimeout(go,Math.max(0,SPEED[speed][last?1:0]*1000-(performance.now()-t0)))};go()}
pick('speed',v=>{speed=v;press('speed',v);try{localStorage.setItem('radar-speed',v)}catch(e){}if(playing){clearTimeout(playing);playing=null;play()}});
const setLook=v=>{look=v;LK=C.looks[v];document.documentElement.dataset.look=v;$('logo').src=LK.logo;press('look',v)};
pick('look',v=>{setLook(v);try{localStorage.setItem('mc-look',v)}catch(e){}show()});
pick('view',v=>{if(v===view)return;stop();view=v;at=null;press('view',v);$('t1').placeholder=autoT();if(!have().length){$('pic').hidden=true;$('wait').hidden=false}show();if(list.ref.length)load();else refresh()});
pick('size',v=>{size=v;press('size',v);show()});pick('names',v=>{names=v==='on';press('names',v);show()});pick('mins',v=>{mins=+v;press('mins',v);show();if(list.ref.length)load()});pick('fmtA',v=>{fmtA=v;press('fmtA',v)});
$('go').onclick=()=>playing?stop():play();$('at').oninput=e=>{stop();const H=have();at=H[+e.target.value];if(at===H.at(-1))at=null;show()};$('last').onclick=()=>{stop();at=null;show()};
let tt;$('t1').oninput=()=>{clearTimeout(tt);tt=setTimeout(show,150)};
/* ---------- saving ---------- */
const blob=c=>{const d=atob(c.toDataURL('image/png').split(',')[1]),u=new Uint8Array(d.length);for(let i=0;i<d.length;i++)u[i]=d.charCodeAt(i);return new Blob([u],{type:'image/png'})};
const file=(n,t,x)=>`${title()} ${stamp(t)} ${SIZE[n].name}.${x}`.replace(/:/g,'').replace(/[^\w .-]/g,'');
async function put(b,n){const u=URL.createObjectURL(b),l=document.createElement('a');l.href=u;l.download=n;document.body.append(l);l.click();l.remove();setTimeout(()=>URL.revokeObjectURL(u),6e4)}
const bad=e=>{console.error(e);say('Not saved. Right-click the picture to save it instead.')};
$('save').onclick=async()=>{const t=now();if(!t)return;try{const f=file(size,t,'png');await put(blob(still(size,t)),f);say('Saved '+f)}catch(e){bad(e)}};
$('copy').onclick=()=>{const t=now();if(t)navigator.clipboard.write([new ClipboardItem({'image/png':blob(still(size,t))})]).then(()=>say('Copied.'),()=>say('This browser did not allow the copy.'))};
$('all').onclick=async()=>{const t=now();if(!t)return;try{for(const n in SIZE){await put(blob(still(n,t)),file(n,t,'png'));await pause(400)}say('Saved TV, feed and story.')}catch(e){bad(e)}};
/* the loop as a video: three times through for MP4. A GIF repeats by itself */
function clip(n,kind){const v=view,F=have(),[STEP,HOLD]=SPEED[speed],one=(F.length-1)*STEP+HOLD,k=kind==='gif'?1:3,z=SIZE[n];return {w:z.w,h:z.h,dur:one*k,fps:STEP===.1?10:15,draw:(x,t)=>{const u=t%one,i=t>=one*k-.001?F.length-1:Math.min(F.length-1,u/STEP+1e-6|0);paint(x,v,n,F[i])}}}
$('vid').onclick=async()=>{stop();const n=size,k=fmtA,t=have().at(-1);if(!t)return;const B=['vid','view','mins','speed','size','look','names','t1'].flatMap(i=>$(i).tagName==='DIV'?[...$(i).children]:[$(i)]);B.forEach(b=>b.disabled=true);try{const b=await MO.save(clip(n,k),k,p=>say(`Making the ${k.toUpperCase()}: ${Math.round(p*100)}%`)),f=file(n,t,b.type.includes('webm')?'webm':k).replace(/(\.\w+)$/,' loop$1');await put(b,f);say('Saved '+f)}catch(e){console.error(e);say('The animation could not be made in this browser. Try Chrome or Edge.')}finally{B.forEach(b=>b.disabled=false);note()}};
window.radarClip=clip;
/* a new look at NOAA every 2 minutes, while the page is in view */
let lastAsk=Date.now();const ask=()=>{if(document.hidden||$('vid').disabled&&have().length>1)return;lastAsk=Date.now();refresh()};setInterval(ask,12e4);setInterval(note,3e4);document.addEventListener('visibilitychange',()=>{if(!document.hidden&&Date.now()-lastAsk>12e4)ask()});
(async()=>{const J=async u=>{const r=await fetch(u,{cache:'no-cache'});if(!r.ok)throw Error(u);return r.json()};[S,G]=await Promise.all([J('radar-settings.json'),J('radar-map.json')]);await Promise.all(Object.entries(C.looks).map(([k,l])=>new Promise((q,n)=>{const i=new Image;i.onload=()=>{logos[k]=i;q()};i.onerror=n;i.src=l.logo})));setLook(look);await document.fonts.load('500 40px NextGraphics').catch(()=>{});
 for(const k in S.views){const b=document.createElement('button');b.dataset.v=k;b.textContent=S.views[k].name;$('view').append(b)}for(const[i,v]of[['view',view],['size',size],['mins','60'],['speed',speed],['names','on'],['fmtA',fmtA]])press(i,v);$('t1').placeholder=autoT();await refresh(1);window.ready=1})().catch(e=>{console.error(e);$('upd').textContent='The radar page did not load. Try reloading.'});
}
