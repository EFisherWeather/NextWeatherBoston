/* New England Climatology page. The statistics views come from the New England Temperature Dashboard, the calendar from New England Record Temperatures. */
const MONTHS=["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
let CITIES=CLIMATE;
const O_=["boston","blue_hill","worcester","providence","hartford","manchester","concord","mt_washington","burlington","portland","caribou"];
const CITY_ORDER=["boston","providence","hartford","burlington","portland","worcester","concord","blue_hill","caribou","mt_washington","manchester"].sort((a,b)=>O_.indexOf(a)-O_.indexOf(b));
const CITY_COLORS={"boston":"#1f6feb","providence":"#E24B4A","hartford":"#17a2b8","burlington":"#9B59B6","portland":"#EF9F27","worcester":"#a0592a","concord":"#e86fa6","blue_hill":"#7fb2e8","caribou":"#b3475f","mt_washington":"#7a8790","manchester":"#c9a227"};

// High thresholds: [label, value, dir]
const HIGH_THRESH_ABOVE=[[0,10],[10,10],[20,20],[32,32],[40,40],[50,50],[60,60],[70,70],[80,80],[90,90],[100,100]];
const HIGH_THRESH_BELOW=[[32,32],[20,20],[10,10],[0,0]];
const LOW_THRESH_ABOVE=[[0,0],[10,10],[20,20],[32,32],[40,40],[50,50],[60,60],[70,70]];
const LOW_THRESH_BELOW=[[32,32],[20,20],[10,10],[0,0]];

const HIGH_STREAK_THR={1:{above:[32,40,50],below:[32,20]},2:{above:[32,40,50],below:[32,20]},3:{above:[40,50,60],below:[32]},4:{above:[50,60,70],below:[]},5:{above:[60,70,80],below:[]},6:{above:[70,80,90],below:[]},7:{above:[70,80,90],below:[]},8:{above:[70,80,90],below:[]},9:{above:[60,70,80],below:[]},10:{above:[50,60,70,80],below:[]},11:{above:[40,50,60,70],below:[]},12:{above:[32,40,50,60],below:[32,20]}};
const LOW_STREAK_THR={1:{above:[10,20,32],below:[32,20,10]},2:{above:[10,20,32],below:[32,20,10]},3:{above:[20,32,40],below:[32,20]},4:{above:[32,40,50],below:[32]},5:{above:[40,50,60],below:[]},6:{above:[50,60,70],below:[]},7:{above:[60,70],below:[]},8:{above:[60,70],below:[]},9:{above:[50,60],below:[]},10:{above:[40,50,60],below:[]},11:{above:[32,40,50],below:[32]},12:{above:[10,20,32,40],below:[32,20,10]}};

const HIGH_AC={10:"#042C53",20:"#185FA5",32:"#378ADD",40:"#85B7EB",50:"#E8C33C",60:"#EF9F27",70:"#D85A30",80:"#E24B4A",90:"#A32D2D",100:"#501313"};
const HIGH_BC={32:"#85B7EB",20:"#378ADD",10:"#185FA5",0:"#042C53"};
const LOW_AC={0:"#042C53",10:"#185FA5",20:"#378ADD",32:"#85B7EB",40:"#E8C33C",50:"#EF9F27",60:"#D85A30",70:"#E24B4A"};
const LOW_BC={32:"#85B7EB",20:"#378ADD",10:"#185FA5",0:"#042C53"};
const NORM_COLORS=["#85B7EB","#378ADD","#185FA5","#E24B4A"];
const PIE_COLORS={"<0":"#042C53","0s":"#0C447C","10s":"#185FA5","20s":"#378ADD","30s":"#85B7EB","40s":"#BBD9F2","50s":"#E8C33C","60s":"#EF9F27","70s":"#D85A30","80s":"#E24B4A","90s":"#A32D2D","100+":"#501313","80+":"#E24B4A"};

let selCity="boston", selHL="high", selMonth=new Date().getMonth()+1, selView="thresholds";
let selThresh=70, selThreshDir="above";
let selStreakType="above", selStreakVal=70;
let selCompareMetric="mean_high";
const CH={};

function gc(){return"rgba(128,140,145,0.22)"} function tc(){return dark()?"#a9c0c6":"#47606b"}
function dark(){const t=document.documentElement.dataset.theme;return t?t==="dark":matchMedia("(prefers-color-scheme:dark)").matches}
function dc(id){if(CH[id]){CH[id].destroy();delete CH[id];}}
function cdata(){return CITIES[selCity]}
function mdata(){return selHL==="high"?cdata().high[String(selMonth)]:cdata().low[String(selMonth)];}
function acol(t){return selHL==="high"?(HIGH_AC[t]||"#888"):(LOW_AC[t]||"#888");}
function bcol(t){return selHL==="high"?(HIGH_BC[t]||"#378ADD"):(LOW_BC[t]||"#378ADD");}
function streakThr(){return selHL==="high"?HIGH_STREAK_THR:LOW_STREAK_THR;}
function streakData(){return selHL==="high"?cdata().high_streaks:cdata().low_streaks;}

// ── Month buttons ──────────────────────────────────────────────────────────
function buildMonthBtns(id){
  const c=document.getElementById(id);c.innerHTML="";
  MONTHS.forEach((m,i)=>{
    const b=document.createElement("button");
    b.className="month-btn";b.setAttribute("aria-pressed",i+1===selMonth);
    b.textContent=m;b.onclick=()=>{selMonth=i+1;monthPicked();};
    c.appendChild(b);
  });
}
function refreshMonthBtns(){
  ["mb1","mb2","mb3"].forEach(id=>{
    document.querySelectorAll("#"+id+" .month-btn").forEach((b,i)=>b.setAttribute("aria-pressed",i+1===selMonth));
  });
}

// ── Stat cards ─────────────────────────────────────────────────────────────
function buildStats(){
  const d=mdata();
  const isH=selHL==="high";
  const rows=isH?
    [["Avg high (1991–2020)",((cdata().high_normals["1991–2020"]||{})[String(selMonth)]||d.mean).toFixed(1)+"°F"],["Median",d.median+"°F"],["Record high",d.max+"°F"],["Record low",d.min+"°F"],["10th pct",d.pct10+"°F"],["25th pct",d.pct25+"°F"],["75th pct",d.pct75+"°F"],["90th pct",d.pct90+"°F"]]:
    [["Avg low (1991–2020)",((cdata().low_normals["1991–2020"]||{})[String(selMonth)]||d.mean).toFixed(1)+"°F"],["Median",d.median+"°F"],["Record warm low",d.max+"°F"],["Record cold low",d.min+"°F"],["10th pct",d.pct10+"°F"],["25th pct",d.pct25+"°F"],["75th pct",d.pct75+"°F"],["90th pct",d.pct90+"°F"]];
  document.getElementById("stat-cards").innerHTML=rows.map(([l,v])=>
    `<div class="stat-card"><div class="stat-label">${l}</div><div class="stat-val">${v}</div></div>`).join("");
}

// ── Threshold chart ─────────────────────────────────────────────────────────
function buildThresh(){
  dc("thresh");const d=mdata();const isH=selHL==="high";
  const thrLabels=isH?["10°F","20°F","32°F","40°F","50°F","60°F","70°F","80°F","90°F","100°F"]:
                      ["0°F","10°F","20°F","32°F","40°F","50°F","60°F","70°F"];
  document.getElementById("thresh-label").textContent=isH?
    "Chance of reaching threshold (% of days)":"Chance of low staying at or above threshold (% of nights)";
  document.getElementById("thresh-legend").innerHTML=isH?
    `<span><span class="leg-sw" style="background:#378ADD"></span>Reach or exceed</span>`:
    `<span><span class="leg-sw" style="background:#378ADD"></span>Low stays at or above</span>`;
  CH["thresh"]=new Chart(document.getElementById("thresh-chart"),{type:"bar",
    data:{labels:thrLabels,datasets:[{label:"% of days",data:d.above,backgroundColor:"#378ADD",borderRadius:3}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},
      tooltip:{callbacks:{label:ctx=>" "+ctx.parsed.y.toFixed(1)+"% of days"}}},
      scales:{x:{ticks:{autoSkip:false,color:tc(),font:{size:14}},grid:{display:false}},
              y:{min:0,max:100,ticks:{callback:v=>+v.toFixed(1)+"%",color:tc(),font:{size:14}},grid:{color:gc()}}}}});
}

