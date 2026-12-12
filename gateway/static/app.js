"use strict";
const $ = id => document.getElementById(id);
let total=0, state, editing=false, offset=0, busy=false, cameraStamp=0;
const labels=['Fan','Room light','Dehumidifier','Alarm light'];
async function api(path, body) {
  const response=await fetch(path,body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  let value; try {value=await response.json();} catch {value={detail:response.statusText};}
  if(!response.ok) throw Error(typeof value.detail==='string'?value.detail:JSON.stringify(value.detail||value));
  return value;
}
function text(id,value){$(id).textContent=value;}
async function action(path,body){
  try{busy=true;renderRelays();const result=await api(path,body);text('command-status',result.command_id?'Sent, waiting for relay…':'Updated');
    if(result.command_id){for(let i=0;i<30;i++){await new Promise(r=>setTimeout(r,500));const c=await api('/api/commands/'+result.command_id);if(c.status!=='pending'){text('command-status',c.status==='succeeded'?'Done: '+c.result.reason:'Not applied: '+c.result.reason+(c.result.outcome_unknown?' (check relay status)':''));break;}}}
  }catch(e){text('command-status',e.message);}finally{busy=false;await refresh();await events();}
}
function renderRelays(){if(!state)return;const container=$('relays');container.replaceChildren();if(!state.relay.fresh){const box=document.createElement('div');box.className='placeholder';const t=document.createElement('strong');t.textContent='Node 2 (Relay) offline';const d=document.createElement('span');d.textContent='Relay controls are unavailable until the board reconnects';box.append(t,d);container.append(box);return;}labels.forEach((name,i)=>{const ch=i+1,row=document.createElement('div');row.className='relay';const info=document.createElement('span');info.textContent=name+': '+(state.relay['ch'+ch]===true?'ON':state.relay['ch'+ch]===false?'OFF':'—');const reason=document.createElement('small');reason.textContent=(state.relay.fresh?'':'Stale · ')+(state.relay['ch'+ch+'_reason']||'no status')+(state.relay['ch'+ch+'_locked']?' · LOCKED (safety)':'');info.append(reason);row.append(info);[true,false].forEach(on=>{const b=document.createElement('button');b.textContent=on?'ON':'OFF';b.disabled=busy||!state.relay.fresh||(!on&&state.relay['ch'+ch+'_locked']);b.addEventListener('click',()=>action('/api/relays/'+ch,{state:on}));row.append(b);});container.append(row);});}
async function refresh(){try{state=await api('/api/state');text('connection','');$('connection').classList.remove('error');text('temperature',state.sensor.fresh?state.sensor.temperature.toFixed(1)+' °C':'—');text('humidity',state.sensor.fresh?state.sensor.humidity.toFixed(1)+' %':'—');text('sensor-status',state.sensor.fresh?'Live':'Node 1 offline');text('humidity-status',state.sensor.fresh?'Live':'Node 1 offline');for(const [id,ok] of [['temperature',state.sensor.fresh],['humidity',state.sensor.fresh],['people',state.vision.fresh]])$(id).closest('article').classList.toggle('offline',!ok);text('people',state.vision.fresh?state.vision.people_count:'—');text('vision-status',state.vision.fresh?'Live':'Camera offline');text('mode',state.security.arming_seconds>0?'Arming… '+Math.ceil(state.security.arming_seconds)+'s':state.security.armed?'Armed':'Disarmed');text('alarm',state.security.intrusion?'Intrusion detected':state.environment_alarm?'Temperature/humidity alert':'No alerts');text('fan-rule','H='+state.fan.H+' · C='+state.fan.C+' · F='+state.fan.F+' · N₀='+(state.fan.baseline??'calibrating '+state.fan.baseline_samples+'/30')+(state.fan.manual_hold?' · Manual override':'')+(state.fan.retry_exhausted?' · Retries exhausted: check relay':''));renderRelays();if(!editing){for(const key of ['temperature_on','temperature_off','humidity_on','humidity_off']){const input=$('safety').elements[key];if(state.relay[key]!==undefined)input.value=state.relay[key];}}for(const el of $('safety').elements)el.disabled=!state.relay.fresh;text('revision',state.relay.fresh?'Revision '+(state.relay.config_revision??'—')+' · Storage '+(state.relay.storage_ok?'OK':'not ready'):'Node 2 (Relay) offline');
    const live=state.vision.frame_fresh;$('camera').hidden=!live;$('camera-off').hidden=live;text('camera-note',state.vision.error==='not_started'||!state.vision.error?'Waiting for camera':'No image received');if(live&&Date.now()-cameraStamp>900){cameraStamp=Date.now();$('camera').src='/api/camera/frame.jpg?t='+cameraStamp;}
  }catch(e){text('connection','Cannot reach gateway: '+e.message);$('connection').classList.add('error');}}
async function events(){try{const query=new URLSearchParams({limit:50,offset});const f=$('filters').elements;for(const key of ['kind','after','before']){if(f[key].value)query.set(key,key==='kind'?f[key].value:String(new Date(f[key].value).getTime()/1000));}const res=await fetch('/api/events?'+query,{cache:'no-store'});if(!res.ok)throw Error('Cannot load events');const rows=await res.json();total=Number(res.headers.get('X-Total-Count'))||0;$('events').replaceChildren();for(const event of rows){const tr=document.createElement('tr');for(const value of [new Date(event.time*1000).toLocaleString(),typeName(event.type),JSON.stringify(event.metadata,null,2)]){const td=document.createElement('td');const pre=document.createElement('pre');pre.textContent=value;td.append(pre);tr.append(td);}const td=document.createElement('td');if(event.snapshot){const a=document.createElement('a');a.href='/api/snapshots/'+encodeURIComponent(event.snapshot);a.textContent='View';a.target='_blank';a.rel='noopener';td.append(a);}else{const m=document.createElement('span');m.className='muted';m.textContent=(event.type==='intrusion'||event.type==='environment_alarm')?'No image':'—';td.append(m);}tr.append(td);$('events').append(tr);}renderPager();}catch(e){text('command-status',e.message);}}
$('arm').onclick=()=>action('/api/mode',{armed:true});$('disarm').onclick=()=>action('/api/mode',{armed:false});$('ack').onclick=()=>action('/api/alarms/ack',{});
$('safety').addEventListener('input',()=>editing=true);$('safety').onsubmit=async e=>{e.preventDefault();try{const current=await api('/api/state');if(!current.relay.fresh||!Number.isInteger(current.relay.config_revision))throw Error('No fresh data from relay');const body={revision:current.relay.config_revision};for(const key of ['temperature_on','temperature_off','humidity_on','humidity_off'])body[key]=Number($('safety').elements[key].value);await action('/api/safety-config',body);editing=false;}catch(error){text('command-status',error.message);}};
$('filters').onsubmit=e=>{e.preventDefault();offset=0;events();};
async function poll(){await refresh();renderStatus();setTimeout(poll,1000);}poll();events();setInterval(events,10000);

document.querySelectorAll('.tabs button').forEach(b=>b.onclick=()=>{document.querySelectorAll('.tabs button,.tab').forEach(e=>e.classList.remove('active'));b.classList.add('active');$(b.dataset.tab).classList.add('active');location.hash=b.dataset.tab;});
if(location.hash&&document.querySelector('.tabs [data-tab="'+location.hash.slice(1)+'"]'))document.querySelector('.tabs [data-tab="'+location.hash.slice(1)+'"]').click();

const seen={};
function renderStatus(){
  const down=$('connection').classList.contains('error'),now=Date.now(),s=state||{};
  const on=v=>v?'Online':'Offline';
  const rows=down||!state?[['Gateway',false,'Offline']]:[
    ['Gateway',true,'Online'],
    ['MQTT broker',!!s.connections.local_mqtt,on(s.connections.local_mqtt)],
    ['CoreIOT',!!s.connections.coreiot,on(s.connections.coreiot)],
    ['Node 1 (Sensor)',!!s.sensor.fresh,on(s.sensor.fresh)],
    ['Node 2 (Relay)',!!s.relay.fresh,on(s.relay.fresh)],
    ['Camera',!!s.vision.fresh,on(s.vision.fresh)]];
  const body=$('status-rows');body.replaceChildren();
  const keys={'Node 1 (Sensor)':'sensor','Node 2 (Relay)':'relay','Camera':'vision'};
  const fmt=t=>t<2?'just now':t<60?Math.round(t)+' s ago':t<3600?Math.round(t/60)+' min ago':Math.round(t/3600)+' h ago';
  for(const [name,ok,label] of rows){
    if(ok)seen[name]=now;
    const server=state&&state.last_seen_s_ago?state.last_seen_s_ago[keys[name]]:undefined;
    const ago=ok?'now':server!=null?fmt(server):keys[name]&&server===null?'never':seen[name]?fmt((now-seen[name])/1000):'—';
    const tr=document.createElement('tr'),dot=document.createElement('span');dot.className='dot '+(ok?'ok':'bad');
    for(const v of [dot,name,label,ago]){const td=document.createElement('td');td.append(v);tr.append(td);}
    body.append(tr);}
}

function renderPager(){
  const pages=Math.max(1,Math.ceil(total/50)),cur=Math.floor(offset/50)+1,box=$('pager');box.replaceChildren();
  if(offset>0&&offset>=total&&total>0){offset=(pages-1)*50;events();return;}
  const add=(label,page,active)=>{const b=document.createElement('button');b.textContent=label;if(active)b.classList.add('active');b.disabled=page===null||active;if(page!==null)b.onclick=()=>{offset=(page-1)*50;events();};box.append(b);};
  add('‹',cur>1?cur-1:null);
  const shown=[...new Set([1,2,cur-1,cur,cur+1,pages-1,pages])].filter(p=>p>=1&&p<=pages).sort((x,y)=>x-y);
  let last=0;for(const p of shown){if(p-last>1){const s=document.createElement('span');s.textContent='…';box.append(s);}add(String(p),p,p===cur);last=p;}
  add('›',cur<pages?cur+1:null);
  const n=document.createElement('small');n.textContent=total+' events';box.append(n);
}

const TYPES={intrusion:'Intrusion',environment_alarm:'Temp/humidity alarm',environment_cleared:'Temp/humidity normal',armed:'Armed',arming:'Arming',disarmed:'Disarmed',alarm_acknowledged:'Alarm silenced',camera_unavailable:'Camera unavailable',command_requested:'Command sent',command_result:'Command result',relay_manual_observed:'Relay changed manually',relay_connected:'Relay connected',fan_demand_changed:'Fan demand changed',heat_changed:'Heat state changed',crowd_changed:'Crowd state changed',surge_started:'Crowd surge started',surge_ended:'Crowd surge ended',gateway_started:'Gateway started'};
function typeName(t){return TYPES[t]||t;}
for(const [value,label] of Object.entries(TYPES)){const o=document.createElement('option');o.value=value;o.textContent=label;$('filters').elements.kind.append(o);}
$('filters').elements.kind.onchange=()=>{offset=0;events();};
