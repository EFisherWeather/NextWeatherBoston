{
const $=i=>document.getElementById(i),C=window.CONFIG,B=window.Blend,K=C.colors,HL=new Set(C.highlight),UP=s=>String(s).toUpperCase();
let FF='NextGraphics,Montserrat,sans-serif';
const MC={ECMWF:'#2f6fdb',EPS:'#2f6fdb',AIFS:'#0b8a7d',GFS:'#a45ad1',AIGFS:'#c2408f',AIFSENS:'#0b8a7d',AIGEFS:'#c2408f',REFS:'#d98a00',HRRR:'#d9483b',NBM:'#5b7083'};
const SIZE={tv:{w:1920,h:1080,name:'TV',m:[0,150,1650,862],c:[-71.2,42.225],lat:2.29},feed:{w:1080,h:1350,name:'Feed',m:[0,190,1080,950],c:[-71.17,42.225],lat:2.29},story:{w:1080,h:1920,name:'Story',m:[0,440,1080,1080],c:[-71.14,42.175],lat:2.42}};
const SCALE={sn:{t:[.1,1,2,3,4,6,8,12,18,24],c:['#dfe4ea','#c3dcf3','#93c1ea','#5a9bdc','#2c6cc0','#1c3f91','#5b2a96','#9a2fa6','#d8479b','#f7a8cf'],l:['0.1','1','2','3','4','6','8','12','18','24+'],u:'inches of snow'},
 pr:{t:[.1,.25,.5,.75,1,1.5,2,3,4,5],c:['#d5efc9','#a5dba0','#63bd74','#2b9250','#f4dc59','#f2ae3b','#e5742c','#c4342a','#8f1d1d','#4a1512'],l:['.10','.25','.50','.75','1','1.5','2','3','4','5+'],u:'inches of water'},
 /* chance maps: snow in white, blue and pink like the snowfall map; rain and melted snow in greens */
 od:{t:[10,20,30,40,50,60,70,80,90],c:['#dcebf8','#b9d7f1','#8dbde8','#5a9bdc','#2c6cc0','#1c3f91','#6a2c9c','#c23f98','#f7a8cf'],l:['10','20','30','40','50','60','70','80','90'],u:'percent chance'},
 or:{t:[10,20,30,40,50,60,70,80,90],c:['#e2f3d9','#c5e8bb','#a0d89b','#74c47c','#48ab60','#2b8d4a','#1a7039','#0f532a','#07371b'],l:['10','20','30','40','50','60','70','80','90'],u:'percent chance'}};
let back=null,look='everyday',LK=C.looks.everyday,logos={},D,V,G,kind='sn',size='tv',a=0,b=5,on=new Set(C.cities.filter(c=>c[3]).map(c=>c[0])),edit={},custom={},city='Boston',S,F,vals={},tok=0,cur=null;
try{const q=JSON.parse(localStorage.getItem('cbs-weights-2'));if(q)custom=q;look=C.looks[localStorage.getItem('mc-look')]?localStorage.getItem('mc-look'):look;const o=JSON.parse(localStorage.getItem('cbs-towns'));if(Array.isArray(o))on=new Set(o)}catch(e){}
const keep=(k,v)=>{try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}};
const esc=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';'),say=s=>{$('msg').textContent=s};
const time=s=>new Date(Date.parse(D.t0)+s*6*36e5),TZ={timeZone:'America/New_York'};
const tl=(s,o)=>time(s).toLocaleString('en-US',{...TZ,weekday:'short',hour:'numeric',...o});
const th=()=>+kind.slice(2)||1,wet=()=>kind==='pr'||kind.startsWith('or'),vr=()=>wet()?1:0,isOd=()=>/^o[dr]/.test(kind),far=()=>S&&S.far,sc=()=>isOd()?SCALE[wet()?'or':'od']:SCALE[kind==='pr'?'pr':'sn'];
const inch=v=>v==null?'–':kind==='pr'?(v<.005?'0"':v<1?v.toFixed(2).replace(/^0/,'')+'"':v.toFixed(1)+'"'):v<.05?'0"':v<1?(+v.toFixed(1))+'"':v<3?(+v.toFixed(1))+'"':Math.round(v)+'"';
const pc=v=>v>0&&v<1?'<1%':Math.round(v)+'%',fmt=v=>isOd()?pc(v):inch(v);
/* ---------- blend ---------- */
const memo=new Map();
const cache=(key,f)=>{let q=memo.get(key);if(!q){if(memo.size>200)memo.clear();memo.set(key,q=f())}return q};
/* amounts add up piece by piece, each with its own weights. Chances need whole-period totals, so they use the row for the end of the period */
function field(k,A,Z,end=Z){const v=k==='pr'||k.startsWith('or')?1:0,P=[];if(/^o[dr]/.test(k)){for(const x of B.row(D,C,end,'odds',custom).list)P.push({f:cache([x.r.m.name,k,A,Z].join(),()=>B.odds(B.totals(V,x.r.m,v,A,Z),+k.slice(2))),g:x.r.m.grid,w:x.w})}
 else for(const q of B.pieces(D,C,A,Z,custom))for(const x of q.list)P.push({f:cache([x.r.m.name,x.r.e,k,q.a,q.b].join(),()=>B.mean(B.totals(V,x.r.m,v,q.a,q.b,x.r.e))),g:x.r.m.grid,w:x.w});
 return {at:(lon,lat)=>P.reduce((t,p)=>t+p.w*B.at(p.f,p.g,lon,lat,G.land),0)}}