// ── Dist chart ─────────────────────────────────────────────────────────────
function hcolor(s,isH){
  const n=parseInt(s);
  if(isH)return n<32?"#042C53":n<50?"#378ADD":n<70?"#E8C33C":n<80?"#EF9F27":"#E24B4A";
  return n<20?"#042C53":n<32?"#378ADD":n<50?"#85B7EB":n<60?"#E8C33C":n<70?"#EF9F27":"#E24B4A";
}
function buildDist(){
  dc("dist");const d=mdata();const isH=selHL==="high";
  CH["dist"]=new Chart(document.getElementById("dist-chart"),{type:"bar",
    data:{labels:d.hl.map(l=>l+"°"),datasets:[{label:"% of days",data:d.hv,
      backgroundColor:d.hl.map(l=>hcolor(l,isH)),borderRadius:2}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},
      tooltip:{callbacks:{label:ctx=>" "+ctx.parsed.y.toFixed(1)+"% of days"}}},
      scales:{x:{ticks:{autoSkip:true,maxRotation:45,color:tc(),font:{size:14}},grid:{display:false}},
              y:{min:0,ticks:{callback:v=>+v.toFixed(1)+"%",color:tc(),font:{size:14}},grid:{color:gc()}}}}});
}
function buildPie(){
  dc("pie");const d=mdata();
  const colors=d.pk.map(k=>PIE_COLORS[k]||"#888");
  CH["pie"]=new Chart(document.getElementById("pie-chart"),{type:"doughnut",
    data:{labels:d.pk,datasets:[{data:d.pv,backgroundColor:colors,borderWidth:1,borderColor:"rgba(128,128,128,0.2)"}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},
      tooltip:{callbacks:{label:ctx=>" "+ctx.label+": "+ctx.parsed.toFixed(1)+"%"}}}}});
  document.getElementById("pie-legend").innerHTML=d.pk.map((k,i)=>
    `<span style="display:flex;align-items:center;gap:4px;font-size:15px;color:var(--sub)"><span style="width:9px;height:9px;border-radius:2px;background:${colors[i]};flex-shrink:0"></span>${k}: ${d.pv[i].toFixed(1)}%</span>`).join("");
}

