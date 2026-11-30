import{lazy,Suspense,useEffect,useState}from'react';import{FlaskConical,LayoutDashboard,Box,SlidersHorizontal,ChartNoAxesCombined,Activity,Gauge,Zap,ShieldCheck,Download,BookOpen,ChevronRight,PanelLeftClose,PanelLeft,ArrowUpRight,Radio,Flame,Snowflake,Droplets}from'lucide-react';
import{useWorkspace,sections}from'./store';import{value}from'./format';import{Profiles,Trends}from'./components/Charts';import Controls,{ConnectionControl}from'./components/Controls';import Operating from './components/Operating';import{Validation,Controller,Optimization,Export,Documentation}from'./components/Modules';import Boundary from './components/Boundary';import DynamicWorkspace from './components/DynamicWorkspace';
const DigitalTwin=lazy(()=>import('./components/DigitalTwin'));
const icons=[LayoutDashboard,Box,SlidersHorizontal,ChartNoAxesCombined,Activity,Gauge,Zap,ShieldCheck,Download,BookOpen];
const persian=['نمای کلی فرایند','مدل سه‌بعدی','شرایط عملیاتی','پروفایل سینی‌ها','شبیه‌سازی دینامیک','کنترل فرایند','بهینه‌سازی انرژی','اعتبارسنجی و عیب‌یابی','خروجی داده','مستندات'];
function Results(){const s=useWorkspace();return <section className="panel results"><div className="panel-heading"><h3>Key results <span>نتایج کلیدی</span></h3><Radio size={14}/></div><div className="result-grid">{[
 ['Distillate · benzene',s.snapshot?.products.distillate_benzene,'mol/mol',Droplets],
 ['Bottoms · toluene',s.snapshot?.products.bottoms_toluene,'mol/mol',Droplets],
 ['Distillate flow',s.snapshot?.products.distillate_kmol_h,'kmol/h',Droplets],
 ['Bottoms flow',s.snapshot?.products.bottoms_kmol_h,'kmol/h',Droplets],
 ['Reboiler duty',s.snapshot?.duties.reboiler_kW,'kW',Flame],
 ['Condenser duty',s.snapshot?.duties.condenser_kW,'kW',Snowflake]
 ].map(([label,v,unit,Icon],i)=>{const Glyph=Icon as typeof Droplets;return <div className={'result-card result-'+i} key={String(label)}><Glyph size={19}/><span>{String(label)}</span><strong>{value(v as number|undefined,i<2?4:2)}</strong><small>{String(unit)}</small></div>;})}</div></section>;}
function Energy(){const s=useWorkspace();return <section className="panel energy"><div className="panel-heading"><h3>Energy & performance <span>انرژی و عملکرد</span></h3><Zap size={15}/></div><div className="gauges">{[['Reboiler',s.snapshot?.duties.reboiler_kW],['Condenser',s.snapshot?.duties.condenser_kW]].map(([n,v])=><div className="gauge" key={String(n)}><div><strong>{value(v as number|undefined,1)}</strong><small>kW</small></div><span>{n}</span></div>)}</div><p>Equipment capacity and efficiency limits not supplied.</p></section>;}
export default function App(){
 const s=useWorkspace();const[collapsed,setCollapsed]=useState(false);const[metric,setMetric]=useState(0);
 useEffect(()=>{if(s.liveSnapshot?.status!=='running'||s.connection==='error'||s.connection==='disconnected')return;const id=setInterval(()=>void useWorkspace.getState().refresh(),1500);return()=>clearInterval(id);},[s.liveSnapshot?.status,s.connection]);
 const overview=s.section==='Process Overview';
 return <div className={'app '+(collapsed?'sidebar-collapsed':'')}><a className="skip-link" href="#workspace">Skip to workspace</a>
 <header className="topbar"><div className="brand"><div className="brand-icon"><FlaskConical size={26}/></div><div>DistillTwin <b>AI Pro</b><small>PROCESS INTELLIGENCE / BENZENE–TOLUENE</small></div></div><div className="topbar-mid"><span className="dot"/>ENGINEERING WORKSPACE <span className="version">v0.7 / SCIENTIFIC EVIDENCE</span></div><div className="identity"><span className="avatar">MA</span><div>Process Engineer<small>مهندس فرایند</small></div></div></header>
 <aside className="sidebar"><div className="sidebar-title"><span>WORKSPACE</span><button aria-label="Toggle sidebar" onClick={()=>setCollapsed(!collapsed)}>{collapsed?<PanelLeft size={16}/>:<PanelLeftClose size={16}/>}</button></div>
 <nav aria-label="Workspace navigation">{sections.map((section,i)=>{const Icon=icons[i];return <button key={section} aria-current={s.section===section?'page':undefined} title={section} onClick={()=>s.setSection(section)}><Icon size={18}/><span>{section}<small lang="fa">{persian[i]}</small></span>{s.section===section&&<ChevronRight size={14}/>}</button>;})}</nav>
 <div className="sidebar-status"><span className={'status-dot '+s.connection}/><strong>{s.connection==='validated'?'MESH verified':s.connection==='loading'?'Connecting':'Solver not ready'}</strong><p>{s.snapshot?'Numerical conservation passed · experimental validation pending':'No accepted column state'}</p></div><div className="sidebar-footer"><FlaskConical size={15}/><span>One process. Deeper insight.</span></div></aside>
 <main id="workspace"><div className="page-heading"><div><div className="breadcrumb">DISTILLATION <ChevronRight size={12}/> C-101 <ChevronRight size={12}/> WORKSPACE</div><h1>{s.section}<span>{persian[sections.indexOf(s.section)]}</span></h1><p>Continuous benzene–toluene distillation · engineering workspace</p></div><div className="connection-actions"><ConnectionControl/></div></div>
 <div className={'connection-banner '+s.connection} role="status"><span className={'status-dot '+s.connection}/><strong>{s.connection==='validated'?'NUMERICALLY VERIFIED':s.connection.toUpperCase()}</strong><span>{s.message}</span><span className="banner-end">No synthetic results</span></div>
 {(overview||s.section==='3D Digital Twin')&&<><div className={overview?'process-grid':'twin-full'}><div className="process-main"><Suspense fallback={<div className="panel empty">Loading 3D workspace…</div>}><Boundary><DigitalTwin/></Boundary></Suspense><Controls/></div>{overview&&<aside className="engineering-panel"><Results/><Profiles/></aside>}</div>{overview&&<div className="bottom-grid"><div className="trends-wrap"><div className="chart-select"><select aria-label="Trend metric" value={metric} onChange={e=>setMetric(Number(e.target.value))}>{['Distillate purity','Bottoms purity','Reboiler duty','Reflux ratio','Tray holdup'].map((n,i)=><option key={n} value={i}>{n}</option>)}</select></div><Trends metric={metric}/></div><Energy/><Optimization compact/></div>}</>}
 {s.section==='Operating Conditions'&&<Operating/>}
 {s.section==='Stage Profiles'&&<div className="two-columns"><Profiles expanded/></div>}
 {s.section==='Dynamic Simulation'&&<DynamicWorkspace/>}
 {s.section==='Process Control'&&<Controller/>}
 {s.section==='Energy Optimization'&&<Optimization/>}
 {s.section==='Validation & Diagnostics'&&<Validation/>}
 {s.section==='Data Export'&&<Export/>}
 {s.section==='Documentation'&&<Documentation/>}
 <footer><span><ShieldCheck size={12}/>Transparent models. Traceable results.</span><button onClick={()=>s.setSection('Documentation')}>Model documentation <ArrowUpRight size={12}/></button></footer>
 </main></div>;
}
