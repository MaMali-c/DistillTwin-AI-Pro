import{useState}from'react';import{useForm}from'react-hook-form';import{zodResolver}from'@hookform/resolvers/zod';import{Save}from'lucide-react';
import{configSchema,type SimulationConfig}from'../contracts';import{useWorkspace}from'../store';
export default function Operating(){
 const loading=useWorkspace(s=>s.connection==='loading');const config=useWorkspace(s=>s.config),save=useWorkspace(s=>s.saveConfig);const[saved,setSaved]=useState(false);
 const{register,handleSubmit,watch,formState:{errors}}=useForm<SimulationConfig>({resolver:zodResolver(configSchema),defaultValues:config});
 const numeric=(key:keyof SimulationConfig,label:string,unit:string,props:Record<string,unknown>={})=><label className="field" key={key}>{label}<span className="input-unit"><input type="number" step="any" {...props} {...register(key,{valueAsNumber:true})}/><span>{unit}</span></span>{errors[key]&&<small role="alert">{errors[key]?.message}</small>}</label>;
 return <section className="panel"><div className="panel-heading"><div><span className="eyebrow">OPERATING ENVELOPE</span><h2>Operating conditions <span>شرایط عملیاتی</span></h2></div><span className="tag amber">LOCAL DRAFT</span></div>
 <p className="notice">Editable specifications, not calculated results. Saving stores a local draft and clears stale simulation data. Use Solve steady state after saving to send this draft to the MESH solver.</p>
 <form onSubmit={handleSubmit(v=>{save(v);setSaved(true);})} onChange={()=>setSaved(false)}>
 <div className="form-grid">
 {numeric('feedFlow','Feed flow (دبی خوراک)','kmol/h',{min:0})}
 {numeric('feedFraction','Feed benzene fraction (ترکیب)','mol/mol',{min:0,max:1,step:.01})}
 <label className="field">Feed thermal condition<select {...register('feedCondition')}><option value="saturated-liquid">Saturated liquid (مایع اشباع)</option><option value="specified-temperature">Subcooled liquid temperature</option></select></label>
 {numeric('feedTemperature','Feed temperature (دما)','K',{disabled:watch('feedCondition')==='saturated-liquid'})}
 {numeric('feedStage','Feed tray (سینی خوراک)','1–20',{min:1,max:20,step:1})}
 {numeric('refluxRatio','Reflux ratio (نسبت رفلاکس)','L/D',{min:0})}
 {numeric('distillateFlow','Distillate withdrawal (دبی بالاسری)','kmol/h',{min:0})}
 {numeric('pressureDrop','Pressure drop per stage (افت فشار)','kPa',{min:0,max:2})}
 {numeric('pressure','Top pressure (فشار بالای برج)','kPa',{min:1,max:150})}
 <label className="field">Reboiler duty setpoint (ریبویلر)<span className="input-unit"><input type="number" step="any" placeholder="Not specified" {...register('reboilerDuty',{setValueAs:v=>v===''||v==null?null:Number(v)})}/><span>kW</span></span>{errors.reboilerDuty&&<small role="alert">{errors.reboilerDuty.message}</small>}</label>
 {numeric('speed','Requested simulation speed','×',{min:.25,max:20})}
 </div><p className="notice">Duty is an optional future dynamic setpoint. It is not an additional steady-state specification alongside reflux ratio and distillate withdrawal.</p>
 <div className="form-actions"><button className="primary" type="submit"><Save size={16}/>Save draft (ذخیره تنظیمات)</button><span role="status">{saved?'Draft saved on this workspace.':''}</span></div></form><p className="notice">Steady-state specifications: R and D. Both duties are calculated. No holdup is inferred. Temperature inputs must be subcooled liquid at feed-stage pressure.</p><button className="primary" disabled={loading} onClick={()=>void useWorkspace.getState().solveSteady()}>Solve saved steady state (حل پایا)</button></section>;
}