// ── All months chart ────────────────────────────────────────────────────────
function buildAllChart(){
  dc("all");
  const isA=selThreshDir==="above";
  const thrIdx=isA?(selHL==="high"?[10,20,32,40,50,60,70,80,90,100]:[0,10,20,32,40,50,60,70]):([32,20,10,0]);
  const tIdx=thrIdx.indexOf(selThresh);
  const vals=MONTHS.map((_,i)=>{
    const md=selHL==="high"?cdata().high[String(i+1)]:cdata().low[String(i+1)];
    return isA?md.above[tIdx]:md.below[tIdx];
  });
  const color=isA?acol(selThresh):bcol(selThresh);
  CH["all"]=new Chart(document.getElementById("all-chart"),{type:"line",
    data:{labels:MONTHS,datasets:[{label:isA?"≥"+selThresh+"°F":"<"+selThresh+"°F",
      data:vals,borderColor:color,backgroundColor:"rgba(55,138,221,0.08)",
      borderWidth:2,pointRadius:5,pointBackgroundColor:color,fill:true,tension:0.3}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},
      tooltip:{callbacks:{label:ctx=>" "+ctx.parsed.y.toFixed(1)+"% of days"}}},
      scales:{x:{ticks:{color:tc(),font:{size:14}},grid:{display:false}},
              y:{min:0,max:100,ticks:{callback:v=>+v.toFixed(1)+"%",color:tc(),font:{size:14}},grid:{color:gc()}}}}});
}
function buildThreshSelect(){
  const c=document.getElementById("thresh-select");c.innerHTML="";
  function sp(t){const s=document.createElement("span");s.style.cssText="font-size:15px;color:var(--sub);align-self:center;padding:0 4px";s.textContent=t;c.appendChild(s);}
  function ab(t,dir,lbl){const b=document.createElement("button");b.setAttribute("aria-pressed",selThresh===t&&selThreshDir===dir);b.textContent=lbl;b.onclick=()=>{selThresh=t;selThreshDir=dir;buildThreshSelect();buildAllChart();};c.appendChild(b);}
  if(selHL==="high"){
    sp("reach:");[50,60,70,80,90].forEach(t=>ab(t,"above","≥"+t+"°F"));
    sp("stay below:");[32,20,10].forEach(t=>ab(t,"below","<"+t+"°F"));
  }else{
    sp("warm nights:");[50,60,70].forEach(t=>ab(t,"above","≥"+t+"°F"));
    sp("cold nights:");[32,20,10,0].forEach(t=>ab(t,"below","<"+t+"°F"));
  }
}
function buildAllTable(){
  const tbl=document.getElementById("all-table");
  const isH=selHL==="high";
  const hdr=isH?"<thead><tr><th>Month</th><th>Mean</th><th>≥50°F</th><th>≥60°F</th><th>≥70°F</th><th>≥80°F</th><th>≥90°F</th><th>&lt;32°F</th><th>&lt;20°F</th></tr></thead>":
    "<thead><tr><th>Month</th><th>Mean</th><th>≥50°F</th><th>≥60°F</th><th>≥70°F</th><th>&lt;32°F</th><th>&lt;20°F</th><th>&lt;10°F</th><th>&lt;0°F</th></tr></thead>";
  tbl.innerHTML=hdr;
  const tb=document.createElement("tbody");
  MONTHS.forEach((mn,i)=>{
    const d=isH?cdata().high[String(i+1)]:cdata().low[String(i+1)];
    const tr=document.createElement("tr");
    if(isH) tr.innerHTML=`<td>${mn}</td><td>${d.mean}°</td><td>${d.above[4].toFixed(1)}%</td><td>${d.above[5].toFixed(1)}%</td><td>${d.above[6].toFixed(1)}%</td><td>${d.above[7].toFixed(1)}%</td><td>${d.above[8].toFixed(1)}%</td><td>${d.below[0].toFixed(1)}%</td><td>${d.below[1].toFixed(1)}%</td>`;
    else     tr.innerHTML=`<td>${mn}</td><td>${d.mean}°</td><td>${d.above[5].toFixed(1)}%</td><td>${d.above[6].toFixed(1)}%</td><td>${d.above[7].toFixed(1)}%</td><td>${d.below[0].toFixed(1)}%</td><td>${d.below[1].toFixed(1)}%</td><td>${d.below[2].toFixed(1)}%</td><td>${d.below[3].toFixed(1)}%</td>`;
    tb.appendChild(tr);
  });
  tbl.appendChild(tb);
}

