import{describe,it,expect,vi,beforeEach}from'vitest';import{useWorkspace,canCommand}from'../store';import{defaults,noCapabilities,configSchema,snapshotSchema}from'../contracts';import{api}from'../api';
vi.mock('../api',()=>({api:{health:vi.fn(),capabilities:vi.fn(),snapshot:vi.fn(),command:vi.fn()}}));
beforeEach(()=>{vi.resetAllMocks();useWorkspace.getState().disconnect();useWorkspace.setState({config:{...defaults},selectedStage:10});});
describe('scientific integrity',()=>{
 it('starts without invented data',()=>{expect(useWorkspace.getState().snapshot).toBeNull();});
 it('blocks every dynamic command while disconnected',()=>{for(const action of ['start','pause','resume','reset'] as const)expect(canCommand(useWorkspace.getState(),action)).toBe(false);});
 it('validates feed composition and pressure',()=>{expect(configSchema.safeParse({...defaults,feedFraction:1.2}).success).toBe(false);expect(configSchema.safeParse({...defaults,pressure:0}).success).toBe(false);});
 it('rejects NaN and out of range thermal inputs',()=>{expect(configSchema.safeParse({...defaults,feedFlow:NaN}).success).toBe(false);expect(configSchema.safeParse({...defaults,feedCondition:'specified-temperature',feedTemperature:390}).success).toBe(false);});
 it('keeps nullable duty and accepts valid drafts',()=>expect(configSchema.parse(defaults).reboilerDuty).toBeNull());
 it('rejects malformed backend states',()=>expect(snapshotSchema.safeParse({validated:true,stages:[]}).success).toBe(false));
 it('clears capabilities after failed health request',async()=>{vi.mocked(api.health).mockRejectedValue(new Error('offline'));await useWorkspace.getState().connect();expect(useWorkspace.getState().connection).toBe('error');expect(useWorkspace.getState().capabilities).toEqual(noCapabilities);});
 it('does not mistake property-only health for a dynamic backend',async()=>{vi.mocked(api.health).mockResolvedValue({status:'ok',phase:1});vi.mocked(api.capabilities).mockRejectedValue(new Error('404'));await useWorkspace.getState().connect();expect(useWorkspace.getState().connection).toBe('connected');expect(canCommand(useWorkspace.getState(),'start')).toBe(false);});
 it('does not send unavailable commands',async()=>{await useWorkspace.getState().command('start');expect(api.command).not.toHaveBeenCalled();});
 it('updates the common selected stage',()=>{useWorkspace.getState().selectStage(15);expect(useWorkspace.getState().selectedStage).toBe(15);});
 it('saves local draft without backend mutation',()=>{useWorkspace.getState().saveConfig({...defaults,feedFlow:125});expect(useWorkspace.getState().config.feedFlow).toBe(125);expect(useWorkspace.getState().snapshot).toBeNull();expect(api.command).not.toHaveBeenCalled();});
 it('ignores a late connection response after disconnect',async()=>{let finish!:(v:unknown)=>void;vi.mocked(api.health).mockImplementation(()=>new Promise(r=>{finish=r;}));const pending=useWorkspace.getState().connect();useWorkspace.getState().disconnect();finish({status:'ok'});vi.mocked(api.capabilities).mockResolvedValue(noCapabilities);await pending;expect(useWorkspace.getState().connection).toBe('disconnected');});
});

