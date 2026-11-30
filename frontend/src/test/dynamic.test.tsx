import{it,expect,vi,beforeEach}from'vitest';import{readFileSync}from'node:fs';
import{render,screen}from'@testing-library/react';
import{snapshotSchema,defaults}from'../contracts';import{useWorkspace,canCommand}from'../store';
import{dynamicApi,dynamicDefaults}from'../dynamicApi';import DynamicWorkspace from'../components/DynamicWorkspace';
vi.mock('../dynamicApi',async importOriginal=>({...await importOriginal<typeof import('../dynamicApi')>(),dynamicApi:{initialize:vi.fn(),state:vi.fn(),frame:vi.fn(),command:vi.fn(),event:vi.fn(),speed:vi.fn(),delete:vi.fn().mockResolvedValue({deleted:true}),exportUrl:vi.fn()}}));
vi.mock('../components/Chart',()=>({default:()=> <div>Actual solver chart inputs</div>}));
const records=JSON.parse(readFileSync('../reports/dynamic/feed_flow.json','utf8'));
function frame(i:number,status:'idle'|'running'|'paused'|'completed'='running'){return snapshotSchema.parse({...records[i],session_id:'test-session',status,history:records.slice(0,i+1).map((r:{point:unknown})=>r.point)});}
beforeEach(()=>{useWorkspace.getState().disconnect();vi.clearAllMocks();useWorkspace.setState({config:{...defaults},comparisons:[]});});
it('initializes real dynamic data and enables only implemented commands',async()=>{
 vi.mocked(dynamicApi.initialize).mockResolvedValue(frame(0,'idle'));await useWorkspace.getState().initializeDynamic(dynamicDefaults,[]);
 expect(canCommand(useWorkspace.getState(),'start')).toBe(true);expect(useWorkspace.getState().capabilities.pid).toBe(false);
 render(<DynamicWorkspace/>);expect(screen.getByRole('button',{name:'start simulation'})).toBeEnabled();
});
it('live polling updates shared tray states from actual integration',async()=>{
 useWorkspace.setState({sessionId:'test-session'});vi.mocked(dynamicApi.state).mockResolvedValue(frame(5));await useWorkspace.getState().refresh();
 expect(useWorkspace.getState().snapshot?.stages[9].temperature_K).toBe(records[5].stages[9].temperature_K);
});
it('scrubbing changes displayed state while keeping live state separate',async()=>{
 useWorkspace.setState({sessionId:'test-session',liveSnapshot:frame(10),snapshot:frame(10)});
 vi.mocked(dynamicApi.frame).mockResolvedValue(frame(2));await useWorkspace.getState().scrub(records[2].time_s);
 vi.mocked(dynamicApi.state).mockResolvedValue(frame(11));await useWorkspace.getState().refresh();
 expect(useWorkspace.getState().snapshot?.time_s).toBe(records[2].time_s);expect(useWorkspace.getState().liveSnapshot?.time_s).toBe(records[11].time_s);
 await useWorkspace.getState().scrub(null);expect(useWorkspace.getState().snapshot?.time_s).toBe(records[11].time_s);
});
it('speed changes pacing without changing computed stage data',async()=>{
 const s=frame(2);useWorkspace.setState({sessionId:'test-session',snapshot:s});vi.mocked(dynamicApi.speed).mockResolvedValue(s);
 await useWorkspace.getState().setSpeed(20);expect(dynamicApi.speed).toHaveBeenCalledWith('test-session',20);expect(useWorkspace.getState().snapshot).toBe(s);
});
it('does not restore a late dynamic response after disconnect',async()=>{
 let finish!:(x:ReturnType<typeof frame>)=>void;useWorkspace.setState({sessionId:'test-session'});
 vi.mocked(dynamicApi.state).mockImplementation(()=>new Promise(r=>finish=r));const pending=useWorkspace.getState().refresh();useWorkspace.getState().disconnect();finish(frame(2));await pending;
 expect(useWorkspace.getState().snapshot).toBeNull();expect(useWorkspace.getState().sessionId).toBeNull();
});
it('retains at most three actual comparison traces',()=>{
 useWorkspace.setState({liveSnapshot:frame(3)});for(let i=0;i<5;i++)useWorkspace.getState().captureComparison();
 expect(useWorkspace.getState().comparisons).toHaveLength(3);expect(useWorkspace.getState().comparisons[0].points[1].time_s).toBe(records[1].time_s);
});
it('clears the old session when replacement initialization fails',async()=>{
 useWorkspace.setState({sessionId:'test-session',snapshot:frame(0,'idle'),liveSnapshot:frame(0,'idle')});
 vi.mocked(dynamicApi.initialize).mockRejectedValue(new Error('Infeasible specifications'));
 await useWorkspace.getState().initializeDynamic(dynamicDefaults,[]);
 expect(useWorkspace.getState().sessionId).toBeNull();
 expect(useWorkspace.getState().snapshot).toBeNull();
 expect(useWorkspace.getState().capabilities.dynamics).toBe(false);
 expect(useWorkspace.getState().message).toContain('Infeasible');
});