// ── Normals chart ───────────────────────────────────────────────────────────
function buildNormalsChart(){
  dc("normals");
  const ndata=selHL==="high"?cdata().high_normals:cdata().low_normals;
  const ps=Object.keys(ndata).filter(p=>Object.keys(ndata[p]).length);
  const N0=NORM_COLORS.length-ps.length,ds=ps.map((p,i)=>({label:p,data:Object.values(ndata[p]),borderColor:NORM_COLORS[i+N0],
    backgroundColor:"transparent",borderWidth:i===ps.length-1?2.5:1.5,pointRadius:3,tension:0.3,
    borderDash:i===ps.length-1?[]:[4,3]}));
  CH["normals"]=new Chart(document.getElementById("normals-chart"),{type:"line",
    data:{labels:MONTHS,datasets:ds},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},
      tooltip:{callbacks:{label:ctx=>" "+ctx.dataset.label+": "+ctx.parsed.y.toFixed(1)+"°F"}}},
      scales:{x:{ticks:{color:tc(),font:{size:14}},grid:{display:false}},
              y:{ticks:{callback:v=>+v.toFixed(1)+"°F",color:tc(),font:{size:14}},grid:{color:gc()}}}}});
  document.getElementById("normals-legend").innerHTML=ps.map((p,i)=>
    `<span><span class="leg-sw" style="background:${NORM_COLORS[i+N0]}"></span>${p}${i===ps.length-1?" (most recent)":""}</span>`).join("");
}
function buildAnnualChart(){
  dc("annual");
  const adata=selHL==="high"?cdata().high_annual:cdata().low_annual;
  const yrs=Object.keys(adata).map(Number),vals=Object.values(adata);
  const sm=vals.map((v,i)=>{const sl=vals.slice(Math.max(0,i-4),i+5);return Math.round(sl.reduce((a,b)=>a+b,0)/sl.length*10)/10;});
  CH["annual"]=new Chart(document.getElementById("annual-chart"),{type:"line",
    data:{labels:yrs,datasets:[
      {label:"Annual",data:vals,borderColor:"rgba(55,138,221,0.3)",backgroundColor:"transparent",borderWidth:1,pointRadius:0},
      {label:"9-yr avg",data:sm,borderColor:"#E24B4A",backgroundColor:"transparent",borderWidth:2,pointRadius:0,tension:0.4}
    ]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},
      tooltip:{callbacks:{label:ctx=>" "+ctx.dataset.label+": "+ctx.parsed.y.toFixed(2)+"°F"}}},
      scales:{x:{ticks:{maxTicksLimit:10,color:tc(),font:{size:14}},grid:{display:false}},
              y:{ticks:{callback:v=>+v.toFixed(1)+"°F",color:tc(),font:{size:14}},grid:{color:gc()}}}}});
}
function buildNormalsTable(){
  const tbl=document.getElementById("normals-table");
  const ndata=selHL==="high"?cdata().high_normals:cdata().low_normals;
  const ps=Object.keys(ndata).filter(p=>Object.keys(ndata[p]).length);
  tbl.innerHTML="<thead><tr><th>Period</th>"+MONTHS.map(m=>`<th>${m}</th>`).join("")+"</tr></thead>";
  const tb=document.createElement("tbody"),base=Object.values(ndata[ps[0]]);
  ps.forEach(p=>{
    const tr=document.createElement("tr"),vals=Object.values(ndata[p]);
    tr.innerHTML=`<td>${p}</td>`+vals.map((v,i)=>{const diff=v-base[i];return`<td style="color:${diff>1?"#E24B4A":diff<-1?"#378ADD":"inherit"}">${v.toFixed(1)}</td>`;}).join("");
    tb.appendChild(tr);
  });
  tbl.appendChild(tb);
}

// ── Streaks ─────────────────────────────────────────────────────────────────
function yrLine(yrs,c){
  if(!yrs||!yrs.length)return"";
  const yr=yrs[0][0],d1=yrs[0][1],d2=yrs[0][2],ties=yrs.length-1;
  return`<div style="font-size:15px;font-weight:700;margin-top:4px;color:${c}">${yr} <span style="font-weight:400;color:var(--sub)">${d1}–${d2}</span></div>`+(ties?`<div style="font-size:14px;color:var(--sub);margin-top:1px">+${ties} other year${ties>1?"s":""} tied</div>`:"");
}
function buildStreakCards(){
  const s=streakData()[String(selMonth)];
  const thr=streakThr()[selMonth];
  const cards=[
    ...thr.above.map(t=>({l:(selHL==="high"?"High":"Low")+" ≥"+t+"°F",v:s.above[String(t)],c:acol(t)})),
    ...thr.below.map(t=>({l:(selHL==="high"?"High":"Low")+" < "+t+"°F",v:s.below[String(t)],c:bcol(t)}))
  ];
  const g=document.getElementById("streak-cards");
  if(!cards.length){g.innerHTML=`<div style="grid-column:1/-1;font-size:22px;color:var(--sub)">No streaks defined.</div>`;return;}
  g.style.gridTemplateColumns=`repeat(${Math.min(cards.length,3)},minmax(0,1fr))`;
  g.innerHTML=cards.map(({l,v,c})=>{
    if(!v) return`<div class="streak-card"><div style="font-size:26px;font-weight:700;color:${c}">— days</div><div style="font-size:15px;color:var(--sub);margin-top:2px">${l}</div></div>`;
    return`<div class="streak-card"><div style="font-size:26px;font-weight:700;color:${c}">${v.days} days</div><div style="font-size:15px;color:var(--sub);margin-top:2px">${l}</div>${yrLine(v.years,c)}</div>`;
  }).join("");
  const aT=thr.above.map(t=>"≥"+t+"°F").join(", "),bT=thr.below.map(t=>"<"+t+"°F").join(", ");
  document.getElementById("streak-note").textContent=
    "Thresholds for "+MONTHS[selMonth-1]+": "+[aT&&"Warm: "+aT,bT&&"Cold: "+bT].filter(Boolean).join(" · ")+" — selected where daily probability is 3–97%";
}
function buildStreakChartSelect(){
  const c=document.getElementById("streak-chart-select");c.innerHTML="";
  function sp(t){const s=document.createElement("span");s.style.cssText="font-size:15px;color:var(--sub);align-self:center;padding:0 4px";s.textContent=t;c.appendChild(s);}
  const thr=streakThr();
  const allAbove=[...new Set(Object.values(thr).flatMap(t=>t.above))].sort((a,b)=>a-b);
  const allBelow=[...new Set(Object.values(thr).flatMap(t=>t.below))].sort((a,b)=>a-b);
  sp(selHL==="high"?"above:":"warm:");
  allAbove.forEach(t=>{
    const b=document.createElement("button");
    b.setAttribute("aria-pressed",selStreakType==="above"&&selStreakVal===t);
    b.textContent="≥"+t+"°F";
    b.onclick=()=>{selStreakType="above";selStreakVal=t;buildStreakChartSelect();buildStreakChart();};
    c.appendChild(b);
  });
  sp(selHL==="high"?"below:":"cold:");
  allBelow.forEach(t=>{
    const b=document.createElement("button");
    b.setAttribute("aria-pressed",selStreakType==="below"&&selStreakVal===t);
    b.textContent="<"+t+"°F";
    b.onclick=()=>{selStreakType="below";selStreakVal=t;buildStreakChartSelect();buildStreakChart();};
    c.appendChild(b);
  });
}
function buildStreakChart(){
  dc("streak");
  const sd=streakData();
  const raw=MONTHS.map((_,i)=>selStreakType==="above"?sd[String(i+1)].above[String(selStreakVal)]:sd[String(i+1)].below[String(selStreakVal)]);
  const vals=raw.map(rv=>rv?rv.days:null);
  const color=selStreakType==="above"?acol(selStreakVal):bcol(selStreakVal);
  CH["streak"]=new Chart(document.getElementById("streak-chart"),{type:"bar",
    data:{labels:MONTHS,datasets:[{label:selStreakType==="above"?"≥"+selStreakVal+"°F":"<"+selStreakVal+"°F",
      data:vals,backgroundColor:vals.map(rv=>rv===null?"rgba(128,128,128,0.12)":color),borderRadius:3}]},
    options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},
      tooltip:{callbacks:{label:ctx=>{if(ctx.parsed.y===null)return" N/A this month";
        const rv=raw[ctx.dataIndex];if(!rv||!rv.years||!rv.years.length)return" "+ctx.parsed.y+" days";
        const yr=rv.years[0][0],d1=rv.years[0][1],d2=rv.years[0][2],ties=rv.years.length-1;
        return" "+ctx.parsed.y+" days — "+yr+", "+d1+"–"+d2+(ties?" (+"+ties+" tied)":"");}}}},
      scales:{x:{ticks:{color:tc(),font:{size:14}},grid:{display:false}},
              y:{ticks:{stepSize:5,color:tc(),font:{size:14}},grid:{color:gc()}}}}});
}

