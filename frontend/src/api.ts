import { capabilitiesSchema,snapshotSchema,type SimulationConfig } from './contracts';
export const base=(import.meta.env.VITE_API_BASE_URL as string|undefined)?.replace(/\/$/,'')??'';
export async function request(path:string,init:RequestInit={}):Promise<unknown>{
 const controller=new AbortController(); const timeout=setTimeout(()=>controller.abort(),60000);
 try{
 const response=await fetch(base+path,{...init,signal:controller.signal,headers:{'Content-Type':'application/json',...init.headers}});
 if(!response.ok){let detail='';try{detail=JSON.stringify((await response.json()).detail);}catch{}throw new Error('HTTP '+response.status+' — '+detail);}
 return await response.json();
 }finally{clearTimeout(timeout);}
}
export const api={
 health:()=>request('/health'),
 solve:async(config:SimulationConfig)=>snapshotSchema.parse(await request('/api/steady-state/solve',{method:'POST',body:JSON.stringify({
 feed:{flow_kmol_h:config.feedFlow,benzene_fraction:config.feedFraction,condition:config.feedCondition==='saturated-liquid'?'saturated-liquid':'subcooled-liquid',temperature_K:config.feedCondition==='saturated-liquid'?null:config.feedTemperature},
 column:{trays:20,feed_stage:config.feedStage},pressure:{top_kPa:config.pressure,drop_per_stage_kPa:config.pressureDrop},
 operating:{reflux_ratio:config.refluxRatio,distillate_kmol_h:config.distillateFlow},thermodynamic_model:'ideal-raoult-column-v2'
 })})),
 capabilities:async()=>capabilitiesSchema.parse(await request('/api/capabilities')),
 snapshot:async()=>snapshotSchema.parse(await request('/api/simulation/state')),
 command:async(command:'start'|'pause'|'resume'|'reset',config:SimulationConfig)=>
 snapshotSchema.parse(await request('/api/simulation/command',{method:'POST',body:JSON.stringify({command,configuration:config})})),
};

