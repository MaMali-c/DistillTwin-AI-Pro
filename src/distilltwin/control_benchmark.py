"""Identical nonlinear plant, disturbances and constraints for all selected modes."""
from copy import deepcopy
from time import perf_counter
from typing import Literal
from pydantic import Field
from .steady import StrictModel,solve
from .dynamic import DynamicRequest,DynamicModel,Trajectory,Disturbance
from .control import ControlConfig,ControlRuntime
from .control_metrics import metrics

class BenchmarkRequest(StrictModel):
    scenario:Literal['feed_composition','feed_flow','setpoint','duty_limit']='feed_composition'
    duration_s:float=Field(default=300,ge=60,le=1800)
    event_s:float=Field(default=20,ge=0,le=300)
    modes:list[Literal['manual','pid','mpc']]=Field(default_factory=lambda:['manual','pid','mpc'],min_length=1,max_length=3)
    dynamic:DynamicRequest=Field(default_factory=DynamicRequest)
    control:ControlConfig=Field(default_factory=ControlConfig)
    prediction_dynamic:DynamicRequest|None=None

def benchmark(req):
    if req.event_s>=req.duration_s:raise ValueError('Event must precede end')
    if req.dynamic.disturbances:raise ValueError('Benchmark uses its named identical disturbance, not additional schedules')
    if len(set(req.modes))!=len(req.modes):raise ValueError('Duplicate controller mode')
    steady=solve(req.dynamic.steady);runs=[];start=perf_counter();target=None
    if req.scenario=='setpoint':
        design=req.dynamic.steady.model_copy(deep=True);design.operating.reflux_ratio*=1.01
        target=solve(design)
        proposed=[target['products']['distillate_kmol_h'],target['products']['bottoms_kmol_h'],target['condenser']['reflux_kmol_h'],target['duties']['reboiler_kW']]
        if any(not lo<=v<=hi for lo,v,hi in zip(req.control.lower,proposed,req.control.upper)):raise ValueError('Setpoint reference lies outside configured actuator bounds')
    for mode in req.modes:
        r=req.dynamic.model_copy(deep=True);r.integration.duration_s=req.duration_s
        r.disturbances=[]
        if req.scenario in ('feed_composition','feed_flow'):
            var='feed_benzene_fraction' if req.scenario=='feed_composition' else 'feed_flow_kmol_h'
            val=.4 if req.scenario=='feed_composition' else r.steady.feed.flow_kmol_h*1.1
            r.disturbances=[Disturbance(time_s=req.event_s,variable=var,value=val)]
        # For setpoint/constraint events split exactly at the requested time.
        elif req.event_s>0:r.disturbances=[Disturbance(time_s=req.event_s,variable='feed_flow_kmol_h',value=r.steady.feed.flow_kmol_h)]
        tr=Trajectory(r,steady);cfg=req.control.model_copy(deep=True);cfg.mode=mode
        predictor=DynamicModel(req.prediction_dynamic,steady) if req.prediction_dynamic else None
        ctl=ControlRuntime(tr.model,cfg,prediction_model=predictor);tr.controller=ctl
        records=[deepcopy(tr.latest)];failure=None;changed=False
        try:
            while tr.time<req.duration_s:
                if not changed and tr.time>=req.event_s-1e-8:
                    if req.scenario=='setpoint':
                        ctl.sp[2]=target['products']['distillate_benzene'];ctl.sp[3]=target['products']['bottoms_toluene']
                    if req.scenario=='duty_limit':
                        # Limit at current duty: no instantaneous violation/rate-limit conflict.
                        ctl.config.upper[3]=min(req.control.upper[3],steady['duties']['reboiler_kW']+1.);ctl.sp[3]=min(.999,ctl.sp[3]+.002)
                    if req.scenario in ('setpoint','duty_limit'):
                        ctl.last['setpoints']=ctl.sp.tolist();ctl.log[-1]['setpoints']=ctl.sp.tolist()
                    changed=True
                if tr.advance():records.append(deepcopy(tr.latest))
        except Exception as e:failure=f'{type(e).__name__}: {e}'
        runs.append(dict(mode=mode,completed=failure is None and tr.time>=req.duration_s,failure=failure,configuration=ctl.config.model_dump(),tuning=ctl.tuning,frames=records,control_history=list(ctl.log),metrics=metrics(records,list(ctl.log),ctl.config),max_material_residual=max(x['diagnostics']['material_residual'] for x in records),max_energy_residual=max(x['diagnostics']['energy_residual'] for x in records)))
    return dict(scenario=req.scenario,request=req.model_dump(),feasible_setpoint_reference=target,comparison_valid=all(r['completed'] for r in runs),validity_scope='Same nonlinear plant/settings/seed/horizon; numerical comparison only. Fallbacks and soft output violations must be considered.',runs=runs,elapsed_wall_s=perf_counter()-start)
