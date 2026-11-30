import{describe,it,expect,vi}from'vitest';import{render,screen}from'@testing-library/react';import userEvent from'@testing-library/user-event';import Controls from'../components/Controls';import Operating from'../components/Operating';import{Optimization,Controller,Export}from'../components/Modules';import{useWorkspace}from'../store';import{defaults}from'../contracts';
vi.mock('../components/Chart',()=>({default:()=> <div>Chart unavailable</div>}));
describe('frontend controls',()=>{
 it('exposes disabled simulation actions',()=>{useWorkspace.getState().disconnect();render(<Controls/>);expect(screen.getByRole('button',{name:'start simulation'})).toBeDisabled();expect(screen.getByRole('button',{name:'pause simulation'})).toBeDisabled();});
 it('offers explicit execution through the physical optimization adapter',()=>{render(<Optimization/>);expect(screen.getByRole('button',{name:'Optimize My Column'})).toBeEnabled();});
 it('saves a valid local configuration',async()=>{useWorkspace.setState({config:{...defaults}});render(<Operating/>);await userEvent.click(screen.getByRole('button',{name:/Save draft/}));expect(await screen.findByText('Draft saved on this workspace.')).toBeInTheDocument();});
 it('switches controller editing mode without running algorithms',async()=>{render(<Controller/>);await userEvent.click(screen.getByRole('button',{name:'MPC'}));expect(screen.getByText('Prediction horizon (steps)')).toBeInTheDocument();expect(screen.getByRole('button',{name:'Activate controller'})).toBeDisabled();});
 it('disables data exports when no scientific data exists',()=>{useWorkspace.getState().disconnect();render(<Export/>);expect(screen.getByRole('button',{name:'Download backend snapshot'})).toBeDisabled();expect(screen.getByRole('button',{name:'Download configuration JSON'})).toBeEnabled();});
});

