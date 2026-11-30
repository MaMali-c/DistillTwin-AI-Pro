import {useWorkspace} from '../store';
import {value} from '../format';

/** SVG fallback shares the actual simulation snapshot; it is not a 3D/CFD model. */
export default function ProcessSchematic(){
 const s=useWorkspace(),stages=s.snapshot?.stages??[];
 const values=stages.map(t=>s.color==='temperature'?t.temperature_K:t.x_benzene);
 const low=Math.min(...values),high=Math.max(...values);
 return <div style={{height:'100%',minHeight:430,padding:16}}>
 <p>Interactive 2D schematic (نمای شماتیک) · WebGL not required · not CFD</p>
 <svg viewBox="0 0 700 540" style={{width:'100%',height:'85%'}} aria-label="Calculated column schematic">
 <defs><linearGradient id="shell"><stop stopColor="#142d47"/><stop offset="1" stopColor="#264d65"/></linearGradient></defs>
 <rect x="220" y="45" width="130" height="460" rx="42" fill="url(#shell)" stroke="#69bedd" opacity={s.shell?0.75:1}/>
 <g fill="none" stroke="#00b8ff" strokeWidth="5" strokeDasharray={s.flows?'12 8':undefined}>{s.flows&&<animate attributeName="stroke-dashoffset" from="40" to="0" dur="2s" repeatCount="indefinite"/>}
 <path d="M285 45 V20 H510 V65 M510 110 V150 M480 185 H390 V70 H350 M540 185 H665 M350 465 H460 M510 490 V520 H665 M460 450 H380 V480 H350"/>
 <path d={'M35 '+(72+(s.config.feedStage-1)*21)+' H220'}/>
 </g>
 <g fill="#17263D" stroke="#69bedd" strokeWidth="2"><rect x="450" y="65" width="120" height="45" rx="15"/><rect x="455" y="150" width="110" height="65" rx="30"/><rect x="450" y="430" width="120" height="60" rx="20"/></g>
 <g fill="#F8FAFC" fontSize="13" textAnchor="middle"><text x="510" y="92">Condenser</text><text x="510" y="187">Reflux drum</text><text x="510" y="463">Reboiler</text><text x="620" y="173">Distillate</text><text x="620" y="508">Bottoms</text><text x="75" y={58+(s.config.feedStage-1)*21}>Feed</text></g>
 {Array.from({length:20},(_,i)=>{
 const n=i+1,t=stages.find(x=>x.stage===n),v=t?(s.color==='temperature'?t.temperature_K:t.x_benzene):null;
 const fraction=v===null?null:(v-low)/Math.max(high-low,1e-9);
 const color=fraction===null?'#466a81':`hsl(${200-fraction*170} 85% 58%)`;
 return <g key={n} role="button" tabIndex={0} aria-label={'Inspect schematic tray '+n} aria-pressed={s.selectedStage===n} onClick={()=>s.selectStage(n)} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();s.selectStage(n);}}} style={{cursor:'pointer'}}>
 <title>{'Tray '+n+' · T '+value(t?.temperature_K)+' K · xB '+value(t?.x_benzene,4)+' · M '+value(t?.liquid_holdup_kmol)+' kmol'}</title>
 <rect x="225" y={62+i*21} width="120" height="13" rx="3" fill={color} stroke={s.selectedStage===n?'white':'transparent'} strokeWidth="3"/>
 {s.labels&&<text x="207" y={73+i*21} textAnchor="end" fill="#d8e9f5" fontSize="12">{n}</text>}
 </g>;
 })}
 <g fill="#94a3b8" fontSize="12"><text x="440" y="125">Qc {value(s.snapshot?.duties.condenser_kW)} kW</text><text x="440" y="413">Qr {value(s.snapshot?.duties.reboiler_kW)} kW</text></g>
 </svg></div>;
}
