// The engineering workspace never mutates the historical release.
export function attachEngineering(h) {
 const $=id=>document.getElementById(id), n=(x,d=1)=>typeof x==='number'&&Number.isFinite(x)?x.toLocaleString(undefined,{maximumFractionDigits:d}):'Unavailable';
 const make=(tag,text,cls)=>{const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;};
 const cell=(tr,v)=>tr.append(make('td',v));
 let context={rows:[],time:null,selected:1,mode:'replay'}, weather=null, wakeTicket=0, latestWake=null, lastWakeTime=null, appliedWeather=undefined;
 const tab=$('engineeringPanel');
 function show(){tab.scrollIntoView({behavior:'smooth',block:'start'});}
 function renderFleet(){
  const by=new Map(context.rows.map(r=>[r.turbine,r]));const grid=$('fleetGrid');grid.replaceChildren();
  let sum=0,count=0;const compare=$('fleetCompare');compare.replaceChildren();
  for(let i=1;i<=6;i++){
   const r=by.get(i)||{};if(Number.isFinite(r.power)){sum+=r.power;count++;}
   const b=make('button',undefined,'fleet-unit');b.type='button';b.dataset.health=r.health||'grey';b.setAttribute('aria-label',`Inspect turbine ${i}`);
   b.append(make('span',`WT-${String(i).padStart(2,'0')} · ${r.health||'unavailable'}`),make('strong',Number.isFinite(r.power)?`${n(r.power/1000,2)} MW`:'—'),make('small',`${r.state||'No reading'} · Score ${n(r.score,2)}`),make('small',`Wind ${n(r.wind_speed)} m/s · Expected ${n(r.expected_power)} kW`));
   b.onclick=()=>{h.select(i);h.inspect();};grid.append(b);
   const valid=context.mode==='replay'&&r.eligible===true&&Number.isFinite(r.power)&&Number.isFinite(r.expected_power);
   const tr=make('tr');cell(tr,`WT-${i}`);cell(tr,valid&&r.expected_power>100?`${n(r.power/r.expected_power*100)}%`:'Unavailable');cell(tr,valid?`${n(Math.max(0,r.expected_power-r.power)/6,2)} kWh`:'Unavailable');cell(tr,Number.isFinite(r.nacelle_direction)&&Number.isFinite(r.wind_direction)?`${n((r.nacelle_direction-r.wind_direction+540)%360-180)}°`:'Unavailable');compare.append(tr);
  }
  $('fleetTotal').textContent=count?`${n(sum/1000,2)} MW · ${count}/6 measured`:'No measurements';
  $('fleetStamp').textContent=context.mode==='replay'?(context.time||'No historical interval'):'Preliminary upload, not historical release';
  const r=by.get(context.selected)||{};const rows=$('engineeringMetrics');rows.replaceChildren();
  const add=(a,b)=>{let tr=make('tr');cell(tr,a);cell(tr,b);rows.append(tr);};
  add('Selected turbine',`WT-${context.selected}`);
  const complete=Number.isFinite(r.nacelle_direction)&&Number.isFinite(r.wind_direction);
  add('Yaw misalignment proxy',complete?`${n((r.nacelle_direction-r.wind_direction+540)%360-180)}° (provisional)`:'Unavailable');
  const valid=context.mode==='replay'&&r.eligible===true&&Number.isFinite(r.power)&&Number.isFinite(r.expected_power);
  add('Model-relative 10-minute energy shortfall',valid?`${n(Math.max(0,r.expected_power-r.power)/6,2)} kWh`:'Unavailable / ineligible');
  add('Measured / expected power',valid&&r.expected_power>100?`${n(r.power/r.expected_power*100)}%`:'Unavailable / ineligible');
  for(const key of Object.keys(r).filter(k=>k.startsWith('standardized_'))){if(Number.isFinite(r[key]))add(key.slice(13).replaceAll('_',' ')+' deviation',`${n(Math.abs(r[key]),2)} standardized units`);}
  renderComponent();
 }
 const componentSignals={gearbox:['gearbox_oil_temperature','gearbox_bearing_temperature'],generator:['generator_stator_temperature','generator_bearing_temperature'],bearing:['generator_bearing_temperature','gearbox_bearing_temperature'],shaft:['rotor_speed'],pitch:['pitch_a','pitch_b','pitch_c']};
 function renderComponent(){const key=$('componentSelect').value;const r=context.rows.find(x=>x.turbine===context.selected)||{};$('componentReadings').replaceChildren();for(const k of componentSignals[key]){$('componentReadings').append(make('p',`${k.replaceAll('_',' ')}: ${n(r[k])} ${k.includes('temperature')?'°C':k==='rotor_speed'?'rpm':'°'}`));if(Number.isFinite(r['expected_'+k]))$('componentReadings').append(make('small',`Expected ${n(r['expected_'+k])} · Residual ${n(r['residual_'+k])}`));}for(const b of document.querySelectorAll('[data-component]'))b.classList.toggle('component-active',b.dataset.component===key);}
 $('componentSelect').onchange=renderComponent;
 for(const b of document.querySelectorAll('[data-component]')){b.onclick=()=>{$('componentSelect').value=b.dataset.component;renderComponent();};b.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();b.onclick();}};}
 async function refreshWake(){
  const stamp=context.time;if(!stamp||context.mode!=='replay')return;const ticket=++wakeTicket;lastWakeTime=stamp;
  $('wakeStatus').textContent=`Calculating ${stamp}…`;try{
   const data=await h.api(`engineering/wake?time=${encodeURIComponent(stamp)}&ct=${encodeURIComponent($('wakeCt').value)}&k=${encodeURIComponent($('wakeK').value)}`);
   if(ticket!==wakeTicket||stamp!==context.time||context.mode!=='replay')return;
   latestWake=data;const body=$('wakeRows');body.replaceChildren();for(const r of data.turbines){const tr=make('tr');cell(tr,`WT-${r.turbine}`);cell(tr,`${n(r.speed_ms,2)} m/s`);cell(tr,`${n(r.deficit_fraction*100,1)}%`);body.append(tr);}
   $('wakeStatus').textContent=`${stamp} · ${n(data.speed_ms)} m/s mean inflow proxy · ${n(data.bearing_from_deg)}° from · ${data.pairs.length} overlapping pairs`;
   $('wakePairs').textContent=data.pairs.map(p=>`WT-${p.upstream} → WT-${p.downstream}: ${n(p.distance_m,0)} m, ${n(p.overlap*100)}% rotor overlap`).join(' · ')||'No overlapping wakes for these assumptions.';
   h.wake(data.ct,data.k);
  }catch(e){if(ticket===wakeTicket){$('wakeStatus').textContent=e.message;$('wakeRows').replaceChildren();$('wakePairs').textContent='';}}
 }
 $('wakeRun').onclick=refreshWake;
 $('scenarioRun').onclick=async()=>{try{const data=await h.api(`engineering/scenario?speed=${$('scenarioSpeed').value}&pitch=${$('scenarioPitch').value}&yaw=${$('scenarioYaw').value}`);$('scenarioOutput').textContent=`${n(data.power_kw)} kW scenario · ${n(data.baseline_kw)} kW aligned reference · ${n(data.difference_kw)} kW difference`; }catch(e){$('scenarioOutput').textContent=e.message;}};
 async function loadWeather(){try{const data=await h.api('weather');weather=data;const w=data.current;$('liveWeatherText').textContent=`${data.source} · ${w.time} UTC · ${n(w.temperature_2m)} °C · Cloud ${n(w.cloud_cover)}% · Rain/precip. ${n(w.precipitation)} mm / ${w.interval?Math.round(w.interval/60):'model'} min · Visibility ${Number.isFinite(w.visibility)?n(w.visibility/1000)+' km':'Unavailable'}`;}
 catch(e){weather=null;$('liveWeatherText').textContent='Current weather unavailable. Illustrative atmosphere retained.';}applyWeather();}
 function applyWeather(force=false){const next=$('weatherEnabled').checked&&h.isLiveSun()?weather?.current||null:null;if(force===true||next!==appliedWeather){h.weather(next);appliedWeather=next;}$('weatherState').textContent=$('weatherEnabled').checked&&h.isLiveSun()&&weather?'Current weather model drives scenery':'Illustrative atmosphere (historical sun or live weather disabled/unavailable)';}
 $('weatherEnabled').onchange=applyWeather; $('weatherRefresh').onclick=loadWeather;
 function download(format='html'){if(!context.time||context.mode!=='replay'){return false;}const a=make('a');a.href=`/api/engineering/report?time=${encodeURIComponent(context.time)}&turbine=${context.selected}&format=${format}`;a.click();return true;}
 $('reportDownload').onclick=()=>{if(!download())$('reportNote').textContent='Select a historical interval first.';};
 $('reportJson').onclick=()=>{if(!download('json'))$('reportNote').textContent='Select a historical interval first.';};
 $('componentTrend').onclick=()=>h.charts(componentSignals[$('componentSelect').value][0]);
 $('researchRefresh').onclick=async()=>{try{const data=await h.api('engineering/research');const out=$('researchOutput');out.replaceChildren();out.append(make('p',data.note));if(!data.available){out.append(make('p','No local research outputs. Run the supplied script.'));return;}for(const [key,values] of Object.entries(data.results)){out.append(make('h4',key.replaceAll('_',' ')));out.append(make('pre',JSON.stringify(values,null,2)));}}catch(e){$('researchOutput').textContent=e.message;}};
 $('openEngineering').onclick=show;
 $('enterTwin').onclick=()=>document.getElementById('farmWorkspace').scrollIntoView({behavior:'smooth'});
 $('openCreator').onclick=()=>document.getElementById('creatorPanel').scrollIntoView({behavior:'smooth'});
 $('scenarioRun').click();
 loadWeather();setInterval(loadWeather,600000);
 function update(rows,time,selected,mode){context={rows,time,selected,mode};renderFleet();applyWeather();if(time!==lastWakeTime||mode!=='replay'){$('wakeStatus').textContent='Select Calculate for the current historical interval.';$('wakeRows').replaceChildren();$('wakePairs').textContent='';wakeTicket++;latestWake=null;}}
 async function act(action){if(!action)return null;switch(action.type){case 'navigate':h.select(action.turbine);h.inspect();return `Opened turbine ${action.turbine}.`;case 'time':if(action.turbine)h.select(action.turbine);h.jump(action.time);if(action.standardized_residual!==undefined){h.charts('gearbox_oil_temperature');return `Largest absolute eligible held-out standardized gearbox oil residual: ${n(action.standardized_residual,2)} at ${action.time}. Source: release/months, 2023–2024. This is not a confirmed fault.`;}return `Historical replay moved to ${action.time}.`;case 'charts':h.charts();return 'Opened historical signal charts.';case 'fleet':show();return 'Opened six-turbine control room.';case 'events':h.events();return 'Opened recorded-event investigation.';case 'report':return download()?'Requested selected historical condition report.':'Select a historical interval first.';default:return null;}}
 return {update,applyWeather,act};
}
