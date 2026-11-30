import { z } from 'zod';
const finite=z.number().finite();
const fraction=finite.min(0).max(1);
export const configSchema=z.object({
 feedFlow:finite.positive().max(10000), feedFraction:finite.gt(0).lt(1),
 feedCondition:z.enum(['saturated-liquid','specified-temperature']),
 feedTemperature:finite.min(298.15).max(400),
 feedStage:z.number().int().min(1).max(20),
 distillateFlow:finite.positive().max(10000),pressureDrop:finite.min(0).max(2),
 refluxRatio:finite.positive().max(20),reboilerDuty:finite.positive().max(100000).nullable(),
 pressure:finite.min(1).max(150),speed:finite.min(.25).max(20),
}).superRefine((v,c)=>{if(v.feedCondition==='specified-temperature'&&v.feedTemperature>384.66)
 c.addIssue({code:'custom',path:['feedTemperature'],message:'Column VLE range ends at 384.66 K'});
 if(v.distillateFlow>=v.feedFlow)c.addIssue({code:'custom',path:['distillateFlow'],message:'Distillate must be less than feed'});
 if(v.pressure+20*v.pressureDrop>150)c.addIssue({code:'custom',path:['pressureDrop'],message:'Kettle pressure must be at most 150 kPa'});});
export type SimulationConfig=z.infer<typeof configSchema>;
export interface FeedStream {flow_kmol_h:number;benzene_fraction:number;temperature_K:number;enthalpy_kJ_kmol:number;}
export interface ProductStream extends FeedStream {phase:'liquid'|'vapor';}
export interface ThermodynamicProperties {temperature_K:number;pressure_kPa:number;enthalpy_kJ_kmol:number;cp_kJ_kmol_K:number;model:string;domain_valid:boolean;}
const stageSchema=z.object({stage:z.number().int().min(1).max(20),temperature_K:finite.positive(),
 pressure_kPa:finite.positive(),x_benzene:fraction,y_benzene:fraction,liquid_flow_kmol_h:finite.positive().optional(),vapor_flow_kmol_h:finite.positive().optional(),liquid_holdup_kmol:finite.nonnegative().nullable()}).passthrough();
export type StageState=z.infer<typeof stageSchema>;
const pointSchema=z.object({time_s:finite.nonnegative(),distillate_benzene:fraction,bottoms_toluene:fraction,
 reboiler_kW:finite,reflux_ratio:finite.nonnegative(),tray_holdup_kmol:z.array(finite.nonnegative()).length(20),
 bottoms_benzene:fraction.optional(),condenser_kW:finite.optional(),reflux_flow_kmol_h:finite.optional(),
 feed_flow_kmol_h:finite.optional(),feed_benzene_fraction:fraction.optional(),tray_temperature_K:z.array(finite).length(20).optional(),
 material_residual:finite.optional(),energy_residual:finite.optional()});
export type DynamicPoint=z.infer<typeof pointSchema>;
export interface ControllerState {mode:'manual'|'pid'|'mpc';enabled:boolean;setpoint:number;measurement:number|null;output:number|null;}
export interface OptimizationResult {id:string;rigorously_rechecked:boolean;energy_kW:number;distillate_purity:number;bottoms_purity:number;config:SimulationConfig;}
export const snapshotSchema=z.object({
 schema_version:z.literal(1),run_id:z.string().min(1),timestamp:z.string().datetime({offset:true}),
 validated:z.boolean(),status:z.enum(['idle','running','paused','completed','failed','stopped']),
 stages:z.array(stageSchema).length(20).refine(s=>new Set(s.map(v=>v.stage)).size===20,'Duplicate stage numbers'),
 products:z.object({distillate_benzene:fraction,bottoms_toluene:fraction,distillate_kmol_h:finite.positive().optional(),bottoms_kmol_h:finite.positive().optional()}).passthrough(),
 duties:z.object({reboiler_kW:finite,condenser_kW:finite}),
 diagnostics:z.object({converged:z.boolean(),material_residual:finite.nonnegative(),
 energy_residual:finite.nonnegative(),property_domain_valid:z.boolean(),warnings:z.array(z.string()),
 benchmark_deviation:finite.nullable(),max_scaled_mesh_residual:finite.nonnegative().optional(),
 benzene_balance_kmol_h:finite.optional(),toluene_balance_kmol_h:finite.optional(),energy_balance_kJ_h:finite.optional(),
 temperature_min_K:finite.optional(),temperature_max_K:finite.optional(),flow_min_kmol_h:finite.optional(),flow_max_kmol_h:finite.optional(),function_evaluations:finite.optional(),termination_reason:z.string().optional()}).passthrough(),
 session_id:z.string().optional(),time_s:finite.optional(),duration_s:finite.optional(),history_dropped:finite.optional(),
 session_error:z.string().nullable().optional(),speed:finite.optional(),
 controls:z.object({feed_flow_kmol_h:finite,feed_benzene_fraction:fraction,reflux_flow_kmol_h:finite,reboiler_kW:finite,distillate_kmol_h:finite,bottoms_kmol_h:finite}).passthrough().optional(),
 scheduled_disturbances:z.array(z.object({time_s:finite,variable:z.string(),value:finite})).optional(),
 condenser:z.object({reflux_kmol_h:finite,liquid_holdup_kmol:finite.optional()}).passthrough().optional(),
 validation_scope:z.string().optional(),
 history:z.array(pointSchema).max(10000).refine(h=>h.every((p,i)=>i===0||p.time_s>=h[i-1].time_s),'Time must be ordered')
}).passthrough();
export type SimulationSnapshot=z.infer<typeof snapshotSchema>;
export type SolverDiagnostics=SimulationSnapshot['diagnostics'];
export type Connection='disconnected'|'loading'|'connected'|'validated'|'error';
export const capabilitiesSchema=z.object({schema_version:z.literal(1),steady_state:z.boolean(),
 dynamics:z.boolean(),pid:z.boolean(),mpc:z.boolean(),optimization:z.boolean()});
export type Capabilities=z.infer<typeof capabilitiesSchema>;
export const defaults:SimulationConfig={feedFlow:100,feedFraction:.5,feedCondition:'saturated-liquid',
 distillateFlow:50,pressureDrop:0,feedTemperature:365.21,feedStage:10,refluxRatio:2,reboilerDuty:null,pressure:101.325,speed:1};
export const noCapabilities:Capabilities={schema_version:1,steady_state:false,dynamics:false,pid:false,mpc:false,optimization:false};

