import {it,expect,vi} from 'vitest';
import {render,screen,fireEvent} from '@testing-library/react';
import Reliability from '../components/ReliabilityPanel';
vi.mock('../components/Chart',()=>({default:({title}:{title:string})=><div>{title}</div>}));
it('requires explicit uncertainty assumptions before running physics',()=>{
 const start=vi.fn();render(<Reliability pending={false} steady={{}} result={null} start={start} load={vi.fn()}/>);
 expect(screen.getByRole('button',{name:'Run assumed Monte Carlo'})).toBeDisabled();
 fireEvent.change(screen.getByLabelText('Assumption source / scope'),{target:{value:'Illustrative engineering uncertainty assumption'}});
 fireEvent.change(screen.getByLabelText('Independence justification'),{target:{value:'Independent input perturbations for screening only'}});
 fireEvent.click(screen.getByRole('button',{name:'Run assumed Monte Carlo'}));
 expect(start).toHaveBeenCalledWith('/api/validation/uncertainty/monte-carlo',expect.objectContaining({samples:16,seed:42,parameters:expect.arrayContaining([expect.objectContaining({basis:'engineering_assumption'})])}));
});
it('does not display results before evidence arrives and respects running state',()=>{
 render(<Reliability pending={true} steady={{}} result={null} start={vi.fn()} load={vi.fn()}/>);
 expect(screen.queryByText('Physical uncertainty samples')).not.toBeInTheDocument();
 expect(screen.getByRole('button',{name:'Run fixed-predictor mismatch'})).toBeDisabled();
});
