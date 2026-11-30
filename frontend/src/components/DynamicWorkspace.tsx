import{useState}from'react';
import{useWorkspace}from'../store';
import{dynamicDefaults,dynamicApi,type DynamicSetup,type Disturbance,type Variable}from'../dynamicApi';
import Controls from'./Controls';import{Trends}from'./Charts';
import{value}from'../format';
const variables:Variable[]=['feed_flow_kmol_h','feed_benzene_fraction','feed_temperature_K','reflux_flow_kmol_h','reboiler_kW','distillate_kmol_h','bottoms_kmol_h'];
export default function DynamicWorkspace(){
 const s=useWorkspace();const[setup,setSetup]=useState<DynamicSetup>({...dynamicDefaults});const[events,setEvents]=useState<Disturbance[]>([]);
 const[event,setEvent]=useState<Disturbance>({time_s:20,variable:'feed_benzene_fraction',value:.4});
 const live=s.liveSnapshot;const history=live?.history??[];const index=Math.max(0,history.findIndex(p=>p.time_s===s.replayTime));
 const add=()=>{if(s.sessionId)void s.applyDisturbance(event);else setEvents([...events,event]);};
 const preset=(scenario:string)=>{const variable:Variable=scenario==='composition'?'feed_benzene_fraction':scenario==='feed'?'feed_flow_kmol_h':scenario==='reflux'?'reflux_flow_kmol_h':'reboiler_kW';const v=scenario==='composition'?.4:scenario==='feed'?s.config.feedFlow*1.1:scenario==='reflux'?s.config.refluxRatio*s.config.distillateFlow*1.1:(s.snapshot?.duties.reboiler_kW??NaN)*1.05;setEvent({time_s:Math.max(20,(live?.time_s??0)+10),variable,value:v});};
 return <><section className="panel module"><div className="panel-heading"><h2>Dynamic MESH <span>شبیه‌سازی دینامیکی</span></h2><span className="tag">DYNAMIC MESH · CONTROL VIA PROCESS CONTROL</span></div>
 <p className="notice">A new session solves the saved steady specifications and initializes liquid inventories. Fixed pressure; negligible vapor storage; illustrative linear hydraulics. This is not an experimentally validated equipment model.</p>
 <details><summary>Editable physical and numerical assumptions (فرض‌های مدل)</summary><div className="form-grid">
 {(Object.keys(setup) as (keyof DynamicSetup)[]).filter(k=>k!=='method').map(k=><label key={k} className="field">{k}<input aria-label={k} type="number" step="any" value={setup[k]} onChange={e=>setSetup({...setup,[k]:Number(e.target.value)})}/></label>)}
 <label className="field">Integrator<select value={setup.method} onChange={e=>setSetup({...setup,method:e.target.value as 'BDF'|'Radau'})}><option>BDF</option><option>Radau</option></select></label></div></details>
 <button className="primary" disabled={s.connection==='loading'||live?.status==='running'} onClick={()=>void s.initializeDynamic(setup,events)}>Initialize from steady state (مقداردهی اولیه)</button>
 <p>Duration {setup.duration_s} s · report interval {setup.sample_interval_s} s · internal maximum step {setup.max_step_s} s. Pacing never changes these tolerances.</p>
 </section><Controls/>
 <section className="panel module"><div className="panel-heading"><h3>Disturbances (اغتشاش‌ها)</h3><span className="tag">Independent flow and duty inputs</span></div>
 <div className="tabs"><button onClick={()=>preset('composition')}>1 · Feed composition → 0.40</button><button onClick={()=>preset('feed')}>2 · Feed +10%</button><button onClick={()=>preset('reflux')}>3 · Reflux +10%</button><button disabled={!s.snapshot} onClick={()=>preset('duty')}>4 · Duty +5%</button></div>
 <form onSubmit={e=>{e.preventDefault();add();}}><div className="form-grid"><label className="field">Simulation time (s)<input required type="number" min={live?.time_s??0} step="any" value={event.time_s} onChange={e=>setEvent({...event,time_s:Number(e.target.value)})}/></label><label className="field">Variable / units<select value={event.variable} onChange={e=>setEvent({...event,variable:e.target.value as Variable})}>{variables.map(v=><option key={v}>{v}</option>)}</select></label><label className="field">New value<input required type="number" step="any" value={event.value} onChange={e=>setEvent({...event,value:Number(e.target.value)})}/></label></div><button type="submit">{s.sessionId?'Schedule in session':'Add to initial schedule'}</button><button type="button" disabled={!s.sessionId||['completed','failed','stopped'].includes(live?.status??'')} onClick={()=>void s.applyDisturbance({...event,time_s:live?.time_s??0})}>Apply at last checkpoint</button></form>
 <p className="notice">A running worker can advance past the last displayed time; such an immediate request is rejected, never backdated. Pause first for an exact checkpoint change. Temperature steps specify subcooled liquid, not vapor quality.</p>
 <div className="table-wrap"><table><thead><tr><th>Time (s)</th><th>Variable</th><th>Value</th><th/></tr></thead><tbody>{(live?.scheduled_disturbances??events).map((e,i)=><tr key={i}><td>{e.time_s}</td><td>{e.variable}</td><td>{e.value}</td><td>{!s.sessionId&&<button onClick={()=>setEvents(events.filter((_,j)=>j!==i))}>Remove</button>}</td></tr>)}</tbody></table></div></section>
 <section className="panel module"><div className="panel-heading"><h3>Timeline & recorded states (خط زمان)</h3><strong>{value(s.snapshot?.time_s,1)} s {s.replayTime!==null?'· RECORDED FRAME':'· LIVE'}</strong></div>
 <label>Recorded frame<input aria-label="Timeline scrubber" type="range" min={0} max={Math.max(0,history.length-1)} value={s.replayTime===null?Math.max(0,history.length-1):index} disabled={!history.length} onChange={e=>void s.scrub(history[Number(e.target.value)].time_s)}/></label>
 <button onClick={()=>void s.scrub(null)}>Return to live state</button><button onClick={()=>s.setTimeRange(null)}>Reset chart zoom</button>
 <p>Retained points: {history.length} · discarded older points: {live?.history_dropped??0}. Scrubbing updates the shared stage inspection and 3D state; it does not rewind the solver.</p>
 {live?.session_error&&<p role="alert" className="notice">Stopped: {live.session_error}. Last accepted checkpoint retained.</p>}
 <div className="metrics-list"><div><span>Material conservation (relative)</span><strong>{live?.diagnostics.material_residual.toExponential(3)??'—'}</strong></div><div><span>Energy conservation (relative)</span><strong>{live?.diagnostics.energy_residual.toExponential(3)??'—'}</strong></div></div>
 <div className="export-options">{['csv','xlsx','json'].map(f=><button key={f} disabled={!s.sessionId} onClick={()=>window.open(dynamicApi.exportUrl(s.sessionId!,f),'_blank','noopener')}>Export {f.toUpperCase()}</button>)}<button disabled={!history.length} onClick={s.captureComparison}>Keep run for comparison</button><button onClick={s.clearComparisons}>Clear comparisons</button></div>
 <p>{s.comparisons.length} comparison runs retained in this browser workspace (maximum 3). Compare using identical initialization and schedules; no controller comparison is claimed.</p>
 </section><div className="two-columns"><Trends all/></div></>;
}
