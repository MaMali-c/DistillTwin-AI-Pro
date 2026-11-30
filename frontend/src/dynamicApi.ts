import{request}from'./api';import{snapshotSchema,type SimulationConfig}from'./contracts';
export interface DynamicSetup{tray_holdup_kmol:number;drum_holdup_kmol:number;kettle_holdup_kmol:number;hydraulic_time_s:number;liquid_molar_volume_m3_kmol:number;minimum_inventory_fraction:number;maximum_inventory_factor:number;maximum_flow_kmol_h:number;maximum_duty_kW:number;duration_s:number;sample_interval_s:number;max_step_s:number;rtol:number;atol:number;method:'BDF'|'Radau';}
export const dynamicDefaults:DynamicSetup={tray_holdup_kmol:.5,drum_holdup_kmol:5,kettle_holdup_kmol:5,hydraulic_time_s:10,liquid_molar_volume_m3_kmol:.1,minimum_inventory_fraction:.1,maximum_inventory_factor:3,maximum_flow_kmol_h:5000,maximum_duty_kW:10000,duration_s:120,sample_interval_s:5,max_step_s:2,rtol:1e-7,atol:1e-9,method:'BDF'};
export type Variable='feed_flow_kmol_h'|'feed_benzene_fraction'|'feed_temperature_K'|'reflux_flow_kmol_h'|'reboiler_kW'|'distillate_kmol_h'|'bottoms_kmol_h';
export interface Disturbance{time_s:number;variable:Variable;value:number;}
export function steadyPayload(c:SimulationConfig){return{feed:{flow_kmol_h:c.feedFlow,benzene_fraction:c.feedFraction,condition:c.feedCondition==='saturated-liquid'?'saturated-liquid':'subcooled-liquid',temperature_K:c.feedCondition==='saturated-liquid'?null:c.feedTemperature},column:{trays:20,feed_stage:c.feedStage},pressure:{top_kPa:c.pressure,drop_per_stage_kPa:c.pressureDrop},operating:{reflux_ratio:c.refluxRatio,distillate_kmol_h:c.distillateFlow},thermodynamic_model:'ideal-raoult-column-v2'};}
const post=async(path:string,body:unknown={})=>snapshotSchema.parse(await request(path,{method:'POST',body:JSON.stringify(body)}));
const route=(id:string)=>'/api/dynamic/sessions/'+encodeURIComponent(id);
export const dynamicApi={
 initialize:(c:SimulationConfig,setup:DynamicSetup,events:Disturbance[])=>{const{duration_s,sample_interval_s,max_step_s,rtol,atol,method,...assumptions}=setup;return post('/api/dynamic/initialize',{steady:steadyPayload(c),assumptions,integration:{duration_s,sample_interval_s,max_step_s,rtol,atol,method,speed:c.speed},disturbances:events});},
 state:async(id:string)=>snapshotSchema.parse(await request(route(id)+'/state')),
 frame:async(id:string,t:number)=>snapshotSchema.parse(await request(route(id)+'/frames/'+t)),
 command:(id:string,action:string)=>post(route(id)+'/'+action),
 event:(id:string,event:Disturbance)=>post(route(id)+'/disturbances',event),
 speed:(id:string,value:number)=>post(route(id)+'/speed',{value}),
 delete:(id:string)=>request(route(id),{method:'DELETE'}),
 exportUrl:(id:string,format:string)=>((import.meta.env.VITE_API_BASE_URL as string|undefined)?.replace(/\/$/,'')??'')+route(id)+'/export/'+format,
};
