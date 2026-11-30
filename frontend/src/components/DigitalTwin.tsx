import {useMemo,useRef,useState} from 'react';
import{Canvas,useFrame}from'@react-three/fiber';
import{OrbitControls,Text3D,ContactShadows}from'@react-three/drei';
import{CatmullRomCurve3,Vector3,Color,type Mesh}from'three';
import{RotateCcw,Layers,Tags,Waypoints}from'lucide-react';
import font from 'three/examples/fonts/helvetiker_regular.typeface.json?url';
import ProcessSchematic from './ProcessSchematic';
import{useWorkspace}from'../store';import{value}from'../format';import Boundary from './Boundary';
type Point=[number,number,number];
const routes:{points:Point[];color:string}[]=[
 {points:[[-4.3,0,0],[-2.3,0,0],[-1.1,0,0]],color:'#2bd4e8'},
 {points:[[-1,4.4,0],[-1,5.1,0],[1.5,5.1,0],[2.8,5.1,0],[2.8,4.1,0]],color:'#ffb55a'},
 {points:[[2.8,3.7,0],[2.8,2,0]],color:'#70d8ee'},
 {points:[[2.8,1.3,0],[2.8,.8,0],[.4,.8,.5],[.4,3.8,.5],[-1,3.8,.5]],color:'#3ed8f5'},
 {points:[[3.6,1.7,0],[4.7,1.7,0],[5.4,1.7,0]],color:'#66e8d0'},
 {points:[[-1,-3.7,0],[.5,-3.7,0],[1.8,-3.2,0]],color:'#fc9471'},
 {points:[[2.3,-2.6,0],[.5,-2.6,.5],[.5,-3.8,.5],[-1,-3.8,.5]],color:'#ffb55a'},
 {points:[[3.5,-3.1,0],[3.8,-3.1,0],[3.8,-4.7,0],[5.3,-4.7,0]],color:'#fc9471'}
];
function Particle({curve,color}:{curve:CatmullRomCurve3;color:string}){
 const ref=useRef<Mesh>(null);
 useFrame(({clock})=>{ref.current?.position.copy(curve.getPoint((clock.elapsedTime*.12)%1));});
 return <mesh ref={ref}><sphereGeometry args={[.065,8,8]}/><meshBasicMaterial color={color}/></mesh>;
}
function Pipe({points,color,flows}:{points:Point[];color:string;flows:boolean}){
 const curve=useMemo(()=>new CatmullRomCurve3(points.map(p=>new Vector3(...p)),false,'catmullrom',.1),[points]);
 return <><mesh><tubeGeometry args={[curve,32,.045,8,false]}/><meshStandardMaterial color={color} metalness={.65} roughness={.25} emissive={color} emissiveIntensity={.12}/></mesh>{flows&&<Particle curve={curve} color={color}/>}</>;
}
function Label({position,children}:{position:Point;children:string}){return <Text3D position={position} font={font} size={.12} height={.005} curveSegments={3}><meshBasicMaterial color="#91b6cd"/>{children}</Text3D>;}
function Vessel({position,length=1.6,radius=.45}:{position:Point;length?:number;radius?:number}){
 return <group position={position} rotation={[0,0,Math.PI/2]}>
 <mesh><cylinderGeometry args={[radius,radius,length,32]}/><meshStandardMaterial color="#7996aa" metalness={.85} roughness={.23}/></mesh>
 {[-1,1].map(k=><mesh key={k} position={[0,k*length/2,0]} scale={[1,.35,1]}><sphereGeometry args={[radius,24,12]}/><meshStandardMaterial color="#acc0d0" metalness={.9} roughness={.18}/></mesh>)}
 {[-.65,0,.65].map((v,i)=><mesh key={i} position={[0,v*length/2,0]} rotation={[Math.PI/2,0,0]}><torusGeometry args={[radius+.025,.025,8,32]}/><meshStandardMaterial color="#3ccdf6" metalness={.7}/></mesh>)}
 </group>;
}
function Scene(){
 const s=useWorkspace(); const [hover,setHover]=useState<number|null>(null);
 const stages=s.snapshot?.stages??[];
 const vals=stages.map(v=>s.color==='temperature'?v.temperature_K:v.x_benzene);
 const lo=vals.length?Math.min(...vals):0,hi=vals.length?Math.max(...vals):1;
 const stageColor=(n:number)=>{const st=stages.find(v=>v.stage===n);if(!st)return '#466a81';const v=s.color==='temperature'?st.temperature_K:st.x_benzene;return new Color('#00b8ff').lerp(new Color('#ffac5d'),(v-lo)/Math.max(hi-lo,1e-9));};
 return <>
 <ambientLight intensity={1.1}/><directionalLight position={[-5,8,8]} intensity={3}/><pointLight position={[4,0,4]} color="#00b8ff" intensity={30}/>
 <group position={[-1,0,0]}>
 <mesh renderOrder={2}><cylinderGeometry args={[1,1,8.7,48,1,true]}/><meshPhysicalMaterial color="#75cbe8" transparent opacity={s.shell?.11:.72} metalness={.35} roughness={.15} side={2} depthWrite={false}/></mesh>
 {[-4.25,4.25].map(y=><mesh key={y} position={[0,y,0]} scale={[1,.4,1]}><sphereGeometry args={[1,32,16]}/><meshStandardMaterial color="#8097a9" metalness={.85} roughness={.2}/></mesh>)}
 {Array.from({length:20},(_,i)=>{const n=i+1,y=3.8-i*.4,selected=s.selectedStage===n;return <group key={n} position={[0,y,0]}>
 <mesh onClick={e=>{e.stopPropagation();s.selectStage(n);}} onPointerOver={e=>{e.stopPropagation();setHover(n);}} onPointerOut={()=>setHover(null)}>
 <cylinderGeometry args={[.94,.94,.055,32]}/><meshStandardMaterial color={selected?'#00d8ff':stageColor(n)} emissive={selected||hover===n?'#0087ac':'#000000'} emissiveIntensity={.7} metalness={.7} roughness={.3}/></mesh>
 {stages.find(v=>v.stage===n)?.liquid_holdup_kmol!=null&&<mesh position={[0,.07,0]} scale={[1,Math.max(.05,Number(stages.find(v=>v.stage===n)?.liquid_holdup_kmol)/Number(s.snapshot?.assumptions&&typeof s.snapshot.assumptions==='object'?'tray_holdup_kmol' in s.snapshot.assumptions?s.snapshot.assumptions.tray_holdup_kmol:1:1)),1]}><cylinderGeometry args={[.89,.89,.08,24]}/><meshStandardMaterial color={stageColor(n)} transparent opacity={.45}/></mesh>}
 <mesh rotation={[Math.PI/2,0,0]}><torusGeometry args={[1.015,.025,8,48]}/><meshStandardMaterial color={selected?'#9beaff':'#6b8598'} metalness={.85}/></mesh>
 {s.labels&&<Text3D position={[-1.35,-.04,1.05]} font={font} size={.13} height={.005} curveSegments={3} onClick={e=>{e.stopPropagation();s.selectStage(n);}}><meshBasicMaterial color={selected?'#9beaff':'#8ba6bc'}/>{String(n).padStart(2,'0')}</Text3D>}
 </group>;})}
 <mesh position={[0,-4.7,0]}><cylinderGeometry args={[1.3,1.5,.25,40]}/><meshStandardMaterial color="#354d61" metalness={.8}/></mesh>
 </group>
 <Vessel position={[2.8,4.1,0]} length={2.1}/><Vessel position={[2.8,1.8,0]} length={1.6} radius={.55}/><Vessel position={[2.3,-3.1,0]} length={2.2} radius={.5}/>
 {routes.map((r,i)=><Pipe key={i} {...r} points={i===0?r.points.map(([x,,z])=>[x,3.8-(s.config.feedStage-1)*.4,z] as Point):r.points} flows={s.flows}/>)}
 <Label position={[3.1,4.9,0]}>E-101 · CONDENSER</Label>
 <Label position={[3.2,2.7,0]}>V-101 · REFLUX DRUM</Label>
 <Label position={[2.6,-2.2,0]}>E-102 · KETTLE REBOILER</Label>
 <Label position={[-3.6,.5,0]}>F · FEED</Label>
 <Label position={[5.1,2.2,0]}>D · DISTILLATE</Label>
 <Label position={[4.8,-4.2,0]}>B · BOTTOMS</Label>
 <ContactShadows position={[0,-4.9,0]} opacity={.35} scale={22} blur={2} far={10} resolution={256} frames={1}/>
 <OrbitControls key={s.cameraRevision} makeDefault target={[.5,.1,0]} minDistance={9} maxDistance={28} maxPolarAngle={Math.PI*.85}/>
 </>;
}
export default function DigitalTwin(){
 const s=useWorkspace();const [schematic,setSchematic]=useState(false); const selected=s.snapshot?.stages.find(x=>x.stage===s.selectedStage);
 return <section className="panel twin-panel">
 <div className="panel-heading"><div><span className="eyebrow">LIVE PROCESS VIEW</span><h2>Column digital twin <span>مدل سه‌بعدی برج</span></h2></div><span className="tag">C-101</span></div>
 <div className="twin-toolbar"><button aria-pressed={schematic} onClick={()=>setSchematic(!schematic)}>{schematic?'Try 3D':'2D schematic'}</button><button aria-pressed={s.shell} onClick={()=>s.toggle('shell')}><Layers size={14}/>Shell</button><button aria-pressed={s.labels} onClick={()=>s.toggle('labels')}><Tags size={14}/>Labels</button><button aria-pressed={s.flows} onClick={()=>s.toggle('flows')}><Waypoints size={14}/>Schematic flow</button><button onClick={s.resetCamera}><RotateCcw size={14}/>Camera</button>
 <select aria-label="Color mapping" value={s.color} onChange={e=>s.setColor(e.target.value as 'temperature'|'composition')}><option value="temperature">Temperature</option><option value="composition">Composition</option></select></div>
 <div className="twin-canvas">{schematic?<ProcessSchematic/>:<Boundary fallback={<ProcessSchematic/>}><Canvas key={s.cameraRevision} camera={{position:[5,2,20],fov:38}} dpr={[1,1.5]} frameloop={s.flows?'always':'demand'} gl={{antialias:true,powerPreference:'low-power'}} fallback={<ProcessSchematic/>}><Scene/></Canvas></Boundary>}
 <div className="twin-badge"><span className="dot"/>20 EQUILIBRIUM TRAYS<br/><small>1 top → 20 bottom · feed tray {s.config.feedStage} (draft)</small></div>
 <div className="color-key"><span className={s.snapshot?'scale':'no-scale'}/><small>{s.snapshot?s.color+' · relative scale':'No calculated color data'}</small></div>
 </div>
 <div className="stage-inspector"><label>Inspect tray <select aria-label="Inspect tray" value={s.selectedStage} onChange={e=>s.selectStage(Number(e.target.value))}>{Array.from({length:20},(_,i)=><option key={i} value={i+1}>{i+1}</option>)}</select></label><div>T <strong>{value(selected?.temperature_K)} <small>K</small></strong></div><div>xB <strong>{value(selected?.x_benzene,4)}</strong></div><div>yB <strong>{value(selected?.y_benzene,4)}</strong></div><div>L <strong>{value(selected?.liquid_flow_kmol_h)} <small>kmol/h</small></strong></div><div>V <strong>{value(selected?.vapor_flow_kmol_h)} <small>kmol/h</small></strong></div><div>Holdup <strong>{value(selected?.liquid_holdup_kmol)} <small>kmol</small></strong></div></div>
 {s.snapshot?.controls&&<div className="panel-foot">F {value(s.snapshot.controls.feed_flow_kmol_h)} kmol/h · zF {value(s.snapshot.controls.feed_benzene_fraction,3)} · L₀ {value(s.snapshot.controls.reflux_flow_kmol_h)} kmol/h · Qᵣ {value(s.snapshot.duties.reboiler_kW)} kW · Qc {value(s.snapshot.duties.condenser_kW)} kW · time {value(s.snapshot.time_s,1)} s</div>}
 <div className="panel-foot">Liquid layer thickness indicates relative holdup, not measured level. Schematic geometry · not to scale · {s.flows?'Animated paths are illustrative, not CFD velocities':'Orbit: drag · Zoom: scroll · Pan: right-drag'} · {s.snapshot?'Backend state':'Awaiting calculated state'}</div>
 </section>;
}