// ── Milestones ──────────────────────────────────────────────────────────────
function d2p(s){const mo={Jan:0,Feb:31,Mar:59,Apr:90,May:120,Jun:151,Jul:181,Aug:212,Sep:243,Oct:273,Nov:304,Dec:334},p=s.trim().split(" ");return Math.round((mo[p[0]]+(parseInt(p[1])||1))/365*100);}
function dateBars(cid,data,color){
  if(!data||!data.median){document.getElementById(cid).innerHTML="<p style='font-size:15px;color:var(--sub)'>Not available for this record.</p>";return;}
  const c=document.getElementById(cid);
  const rows=[["earliest","All-time earliest"],["p10","10th pct"],["p25","25th pct"],["median","Median"],["p75","75th pct"],["p90","90th pct"],["latest","All-time latest"]];
  c.innerHTML="<div style='display:grid;grid-template-columns:minmax(104px,150px) 1fr 64px;gap:5px;align-items:center;padding:3px 0;font-size:14px;color:var(--sub);margin-bottom:2px'><span>Benchmark</span><span>Jan ————— Dec</span><span style='text-align:right'>Date</span></div>"+
  rows.map(([k,l])=>{if(!data[k])return"";const pos=d2p(data[k]),bold=["p25","median","p75"].includes(k);
    return`<div style="display:grid;grid-template-columns:minmax(104px,150px) 1fr 64px;gap:5px;align-items:center;padding:4px 0;border-top:1px solid var(--line)"><span style="font-size:15px;color:var(--sub)">${l}</span><div class="bar-track"><div class="bar-fill" style="width:${pos}%;background:${color};opacity:${bold?0.9:0.4}"></div></div><span style="font-size:15px;font-weight:${bold?700:500};text-align:right">${data[k]}</span></div>`;
  }).join("");
}
function buildMilestones(){
  const isH=selHL==="high";
  document.getElementById("high-milestones").style.display=isH?"block":"none";
  document.getElementById("low-milestones").style.display=isH?"none":"block";
  if(isH){
    const mh=cdata().milestones_high;
    dateBars("first70-bars",mh.first70,"#E8C33C");
    dateBars("last70-bars",mh.last70,"#EF9F27");
    dateBars("first80-bars",mh.first80,"#D85A30");
    dateBars("last80-bars",mh.last80,"#A32D2D");
    dateBars("first90-bars",mh.first90,"#E24B4A");
    document.getElementById("milestone-facts").innerHTML=[
      ["Earliest ever 70°F",mh.first70?.earliest,"#EF9F27"],
      ["Latest ever first 70°F",mh.first70?.latest,"#E8C33C"],
      ["Earliest ever 80°F",mh.first80?.earliest,"#D85A30"],
      ["Latest ever first 80°F",mh.first80?.latest,"#A32D2D"],
      ["Earliest ever last 70°F",mh.last70?.earliest,"#85B7EB"],
      ["Latest ever last 70°F",mh.last70?.latest,"#D85A30"],
      ["Earliest ever 90°F",mh.first90?.earliest,"#E24B4A"],
      ["Latest first 90°F ever",mh.first90?.latest,"#185FA5"],
    ].map(([l,v,c])=>v?`<div class="streak-card"><div style="font-size:22px;font-weight:700;color:${c}">${v}</div><div class="stat-label" style="margin-top:2px">${l}</div></div>`:"").join("");
  }else{
    const ml=cdata().milestones_low;
    dateBars("first-freeze-bars",ml.first_freeze,"#378ADD");
    dateBars("last-freeze-bars",ml.last_freeze,"#378ADD");
    dateBars("first-sub20-bars",ml.first_sub20,"#185FA5");
    dateBars("last-sub20-bars",ml.last_sub20,"#185FA5");
    dateBars("first-70night-bars",ml.first_70night,"#EF9F27");
    dateBars("last-70night-bars",ml.last_70night,"#EF9F27");
    document.getElementById("milestone-facts").innerHTML=[
      ["Earliest ever first freeze",ml.first_freeze?.earliest,"#378ADD"],
      ["Latest ever first freeze",ml.first_freeze?.latest,"#85B7EB"],
      ["Earliest ever last freeze",ml.last_freeze?.earliest,"#85B7EB"],
      ["Latest ever last freeze",ml.last_freeze?.latest,"#378ADD"],
      ["Median first freeze",ml.first_freeze?.median,"#378ADD"],
      ["Median last freeze",ml.last_freeze?.median,"#378ADD"],
      ["Earliest 70°F+ night",ml.first_70night?.earliest,"#EF9F27"],
      ["Latest 70°F+ night",ml.last_70night?.latest,"#D85A30"],
    ].map(([l,v,c])=>v?`<div class="streak-card"><div style="font-size:22px;font-weight:700;color:${c}">${v}</div><div class="stat-label" style="margin-top:2px">${l}</div></div>`:"").join("");
  }
}