function townMembers(c){return S.odds.list.map(x=>({k:x.k,m:x.r.m,w:x.w,v:mem(x.r.m).map(f=>B.at(f,x.r.m.grid,c[2],c[1],G.land))}))}
/* one way to work out a chance, so the maps, table and town graphic always agree */
const chance=(w,t)=>{const f=field((w?'or':'od')+t,a,b);return c=>Math.max(0,f.at(c[2],c[1]))};
const srcName=k=>C.sources[k].label.replace(/ \(.*/,'');
/* one line for the bottom of a graphic */
function blendLine(){const od=isOd()||kind==='town',P=od?[{list:S.odds.list}]:S.pieces;if(P.length===1)return 'Blend: '+P[0].list.map(x=>`${srcName(x.k)} ${Math.round(x.w*100)}%`).join(', ');return 'Blend by lead time: '+[...new Set(P.flatMap(p=>p.list.map(x=>srcName(x.k))))].join(', ')}
const mm=new Map();function mem(m){const k=[m.name,vr(),a,b].join();if(!mm.has(k)){if(mm.size>12)mm.clear();mm.set(k,B.totals(V,m,vr(),a,b))}return mm.get(k)}
const parse=s=>{if(/^\s*t(race)?\s*$/i.test(s))return .05;const n=(s.match(/\d*\.?\d+/g)||[]).map(Number);return n.length?(n.length>1?(n[0]+n[1])/2:n[0]):null};
const label=s=>{s=s.trim().replace(/-/g,'–');return /^[<>]?[\d.–+ ]+$/.test(s)?s+(isOd()?'%':'"'):s};
/* typed numbers bend the colors: exact at the town, fading toward the next town */
function bender(){const T=C.cities.filter(c=>on.has(c[0])).map(c=>{const p=edit[c[0]]?parse(edit[c[0]]):null;return [c[2]*.74,c[1],p==null?0:p-vals[c[0]]]});if(!T.some(t=>t[2]))return null;return(lon,lat)=>{let s=0,w=0;for(const t of T){const q=1/(((lon*.74-t[0])**2+(lat-t[1])**2)**1.5+1e-6);s+=q*t[2];w+=q}return s/w}}
/* ---------- map drawing ---------- */
const my=l=>180/Math.PI*Math.log(Math.tan(Math.PI/4+l*Math.PI/360)),im=y=>(Math.atan(Math.exp(y*Math.PI/180))-Math.PI/4)*360/Math.PI;
function proj(z){const[x0,y0,w,h]=z.m,k=h/(my(z.c[1]+z.lat/2)-my(z.c[1]-z.lat/2)),cy=(my(z.c[1]+z.lat/2)+my(z.c[1]-z.lat/2))/2;return {p:(lo,la)=>[x0+w/2+(lo-z.c[0])*k,y0+h/2-(my(la)-cy)*k],inv:(x,y)=>[z.c[0]+(x-x0-w/2)/k,im(cy-(y-y0-h/2)/k)]}}
const cv=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c};
const txt=(x,s,X,Y,z,c,o={})=>{s=UP(s);const w=500;x.font=`${w} ${z}px ${FF}`;while(o.max&&z>12&&x.measureText(s).width>o.max)x.font=`${w} ${--z}px ${FF}`;x.fillStyle=c;x.textAlign=o.a||'left';x.textBaseline='middle';x.fillText(s,X,Y+z*.05)};
const base={};
function shapes(z){if(base[z.name])return base[z.name];const P=proj(z),ring=(p,r)=>{for(let i=0;i<r.length;i+=2){const q=P.p(r[i],r[i+1]);i?p.lineTo(q[0],q[1]):p.moveTo(q[0],q[1])}},o={P,land:new Path2D,hi:new Path2D,lo:new Path2D,st:new Path2D,rd:new Path2D};
 for(const[f,rs]of G.counties)for(const r of rs)for(const p of[o.land,HL.has(f)?o.hi:o.lo]){ring(p,r);p.closePath()}for(const r of G.states){ring(o.st,r);o.st.closePath()}for(const[,r]of G.roads)ring(o.rd,r);return base[z.name]=o}
