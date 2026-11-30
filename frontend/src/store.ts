import { create } from 'zustand';
import {api} from './api';
import{dynamicApi,type DynamicSetup,type Disturbance}from'./dynamicApi';
import type{DynamicPoint}from'./contracts';
import {defaults,noCapabilities,type SimulationConfig,type SimulationSnapshot,type Connection,type Capabilities} from './contracts';
export const sections=['Process Overview','3D Digital Twin','Operating Conditions','Stage Profiles','Dynamic Simulation','Process Control','Energy Optimization','Validation & Diagnostics','Data Export','Documentation'] as const;
export type Section=typeof sections[number];
interface Workspace{
 sessionId:string|null;liveSnapshot:SimulationSnapshot|null;replayTime:number|null;
 comparisons:{name:string;points:DynamicPoint[]}[];captureComparison:()=>void;clearComparisons:()=>void;
 initializeDynamic:(setup:DynamicSetup,events:Disturbance[])=>Promise<void>;
 applyDisturbance:(event:Disturbance)=>Promise<void>;setSpeed:(speed:number)=>Promise<void>;scrub:(t:number|null)=>Promise<void>;
 section:Section;config:SimulationConfig;snapshot:SimulationSnapshot|null;connection:Connection;
 capabilities:Capabilities;message:string;selectedStage:number;shell:boolean;labels:boolean;flows:boolean;
 color:'temperature'|'composition';cameraRevision:number;timeRange:[number,number]|null;
 setSection:(v:Section)=>void;saveConfig:(v:SimulationConfig)=>void;selectStage:(v:number)=>void;
 toggle:(v:'shell'|'labels'|'flows')=>void;setColor:(v:'temperature'|'composition')=>void;
 resetCamera:()=>void;setTimeRange:(v:[number,number]|null)=>void;connect:()=>Promise<void>;
 solveSteady:()=>Promise<void>;disconnect:()=>void;refresh:()=>Promise<void>;command:(v:'start'|'pause'|'resume'|'reset'|'stop')=>Promise<void>;
}
let generation=0;
export const useWorkspace=create<Workspace>((set,get)=>({
 sessionId:null,liveSnapshot:null,replayTime:null,comparisons:[],
 section:'Process Overview',config:{...defaults},snapshot:null,connection:'disconnected',capabilities:{...noCapabilities},
 message:'Simulation backend not connected',selectedStage:10,shell:true,labels:true,flows:false,
 color:'temperature',cameraRevision:0,timeRange:null,
 setSection:section=>set({section}),saveConfig:config=>{if(get().sessionId)void dynamicApi.delete(get().sessionId!).catch(()=>{});generation++;set({sessionId:null,liveSnapshot:null,replayTime:null,config,snapshot:null,connection:'disconnected',capabilities:{...noCapabilities},message:'Draft saved locally — reconnect before requesting a new run'});},
 selectStage:selectedStage=>set({selectedStage}),toggle:key=>set({[key]:!get()[key]}),
 setColor:color=>set({color}),resetCamera:()=>set({cameraRevision:get().cameraRevision+1}),
 setTimeRange:timeRange=>set({timeRange}),
 disconnect:()=>{if(get().sessionId)void dynamicApi.delete(get().sessionId!).catch(()=>{});generation++;set({sessionId:null,liveSnapshot:null,replayTime:null,connection:'disconnected',snapshot:null,capabilities:{...noCapabilities},message:'Disconnected; results cleared'});},
 connect:async()=>{
 if(get().sessionId)void dynamicApi.delete(get().sessionId!).catch(()=>{});const ticket=++generation;set({sessionId:null,liveSnapshot:null,replayTime:null,connection:'loading',snapshot:null,capabilities:{...noCapabilities},message:'Checking backend capabilities…'});
 try{await api.health();let capabilities:Capabilities;
 try{capabilities=await api.capabilities();}catch(error){if(ticket!==generation)return;set({connection:'connected',message:'Property backend reachable; simulation API unavailable. '+String(error)});return;}
 if(ticket!==generation)return;
 if(!capabilities.steady_state){set({capabilities,connection:'connected',message:'Backend connected; no column solver available'});return;}
 set({capabilities,connection:'connected',message:'Steady-state MESH ready. Save specifications, then solve. Numerical verification is not experimental validation.'});
 }catch(error){if(ticket===generation)set({connection:'error',snapshot:null,capabilities:{...noCapabilities},message:String(error)});}
 },
 solveSteady:async()=>{
 if(get().connection==='loading')return;if(get().sessionId)void dynamicApi.delete(get().sessionId!).catch(()=>{});const ticket=++generation;set({sessionId:null,liveSnapshot:null,replayTime:null,snapshot:null,connection:'loading',message:'Solving coupled MESH balances…'});
 try{const snapshot=await api.solve(get().config);if(ticket===generation)set({snapshot,capabilities:{...noCapabilities,steady_state:true},connection:isValidated(snapshot)?'validated':'connected',message:'Steady state solved. Use Initialize dynamics, then Start to run transient simulation. Numerical verification only.'});}
 catch(error){if(ticket===generation)set({snapshot:null,connection:'error',message:String(error)});}
 },
 initializeDynamic:async(setup,events)=>{
 const ticket=++generation;const old=get().sessionId;if(old)void dynamicApi.delete(old).catch(()=>{});set({sessionId:null,capabilities:{...noCapabilities},connection:'loading',snapshot:null,liveSnapshot:null,replayTime:null,message:'Initializing dynamic MESH from a newly accepted steady solution…'});
 try{const snapshot=await dynamicApi.initialize(get().config,setup,events);if(ticket!==generation){if(snapshot.session_id)void dynamicApi.delete(snapshot.session_id);return;}
 set({sessionId:snapshot.session_id!,snapshot,liveSnapshot:snapshot,connection:'validated',capabilities:{...noCapabilities,steady_state:true,dynamics:true},message:'Dynamic state initialized. Illustrative equipment assumptions; numerical verification only.'});}
 catch(error){if(ticket===generation)set({connection:'error',message:String(error)});}
 },
 applyDisturbance:async(event)=>{const id=get().sessionId;if(!id)return;try{const snapshot=await dynamicApi.event(id,event);if(get().sessionId===id)set({liveSnapshot:snapshot,snapshot,replayTime:null,message:'Disturbance accepted at simulation time '+event.time_s+' s'});}catch(error){set({message:String(error)});}},
 setSpeed:async(speed)=>{const id=get().sessionId;set({config:{...get().config,speed}});if(id)try{await dynamicApi.speed(id,speed);}catch(error){set({message:String(error)});}},
 scrub:async(t)=>{set({replayTime:t});const id=get().sessionId;if(t===null){set({snapshot:get().liveSnapshot});return;}if(!id)return;
 try{const snapshot=await dynamicApi.frame(id,t);if(get().sessionId===id&&get().replayTime===t)set({snapshot});}catch(error){set({message:String(error)});}},
 captureComparison:()=>{const s=get().liveSnapshot??get().snapshot;if(s?.history.length)set({comparisons:[...get().comparisons.slice(-2),{name:'Run '+(get().comparisons.length+1),points:structuredClone(s.history)}]});},
 clearComparisons:()=>set({comparisons:[]}),
 refresh:async()=>{const ticket=generation;try{const id=get().sessionId;const snapshot=id?await dynamicApi.state(id):await api.snapshot();
 if(ticket===generation)set({liveSnapshot:id?snapshot:null,...(get().replayTime===null?{snapshot}:{}),connection:isValidated(snapshot)?'validated':'error',message:snapshot.session_error??'Dynamic conservation checked · simulation time '+(snapshot.time_s??0).toFixed(1)+' s'});
 }catch(error){if(ticket===generation)set({connection:'error',message:String(error)});}},
 command:async(command)=>{
 if(!canCommand(get(),command))return;
 const ticket=++generation;set({connection:'loading',message:'Waiting for backend acknowledgement…'});
 try{const snapshot=get().sessionId?await dynamicApi.command(get().sessionId!,command):await api.command(command as 'start'|'pause'|'resume'|'reset',get().config);if(ticket===generation)set({snapshot,liveSnapshot:snapshot,replayTime:null,connection:isValidated(snapshot)?'validated':'connected',message:'Backend acknowledged '+command});}
 catch(error){if(ticket===generation)set({connection:'error',snapshot:null,capabilities:{...noCapabilities},message:String(error)});}
 }
}));
export function isValidated(s:SimulationSnapshot){return s.validated&&s.diagnostics.converged&&s.diagnostics.property_domain_valid&&s.status!=='failed';}
export function canCommand(s:Pick<Workspace,'connection'|'capabilities'|'snapshot'>,command:'start'|'pause'|'resume'|'reset'|'stop'){
 if(command==='reset'&&s.capabilities.dynamics&&s.snapshot?.status==='failed')return true;
 if(s.connection!=='validated'||!s.capabilities.dynamics||!s.snapshot||!isValidated(s.snapshot))return false;
 const status=s.snapshot.status;
 return command==='stop'?['idle','running','paused'].includes(status):command==='pause'?status==='running':command==='resume'?status==='paused':command==='start'?status==='idle':status!=='running';
}