// ── Compare tab ─────────────────────────────────────────────────────────────
const COMPARE_METRICS=[
  {id:"mean_high",   label:"Mean high temp",   hl:"high", fn:d=>MONTHS.map((_,i)=>d.high[String(i+1)].mean)},
  {id:"mean_low",    label:"Mean low temp",    hl:"low",  fn:d=>MONTHS.map((_,i)=>d.low[String(i+1)].mean)},
  {id:"high_90",     label:"High ≥90°F prob",  hl:"high", fn:d=>MONTHS.map((_,i)=>d.high[String(i+1)].above[8])},
  {id:"high_70",     label:"High ≥70°F prob",  hl:"high", fn:d=>MONTHS.map((_,i)=>d.high[String(i+1)].above[6])},
  {id:"low_freeze",  label:"Low <32°F prob", hl:"low", fn:d=>MONTHS.map((_,i)=>d.low[String(i+1)].below[0])},
  {id:"low_sub20",   label:"Low <20°F prob", hl:"low", fn:d=>MONTHS.map((_,i)=>d.low[String(i+1)].below[1])},
  {id:"low_70night", label:"Low ≥70°F prob",   hl:"low",  fn:d=>MONTHS.map((_,i)=>d.low[String(i+1)].above[7])},
];
function buildCompareControls(){
  const c=document.getElementById("compare-controls");c.innerHTML="";
  COMPARE_METRICS.forEach(m=>{
    const b=document.createElement("button");
    b.setAttribute("aria-pressed",selCompareMetric===m.id);
    b.textContent=m.label;
    b.onclick=()=>{selCompareMetric=m.id;buildCompareControls();buildCompareChart();buildCompareAnnualChart();};
    c.appendChild(b);
  });
}
function buildCompareChart(){
  dc("compare");
  const metric=COMPARE_METRICS.find(m=>m.id===selCompareMetric);
  document.getElementById("compare-chart-label").textContent=metric.label+" by month — all cities";
  const ds=CITY_ORDER.filter(k=>CITIES[k]).map(city=>({
    label:CITIES[city].label,
    data:metric.fn(CITIES[city]),
    borderColor:CITY_COLORS[city],
    backgroundColor:"transparent",
    borderWidth:city===selCity?4:1.5,pointRadius:city===selCity?4:0,order:city===selCity?0:1,tension:0.3,
  }));
  CH["compare"]=new Chart(document.getElementById("compare-chart"),{type:"line",
    data:{labels:MONTHS,datasets:ds},
    options:{responsive:true,maintainAspectRatio:false,
      plugins:{legend:{display:true,position:"bottom",labels:{boxWidth:14,color:tc(),font:{size:14}}},
        tooltip:{callbacks:{label:ctx=>" "+ctx.dataset.label+": "+ctx.parsed.y.toFixed(1)+(metric.id.includes("prob")||metric.id==="high_90"||metric.id==="high_70"||metric.id==="low_freeze"||metric.id==="low_sub20"||metric.id==="low_70night"?"%":"°F")}}},
      scales:{x:{ticks:{color:tc(),font:{size:14}},grid:{display:false}},
              y:{ticks:{callback:v=>+v.toFixed(1)+(metric.id.startsWith("mean")?"°F":"%"),color:tc(),font:{size:14}},grid:{color:gc()}}}}});
}
function buildCompareAnnualChart(){
  dc("compare-annual");
  const metric=COMPARE_METRICS.find(m=>m.id===selCompareMetric);
  const isHigh=metric.hl==="high";
  const ds=CITY_ORDER.filter(k=>CITIES[k]).map(city=>{
    const adata=isHigh?CITIES[city].high_annual:CITIES[city].low_annual;
    const yrs=Object.keys(adata).map(Number),vals=Object.values(adata);
    const sm=vals.map((v,i)=>{const sl=vals.slice(Math.max(0,i-4),i+5);return Math.round(sl.reduce((a,b)=>a+b,0)/sl.length*10)/10;});
    return{label:CITIES[city].label,data:yrs.map((y,i)=>({x:y,y:sm[i]})),
      borderColor:CITY_COLORS[city],backgroundColor:"transparent",borderWidth:city===selCity?4:1.5,order:city===selCity?0:1,pointRadius:0,tension:0.4};
  });
  CH["compare-annual"]=new Chart(document.getElementById("compare-annual-chart"),{type:"line",
    data:{datasets:ds},
    options:{responsive:true,maintainAspectRatio:false,
      plugins:{legend:{display:true,position:"bottom",labels:{boxWidth:14,color:tc(),font:{size:14}}},
        tooltip:{callbacks:{label:ctx=>" "+ctx.dataset.label+": "+ctx.parsed.y.toFixed(1)+"°F"}}},
      scales:{x:{type:"linear",ticks:{maxTicksLimit:10,callback:v=>v,color:tc(),font:{size:14}},grid:{display:false}},
              y:{ticks:{callback:v=>+v.toFixed(1)+"°F",color:tc(),font:{size:14}},grid:{color:gc()}}}}});
}

