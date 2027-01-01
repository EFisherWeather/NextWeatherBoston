/* Turns a drawing into a short MP4 or GIF, or plays it on the page. Used by the model center and the ski page.
   A clip is {w, h, dur (seconds), draw(ctx, seconds)}. */
(function(){
const wait=()=>new Promise(r=>setTimeout(r)),clamp=v=>Math.max(0,Math.min(1,v));
/* ---------- things popping on ---------- */
const back=p=>1+2.2*(p-1)**3+1.2*(p-1)**2,ease=p=>1-(1-p)**3;
/* draw something growing out of its own middle, a touch past full size and back */
function popAt(x,cx,cy,p,f){if(p<=0)return;if(p>=1){f();return}x.save();x.globalAlpha*=clamp(p*3);x.translate(cx,cy);const s=Math.max(.01,back(p));x.scale(s,s);x.translate(-cx,-cy);f();x.restore()}
/* when each item starts. items: [{i, len}], len in units of one pop. Item 99 is always last */
function timeline(items,first=.5,each=.4,total=2.8){const L=[...items].sort((a,b)=>a.i-b.i),n=L.length,step=n<6?.45:Math.min(.2,total/n),at=new Map();let t=first,end=first;for(const q of L){if(q.i===99)t=Math.max(t,end);at.set(q.i,[t,each*q.len]);end=Math.max(end,t+each*q.len);t+=q.len>3?each*q.len:step}return {end,p:(i,s)=>{const q=at.get(i);return q?clamp((s-q[0])/q[1]):1}}}
/* ---------- MP4: H.264 at an even 30 frames a second ---------- */
const FPS=30,u32=n=>[n>>>24&255,n>>>16&255,n>>>8&255,n&255],u16=n=>[n>>>8&255,n&255],str=s=>[...s].map(c=>c.charCodeAt(0));
function box(type,...parts){let n=8;const P=parts.map(p=>p instanceof Uint8Array?p:Uint8Array.from(p));for(const p of P)n+=p.length;const o=new Uint8Array(n);o.set(u32(n));o.set(str(type),4);let k=8;for(const p of P){o.set(p,k);k+=p.length}return o}
function mux(S,w,h,avcC,cs){const n=S.length,ts=15360,d=ts/FPS,mat=[...u32(65536),...u32(0),...u32(0),...u32(0),...u32(65536),...u32(0),...u32(0),...u32(0),...u32(0x40000000)],Z=k=>Array(k).fill(0);
 const order=S.map((s,i)=>s.pts-i),shift=-Math.min(0,...order),late=order.some(v=>v!==0);
 const colr=cs?[box('colr',str('nclx'),u16(1),u16(cs.transfer==='iec61966-2-1'?13:1),u16(cs.matrix==='smpte170m'||cs.matrix==='bt470bg'?6:1),[cs.fullRange?128:0])]:[];
 const avc1=box('avc1',Z(6),u16(1),Z(16),u16(w),u16(h),u32(0x480000),u32(0x480000),Z(4),u16(1),Z(32),u16(24),[255,255],box('avcC',avcC),...colr),ftyp=box('ftyp',str('isom'),u32(512),str('isomiso2avc1mp41'));
 const moov=off=>box('moov',box('mvhd',Z(12),u32(1000),u32(Math.round(n/FPS*1000)),u32(65536),u16(256),Z(10),mat,Z(24),u32(2)),box('trak',box('tkhd',[0,0,0,3],Z(8),u32(1),Z(4),u32(Math.round(n/FPS*1000)),Z(16),mat,u32(w*65536),u32(h*65536)),
  ...(shift?[box('edts',box('elst',Z(4),u32(1),u32(Math.round(n/FPS*1000)),u32(shift*d),u32(65536)))]:[]),
  box('mdia',box('mdhd',Z(12),u32(ts),u32(n*d),u16(0x55c4),Z(2)),box('hdlr',Z(8),str('vide'),Z(12),str('Video'),[0]),box('minf',box('vmhd',[0,0,0,1],Z(8)),box('dinf',box('dref',Z(4),u32(1),box('url ',[0,0,0,1]))),
   box('stbl',box('stsd',Z(4),u32(1),avc1),box('stts',Z(4),u32(1),u32(n),u32(d)),...(late?[box('ctts',Z(4),u32(n),Uint8Array.from(S.flatMap((s,i)=>[...u32(1),...u32((s.pts-i+shift)*d)])))]:[]),box('stss',Z(4),u32(S.filter(s=>s.key).length),Uint8Array.from(S.flatMap((s,i)=>s.key?u32(i+1):[]))),box('stsc',Z(4),u32(1),u32(1),u32(n),u32(1)),box('stsz',Z(8),u32(n),Uint8Array.from(S.flatMap(s=>u32(s.data.length)))),box('stco',Z(4),u32(1),u32(off)))))));
 const m=moov(0).length,size=S.reduce((t,s)=>t+s.data.length,8);return new Blob([ftyp,moov(ftyp.length+m+8),Uint8Array.from([...u32(size),...str('mdat')]),...S.map(s=>s.data)],{type:'video/mp4'})}
/* broadcast color: BT.709, video range (16 to 235), so editing systems show the same blues and reds */
function yuv(d,w,h,o){const n=w*h,c=n>>2,W=w>>1;for(let y=0;y<h;y+=2)for(let x=0;x<w;x+=2){let r=0,g=0,b=0;for(let k=0;k<4;k++){const p=(y+(k>>1))*w+x+(k&1),i=p*4,R=d[i],G=d[i+1],B=d[i+2];r+=R;g+=G;b+=B;o[p]=(R*11966+G*40254+B*4064+1081344)>>16}const q=(y>>1)*W+(x>>1);o[n+q]=(-r*6596-g*22189+b*28784+33685504)>>18;o[n+c+q]=(r*28784-g*26145-b*2639+33685504)>>18}return o}
const canvas=(w,h)=>{const c=document.createElement('canvas');c.width=w;c.height=h;return c};
async function mp4(clip,tell){const {w,h,dur,draw}=clip,cfg={codec:'avc1.640028',width:w,height:h,framerate:FPS,bitrate:8e6,latencyMode:'quality',avc:{format:'avc'}};
 if(!window.VideoEncoder||!(await VideoEncoder.isConfigSupported(cfg)).supported)return recorded(clip,tell);
 const c=canvas(w,h),x=c.getContext('2d',{willReadFrequently:true}),Y=new Uint8Array(w*h*3/2),S=[],n=Math.round(dur*FPS);let C=null,cs=null,bad=null;const enc=new VideoEncoder({output:(k,m)=>{if(m&&m.decoderConfig){C=new Uint8Array(m.decoderConfig.description.slice?m.decoderConfig.description.slice(0):m.decoderConfig.description);cs=m.decoderConfig.colorSpace}const data=new Uint8Array(k.byteLength);k.copyTo(data);S.push({data,key:k.type==='key',pts:Math.round(k.timestamp*FPS/1e6)})},error:e=>{bad=e}});enc.configure(cfg);
 for(let i=0;i<n;i++){if(bad)throw bad;draw(x,i/FPS);yuv(x.getImageData(0,0,w,h).data,w,h,Y);const f=new VideoFrame(Y,{format:'I420',codedWidth:w,codedHeight:h,colorSpace:{primaries:'bt709',transfer:'bt709',matrix:'bt709',fullRange:false},timestamp:Math.round(i*1e6/FPS),duration:Math.round(1e6/FPS)});enc.encode(f,{keyFrame:i%60===0});f.close();if(i%6===5||enc.encodeQueueSize>8){tell(i/n);do await wait();while(enc.encodeQueueSize>8&&!bad)}}
 await enc.flush();enc.close();if(bad)throw bad;return mux(S,w,h,C,cs)}
/* older browsers: record it playing */
async function recorded(clip,tell){const {w,h,dur,draw}=clip,c=canvas(w,h),x=c.getContext('2d'),type=['video/mp4;codecs=avc1.640028','video/mp4','video/webm;codecs=vp9','video/webm'].find(t=>window.MediaRecorder&&MediaRecorder.isTypeSupported(t));if(!type)throw Error('no recorder');draw(x,0);const ch=[],r=new MediaRecorder(c.captureStream(30),{mimeType:type,videoBitsPerSecond:8e6});r.ondataavailable=e=>e.data.size&&ch.push(e.data);const done=new Promise(q=>r.onstop=q),t0=performance.now();r.start();
 await new Promise(q=>{const go=()=>{const t=(performance.now()-t0)/1000;draw(x,Math.min(t,dur));tell(t/dur);t<dur?setTimeout(go,33):q()};go()});r.stop();await done;return new Blob(ch,{type:type.split(';')[0]})}
/* ---------- GIF: smaller picture, 15 frames a second, and only what changed in each frame ---------- */
function palette(imgs){const H=new Map();for(const d of imgs)for(let i=0;i<d.length;i+=4){const k=d[i]>>3<<10|d[i+1]>>3<<5|d[i+2]>>3,q=H.get(k);if(q){q[0]++;q[1]+=d[i];q[2]+=d[i+1];q[3]+=d[i+2]}else H.set(k,[1,d[i],d[i+1],d[i+2]])}
 let B=[[...H.values()].map(q=>[q[1]/q[0],q[2]/q[0],q[3]/q[0],q[0]**.5])];const spread=b=>{let m=[0,0,0];for(let c=0;c<3;c++){let lo=255,hi=0;for(const p of b){if(p[c]<lo)lo=p[c];if(p[c]>hi)hi=p[c]}m[c]=(hi-lo)*[.8,1,.6][c]}const c=m.indexOf(Math.max(...m));return [m[c],c]};
 B=B.map(b=>({b,s:spread(b)}));while(B.length<255){let k=-1,m=0;B.forEach((q,i)=>{const v=q.b.length>1?q.s[0]*q.b.reduce((t,p)=>t+p[3],0)**.4:0;if(v>m){m=v;k=i}});if(k<0)break;const {b,s}=B[k];b.sort((p,q)=>p[s[1]]-q[s[1]]);const T=b.reduce((t,p)=>t+p[3],0);let t=0,i=0;while(i<b.length-1&&(t+=b[i][3])<T/2)i++;i=Math.max(1,Math.min(b.length-1,i));const l=b.slice(0,i),r=b.slice(i);B.splice(k,1,{b:l,s:spread(l)},{b:r,s:spread(r)})}
 return B.map(({b})=>{const T=b.reduce((t,p)=>t+p[3],0);return [0,1,2].map(c=>Math.round(b.reduce((t,p)=>t+p[c]*p[3],0)/T))})}
function lzw(px,out){const CL=256,EN=257;let bits=9,next=258,buf=0,nb=0,blk=[];const T=new Map(),put=c=>{buf|=c<<nb;nb+=bits;while(nb>=8){blk.push(buf&255);buf>>>=8;nb-=8;if(blk.length===255){out.push(255,...blk);blk=[]}}};out.push(8);put(CL);let p=px[0];for(let i=1;i<px.length;i++){const k=p<<8|px[i],q=T.get(k);if(q!==undefined){p=q;continue}put(p);if(next<4096){T.set(k,next++);if(next>1<<bits&&bits<12)bits++}else{put(CL);T.clear();next=258;bits=9}p=px[i]}put(p);if(next<4096&&next+1>1<<bits&&bits<12)bits++;put(EN);if(nb)blk.push(buf&255);if(blk.length)out.push(blk.length,...blk);out.push(0)}
async function gif(clip,tell){const k=clip.w>clip.h?.5:clip.h>1500?.5:2/3,w=Math.round(clip.w*k),h=Math.round(clip.h*k),big=canvas(clip.w,clip.h),bx=big.getContext('2d'),c=canvas(w,h),x=c.getContext('2d',{willReadFrequently:true}),F=clip.fps||15,n=Math.round(clip.dur*F);x.imageSmoothingQuality='high';
 const at=t=>{clip.draw(bx,t);x.globalAlpha=1;x.drawImage(big,0,0,w,h);return x.getImageData(0,0,w,h).data};const P=palette([at(0),at(clip.dur*.35),at(clip.dur)]),near=new Int16Array(1<<18).fill(-1),TR=255;
 const look=(r,g,b)=>{const q=r>>2<<12|g>>2<<6|b>>2;let v=near[q];if(v<0){let m=1e9;for(let i=0;i<P.length;i++){const p=P[i],d=(p[0]-r)**2*.3+(p[1]-g)**2*.59+(p[2]-b)**2*.2;if(d<m){m=d;v=i}}near[q]=v}return v};
 const out=[...str('GIF89a'),w&255,w>>8,h&255,h>>8,0xF7,0,0];for(let i=0;i<256;i++)out.push(...(P[i]||[0,0,0]));out.push(0x21,0xFF,11,...str('NETSCAPE2.0'),3,1,0,0,0);
 const chunks=[];let prev=null,pend=null,done=0;const flush=()=>{if(!pend)return;const D=Math.min(65535,Math.round((done+pend.ticks)*100/F)-Math.round(done*100/F)),{X,Y,W,H,px}=pend,o=[0x21,0xF9,4,5,D&255,D>>8,TR,0,0x2C,X&255,X>>8,Y&255,Y>>8,W&255,W>>8,H&255,H>>8,0];lzw(px,o);chunks.push(Uint8Array.from(o));done+=pend.ticks};
 for(let i=0;i<n;i++){const d=at(i/F),cur=new Uint8Array(w*h);for(let j=0,q=0;j<cur.length;j++,q+=4)cur[j]=look(d[q],d[q+1],d[q+2]);let X=0,Y=0,W=w,H=h,px=cur;
  if(prev){let a=w,b=h,e=-1,f=-1;for(let y=0;y<h;y++)for(let z=0;z<w;z++)if(cur[y*w+z]!==prev[y*w+z]){if(z<a)a=z;if(z>e)e=z;if(y<b)b=y;if(y>f)f=y}if(e<0){pend.ticks++;tell(i/n);if(i%4===3)await wait();continue}X=a;Y=b;W=e-a+1;H=f-b+1;px=new Uint8Array(W*H);for(let y=0;y<H;y++)for(let z=0;z<W;z++){const q=(y+Y)*w+z+X;px[y*W+z]=cur[q]===prev[q]?TR:cur[q]}}
  flush();pend={X,Y,W,H,px,ticks:1};prev=cur;tell(i/n);await wait()}
 flush();return new Blob([Uint8Array.from(out),...chunks,Uint8Array.from([0x3B])],{type:'image/gif'})}
/* plays once in a canvas on the page. stop() ends it early */
function play(cv,clip){cv.width=clip.w;cv.height=clip.h;const x=cv.getContext('2d'),t0=performance.now();let on=true;const done=new Promise(q=>{const go=()=>{if(!on)return q();const t=(performance.now()-t0)/1000;clip.draw(x,Math.min(t,clip.dur));t<clip.dur?requestAnimationFrame(go):q()};go()});return {done,stop:()=>{on=false}}}
window.Motion={popAt,ease,timeline,canvas,play,save:(clip,kind,tell=()=>{})=>kind==='gif'?gif(clip,tell):mp4(clip,tell)};
})();
