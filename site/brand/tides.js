// Live tide chart for the /tides/ pages. The page arrives with this morning's times already written
// in (for search engines and slow phones); this redraws the chart and the "now" marker from /data.json.
const $=id=>document.getElementById(id);
const ROOT=$("tideapp"),HOME=ROOT?ROOT.dataset.station:"Edgartown";
let DATA=null;
const chips=$("tChips");
const TZ="America/New_York";
function etParts(d){const o={};for(const p of new Intl.DateTimeFormat("en-US",{timeZone:TZ,year:"numeric",month:"2-digit",day:"2-digit",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).formatToParts(d))o[p.type]=p.value;return o}
const wall=s=>{const[a,b]=s.split("T");const[y,m,d]=a.split("-").map(Number);const[h,mi]=b.split(":").map(Number);return Date.UTC(y,m-1,d,h,mi)/6e4};
function fmt12(hm){let[h,m]=hm.split(":").map(Number);const ap=h<12?"am":"pm";h=h%12||12;return h+":"+String(m).padStart(2,"0")+" "+ap}
function level(tides,t){for(let i=0;i<tides.length-1;i++){const a=tides[i],b=tides[i+1];if(t>=a.m&&t<=b.m){const f=(t-a.m)/(b.m-a.m);return a.ft+(b.ft-a.ft)*(1-Math.cos(Math.PI*f))/2}}return null}
let tideStation=HOME;
function showTides(town){
  const T=DATA&&DATA.today;if(!T||!T.stations||!Object.keys(T.stations).length)return;
  const names=Object.keys(T.stations);
  if(!tideStation||!T.stations[tideStation])tideStation=T.town_station[town]&&T.stations[T.town_station[town]]?T.town_station[town]:(T.stations[T.default_station]?T.default_station:names[0]);
  const p=etParts(new Date()),day=p.year+"-"+p.month+"-"+p.day,now=wall(day+"T"+p.hour+":"+p.minute),d0=wall(day+"T00:00"),d1=d0+1440;
  const tides=T.stations[tideStation].tides.map(x=>({...x,m:wall(x.t)}));
  const todays=tides.filter(x=>x.m>=d0&&x.m<d1);
  if(!todays.length||level(tides,d0)==null||level(tides,d1-1)==null){$("tideapp").hidden=true;return}
  $("tideapp").hidden=false;
  if(chips&&chips.dataset.live)chips.innerHTML=names.map(n=>`<button class="chip" type="button" aria-pressed="${n===tideStation}" data-st="${n}">${n}</button>`).join("");
  const pts=[];let lo=Infinity,hi=-Infinity;for(let t=d0;t<=d1;t+=15){const v=level(tides,t);pts.push([t,v]);lo=Math.min(lo,v);hi=Math.max(hi,v)}
  const pad=(hi-lo)*.15||.5,X=t=>(t-d0)/1440*600,Y=v=>88-(v-lo+pad)/(hi-lo+2*pad)*80;
  const line=pts.map(([t,v],i)=>(i?"L":"M")+X(t).toFixed(1)+" "+Y(v).toFixed(1)).join("");
  let svg=[6,12,18].map(h=>`<line class="grid" x1="${X(d0+h*60)}" x2="${X(d0+h*60)}" y1="4" y2="92"/>`).join("");
  svg+=`<path class="area" d="${line}L600 96L0 96Z"/><path class="line" d="${line}" vector-effect="non-scaling-stroke"/>`;
  const nv=level(tides,now);
  const dot=$("tDot");
  if(now>=d0&&now<d1&&nv!=null){dot.hidden=false;dot.style.left=(X(now)/6)+"%";dot.style.top=(Y(nv)/96*100)+"%"}else dot.hidden=true;
  $("tCurve").innerHTML=svg;
  $("tList").innerHTML=todays.map(x=>`<li><b>${x.type==="H"?"High":"Low"}</b>${fmt12(x.t.slice(11))} <small>${x.ft.toFixed(1)} ft</small></li>`).join("");
  const next=tides.find(x=>x.m>now);
  $("tNow").textContent=next&&nv!=null?(next.type==="H"?"Rising":"Falling")+` at ${tideStation}, ${next.type==="H"?"high":"low"} at ${fmt12(next.t.slice(11))}`:tideStation;
  const sun=T.sun[day];
  $("tSun").innerHTML=sun?`<span><b>Sunrise</b>${fmt12(sun.rise)}</span><span><b>Sunset</b>${fmt12(sun.set)}</span>`:"";
  $("tNote").textContent=`NOAA tide predictions for ${tideStation}. Times are Eastern.`;
}



fetch("/data.json").then(r=>r.json()).then(d=>{DATA=d;showTides(null)}).catch(()=>{});
if(chips&&chips.dataset.live)chips.addEventListener("click",ev=>{const b=ev.target.closest("[data-st]");if(!b)return;ev.preventDefault();tideStation=b.dataset.st;showTides(null)});