function heat(z,P,f,bend){const[x0,y0,w,h]=z.m,q=8,W=Math.ceil(w/q)+1,H=Math.ceil(h/q)+1,g=new Float32Array(W*H);for(let j=0;j<H;j++)for(let i=0;i<W;i++){const[lo,la]=P.inv(x0+i*q,y0+j*q);g[j*W+i]=Math.max(0,f(lo,la)+(bend?bend(lo,la):0))}
 const R=2,c=cv(Math.ceil(w/R),Math.ceil(h/R)),x=c.getContext('2d'),I=x.createImageData(c.width,c.height),s=sc(),rgb=s.c.map(k=>[1,3,5].map(i=>parseInt(k.slice(i,i+2),16)));
 for(let j=0;j<c.height;j++){const y=j*R/q,J=Math.min(H-2,y|0),v=y-J;for(let i=0;i<c.width;i++){const X=i*R/q,A=Math.min(W-2,X|0),u=X-A,k=J*W+A,t=(g[k]*(1-u)+g[k+1]*u)*(1-v)+(g[k+W]*(1-u)+g[k+W+1]*u)*v;let n=-1;while(n+1<s.t.length&&t>=s.t[n+1])n++;if(n>=0){const o=(j*c.width+i)*4;I.data[o]=rgb[n][0];I.data[o+1]=rgb[n][1];I.data[o+2]=rgb[n][2];I.data[o+3]=255}}}
 x.putImageData(I,0,0);return c}
/* each label starts centered on its town. Where two would overlap, both slide apart by the least amount, keeping their true north-south or east-west order */
function place(L,m){const G=5,E=8;for(const l of L){l.cx=l.tx=l.x+l.dx;l.cy=l.ty=l.y+l.dy}
 const keep=l=>{l.cx=Math.max(m[0]+E+l.w/2,Math.min(m[0]+m[2]-E-l.w/2,l.cx));l.cy=Math.max(m[1]+E+l.h/2,Math.min(m[1]+m[3]-E-l.h/2,l.cy))};
 for(let n=0;n<900;n++){let hit=0;if(n<600)for(const l of L){l.cx+=(l.tx-l.cx)*.04;l.cy+=(l.ty-l.cy)*.04}
  for(let i=0;i<L.length;i++)for(let j=i+1;j<L.length;j++){const p=L[i],q=L[j],ox=(p.w+q.w)/2+G-Math.abs(p.cx-q.cx),oy=(p.h+q.h)/2+G-Math.abs(p.cy-q.cy);if(ox<=.01||oy<=.01)continue;hit=1;
   /* slide along whichever way is shorter, given where the two towns really are */
   const sx=Math.sign(q.x-p.x)||1,sy=Math.sign(q.y-p.y)||1,nx=(p.w+q.w)/2+G-(q.cx-p.cx)*sx,ny=(p.h+q.h)/2+G-(q.cy-p.cy)*sy;if(ny<=nx){p.cy-=sy*ny/2;q.cy+=sy*ny/2}else{p.cx-=sx*nx/2;q.cx+=sx*nx/2}}
  L.forEach(keep);if(n>=600&&!hit)break}
 return L.map(l=>[l,[Math.round(l.cx-l.w/2),Math.round(l.cy-l.h/2),l.w,l.h]])}
