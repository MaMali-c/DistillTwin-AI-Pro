import {beforeEach,it,expect} from 'vitest';
import {render,screen,fireEvent} from '@testing-library/react';
import {readFileSync} from 'node:fs';
import ProcessSchematic from '../components/ProcessSchematic';
import {useWorkspace} from '../store';
import {snapshotSchema} from '../contracts';
beforeEach(()=>useWorkspace.getState().disconnect());
it('provides twenty keyboard-selectable trays without fabricated properties',()=>{
 render(<ProcessSchematic/>);
 expect(screen.getAllByRole('button',{name:/Inspect schematic tray/})).toHaveLength(20);
 fireEvent.keyDown(screen.getByRole('button',{name:'Inspect schematic tray 7'}),{key:'Enter'});
 expect(useWorkspace.getState().selectedStage).toBe(7);
 expect(screen.getByText('Qr — kW')).toBeInTheDocument();
});
it('displays actual backend duty and stage properties',()=>{
 const snapshot=snapshotSchema.parse(JSON.parse(readFileSync('../reports/steady-reference.json','utf8')));
 useWorkspace.setState({snapshot});
 render(<ProcessSchematic/>);
 expect(screen.getByText('Qr '+snapshot.duties.reboiler_kW.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2})+' kW')).toBeInTheDocument();
 expect(screen.getByRole('button',{name:'Inspect schematic tray 1'}).querySelector('title')?.textContent).toContain(snapshot.stages[0].temperature_K.toFixed(2));
});
