import{Play,Pause,RotateCcw,WifiOff,Link2}from'lucide-react';import{useWorkspace,canCommand}from'../store';
import {dynamicDefaults} from '../dynamicApi';
export default function Controls(){
 const s=useWorkspace();
 return <section className="panel transport"><div><span className="eyebrow">SIMULATION ENGINE</span><strong>{s.snapshot?.status??'Not connected'} <small>{s.snapshot?'(وضعیت محاسبه‌شده)':'(هنوز نتیجه‌ای دریافت نشده)'}</small></strong></div><div className="transport-actions">{!s.sessionId&&<button disabled={s.connection==='loading'} onClick={()=>void s.initializeDynamic({...dynamicDefaults},[])}>Initialize dynamics (آماده‌سازی دینامیک)</button>}
 {(['start','pause','resume','reset','stop'] as const).map((action,i)=>{const Icon=[Play,Pause,Play,RotateCcw,Pause][i];return <button key={action} aria-label={action+' simulation'} disabled={!canCommand(s,action)} onClick={()=>void s.command(action)} title={!canCommand(s,action)?'Requires a validated dynamic backend':action}><Icon size={15}/>{action}</button>;})}</div><label className="field">Pacing (سرعت)<select aria-label="Simulation speed" value={s.config.speed} onChange={e=>void s.setSpeed(Number(e.target.value))}>{[.25,1,5,20,100].map(v=><option value={v} key={v}>{v}×</option>)}</select></label>{!s.sessionId&&<p className="notice">Initialize first, then Start. Defaults: tray 0.5 kmol, drum/kettle 5 kmol, hydraulic time 10 s, horizon 120 s. <button onClick={()=>s.setSection('Dynamic Simulation')}>Edit dynamic assumptions</button></p>}</section>;
}
export function ConnectionControl(){
 const s=useWorkspace();
 return <><button className="primary" disabled={s.connection==='loading'} onClick={()=>void s.solveSteady()}>Solve steady state (حل پایا)</button><button className="connect-button" disabled={s.connection==='loading'} onClick={()=>void s.connect()}><Link2 size={14}/>{s.connection==='loading'?'Connecting…':'Connect backend'}</button>{s.connection!=='disconnected'&&<button aria-label="Disconnect backend" onClick={s.disconnect}><WifiOff size={14}/></button>}</>;
}