const autoT=()=>kind==='sn'?'Snowfall forecast':kind==='pr'?'Rain forecast':kind==='town'?`${city}: snow odds`:`Chance of ${th()}"+ ${wet()?'precipitation':'snow'}`,long=()=>b>=24?{month:'numeric',day:'numeric'}:{},autoS=()=>`${tl(a,long())} to ${tl(b+1,long())}`;
/* the logo's diagonal, kept to the footer so it never crosses text */
function backdrop(x,z){const[y0,X]=z===SIZE.tv?[1012,1200]:z===SIZE.feed?[1262,800]:[1660,800],h=z===SIZE.story?260:z.h-y0;x.fillStyle=LK.field;x.fillRect(0,0,z.w,z.h);const q=(l,r,c)=>{x.fillStyle=c;x.beginPath();x.moveTo(X+l+h*.8,y0);x.lineTo(r,y0);x.lineTo(r,y0+h);x.lineTo(X+l,y0+h);x.fill()};q(0,z.w,LK.second);x.fillStyle='#fff';x.beginPath();x.moveTo(X-26+h*.8,y0);x.lineTo(X+h*.8,y0);x.lineTo(X,y0+h);x.lineTo(X-26,y0+h);x.fill()}
function frame(x,z,sub){const tv=z===SIZE.tv;backdrop(x,z);const y=z===SIZE.story?250:0,h=tv?150:190,t=$('t1').value.trim()||autoT(),s=sub||$('t2').value.trim()||autoS(),im=logos[look],lh=tv?118:112,lw=lh*im.width/im.height;x.fillStyle='#fff';x.fillRect(0,y,z.w,h);
 if(tv){x.drawImage(im,48,16,lw,lh);const X=48+lw+44;txt(x,t,X,56,74,LK.title,{max:1872-X});txt(x,s,X,115,40,'#3c4557',{w:500,max:1872-X})}else{x.drawImage(im,z.w-44-lw,y+(h-lh)/2,lw,lh);const W=z.w-88-lw-30;txt(x,t,44,y+76,74,LK.title,{max:W});txt(x,s,44,y+138,38,'#3c4557',{w:500,max:W})}
 const src='Data: ECMWF, NOAA, modified',bl=blendLine();
 if(tv){txt(x,bl,48,1046,27,'#fff',{w:500,max:1090});txt(x,src,1872,1046,27,'#fff',{w:500,a:'right',max:800})}else{const q=z===SIZE.feed?1292:1690;txt(x,bl,44,q,26,'#fff',{max:z===SIZE.feed?750:900});txt(x,src,44,q+34,24,'#fff',{max:720})}
}
/* in open water at the upper right of the map */
function stamp(x,z){if(!D.sample)return;const X=z.m[0]+z.m[2]-262,Y=z.m[1]+32;x.fillStyle='#ffb400';x.fillRect(X-250,Y-20,500,40);txt(x,'SAMPLE DATA, NOT A FORECAST',X,Y,28,K.ink,{a:'center',max:460})}
function mapPic(z,Fd,sub,noEdit){const tv=z===SIZE.tv,c=cv(z.w,z.h),x=c.getContext('2d'),o=shapes(z),[X,Y,W,H]=z.m,h=heat(z,o.P,Fd.at,noEdit?null:bender());
 x.save();x.beginPath();x.rect(X,Y,W,H);x.clip();x.fillStyle=K.sea;x.fillRect(X,Y,W,H);x.lineJoin='round';
 x.fillStyle=K.land;x.fill(o.land);x.save();x.clip(o.land);x.drawImage(h,X,Y,W,H);x.restore();x.fillStyle=K.veil;x.fill(o.lo);x.strokeStyle='#9fb0b4';x.lineWidth=1;x.stroke(o.lo);x.strokeStyle='#6f8388';x.lineWidth=2.2;x.stroke(o.st);
 /* the pop-out: shadow and dark rim under the highlighted counties, then full color on top */
 const u=cv(z.w,z.h),y=u.getContext('2d');y.lineJoin='round';y.strokeStyle=y.fillStyle=K.ink;y.lineWidth=5;y.stroke(o.hi);y.fill(o.hi);x.save();x.shadowColor='rgba(8,16,32,.45)';x.shadowBlur=22;x.shadowOffsetX=8;x.shadowOffsetY=12;x.drawImage(u,0,0);x.restore();
 x.fillStyle='#fff';x.fill(o.hi);x.save();x.clip(o.hi);x.drawImage(h,X,Y,W,H);x.strokeStyle='rgba(19,32,43,.28)';x.lineWidth=2.4;x.stroke(o.rd);x.strokeStyle='rgba(19,32,43,.5)';x.lineWidth=1.6;x.stroke(o.hi);x.strokeStyle=K.ink;x.lineWidth=3;x.stroke(o.st);x.restore();
 const ns=17,vs=29,L=[];for(const t of C.cities){if(!on.has(t[0]))continue;const p=o.P.p(t[2],t[1]),e=!noEdit&&edit[t[0]],v=e?label(e):fmt(Math.max(0,Fd.at(t[2],t[1])));x.font=`500 ${ns}px ${FF}`;const w1=x.measureText(UP(t[0])).width;x.font=`500 ${vs}px ${FF}`;L.push({t:UP(t[0]),v,x:p[0],y:p[1],w:Math.max(w1,x.measureText(v).width)+16,h:ns+vs+6,dx:t[4]?.[0]||0,dy:t[4]?.[1]||0})}
 const PL=place(L,z.m);window.lastLabels=PL.map(([l,q])=>({t:l.t,x:l.x,y:l.y,q,m:z.m}));
 for(const[l,q]of PL){x.fillStyle='rgba(255,255,255,.95)';x.fillRect(q[0],q[1],q[2],q[3]);x.fillStyle=K.ink;x.fillRect(q[0],q[1],q[2],ns+5);txt(x,l.t,q[0]+q[2]/2,q[1]+ns/2+2.5,ns,'#fff',{a:'center',w:700});txt(x,l.v,q[0]+q[2]/2,q[1]+ns+vs/2+5,vs,K.ink,{a:'center'})}
 x.restore();const u2=cv(z.w,z.h),fr=u2.getContext('2d');frame(fr,z,sub);fr.save();fr.clearRect(X,Y,W,H);fr.restore();x.drawImage(u2,0,0);stamp(x,z);
 const s=sc(),n=s.t.length;if(tv){const lx=1682,r=Math.min(74,(H-90)/n),y0=Y+76;txt(x,s.u,lx,Y+34,28,'#fff',{max:220});for(let i=0;i<n;i++){const yy=y0+(n-1-i)*r;x.fillStyle=s.c[i];x.fillRect(lx,yy,84,r+.5);txt(x,s.l[i]+(isOd()?'%':'"'),lx+100,yy+r/2,38,'#fff',{max:120})}}
 else{const y0=Y+H+18,cw=(z.w-88)/n;for(let i=0;i<n;i++){x.fillStyle=s.c[i];x.fillRect(44+i*cw,y0,cw+.5,44);txt(x,s.l[i]+(isOd()?'%':'"'),44+(i+.5)*cw,y0+66,30,'#fff',{a:'center',max:cw-4})}}
 return c}
