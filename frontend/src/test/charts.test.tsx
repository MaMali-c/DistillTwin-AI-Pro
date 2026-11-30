import{it,expect,vi,beforeEach}from'vitest';
import{render,screen,waitFor}from'@testing-library/react';
import Chart from'../components/Chart';
const mocks=vi.hoisted(()=>({plot:vi.fn(),purge:vi.fn(),resize:vi.fn()}));
vi.mock('plotly.js-dist-min',()=>({default:{newPlot:mocks.plot,purge:mocks.purge,Plots:{resize:mocks.resize}}}));
beforeEach(()=>{vi.clearAllMocks();mocks.plot.mockResolvedValue({on:vi.fn()});vi.stubGlobal('ResizeObserver',class{observe(){} disconnect(){}});});
it('creates an empty plot without inventing data',async()=>{
 render(<Chart title="Temperature" unit="K" data={[]}/>);
 expect(screen.getByRole('img',{name:'Temperature — no data'})).toBeInTheDocument();
 await waitFor(()=>expect(mocks.plot).toHaveBeenCalled());
 expect(mocks.plot.mock.calls[0][1]).toEqual([]);
});
it('cleans up only its own chart node on navigation',async()=>{
 const{unmount}=render(<Chart title="Composition" unit="mol/mol" data={[]}/>);
 await waitFor(()=>expect(mocks.plot).toHaveBeenCalled());
 const element=mocks.plot.mock.calls[0][0] as HTMLElement;
 expect(element.isConnected).toBe(true);
 unmount();
 await waitFor(()=>expect(mocks.purge).toHaveBeenCalledWith(element));
 expect(element.isConnected).toBe(false);
});
