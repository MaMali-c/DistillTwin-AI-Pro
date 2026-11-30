import{it,expect,vi,beforeEach}from'vitest';
import{readFileSync}from'node:fs';
import{render,screen}from'@testing-library/react';
import{useWorkspace,canCommand}from'../store';
import{snapshotSchema,defaults,configSchema}from'../contracts';
import{api}from'../api';
import{Profiles}from'../components/Charts';
import{Validation}from'../components/Modules';
vi.mock('../api',()=>({api:{solve:vi.fn()}}));
vi.mock('../components/Chart',()=>({default:({data,title}:{data:{y:number[]}[];title:string})=><div data-testid={title}>{JSON.stringify(data)}</div>}));
// Captured by scripts/solve_reference.py from the real Python solver; test-only fixture.
const actual=JSON.parse(readFileSync('../reports/steady-reference.json','utf8'));
beforeEach(()=>{vi.resetAllMocks();useWorkspace.getState().disconnect();useWorkspace.setState({config:{...defaults}});});
it('accepts actual Python MESH output and preserves full metadata',()=>{
 const s=snapshotSchema.parse(actual);expect(s.stages).toHaveLength(20);expect(s.stages[0].liquid_holdup_kmol).toBeNull();expect(s.stagewise_residuals).toBeDefined();expect(s.products.distillate_kmol_h).toBe(50);
});
it('shows real solved profiles and diagnostics without enabling dynamic controls',async()=>{
 vi.mocked(api.solve).mockResolvedValue(snapshotSchema.parse(actual));await useWorkspace.getState().solveSteady();
 expect(useWorkspace.getState().connection).toBe('validated');expect(canCommand(useWorkspace.getState(),'start')).toBe(false);
 render(<><Profiles/><Validation/></>);
 expect(screen.getByTestId('Temperature profile (دما)')).toHaveTextContent(String(actual.stages[0].temperature_K));
 expect(screen.getByText('NUMERICAL CHECKS PASSED')).toBeInTheDocument();
});
it('clears stale results when a solve fails',async()=>{
 useWorkspace.setState({snapshot:snapshotSchema.parse(actual)});vi.mocked(api.solve).mockRejectedValue(new Error('PROPERTY_DOMAIN'));
 await useWorkspace.getState().solveSteady();expect(useWorkspace.getState().snapshot).toBeNull();expect(useWorkspace.getState().message).toContain('PROPERTY_DOMAIN');
});
it('does not restore late results after editing specifications',async()=>{
 let finish!:(v:ReturnType<typeof snapshotSchema.parse>)=>void;
 vi.mocked(api.solve).mockImplementation(()=>new Promise(r=>finish=r));const pending=useWorkspace.getState().solveSteady();
 useWorkspace.getState().saveConfig({...defaults,refluxRatio:3});finish(snapshotSchema.parse(actual));await pending;
 expect(useWorkspace.getState().snapshot).toBeNull();
});
it('rejects over-withdrawal and excessive kettle pressure',()=>{
 expect(configSchema.safeParse({...defaults,distillateFlow:100}).success).toBe(false);
 expect(configSchema.safeParse({...defaults,pressure:145,pressureDrop:1}).success).toBe(false);
});