function townPic(z){const tv=z===SIZE.tv,c=cv(z.w,z.h),x=c.getContext('2d'),t=C.cities.find(q=>q[0]===city),M=townMembers(t),P=M.flatMap(m=>m.v.map(v=>[v,m.w/m.v.length]));frame(x,z);const[X,Y,W0,H]=z.m,W=tv?z.w:W0;x.fillStyle='#fff';x.fillRect(X,Y,W,H);
 const T=[1,3,6,12],p=q=>chance(0,q)(t),px=48,bw=W-px*2-(tv?620:360),rh=(H-(tv?250:240))/4;T.forEach((q,i)=>{const y=Y+34+i*rh,v=p(q);txt(x,`${q}" or more`,px,y+rh/2,tv?64:52,K.ink,{max:tv?330:215});const bx=px+(tv?350:235);x.fillStyle='#dfe6e7';x.fillRect(bx,y+rh*.2,bw,rh*.6);x.fillStyle=LK.second;x.fillRect(bx,y+rh*.2,bw*v/100,rh*.6);txt(x,pc(v),W-px,y+rh/2,tv?104:76,K.ink,{a:'right',max:tv?250:130})});
 const y=Y+H-(tv?196:196);x.fillStyle=LK.field;x.fillRect(X,y,W,H-(y-Y));txt(x,far()?`Any measurable snow: ${pc(p(.1))}`:`Most likely: ${inch(B.pct(P,.25))} to ${inch(B.pct(P,.75))}`,px,y+58,tv?62:52,'#fff',{max:W-px*2});txt(x,far()?`Share of ${M.reduce((s,m)=>s+m.v.length,0)} model runs, weighted by model`:`8 in 10 model runs: ${inch(B.pct(P,.1))} to ${inch(B.pct(P,.9))}`,px,y+118,tv?40:38,'#fff',{w:500,max:W-px*2});
 if(D.sample){x.fillStyle='#ffb400';x.fillRect(W/2-250,Y+H-42,500,38);txt(x,'SAMPLE DATA, NOT A FORECAST',W/2,Y+H-23,26,K.ink,{a:'center',max:460})}return c}
