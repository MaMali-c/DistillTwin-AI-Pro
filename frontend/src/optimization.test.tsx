import {describe,it,expect,vi,beforeEach} from 'vitest';
import {readFileSync} from 'node:fs';
import {render,screen,fireEvent,waitFor} from '@testing-library/react';
import Optimization,{studySchema} from './components/OptimizationWorkspace';
vi.mock('./components/Chart',()=>({default:()=>null}));
const {request}=vi.hoisted(()=>({request:vi.fn()}));
vi.mock('./api',()=>({request,base:''}));
describe('optimization workspace',()=>{
 beforeEach(()=>{sessionStorage.clear();request.mockReset();});
 it('renders a real MESH study response',async()=>{const result=JSON.parse(readFileSync('../reports/optimization/slsqp.json','utf8'));request.mockResolvedValueOnce({id:'actual-study'}).mockResolvedValue({id:'actual-study',status:'completed',progress:{evaluations:48,budget:48},result});render(<Optimization/>);fireEvent.click(screen.getByRole('button',{name:'Optimize My Column'}));await waitFor(()=>expect(screen.getByText(/9.586%/)).toBeInTheDocument());expect(screen.getByRole('button',{name:'Inspect static 3D profiles'})).toBeEnabled();});
 it('requires explicit execution and separates unimplemented features',()=>{render(<Optimization/>);expect(screen.getByRole('button',{name:'Optimize My Column'})).toBeEnabled();expect(screen.getByText(/Hydraulic flooding/)).toBeInTheDocument();});
 it('shows backend failure instead of fabricated savings',async()=>{request.mockRejectedValueOnce(new Error('backend unavailable'));render(<Optimization/>);fireEvent.click(screen.getByRole('button',{name:'Optimize My Column'}));await waitFor(()=>expect(screen.getByRole('alert')).toHaveTextContent('backend unavailable'));});
 it('rejects malformed results',()=>{expect(()=>studySchema.parse({id:'x',status:'completed',result:{}})).toThrow();});
});