// ── Daily records ───────────────────────────────────────────────────────────
const RCITIES={boston:"Boston, MA",blue_hill:"Blue Hill Obs., MA",worcester:"Worcester, MA",providence:"Providence, RI",hartford:"Hartford, CT",manchester:"Manchester, NH",concord:"Concord, NH",mt_washington:"Mt. Washington, NH",burlington:"Burlington, VT",portland:"Portland, ME",caribou:"Caribou, ME"};
const FULL=["January","February","March","April","May","June","July","August","September","October","November","December"];
const MLEN=[31,29,31,30,31,30,31,31,30,31,30,31],MOFF=MLEN.map((_,i)=>MLEN.slice(0,i).reduce((a,b)=>a+b,0));
const DECADES={high:["#2166ac","#2b7cbf","#3592cc","#4faad6","#6bbfdf","#96cfe8","#b8dff0","#d4edf8","#fddbc7","#f9b99a","#f4926a","#e96b46","#d84627","#c62b13","#a51507","#7d0404"],low:["#543005","#7a4511","#a05e20","#bf7c2a","#d4993a","#e0b55a","#eacf8a","#f2e4bb","#d8eaf5","#aacfe8","#74b0d8","#4090c4","#2070ae","#0d5490","#083d72","#042855"]};
let RECORDS=null,recFail=false,scope="month",part="stats";
const el=id=>document.getElementById(id),dec=y=>Math.floor(y/10)*10,dcol=y=>DECADES[selHL][Math.max(0,Math.min(15,(dec(y)-1870)/10))];
const inkOn=h=>{const n=i=>parseInt(h.slice(i,i+2),16);return(n(1)*299+n(3)*587+n(5)*114)/1000>128?"#111":"#fff"};
const longDate=s=>{const[y,m,d]=s.split("-").map(Number);return`${FULL[m-1]} ${d}, ${y}`};
const rows=m=>RECORDS.cities[selCity][selHL].slice(MOFF[m],MOFF[m]+MLEN[m]).map(([t,y],i)=>({t,y,m,d:i+1}));
function buildRecords(){
  const c=RECORDS&&RECORDS.cities[selCity],m=selMonth-1;el("rec-body").hidden=!c;
  el("rec-meta").textContent=c?`${RCITIES[selCity]}: records since ${longDate(c.start)}, through ${longDate(c.through)}.`+(selCity==="blue_hill"?" The observatory's reading day ends in the morning, so many of its highs since the 1960s are filed on the day after they happened.":""):RECORDS?`The records for ${RCITIES[selCity]} have not been loaded from NOAA yet. They are fetched at the next site update.`:recFail?"The daily records did not load. Refresh the page to try again.":"Loading the records.";
  if(!c)return;
  el("rec-month").textContent=FULL[m];document.querySelectorAll("#mb4 button").forEach((b,i)=>b.setAttribute("aria-pressed",i===m));
  const now=new Date(),Y=now.getFullYear(),R=rows(m);
  el("rec-cal").innerHTML="<i></i>".repeat(new Date(Y,m,1).getDay())+R.map(r=>{const k=dcol(r.y),today=now.getMonth()===m&&now.getDate()===r.d;
    return`<div class="day${today?" today":""}" style="background:${k};color:${inkOn(k)}"><span>${r.d}</span><b>${r.t}°</b><span>${r.y}</span></div>`}).join("");
  // records set or tied in the month before the last day on file
  const end=new Date(c.through+"T12:00"),fresh30=[];for(const h of["high","low"])FULL.forEach((_,i)=>c[h].slice(MOFF[i],MOFF[i]+MLEN[i]).forEach(([t,y],j)=>{const d=new Date(y,i,j+1,12),a=(end-d)/864e5;if(a>=0&&a<=30)fresh30.push([d,`${MONTHS[i]} ${j+1}: record ${h} ${t}°F`])}));
  el("rec-new").textContent=fresh30.length?`New or tied records in the 30 days through ${longDate(c.through)}: ${fresh30.sort((a,b)=>b[0]-a[0]).map(x=>x[1]).join("; ")}.`:`No new daily records in the 30 days through ${longDate(c.through)}.`;
  el("rec-week").textContent=`Weekdays are for ${Y}. Color shows the decade the record was set.`+(m===now.getMonth()?" Today is outlined.":"");
  const all=scope==="all"?FULL.flatMap((_,i)=>rows(i)):R,hi=selHL==="high",best=all.reduce((a,b)=>(hi?b.t>a.t:b.t<a.t)?b:a),n={};all.forEach(r=>n[dec(r.y)]=(n[dec(r.y)]||0)+1);
  const top=Object.entries(n).sort((a,b)=>b[1]-a[1])[0],pc=f=>{const k=all.filter(f).length;return[Math.round(k/all.length*100)+"%",`${k} of ${all.length} days`]},old=all.reduce((a,b)=>b.y<a.y?b:a),fresh=all.reduce((a,b)=>b.y>a.y?b:a),day=r=>`${MONTHS[r.m]} ${r.d}`;
  el("rec-stats").innerHTML=[[hi?"Hottest record":"Coldest record",best.t+"°F",`${day(best)}, ${best.y}`],["Most records",top[0]+"s",`${top[1]} day${top[1]>1?"s":""}`],["Since 2000",...pc(r=>r.y>=2000)],["Before 1950",...pc(r=>r.y<1950)],["Oldest record",old.y,`${old.t}°F, ${day(old)}`],["Most recent",fresh.y,`${fresh.t}°F, ${day(fresh)}`]].map(([l,v,s])=>`<div class="stat-card"><div class="stat-label">${l}</div><div class="stat-val">${v}</div><div class="stat-label">${s}</div></div>`).join("");
  const max=Math.max(...Object.values(n)),from=dec(+c.start.slice(0,4)),to=dec(Y);let h="";for(let d=from;d<=to;d+=10)h+=`<div class="dr"><span>${d}s</span><div><i style="width:${(n[d]||0)/max*100}%;background:${dcol(d)}"></i></div><b>${n[d]||0}</b></div>`;el("rec-dec").innerHTML=h;
}

