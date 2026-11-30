import{useMemo}from'react';import type{Data}from'plotly.js';import Chart from './Chart';import{useWorkspace}from'../store';
export function Profiles({expanded=false}:{expanded?:boolean}){
 const snapshot=useWorkspace(s=>s.snapshot);
 const data=useMemo(()=>{const stages=[...(snapshot?.stages??[])].sort((a,b)=>a.stage-b.stage);
 const line=(key:'temperature_K'|'x_benzene'|'y_benzene',name:string,color:string):Data=>({x:stages.map(v=>v.stage),y:stages.map(v=>v[key]),type:'scatter',mode:'lines+markers',name,line:{color,width:2},marker:{size:4}});
 return {temperature:stages.length?[line('temperature_K','Temperature','#36d0ec')]:[],composition:stages.length?[line('x_benzene','Liquid xB','#36d0ec'),line('y_benzene','Vapor yB','#b497f5')]:[]};},[snapshot]);
 return <><Chart title="Temperature profile (دما)" unit="K" data={data.temperature} stage height={expanded?280:165}/><Chart title="Composition profiles (ترکیب)" unit="mol/mol" data={data.composition} stage height={expanded?280:165}/></>;
}
const metrics=[['distillate_benzene','Distillate benzene purity','mol/mol'],['bottoms_toluene','Bottoms toluene purity','mol/mol'],['reboiler_kW','Reboiler duty','kW'],['reflux_ratio','Reflux ratio','mol/mol'],['tray_holdup_kmol','Tray liquid holdup','kmol'],['bottoms_benzene','Bottoms benzene composition','mol/mol'],['tray_temperature_K','Stage temperatures','K'],['reflux_flow_kmol_h','Reflux flow','kmol/h'],['feed_flow_kmol_h','Feed flow','kmol/h'],['feed_benzene_fraction','Feed benzene composition','mol/mol'],['material_residual','Cumulative material residual','relative'],['energy_residual','Cumulative energy residual','relative']] as const;
export function Trends({all=false,metric=0}:{all?:boolean;metric?:number}){
 const live=useWorkspace(s=>s.liveSnapshot),snapshot=useWorkspace(s=>s.snapshot),selected=useWorkspace(s=>s.selectedStage),comparisons=useWorkspace(s=>s.comparisons);
 const datasets=useMemo(()=>metrics.map(([key])=>{
 const series=[{name:'Current',points:(live??snapshot)?.history??[]},...comparisons];
 return series.filter(s=>s.points.length).map((s,i)=>({type:'scatter',mode:'lines',name:s.name,x:s.points.map(v=>v.time_s),y:s.points.map(v=>key==='tray_holdup_kmol'?v.tray_holdup_kmol[selected-1]:key==='tray_temperature_K'?v.tray_temperature_K?.[selected-1]:v[key]),line:{color:['#38cfdf','#ecad66','#b497f5','#4edc9a'][i],width:2}} as Data));
 }),[live,snapshot,selected,comparisons]);
 return <>{metrics.map(([key,name,unit],i)=>(all||i===metric)&&<Chart key={name} title={name+(key.startsWith('tray_')?' · tray '+selected:'')} unit={unit} time data={datasets[i]} height={all?210:180}/>)}</>;
}