const paint=n=>kind==='town'?townPic(SIZE[n]):mapPic(SIZE[n],F),blob=async c=>{const d=atob(c.toDataURL('image/png').split(',')[1]),u=new Uint8Array(d.length);for(let i=0;i<d.length;i++)u[i]=d.charCodeAt(i);return new Blob([u],{type:'image/png'})}/* toBlob can stall in Chrome and leave the old picture up */;
const fname=n=>`${$('t1').value.trim()||autoT()} ${autoS()} ${SIZE[n].name}.png`.replace(/\//g,'-').replace(/"\+?/g,' in').replace(/[^\w .-]/g,'');
async function draw(){const t=++tok,B1=await blob(paint(size));if(t!==tok)return;if(cur)URL.revokeObjectURL(cur.u);cur={b:B1,u:URL.createObjectURL(B1),n:fname(size)};$('pic').src=cur.u;$('pic').alt=`${autoT()}, ${autoS()}. `+(kind==='town'?'':C.cities.filter(c=>on.has(c[0])).map(c=>`${c[0]} ${edit[c[0]]?label(edit[c[0]]):fmt(vals[c[0]])}`).join(', '))}
/* ---------- saving ---------- */
async function put(b,n){if(window.claude?.downloads){await window.claude.downloads.save({filename:n,data:b});return}const u=URL.createObjectURL(b),l=document.createElement('a');l.href=u;l.download=n;document.body.append(l);l.click();l.remove();setTimeout(()=>URL.revokeObjectURL(u),6e4)}
const bad=()=>say('Not saved. Press and hold the picture, or right-click it, to save it.');
$('save').onclick=()=>cur&&put(cur.b,cur.n).then(()=>say('Saved '+cur.n),bad);
$('copy').onclick=()=>navigator.clipboard.write([new ClipboardItem({'image/png':cur.b})]).then(()=>say('Copied.'),()=>say('This browser did not allow the copy.'));
$('all').onclick=async()=>{try{for(const n in SIZE){await put(await blob(paint(n)),fname(n));await new Promise(r=>setTimeout(r,400))}say('Saved TV, feed and story.')}catch(e){bad()}};
/* animation: totals building up 6 hours at a time, then a hold on the finished map */
async function film(n=size){const z=SIZE[n],c=cv(z.w,z.h),x=c.getContext('2d'),fr=[],k=kind;for(let s=a;s<=b;s++){say(`Drawing frame ${s-a+1} of ${b-a+1}`);await new Promise(r=>setTimeout(r));fr.push(s===b?mapPic(z,F):mapPic(z,field(k,a,s,b),`Through ${tl(s+1)}`,true))}
 const type=['video/mp4;codecs=avc1.640028','video/mp4','video/webm;codecs=vp9','video/webm'].find(t=>MediaRecorder.isTypeSupported(t));if(!type)throw Error('no recorder');const ch=[],st=c.captureStream(30),r=new MediaRecorder(st,{mimeType:type,videoBitsPerSecond:12e6});r.ondataavailable=e=>e.data.size&&ch.push(e.data);const done=new Promise(q=>r.onstop=q);x.drawImage(fr[0],0,0);r.start();say('Recording');
 const T0=performance.now(),each=700,hold=3000,len=(fr.length-1)*each+hold;await new Promise(q=>{const go=()=>{const t=performance.now()-T0,i=Math.min(fr.length-1,t/each|0),u=Math.min(1,(t-i*each)/250);x.globalAlpha=1;x.drawImage(fr[Math.max(0,i-1)],0,0);x.globalAlpha=i?u:1;x.drawImage(fr[i],0,0);t<len?setTimeout(go,33):q()};go()});r.stop();await done;return new Blob(ch,{type:type.split(';')[0]})}
window.film=film;
$('vid').onclick=async()=>{if(kind==='town'){say('Animation works on the maps. Pick a map first.');return}$('vid').disabled=true;try{const v=await film();await put(v,fname(size).replace('.png',v.type.includes('mp4')?'.mp4':'.webm'));say('Saved the animation.')}catch(e){console.error(e);say('This browser could not save the animation. Try Chrome or Safari.')}$('vid').disabled=false};
/* ---------- font ---------- */
const STATION=['TT Norms Pro Medium','TTNormsPro-Medium','TT Norms Pro Medium Caps','TTNormsPro-MediumCaps','TT Norms Medium','TTNorms-Medium'];
async function fontStatus(){let ok=false;try{await new FontFace('probe',STATION.map(n=>`local("${n}")`).join()).load();ok=true}catch(e){}$('fontN').textContent=ok?'Graphics font: TT Norms Pro, from this computer.':'Graphics font: Montserrat. TT Norms Pro was not found on this computer.';$('fontL').hidden=ok;window.stationFont=ok}
/* a font file picked here is used in this tab only: it is never uploaded or saved */
$('fontF').onchange=async e=>{const f=e.target.files[0];if(!f)return;try{const q=new FontFace('NextFile',await f.arrayBuffer());await q.load();document.fonts.add(q);FF='NextFile,NextGraphics,sans-serif';$('fontN').textContent=`Graphics font: ${f.name}, until you close or reload this page.`;draw()}catch(x){$('fontN').textContent='That file could not be read as a font. Try the .otf or .ttf file.'}};
/* ---------- page ---------- */
const press=(id,v)=>$(id).querySelectorAll('button').forEach(q=>q.setAttribute('aria-pressed',q.dataset.v===String(v)));
const lastFor=h=>{let i=0;while(i+1<D.steps&&(i+2)*6-D.lag<=h)i++;return i};
let tm;const soon=()=>{clearTimeout(tm);tm=setTimeout(draw,200)};
function weights(){const T=new Set(S.pieces.map(p=>p.t)),miss=k=>!C.sources[k].amount.some(n=>D.models.some(m=>m.name===n.split('#')[0]));
 $('wNote').textContent=S.far?'This period runs past day 7, so its chances come from the 7 to 14 day weights.':T.size>1?'This map crosses more than one time window. Each 6-hour piece uses the weights for its own window, then the pieces are added up. Chances use the window where the period ends.':'This map falls in one time window. Move a slider to change a model\u2019s share.';
 $('wts').innerHTML=C.tiers.map((t,i)=>{const w=custom[i]||t.w,sum=Object.keys(t.w).reduce((s,k)=>s+(w[k]||0),0);return `<div class="${T.has(i)?'on':''}"><h3>${esc(t.name)}${T.has(i)?'<span>In this map</span>':''}</h3>${Object.keys(t.w).map(k=>{const r=[...new Set(C.sources[k].amount.concat(C.sources[k].odds).map(n=>n.split('#')[0]))].map(n=>D.models.find(m=>m.name===n)).find(Boolean);return `<label for="w-${i}-${k}"><span>${esc(C.sources[k].label)}</span><output>${Math.round(100*(w[k]||0)/sum)}%</output><input type="range" id="w-${i}-${k}" min="0" max="100" step="5" value="${w[k]||0}"><small>${miss(k)?'Not loaded, the others share its part':esc(r.run)}</small></label>`}).join('')}</div>`}).join('')}
$('wts').addEventListener('change',e=>{const[,i,k]=e.target.id.split('-'),w={...(custom[i]||C.tiers[i].w),[k]:+e.target.value};if(!Object.values(w).some(v=>v>0)){weights();return}custom[i]=w;keep('cbs-weights-2',custom);all()});
$('wR').onclick=()=>{custom={};keep('cbs-weights-2',{});all()};
function table(){const w=wet(),T=w?[.25,.5,1,2]:[1,3,6,12],pre=isOd(),A0=S.far?null:field(w?'pr':'sn',a,b),kk=kind,Q=T.map(t=>chance(w,t)),any=chance(w,w?.01:.1);
 $('th').innerHTML=`<tr><th>Town</th><th>${pre?'Your percent':'Your number'}</th>${S.far?`<th>${w?'.01':'0.1'}"+</th>`:'<th>Blend</th><th>Middle 80%</th>'}${T.map(t=>`<th>${t}"+</th>`).join('')}</tr>`;kind=w?'pr':'sn';
 const rows=C.cities.map((c,i)=>{const P=townMembers(c).flatMap(m=>m.v.map(v=>[v,m.w/m.v.length])),o=f=>{const q=f(c);return `<td class="p" style="--p:${q.toFixed(0)}%">${pc(q)}</td>`},av=A0&&A0.at(c[2],c[1]);
  return `<tr><td class="name"><label><input type="checkbox" id="on${i}" ${on.has(c[0])?'checked':''}>${esc(c[0])}</label></td><td><input type="text" id="ed${i}" maxlength="8" autocomplete="off" aria-label="${esc(c[0])} ${pre?'percent':'number'}" value="${esc(edit[c[0]]||'')}" placeholder="${pre?pc(vals[c[0]]):S.far?'':inch(av)}" ${kk==='town'?'disabled':''}></td>${S.far?o(any):`<td>${inch(av)}</td><td>${inch(B.pct(P,.1))} to ${inch(B.pct(P,.9))}</td>`}${Q.map(o).join('')}</tr>`}).join('');kind=kk;$('tb').innerHTML=rows}
$('tb').addEventListener('change',e=>{if(e.target.type==='checkbox'){const n=C.cities[+e.target.id.slice(2)][0];e.target.checked?on.add(n):on.delete(n);keep('cbs-towns',[...on]);soon()}});
$('tb').addEventListener('input',e=>{if(e.target.type==='text'){const n=C.cities[+e.target.id.slice(2)][0],v=e.target.value.trim();v?edit[n]=v:delete edit[n];soon()}});
$('reset').onclick=()=>{edit={};table();draw()};
function spread(){const s=$('spS'),W=s.clientWidth;if(!W)return;const kk=kind;kind=wet()?'pr':'sn';const M=townMembers(C.cities.find(c=>c[0]===city)),P=M.flatMap(m=>m.v.map(v=>[v,m.w/m.v.length])),mx=Math.max(kind==='pr'?.5:1,...P.map(p=>p[0])),st=[.1,.25,.5,1,2,3,5,10].find(q=>mx/q<=6)||20,L=W<600?74:110,x=v=>L+(W-L-30)*v/(Math.ceil(mx/st)*st),rh=48,H=(M.length+1)*rh+30;$('spH').textContent=`Every member: ${city} ${kind==='pr'?'precipitation':'snow'}`;let g='';for(let v=0;v<=Math.ceil(mx/st)*st+1e-9;v+=st)g+=`<line x1="${x(v)}" x2="${x(v)}" y1="0" y2="${H-26}" stroke="var(--line)"/><text x="${x(v)}" y="${H-6}" text-anchor="middle">${+v.toFixed(2)}"</text>`;
 g+=`<text x="0" y="29" style="font-weight:800">Blend</text><rect x="${x(B.pct(P,.1))}" y="10" width="${Math.max(3,x(B.pct(P,.9))-x(B.pct(P,.1)))}" height="28" fill="#ffb400"/><rect x="${x(B.pct(P,.5))-2}" y="4" width="4" height="40" fill="var(--ink)"/>`;M.forEach((m,i)=>{const y=(i+1)*rh+24;g+=`<text x="0" y="${y+5}">${srcName(m.k)}</text>`+m.v.map((v,j)=>`<circle cx="${x(v).toFixed(1)}" cy="${y+((j*37)%11-5)*2.6}" r="4" fill="${MC[m.k]}" fill-opacity=".75"/>`).join('')});s.setAttribute('height',H);s.innerHTML=g;kind=kk}
function all(clear){if(clear)edit={};S={pieces:B.pieces(D,C,a,b,custom),odds:B.row(D,C,b,'odds',custom),far:(b+1)*6-D.lag>168};if(S.far&&(kind==='sn'||kind==='pr')){back=kind;kind=kind==='sn'?'od3':'or0.5';$('t1').value=''}else if(!S.far&&back){kind=back;back=null;$('t1').value=''}if(S.far)S.pieces=[{t:S.odds.t,list:S.odds.list}];if(!S.odds.list.length||S.pieces.some(p=>!p.list.length)){say('No model reaches that far. Pick an earlier end time.');return}F=field(kind==='town'?(S.far?'od1':'sn'):kind,a,b);vals={};for(const c of C.cities)vals[c[0]]=Math.max(0,F.at(c[2],c[1]));$('t1').placeholder=autoT();$('t2').placeholder=autoS();slide();press('kind',kind);press('size',size);press('pre',a===0?[24,36,72,168].find(h=>lastFor(h)===b):a===lastFor(168)+1&&b===lastFor(336)?'wk2':'');for(const v of['sn','pr'])$('kind').querySelector(`[data-v=${v}]`).disabled=S.far;$('far').hidden=!S.far;$('members').hidden=S.far;$('tbN').textContent='Untick a town to take it off the map. '+(isOd()?'Type your own percentage, such as 40, to replace the blend\u2019s, and the colors shift to match.':'Type your own number to replace the blend\u2019s, such as 5 or 4-6, and the colors shift to match.');say('');weights();table();spread();draw()}
const pick=(id,f)=>$(id).addEventListener('click',e=>{const q=e.target.closest('button');if(q&&D)f(q.dataset.v)});
pick('kind',v=>{kind=v;back=null;$('t1').value='';all(1)});const setLook=v=>{look=v;LK=C.looks[v];document.documentElement.dataset.look=v;$('logo').src=LK.logo;press('look',v)};pick('look',v=>{setLook(v);try{localStorage.setItem('mc-look',v)}catch(e){}draw()});pick('size',v=>{size=v;press('size',v);draw()});pick('pre',v=>{a=v==='wk2'?lastFor(168)+1:0;b=lastFor(v==='wk2'?336:+v);all(1)});
/* ---------- timeline: a = first 6-hour step, b = last one, so the right handle sits at b+1 ---------- */
function slide(){const n=D.steps,w=x=>x/n*100+'%';$('a').value=a;$('b').value=b+1;$('win').style.left=w(a);$('win').style.width=w(b+1-a);$('span').textContent=`${tl(a,{month:'numeric',day:'numeric'})} to ${tl(b+1,{month:'numeric',day:'numeric'})}`;const h=(b+1-a)*6;$('len').textContent=h<72?`${h} hours`:`${+(h/24).toFixed(2)} days`;$('a').style.zIndex=a>n/2?3:2;$('b').style.zIndex=a>n/2?2:3;
 for(const[i,v]of[['a',a],['b',b+1]])$(i).setAttribute('aria-valuetext',tl(v,{month:'long',day:'numeric'}))}
/* the four weight windows, marked where the blend really changes */
function zones(){const n=D.steps,c=C.tiers.map(()=>0);for(let i=0;i<n;i++)c[B.tier(D,C,i)]++;$('zones').innerHTML=C.tiers.map((t,i)=>c[i]?`<div class="${i===C.tiers.length-1?'far':''}" style="left:${c.slice(0,i).reduce((x,y)=>x+y,0)/n*100}%;width:${c[i]/n*100}%" title="${esc(t.name)}">${esc(t.name)}${i===C.tiers.length-1?' (chances only)':''}</div>`:'').join('');
 let g='';for(let i=0;i<=n;i++)if(+time(i).toLocaleString('en-US',{...TZ,hour:'numeric',hourCycle:'h23'})>=12&&+time(i).toLocaleString('en-US',{...TZ,hour:'numeric',hourCycle:'h23'})<18)g+=`<span style="left:${i/n*100}%">${time(i).toLocaleDateString('en-US',{...TZ,weekday:'short',day:'numeric'}).replace(/^(\d+) (\w+)$/,'$2 $1')}</span>`;$('days').innerHTML=g}
let tt;const later=()=>{slide();press('pre','');clearTimeout(tt);tt=setTimeout(()=>all(1),140)};
$('a').oninput=e=>{a=Math.max(0,Math.min(D.steps-1,+e.target.value));if(b<a)b=a;later()};$('b').oninput=e=>{b=Math.max(0,Math.min(D.steps-1,+e.target.value-1));if(a>b)a=b;later()};
/* drag the yellow bar itself to move the whole period */
$('win').onpointerdown=e=>{const x=e.clientX,a0=a,L=b-a,px=$('bar').clientWidth/D.steps;$('win').setPointerCapture(e.pointerId);$('win').onpointermove=m=>{const v=Math.max(0,Math.min(D.steps-1-L,a0+Math.round((m.clientX-x)/px)));if(v!==a){a=v;b=v+L;later()}};$('win').onpointerup=$('win').onpointercancel=()=>{$('win').onpointermove=null}};
$('city').onchange=e=>{city=e.target.value;$('t1').placeholder=autoT();spread();draw()};for(const i of['t1','t2'])$(i).oninput=soon;
const ro=new ResizeObserver(()=>D&&S&&spread());ro.observe($('sp'));
(async()=>{const J=async u=>{const r=await fetch(u,{cache:'no-store'});if(!r.ok)throw Error(u);return r.json()};[D,G]=await Promise.all([J('data.json'),J('geo.json')]);V=await B.unpack(D);await Promise.all(Object.entries(C.looks).map(([k,l])=>new Promise((q,n)=>{const i=new Image;i.onload=()=>{logos[k]=i;q()};i.onerror=n;i.src=l.logo})));setLook(look);D.steps=Math.max(...D.models.map(m=>m.steps));await document.fonts.load('500 40px NextGraphics').catch(()=>{});await fontStatus();
 $('sample').hidden=!D.sample;$('upd').textContent=D.sample?'Sample data':'Updated '+new Date(D.updated).toLocaleString('en-US',{...TZ,weekday:'short',month:'short',day:'numeric',hour:'numeric',minute:'2-digit'});$('a').max=$('b').max=D.steps;zones();for(const c of C.cities)$('city').add(new Option(c[0]));$('runs').textContent='Runs used: '+D.models.map(m=>`${m.name} ${m.run}`).join(', ')+'.'+(D.missing?.length?` Missing this time: ${D.missing.join(', ')}.`:'');b=lastFor(36);all();window.ready=1})().catch(e=>{console.error(e);$('upd').textContent='The model data did not load. Try reloading.'});
}