// ── Page ────────────────────────────────────────────────────────────────────
const press=(id,v)=>document.querySelectorAll("#"+id+" button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.v===v));
function monthPicked(){refreshMonthBtns();show();}
function buildCities(){
  const stats=part==="stats",L=stats?CITY_ORDER.filter(k=>CITIES[k]).map(k=>[k,CITIES[k].label]):Object.entries(RCITIES);if(!L.some(x=>x[0]===selCity))selCity="boston";
  el("cities").innerHTML=L.map(([k,n])=>`<button data-v="${k}" aria-pressed="${k===selCity}">${n}</button>`).join("");
}
function show(){
  press("part",part);press("hl",selHL);press("cities",selCity);press("views",selView);press("scope",scope);
  el("stats").hidden=part!=="stats";el("records").hidden=part!=="records";
  if(part==="records")return buildRecords();
  el("subtitle").textContent=`${CITIES[selCity].label} daily ${selHL==="high"?"highs":"lows"}, ${CITIES[selCity].start} through ${longDate(CITIES[selCity].through||"2026-04-07")}.`;
  document.querySelectorAll("#stats [id^=view-]").forEach(v=>v.style.display=v.id==="view-"+selView?"block":"none");
  ({thresholds(){buildStats();buildThresh()},distribution(){buildDist();buildPie()},allmonths(){buildThreshSelect();buildAllChart();buildAllTable()},decadal(){buildNormalsChart();buildAnnualChart();buildNormalsTable()},streaks(){buildStreakCards();buildStreakChartSelect();buildStreakChart()},milestones(){buildMilestones()},compare(){buildCompareControls();buildCompareChart();buildCompareAnnualChart()}})[selView]();
}
const tap=(id,f)=>el(id).addEventListener("click",e=>{const b=e.target.closest("button");if(b){f(b.dataset.v);show()}});
tap("part",v=>{part=v;buildCities();try{history.replaceState(null,"","#"+v)}catch(e){}});tap("cities",v=>selCity=v);tap("views",v=>selView=v);tap("scope",v=>scope=v);
tap("hl",v=>{if(v===selHL)return;selHL=v;const h=v==="high";selThresh=h?70:32;selThreshDir=h?"above":"below";selStreakType=h?"above":"below";selStreakVal=h?70:32;});
tap("step",v=>{selMonth=(selMonth-1+ +v+12)%12+1;refreshMonthBtns()});
const C=window.CONFIG;
const setLook=v=>{document.documentElement.dataset.look=v;el("logo").src=C.looks[v].logo;press("look",v)};
el("look").addEventListener("click",e=>{const b=e.target.closest("button");if(b){setLook(b.dataset.v);try{localStorage.setItem("mc-look",b.dataset.v)}catch(e){}}});
let l0="everyday";try{l0=C.looks[localStorage.getItem("mc-look")]?localStorage.getItem("mc-look"):l0}catch(e){}setLook(l0);
if(location.hash==="#records")part="records";
Chart.defaults.font.family='"Barlow Semi Condensed",system-ui,sans-serif';Chart.defaults.font.weight=500;Chart.defaults.animation=false;
matchMedia("(prefers-color-scheme:dark)").addEventListener("change",()=>show());
["mb1","mb2","mb3","mb4"].forEach(buildMonthBtns);buildCities();show();document.fonts.ready.then(()=>show());
const load=n=>fetch(n+"?t="+Date.now()).then(r=>{if(!r.ok)throw 0;return r.json()});
load("climate-stats.json").then(j=>{CITIES=j.cities;if(part==="stats"){buildCities();show()}}).catch(()=>{});
load("climate-records.json").then(j=>{RECORDS=j;if(part==="records")show()}).catch(()=>{recFail=true;if(part==="records")show()});
