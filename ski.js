/* Ski area snow graphics: Weather Prediction Center low (10%), most likely (50%) and high (90%) 48-hour snowfall.
   Mountains and map views live in ski-settings.json. The numbers come from tools/ski.py. */
{
const $=i=>document.getElementById(i),C=window.CONFIG,TZ={timeZone:'America/New_York'},GF='NextGraphics,Montserrat,sans-serif',BF='"Barlow Semi Condensed",sans-serif';
const LEVELS=[.1,1,2,3,4,6,8,12,18,24,30,36],SHADES=['#E3F0FB','#CBE3F7','#AFD3F2','#8FC0EB','#6CA9E1','#4B90D4','#3376C2','#215DAA','#194C93','#113B7B','#0B2C62','#061F47'],NAVY='#0A2347',BLUE='#3C82D0',ICE='#CFE3F7',WATER='#BDD3E8',NEAR='#DDE7F1',EDGE='#7C97B5';
const SIZE={tv:[1920,1080],feed:[1080,1350],story:[1080,1920]},NAME={tv:'TV',feed:'Feed',story:'Story'};
let D,V,P,M,view='all',per=0,size='tv',part='map',ban='on',look='everyday',LK,logos={},pick={},cur=null,tok=0;
try{look=C.looks[localStorage.getItem('mc-look')]?localStorage.getItem('mc-look'):look;const q=JSON.parse(localStorage.getItem('cbs-ski'));if(q&&typeof q==='object')pick=q}catch(e){}
const esc=s=>String(s).replace(/[&<>"']/g,c=>'&#'+c.charCodeAt(0)+';'),say=s=>{$('msg').textContent=s};
const clock=t=>{const d=new Date(t);return d.toLocaleString('en-US',{...TZ,hour:'numeric'})+' '+d.toLocaleString('en-US',{...TZ,weekday:'short'})},when=(s=' to ')=>clock(D.periods[per].start)+s+clock(D.periods[per].end);
const issued=()=>{const t=D.periods[per].issued;return new Date(t).toLocaleString('en-US',{...TZ,month:'short',day:'numeric'})+' '+clock(t)};
/* whole inches; a trace shows as <1 so it is not mistaken for nothing */
const inches=v=>{const n=Math.floor(v+.5);return n>=1?String(n):v>=.1?'<1':'0'};
const shown=()=>{const L=pick[view]||P.views[view].show,R=D.periods[per].rows,order={VT:0,NH:1,ME:2,MA:3,CT:4,RI:5};return L.filter(n=>P.places[n]&&R[n]).map(n=>({n,st:P.places[n][0],la:P.places[n][1],lo:P.places[n][2],a:R[n][0],m:R[n][1],b:R[n][2],o:R[n][3]})).sort((p,q)=>order[p.st]-order[q.st]||q.la-p.la)};
const inView=()=>view==='all'?Object.keys(P.places):P.views[view].show,near=()=>[...new Set([...inView(),...(pick[view]||[])])].filter(n=>D.periods[per].rows[n]);
/* ---------- drawing helpers ---------- */
const cv=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c};
const font=(x,z,w=700,f=BF)=>{x.font=`${w} ${z}px ${f}`};
const txt=(x,s,X,Y,z,c,o={})=>{s=String(s);font(x,z,o.w,o.f);while(o.max&&z>12&&x.measureText(s).width>o.max)font(x,--z,o.w,o.f);x.textAlign=o.a||'left';x.textBaseline='middle';if(o.halo){x.lineJoin='round';x.lineWidth=5;x.strokeStyle='#fff';x.strokeText(s,X,Y+z*.05)}x.fillStyle=c;x.fillText(s,X,Y+z*.05)};
const box=(x,X,Y,W,H,r,f,s,l)=>{x.beginPath();x.roundRect(X,Y,W,H,Math.min(r,W/2,H/2));if(f){x.fillStyle=f;x.fill()}if(s){x.strokeStyle=s;x.lineWidth=l;x.stroke()}};
/* Lambert conformal, km from the middle of the view, and back */
function lcc(la0,lo0){const r=Math.PI/180,T=a=>Math.tan(Math.PI/4+a*r/2),n=Math.log(Math.cos(42*r)/Math.cos(46*r))/Math.log(T(46)/T(42)),F=6371*Math.cos(42*r)*T(42)**n/n,R0=F/T(la0)**n;
 return {f:(lo,la)=>{const p=F/T(la)**n,t=n*r*(lo-lo0);return [p*Math.sin(t),p*Math.cos(t)-R0]},i:(x,y)=>{const q=R0+y,p=Math.hypot(x,q),t=Math.atan2(x,q);return [lo0+t/(n*r),(2*Math.atan((F/p)**(1/n))-Math.PI/2)/r]}}}
function field(lo,la){const g=D.grid,x=Math.max(0,Math.min(g.nx-1.001,(lo-g.lon0)/g.dx)),y=Math.max(0,Math.min(g.ny-1.001,(la-g.lat0)/g.dy)),i=x|0,j=y|0,u=x-i,v=y-j,o=per*g.nx*g.ny+j*g.nx+i;return ((V[o]*(1-u)+V[o+1]*u)*(1-v)+(V[o+g.nx]*(1-u)+V[o+g.nx+1]*u)*v)/50}
/* ---------- where each name tag goes ---------- */
const over=(a,b,g=0)=>a[0]<b[2]+g&&b[0]<a[2]+g&&a[1]<b[3]+g&&b[1]<a[3]+g;
function hits(a,b,q,pad=3){let t0=0,t1=1;const d=[b[0]-a[0],b[1]-a[1]];for(const k of[0,1]){const lo=q[k]-pad-a[k],hi=q[k+2]+pad-a[k];if(Math.abs(d[k])<1e-9){if(lo>0||hi<0)return false}else{let u=lo/d[k],v=hi/d[k];if(u>v)[u,v]=[v,u];t0=Math.max(t0,u);t1=Math.min(t1,v);if(t0>t1)return false}}return true}
const cross=(a,b,c,d)=>{const o=(p,q,r)=>(q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]);return o(a,b,c)*o(a,b,d)<0&&o(c,d,a)*o(c,d,b)<0};
/* tries many spots around each mountain and keeps the set with no tag over another tag, a dot, a line or the key. Same mountains, same answer */
const memo=new Map();
function placeTags(pts,W,H,fr,blocks,soft,key){if(memo.has(key))return memo.get(key);
 const cand=pts.map(([x,y],i)=>{const c=[];for(const d of[20,45,75,110,150,200,260,330])for(let k=0;k<24;k++){const t=Math.PI*k/12,ux=Math.cos(t),uy=Math.sin(t),cx=x+ux*(d+W[i]/2),cy=y+uy*(d+H/2),b=[cx-W[i]/2,cy-H/2,cx+W[i]/2,cy+H/2];if(b[0]<fr[0]||b[1]<fr[1]||b[2]>fr[2]||b[3]>fr[3]||blocks.some(q=>over(b,q,8))||pts.some(q=>over(b,[q[0]-9,q[1]-9,q[0]+9,q[1]+9],3)))continue;
  const e=[Math.min(Math.max(x,b[0]),b[2]),Math.min(Math.max(y,b[1]),b[3])];let s=d;for(const q of soft)if(over(b,q,2))s+=60;pts.forEach((q,j)=>{if(j!==i&&hits([x,y],e,[q[0]-6,q[1]-6,q[0]+6,q[1]+6]))s+=70});c.push({s,b,e})}
  if(!c.length)c.push({s:5000,b:[x+20,y-H/2,x+20+W[i],y+H/2],e:[x+20,y]});return c});
 let sd=1;const rnd=()=>{sd=sd+0x6D2B79F5|0;let t=Math.imul(sd^sd>>>15,1|sd);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
 const n=pts.length,cc=new Map(),pair=(i,a,j,b)=>{if(i>j)[i,a,j,b]=[j,b,i,a];const k=((i*200+a)*200+j)*200+b,v=cc.get(k);if(v!==undefined)return v;const A=cand[i][a],Q=cand[j][b],r=3000*over(A.b,Q.b,5)+800*hits(pts[i],A.e,Q.b)+800*hits(pts[j],Q.e,A.b)+800*cross(pts[i],A.e,pts[j],Q.e);cc.set(k,r);return r};
 let best=null,bc=1e18;for(let g=0;g<14;g++){const p=cand.map(c=>rnd()*c.length|0);for(let z=0;z<12;z++){let mv=false;const ord=[...Array(n).keys()].map(i=>[rnd(),i]).sort((a,b)=>a[0]-b[0]).map(q=>q[1]);for(const i of ord){let ba=0,bs=1e18;cand[i].forEach((c,a)=>{let s=c.s;for(let j=0;j<n&&s<bs;j++)if(j!==i)s+=pair(i,a,j,p[j]);if(s<bs){bs=s;ba=a}});if(ba!==p[i]){p[i]=ba;mv=true}}if(!mv)break}
  let t=0;for(let i=0;i<n;i++){t+=cand[i][p[i]].s;for(let j=0;j<i;j++)t+=pair(i,p[i],j,p[j])}if(t<bc){bc=t;best=[...p]}}
 const r={L:best.map((a,i)=>cand[i][a]),crowded:bc>800+120*n};memo.set(key,r);return r}
function spread(ys,gap,lo,hi){const o=ys.map((y,i)=>i).sort((a,b)=>ys[a]-ys[b]),p=o.map(i=>ys[i]);for(let k=0;k<500;k++){for(let i=0;i<p.length-1;i++){const d=gap-(p[i+1]-p[i]);if(d>0){p[i]-=d/2;p[i+1]+=d/2}}p[0]=Math.max(p[0],lo);p[p.length-1]=Math.min(p[p.length-1],hi)}const r=[];o.forEach((i,k)=>r[i]=p[k]);return r}
/* ---------- the map ---------- */
let crowded=false,AN=null,last=null;const MO=window.Motion,pop=(i,len=1)=>AN?AN(i,len):1;
/* the dot and line, then the name, then the number */
function drawTags(x,{R,T,pts,TH,NB,clip}){x.save();x.beginPath();x.rect(...clip);x.clip();x.lineJoin='round';const P=T.map((t,i)=>pop(i,1.6)),a=i=>Math.min(1,P[i]*1.6),b=i=>Math.max(0,P[i]*1.6-.6);
 T.forEach((t,i)=>{const e=MO.ease(a(i));if(!e)return;const to=[pts[i][0]+(t.e[0]-pts[i][0])*e,pts[i][1]+(t.e[1]-pts[i][1])*e];for(const[w,s]of[[5.8,'#fff'],[2.5,NAVY]]){x.strokeStyle=s;x.lineWidth=w;x.lineCap='round';x.beginPath();x.moveTo(...pts[i]);x.lineTo(...to);x.stroke()}});
 T.forEach((t,i)=>{const[u,v]=pts[i],[l,o,r]=t.b;MO.popAt(x,u,v,a(i),()=>{x.beginPath();x.arc(u,v,6,0,7);x.fillStyle=NAVY;x.fill();x.strokeStyle='#fff';x.lineWidth=2.4;x.stroke()});MO.popAt(x,(l+r)/2,o+TH/2,a(i),()=>{box(x,l,o,r-l,TH,6,'#fff',NAVY,2);txt(x,R[i].n,l+12,o+TH/2,26,NAVY,{max:r-l-NB-20});box(x,r-NB,o,NB,TH,6,NAVY,NAVY,2)});MO.popAt(x,r-NB/2,o+TH/2,b(i),()=>txt(x,inches(R[i].m),r-NB/2,o+TH/2,34,'#fff',{w:800,a:'center'}))});x.restore()}
function drawMap(c,X0,Y0,W,H,bare){const x=c.getContext('2d'),v=P.views[view],R=shown(),L=lcc(...v.center),cx=X0+v.at[0]*W/1090,cy=Y0+H/2+(465-v.at[1]),k=v.scale,xy=(lo,la)=>{const q=L.f(lo,la);return [cx+q[0]*k,cy+q[1]*k]};
 const path=G=>{const p=new Path2D;for(const r of G){r.forEach((q,i)=>{const a=xy(q[0],q[1]);i?p.lineTo(a[0],a[1]):p.moveTo(a[0],a[1])});p.closePath()}return p};
 x.save();x.beginPath();x.rect(X0,Y0,W,H);x.clip();x.lineJoin='round';x.fillStyle=WATER;x.fillRect(X0,Y0,W,H);const nb=path(M.neighbors);x.fillStyle=NEAR;x.fill(nb);x.strokeStyle='#fff';x.lineWidth=1.4;x.stroke(nb);
 const st=Object.values(M.new_england),ne=path(st.flat()),q=4,gw=Math.ceil(W/q)+2,gh=Math.ceil(H/q)+2,g=new Float32Array(gw*gh);x.fillStyle='#fff';x.fill(ne);
 for(let j=0;j<gh;j++)for(let i=0;i<gw;i++){const a=L.i((X0+i*q-cx)/k,(Y0+j*q-cy)/k);g[j*gw+i]=field(a[0],a[1])}
 const h=cv(W,H),hx=h.getContext('2d'),I=hx.createImageData(W,H),rgb=SHADES.map(s=>[1,3,5].map(i=>parseInt(s.slice(i,i+2),16)));
 for(let j=0;j<H;j++){const J=j/q|0,w=j/q-J;for(let i=0;i<W;i++){const A=i/q|0,u=i/q-A,o=J*gw+A,t=(g[o]*(1-u)+g[o+1]*u)*(1-w)+(g[o+gw]*(1-u)+g[o+gw+1]*u)*w;if(t<.1)continue;let n=0;while(n<11&&t>=LEVELS[n+1])n++;const z=(j*W+i)*4;I.data[z]=rgb[n][0];I.data[z+1]=rgb[n][1];I.data[z+2]=rgb[n][2];I.data[z+3]=255}}
 hx.putImageData(I,0,0);x.save();x.clip(ne);x.drawImage(h,X0,Y0);x.restore();for(const s of st){const p=path(s);x.strokeStyle='#fff';x.lineWidth=4.7;x.stroke(p);x.strokeStyle=EDGE;x.lineWidth=1.8;x.stroke(p)}
 /* key, over the ocean */
 const kx=X0+W-418,ky=Y0+H-62,key=[kx-18,ky-120,kx+402,ky+8],soft=[],pts=R.map(r=>xy(r.lo,r.la));
 for(const[n,[la,lo]]of Object.entries(v.towns)){const[a,b]=xy(lo,la);font(x,21,500);const w=x.measureText(n).width+14,left=pts.some(p=>p[0]-a>-5&&p[0]-a<w+12&&Math.abs(p[1]-b)<20);x.fillStyle='#fff';x.fillRect(a-4,b-4,8,8);x.fillStyle='#4A6484';x.fillRect(a-3,b-3,6,6);txt(x,n,left?a-9:a+9,b,21,'#3A5573',{w:500,a:left?'right':'left',halo:1});soft.push([left?a-w:a-6,b-11,left?a+6:a+w,b+11])}
 const TH=42,NB=54;let T;if(v.columns){T=[];for(const left of[1,0]){const I2=R.map((r,i)=>i).filter(i=>(R[i].lo<-72.4)===!!left),ed=left?X0+302:X0+W-294,ys=spread(I2.map(i=>pts[i][1]),47,Y0+40,Y0+H-(left?40:172));I2.forEach((i,m)=>{const x0=left?ed-228:ed;T[i]={b:[x0,ys[m]-TH/2,x0+228,ys[m]+TH/2],e:[ed,ys[m]]}})}crowded=R.length>24}
 else{font(x,26);const w=R.map(r=>x.measureText(r.n).width+24+NB),z=placeTags(pts,w,TH,[X0+20,Y0+16,X0+W-20,Y0+H-24],[key],soft,[view,W,H,R.map(r=>r.n)].join());T=z.L;crowded=z.crowded}
 window.skiTags=T.map((t,i)=>({n:R[i].n,b:t.b,key,fr:[X0,Y0,X0+W,Y0+H]}));
 last={R,T,pts,TH,NB,clip:[X0,Y0,W,H]};if(!bare)drawTags(x,last);
 box(x,kx-18,ky-120,420,128,8,'#fff');txt(x,'Most likely snowfall, inches',kx,ky-99,26,NAVY);txt(x,'WPC 50th percentile',kx,ky-72,21,'#3C5A80',{w:500});SHADES.forEach((s,i)=>{x.fillStyle=s;x.fillRect(kx+i*32,ky-54,31,24);txt(x,LEVELS[i]+(i===11?'+':''),kx+i*32,ky-11,20,NAVY,{a:'center'})});
 x.restore()}
/* ---------- the list of ranges, laid out 830 wide and scaled to fit ---------- */
function drawList(c,X0,Y0,W,H,sub){const x=c.getContext('2d'),k=W/830,h=H/k,R=shown();x.save();x.translate(X0,Y0);x.scale(k,k);x.fillStyle=LK.field;x.fillRect(0,0,830,h);
 txt(x,'How much could each mountain get?',40,42,38,'#fff',{w:800});txt(x,sub,40,83,27,ICE,{w:500});const ky=150;box(x,240,ky-9,320,18,9,BLUE);box(x,349,ky-17,46,34,7,'#fff');txt(x,'Low end (10%)',228,ky,23,ICE,{a:'right'});txt(x,'High end (90%)',572,ky,23,ICE);txt(x,'Most likely (50%)',372,ky-31,23,'#fff',{w:800,a:'center'});
 const S=[...new Set(R.map(r=>r.st))],top=ky+34,bot=h-92,gap=9,rh=Math.min(74,(bot-top-gap*(S.length-1))/Math.max(1,R.length)),z=Math.min(1,rh/36),A=356,Z=696;let mx=Math.max(4,...R.map(r=>r.b));const step=[1,2,3,4,6,12,24].find(s=>mx/s<=6)||24;mx=Math.ceil(mx/step)*step;const sx=v=>A+(Z-A)*v/mx,end=top+rh*R.length+gap*(S.length-1);
 for(let t=0;t<=mx;t+=step){x.strokeStyle='rgba(120,160,215,.28)';x.lineWidth=2;x.beginPath();x.moveTo(sx(t),top);x.lineTo(sx(t),end);x.stroke();txt(x,t+'"',sx(t),end+18,22,ICE,{w:500,a:'center'})}
 let y=top,no=0;S.forEach((s,n)=>{if(n){x.strokeStyle='#3A5F93';x.lineWidth=2;x.beginPath();x.moveTo(40,y-gap/2);x.lineTo(734,y-gap/2);x.stroke()}for(const r of R.filter(q=>q.st===s)){const Y=y+rh/2,pp=pop(no++,1.6);y+=rh;if(!pp)continue;const e=MO.ease(pp),m=sx(r.m),a=m+(sx(r.a)-m)*e,b=m+(sx(r.b)-m)*e;x.save();x.globalAlpha=Math.min(1,pp*2);txt(x,r.n,40,Y,27*z,'#fff',{max:218});txt(x,s,288,Y,20*z,'#9CC0E8',{w:500,a:'right'});box(x,a,Y-9*z,Math.max(b-a,2),18*z,9,BLUE);box(x,m-20,Y-16*z,40,32*z,7,'#fff',LK.field,2);txt(x,inches(r.m),m,Y,28*z,NAVY,{w:800,a:'center'});txt(x,inches(r.a),Math.min(a,m-20)-7,Y,23*z,ICE,{a:'right'});txt(x,inches(r.b),Math.max(b,m+20)+7,Y,23*z,ICE);x.restore()}y+=gap});
 txt(x,'Source: NWS Weather Prediction Center, issued '+issued(),40,h-43,21,'#9CC0E8',{w:500,max:750});x.restore()}
const autoT=()=>'Ski area snowfall',autoS=()=>`${P.views[view].title}, ${when()}`;
function banner(x,Y,W,H,tv){if(ban!=='on')return;const T=($('t1').value.trim()||autoT()).toUpperCase(),S=($('t2').value.trim()||autoS()).toUpperCase(),im=logos[look],lh=tv?118:112,lw=lh*im.width/im.height,o={w:500,f:GF};x.fillStyle='#fff';x.fillRect(0,Y,W,H);
 if(tv){x.drawImage(im,48,16,lw,lh);const X=92+lw;txt(x,T,X,56,74,LK.title,{...o,max:1872-X});txt(x,S,X,115,40,'#3c4557',{...o,max:1872-X})}else{x.drawImage(im,W-44-lw,Y+(H-lh)/2,lw,lh);const m=W-118-lw;txt(x,T,44,Y+76,74,LK.title,{...o,max:m});txt(x,S,44,Y+138,38,'#3c4557',{...o,max:m})}}
function paint(sz=size,pt=part,bare=false){const[W,H]=SIZE[sz],c=cv(W,H),x=c.getContext('2d');if(sz==='tv'){drawMap(c,0,150,1090,930,bare);drawList(c,1090,150,830,930,ban==='on'?when():autoS());banner(x,0,W,150,1)}
 else{const y=sz==='story'?250:0;x.fillStyle=LK.field;if(sz==='story'){x.fillRect(0,0,W,250);x.fillRect(0,440,W,H-440)}else x.fillRect(0,190,W,H-190);const Y=y+190;if(pt==='map'){const h=sz==='story'?1120:1090;drawMap(c,0,Y,W,h,bare);txt(x,'Source: NWS Weather Prediction Center, issued '+issued(),44,Y+h+(sz==='story'?40:36),28,ICE,{w:500,max:W-88})}else drawList(c,0,Y,W,sz==='story'?1200:H-Y,ban==='on'?'48-hour snowfall':autoS());banner(x,y,W,190,0)}
 if(D.sample){x.save();x.fillStyle='#ffb400';const X=sz==='tv'?545:540,Y=sz==='tv'?178:sz==='feed'?218:468;if(pt==='map'||sz==='tv'){x.fillRect(X-210,Y-20,420,40);txt(x,'SAMPLE DATA, NOT A FORECAST',X,Y,28,NAVY,{a:'center'})}else{x.fillRect(660,Y-20,400,40);txt(x,'SAMPLE DATA, NOT A FORECAST',860,Y,26,NAVY,{a:'center'})}x.restore()}return c}
const blob=c=>{const d=atob(c.toDataURL('image/png').split(',')[1]),u=new Uint8Array(d.length);for(let i=0;i<d.length;i++)u[i]=d.charCodeAt(i);return new Blob([u],{type:'image/png'})};
const fname=(s=size,p=part,v=view)=>`Ski snow ${P.views[v].title} ${when()} ${NAME[s]}${s==='tv'?'':p==='map'?' map':' list'}.png`.replace(/[^\w .-]/g,'');
function draw(){stopShow();const b=blob(paint());if(cur)URL.revokeObjectURL(cur.u);cur={b,u:URL.createObjectURL(b),n:fname()};$('pic').src=cur.u;$('pic').alt=`${autoT()}, ${autoS()}. `+shown().map(r=>`${r.n} ${inches(r.a)} to ${inches(r.b)}, most likely ${inches(r.m)}`).join('; ');say(crowded?'The names are crowded in this view. Check the map, or untick a mountain below.':'')}
async function put(b,n){const u=URL.createObjectURL(b),l=document.createElement('a');l.href=u;l.download=n;document.body.append(l);l.click();l.remove();setTimeout(()=>URL.revokeObjectURL(u),6e4)}
const press=(id,v)=>$(id).querySelectorAll('button').forEach(q=>q.setAttribute('aria-pressed',q.dataset.v===String(v)));
/* ---------- animation: names and numbers popping on, with the list filling in alongside ---------- */
let fmtA='mp4',showing=null;
function clipOf(){const [w,h]=SIZE[size],R=shown(),T=MO.timeline(R.map((r,i)=>({i,len:1.6}))),set=t=>{AN=i=>T.p(i,t)},tv=size==='tv',list=!tv&&part==='list',base=paint(size,part,true),L=last,y=size==='story'?440:190,dur=T.end+3;
 return {w,h,dur,draw:(x,t)=>{x.globalAlpha=1;x.clearRect(0,0,w,h);if(ban==='off'){x.fillStyle='#fff';x.fillRect(0,0,w,h)}x.drawImage(base,0,0);set(t);try{if(tv)drawList(x.canvas,1090,150,830,930,ban==='on'?when():autoS());if(list){drawList(x.canvas,0,y,w,size==='story'?1200:h-y,ban==='on'?'48-hour snowfall':autoS())}else drawTags(x,L)}finally{AN=null}}}}
window.skiFilm=(f='mp4')=>MO.save(clipOf(),f);
const stopShow=()=>{if(showing){showing.stop();showing=null}$('play').hidden=true;$('pic').hidden=false};
$('see').onclick=async()=>{stopShow();const c=clipOf();$('play').hidden=false;$('pic').hidden=true;const p=showing=MO.play($('play'),c);await p.done;if(showing===p)stopShow()};
$('vid').onclick=async()=>{const B=['vid','see'].map($);B.forEach(q=>q.disabled=true);try{const v=await MO.save(clipOf(),fmtA,p=>say(`Making the ${fmtA==='gif'?'GIF':'video'}: ${Math.round(p*100)}%`)),ext=v.type.includes('gif')?'.gif':v.type.includes('mp4')?'.mp4':'.webm';await put(v,fname().replace('.png',' pop'+ext));say(`Saved the ${ext==='.gif'?'GIF':'video'}, ${(v.size/1e6).toFixed(1)} MB.`)}catch(e){console.error(e);say('This browser could not save the animation. Try Chrome or Edge.')}B.forEach(q=>q.disabled=false)};
function table(){const on=new Set(shown().map(r=>r.n)),R=D.periods[per].rows,f=v=>v==null?'–':v.toFixed(1)+'"';$('tb').innerHTML=near().map((n,i)=>{const r=R[n];return `<tr><td class="name"><label><input type="checkbox" data-n="${esc(n)}" ${on.has(n)?'checked':''}>${esc(n)}, ${P.places[n][0]}</label></td><td>${f(r[0])}</td><td><b>${f(r[1])}</b></td><td>${f(r[2])}</td><td>${f(r[3])}</td></tr>`}).join('')}
function all(){press('view',view);press('per',per);press('size',size);press('part',part);press('ban',ban);press('fmtA',fmtA);press('look',look);$('partW').hidden=size==='tv';$('tW').hidden=ban!=='on';$('t1').placeholder=autoT();$('t2').placeholder=autoS();table();draw()}
const tap=(id,f)=>$(id).addEventListener('click',e=>{const q=e.target.closest('button');if(q&&D){f(q.dataset.v);all()}});
const setLook=v=>{look=v;LK=C.looks[v];document.documentElement.dataset.look=v;$('logo').src=LK.logo};
tap('view',v=>view=v);tap('per',v=>per=+v);tap('size',v=>size=v);tap('part',v=>part=v);tap('ban',v=>ban=v);tap('fmtA',v=>fmtA=v);tap('look',v=>{setLook(v);try{localStorage.setItem('mc-look',v)}catch(e){}});
let tm;for(const i of['t1','t2'])$(i).oninput=()=>{clearTimeout(tm);tm=setTimeout(draw,200)};
const keep=()=>{try{localStorage.setItem('cbs-ski',JSON.stringify(pick))}catch(e){}};
$('tb').addEventListener('change',e=>{const n=e.target.dataset.n,s=new Set(shown().map(r=>r.n));e.target.checked?s.add(n):s.delete(n);if(!s.size){e.target.checked=true;say('Keep at least one mountain.');return}pick[view]=[...s];keep();draw()});
$('reset').onclick=()=>{delete pick[view];keep();all()};
$('save').onclick=()=>cur&&put(cur.b,cur.n).then(()=>say('Saved '+cur.n));
$('copy').onclick=()=>navigator.clipboard.write([new ClipboardItem({'image/png':cur.b})]).then(()=>say('Copied.'),()=>say('This browser did not allow the copy.'));
$('five').onclick=async()=>{const v0=view;for(const v in P.views){view=v;await put(blob(paint()),fname());await new Promise(r=>setTimeout(r,400))}view=v0;all();say('Saved all five views.')};
$('csv').onclick=()=>{const p=D.periods[per],q=s=>`"${s}"`;put(new Blob([['mountain,state,p10_in,p50_in,p90_in,nws_official_in',...Object.entries(p.rows).map(([n,r])=>[q(n),P.places[n]?.[0]||'',...r.map(v=>v??'')].join())].join('\n')],{type:'text/csv'}),'ski_snow.csv')};
(async()=>{const J=async u=>{const r=await fetch(u,{cache:'no-store'});if(!r.ok)throw Error(u);return r.json()};[D,P,M]=await Promise.all([J('ski.json'),J('ski-settings.json'),J('ski-map.json')]);V=await window.Blend.unpack(D);
 await Promise.all(Object.entries(C.looks).map(([k,l])=>new Promise((q,n)=>{const i=new Image;i.onload=()=>{logos[k]=i;q()};i.onerror=n;i.src=l.logo})));setLook(look);await Promise.all(['500 40px NextGraphics','500 20px "Barlow Semi Condensed"','700 20px "Barlow Semi Condensed"','800 20px "Barlow Semi Condensed"'].map(f=>document.fonts.load(f).catch(()=>{})));
 const now=Date.now(),old=now-Date.parse(D.periods[0].issued)>18*36e5&&!D.sample;per=D.periods.map((p,i)=>[Math.abs(Date.parse(p.start)-now),i]).sort((a,b)=>a[0]-b[0])[0][1];if(D.sample)per=0;
 $('sample').hidden=!D.sample;$('upd').textContent=D.sample?'Sample data':`WPC forecast issued ${issued()}${old?'. This is more than 18 hours old.':''}`;$('view').innerHTML=Object.entries(P.views).map(([k,v])=>`<button data-v="${k}">${esc(v.title)}</button>`).join('');$('per').innerHTML=D.periods.map((p,i)=>`<button data-v="${i}">${esc(clock(p.start)+' to '+clock(p.end))}</button>`).join('');all();window.ready=1})().catch(e=>{console.error(e);$('upd').textContent='The WPC snow forecast did not load. It is tried again at each update.';$('main').hidden=true});
}
