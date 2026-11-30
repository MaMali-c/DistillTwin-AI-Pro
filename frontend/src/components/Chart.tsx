import {useEffect,useRef} from 'react';
import type{Data,Layout,PlotMouseEvent,PlotRelayoutEvent,PlotlyHTMLElement}from'plotly.js';
import {useWorkspace} from '../store';
type Props={title:string;unit:string;data:Data[];time?:boolean;stage?:boolean;height?:number;xLabel?:string};
export default function Chart({title,unit,data,time=false,stage=false,height=180,xLabel}:Props){
 const ref=useRef<HTMLDivElement>(null);const revision=useRef(0);
 const range=useWorkspace(s=>s.timeRange);const setRange=useWorkspace(s=>s.setTimeRange);const select=useWorkspace(s=>s.selectStage);
 const empty=data.length===0;
 useEffect(()=>{
 let gone=false;const ticket=++revision.current;const parent=ref.current;
 if(!parent)return;
 const element=document.createElement('div');parent.appendChild(element);
 let chart:PlotlyHTMLElement|undefined;
 let observer:ResizeObserver|undefined;
 void import('plotly.js-dist-min').then(async({default:Plotly})=>{
 if(gone||ticket!==revision.current)return;
 const axis={gridcolor:'#20364a',zerolinecolor:'#20364a',tickfont:{size:10,color:'#8da3b8'}};
 const layout:Partial<Layout>={autosize:true,height,margin:{l:48,r:14,t:12,b:36},paper_bgcolor:'transparent',plot_bgcolor:'transparent',font:{family:'Arial',color:'#94a3b8',size:11},showlegend:data.length>1,legend:{orientation:'h',y:1.2},xaxis:{...axis,title:{text:xLabel??(time?'Time (s)':'Tray · top → bottom')},...(time&&range?{range}:{}),...(stage?{dtick:5}: {})},yaxis:{...axis,title:{text:unit}},annotations:empty?[{text:'Awaiting simulation data',xref:'paper',yref:'paper',x:.5,y:.5,showarrow:false,font:{color:'#647e97',size:12}}]:[]};
 chart=await Plotly.newPlot(element,data,layout,{responsive:true,displaylogo:false,displayModeBar:'hover',modeBarButtonsToRemove:['lasso2d','select2d'],toImageButtonOptions:{format:'png',filename:title.replaceAll(' ','-'),width:1200,height:600,scale:2}});
 if(gone){Plotly.purge(element);return;}
 if(stage)chart.on('plotly_click',(e:PlotMouseEvent)=>{const n=Number(e.points[0]?.x);if(Number.isInteger(n)&&n>=1&&n<=20)select(n);});
 if(time)chart.on('plotly_relayout',(e:PlotRelayoutEvent)=>{if(e['xaxis.autorange'])setRange(null);else if(e['xaxis.range[0]']!==undefined&&e['xaxis.range[1]']!==undefined)setRange([Number(e['xaxis.range[0]']),Number(e['xaxis.range[1]'])]);});
 observer=new ResizeObserver(()=>{if(!gone)void Plotly.Plots.resize(element);});observer.observe(element);
 }).catch(()=>{if(!gone)element.textContent='Chart unavailable — reload to retry';});
 return()=>{gone=true;observer?.disconnect();element.remove();if(chart)void import('plotly.js-dist-min').then(({default:P})=>P.purge(element));};
 },[data,empty,height,range,select,setRange,stage,time,title,unit,xLabel]);
 return <section className="panel chart"><div className="panel-heading"><h3>{title}</h3><span className="unit">{unit}</span></div><div ref={ref} role="img" aria-label={title+(empty?' — no data':'')} style={{height}}/></section>;
}
