/* Blend math. No page code in here, so it can be tested alone (tools/test_blend.mjs). */
(function(root){
const NOVAL=65535;
/* data.json: {t0, hours, models:[{name,run,n,grid:{lon0,lat0,d,nx,ny},steps,at}], deflate}. Values are hundredths of an inch per 6 hours,
   order [snow|precip][member][step][point], low bytes first then high bytes. */
async function unpack(j){const z=Uint8Array.from(atob(j.deflate),c=>c.charCodeAt(0)),u=new Uint8Array(await new Response(new Blob([z]).stream().pipeThrough(new DecompressionStream('deflate'))).arrayBuffer()),n=u.length/2,V=new Uint16Array(n);for(let i=0;i<n;i++)V[i]=u[i]|u[i+n]<<8;return V}
const tier=(D,C,s)=>C.tiers.findIndex(t=>(s+1)*6-D.lag<=t.upTo);
/* first listed run that reaches step s: {m: model, e: single member or null} */
function pick(D,L,s){for(const q of L){const[n,e]=q.split('#'),m=D.models.find(x=>x.name===n);if(m&&s<m.steps)return {m,e:e==null?null:+e}}return null}
/* who is in the blend at step s, and their share. For snowfall, a model that is not used for snow hands its share to the next best one that reaches step s */
function row(D,C,s,use,custom,snow){const t=tier(D,C,s),w={...(custom?.[t]||C.tiers[t].w)};if(snow)for(const[x,L]of Object.entries(C.notForSnow||{}))if(x in w){const k=L.find(k=>pick(D,C.sources[k][use],s));if(k)w[k]=(w[k]||0)+w[x];delete w[x]}const l=Object.keys(w).filter(k=>w[k]>0).map(k=>({k,w:w[k],r:pick(D,C.sources[k][use],s)})).filter(x=>x.r),T=l.reduce((q,x)=>q+x.w,0);return {t,list:l.map(x=>({...x,w:x.w/T}))}}
/* amounts: runs of steps that share the same blend, so each piece of the period uses its own weights */
function pieces(D,C,a,b,custom,snow){const o=[];for(let s=a;s<=b;s++){const r=row(D,C,s,'amount',custom,snow),id=r.t+r.list.map(x=>x.r.m.name).join(),q=o[o.length-1];if(q&&q.id===id)q.b=s;else o.push({id,a:s,b:s,t:r.t,list:r.list})}return o}
/* each member's total at each grid point */
function totals(V,m,v,a,b,only=null){const np=m.grid.nx*m.grid.ny,out=[];for(let e=only??0;e<(only==null?m.n:only+1);e++){const f=new Float32Array(np);for(let s=a;s<=b;s++){const o=m.at+((v*m.n+e)*m.steps+s)*np;for(let p=0;p<np;p++)f[p]+=V[o+p]===NOVAL?NaN:V[o+p]}for(let p=0;p<np;p++)f[p]/=100;out.push(f)}return out}
/* wind: each member's strongest 6 hours in the period, in mph */
function peaks(V,m,v,a,b,only=null){const np=m.grid.nx*m.grid.ny,out=[];for(let e=only??0;e<(only==null?m.n:only+1);e++){const f=new Float32Array(np);for(let s=a;s<=b;s++){const o=m.at+((v*m.n+e)*m.steps+s)*np;for(let p=0;p<np;p++)if(V[o+p]>f[p])f[p]=V[o+p]}out.push(f)}return out}
const mean=T=>{const f=new Float32Array(T[0].length);for(const t of T)for(let p=0;p<f.length;p++)f[p]+=t[p]/T.length;return f};
const odds=(T,th)=>{const f=new Float32Array(T[0].length);for(const t of T)for(let p=0;p<f.length;p++)if(t[p]>=th-.005)f[p]+=100/T.length;return f};
/* share of land around a point, from geo.json */
function landAt(L,lon,lat){const i=Math.max(0,Math.min(L.nx-1,Math.round((lon-L.lon0)/L.d))),j=Math.max(0,Math.min(L.ny-1,Math.round((lat-L.lat0)/L.d)));return L.f[j*L.nx+i]}
/* bilinear. Coarse grids lean on land points, so coastal towns do not read open water */
function at(f,g,lon,lat,L){const x=Math.max(0,Math.min(g.nx-1.001,(lon-g.lon0)/g.d)),y=Math.max(0,Math.min(g.ny-1.001,(lat-g.lat0)/g.d)),i=x|0,j=y|0,u=x-i,w=y-j;let s=0,t=0;for(const[a,b,c]of[[i,j,(1-u)*(1-w)],[i+1,j,u*(1-w)],[i,j+1,(1-u)*w],[i+1,j+1,u*w]]){const z=c*(L&&g.d>.1?landAt(L,g.lon0+a*g.d,g.lat0+b*g.d):1);s+=z*f[b*g.nx+a];t+=z}return t?s/t:0}
/* weighted percentile of [value,weight] */
function pct(P,q){const s=[...P].sort((a,b)=>a[0]-b[0]),T=s.reduce((t,x)=>t+x[1],0);let c=0;for(const x of s){c+=x[1];if(c>=q*T-1e-9)return x[0]}return s.length?s[s.length-1][0]:null}
/* ---------- snow ratio from the soundings (ratio.json, made by tools/ratio.py) ----------
   r: a model's own inches of snow per inch of water, d: what the dendrite growth supports. Near-melting snow (r of 5 or less) keeps its own ratio. The same as mix() in ratio.py */
const mix=(r,d)=>{if(!(d>0)||!(r>0))return r;const w=Math.max(0,Math.min(1,(r-5)/5));return Math.exp((1-w)*Math.log(r)+w*Math.log(d))};
/* these only give water that falls as snow, counted at 10 to 1, so their own ratio comes from the temperature instead */
const TEN=new Set(['EPS','AIFS','AIFSENS','GFS','GEFS','AIGFS','AIGEFS']);
/* a copy of the model numbers with the snow changed. RT, RV: ratio.json and its numbers */
function fluffy(D,V,RT,RV){const o=V.slice(),g=RT.grid,gn=g.nx*g.ny;for(const m of D.models){const q=m.grid,np=q.nx*q.ny,I=new Int32Array(np),ten=TEN.has(m.name);for(let p=0;p<np;p++){const i=Math.round((q.lon0+p%q.nx*q.d-g.lon0)/g.d),j=Math.round((q.lat0+(p/q.nx|0)*q.d-g.lat0)/g.d);I[p]=Math.max(0,Math.min(g.ny-1,j))*g.nx+Math.max(0,Math.min(g.nx-1,i))}
 for(let s=0;s<Math.min(RT.steps,m.steps);s++)for(let e=0;e<m.n;e++){const a=m.at+(e*m.steps+s)*np,b=m.at+((m.n+e)*m.steps+s)*np;for(let p=0;p<np;p++){const S=V[a+p],P=V[b+p];if(!S||!P||S===NOVAL||P===NOVAL)continue;const d=RV[s*gn+I[p]]/100,k=RV[(RT.steps+s)*gn+I[p]]/100;if(!(d>0))continue;const r=S/P*(ten&&k>0?k/10:1);o[a+p]=Math.min(65000,Math.round(P*mix(r,d)))}}}return o}
root.Blend={mix,fluffy,unpack,tier,pick,row,pieces,totals,peaks,mean,odds,at,pct,landAt};
})(typeof window==='undefined'?globalThis:window);
