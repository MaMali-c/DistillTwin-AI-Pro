"""Reproducible numerical scenarios; not experimental benchmarks."""
import json,time
from pathlib import Path
import numpy as np
from distilltwin.steady import solve,SolveRequest
from distilltwin.dynamic import DynamicRequest,Trajectory
root=Path(__file__).resolve().parents[1];out=root/'reports/dynamic';out.mkdir(exist_ok=True)
steady=solve(SolveRequest());summary=[]
cases=[('hold',None,None),('feed_composition','feed_benzene_fraction',.4),('feed_flow','feed_flow_kmol_h',110),('reflux','reflux_flow_kmol_h',110),('duty','reboiler_kW',steady['duties']['reboiler_kW']*1.05)]
for name,variable,value in cases:
 req=DynamicRequest(integration={'duration_s':300,'sample_interval_s':5},disturbances=[] if variable is None else [dict(time_s=20,variable=variable,value=value)])
 (root/'config'/('dynamic_'+name+'.json')).write_text(req.model_dump_json(indent=2))
 q=Trajectory(req,steady);start=time.perf_counter();records=q.run()
 (out/(name+'.json')).write_text(json.dumps(records,indent=2))
 row=dict(scenario=name,elapsed_wall_s=time.perf_counter()-start,final_products=records[-1]['products'],
  final_diagnostics=records[-1]['diagnostics'],max_state_drift=float(max(abs(q.state[:44]-q.model.initial[:44]))),
  max_temperature_drift_K=max(abs(records[-1]['stages'][i]['temperature_K']-records[0]['stages'][i]['temperature_K']) for i in range(20)))
 summary.append(row);print(name,row,flush=True)
# Independent numerical resolution and explicit-assumption sensitivity cases.
for name,patch in [('tight',{'integration':{'rtol':1e-8,'atol':1e-10,'max_step_s':.5}}),
                   ('radau',{'integration':{'method':'Radau','rtol':1e-8,'atol':1e-10,'max_step_s':1}}),
                   ('half_inventory',{'assumptions':{'tray_holdup_kmol':.25,'drum_holdup_kmol':2.5,'kettle_holdup_kmol':2.5}}),
                   ('double_inventory',{'assumptions':{'tray_holdup_kmol':1,'drum_holdup_kmol':10,'kettle_holdup_kmol':10}}),
                   ('hydraulics_5s',{'assumptions':{'hydraulic_time_s':5}}),('hydraulics_20s',{'assumptions':{'hydraulic_time_s':20}})]:
 req=DynamicRequest.model_validate({**patch,'disturbances':[dict(time_s=20,variable='feed_flow_kmol_h',value=110)]})
 q=Trajectory(req,steady);records=q.run();summary.append(dict(scenario=name,configuration=req.model_dump(),final_products=records[-1]['products'],final_diagnostics=records[-1]['diagnostics']))
 print(name,'done',flush=True)
(out/'summary.json').write_text(json.dumps(summary,indent=2))
