"""Evidence-scoped numerical verification. No whole-application validation label."""
import hashlib,platform,sys
from pathlib import Path
from datetime import datetime,timezone
from typing import Literal
import numpy as np
import scipy
from scipy.optimize import brentq
from pydantic import Field
from .steady import StrictModel,SolveRequest,solve
from .column_thermo import ColumnProperties,MODEL,N,POWERS
from .data import COMPONENTS
from .thermo import pure_enthalpy,latent_heat

class Evidence(StrictModel):
    test_id:str
    category:Literal['code_verification','solution_verification','model_validation','benchmark_comparison','operational_qualification']
    status:Literal['VERIFIED','VALIDATED','BENCHMARKED','INCONCLUSIVE','FAILED','NOT TESTED']
    model_version:str=MODEL
    configuration:dict
    reference_source:str
    units:str
    tolerance:float|None
    observed_error:float|None
    timestamp:str=Field(default_factory=lambda:datetime.now(timezone.utc).isoformat())
    reproducibility:dict
    notes:str=''

def environment():
    files=sorted(Path(__file__).parent.glob('*.py'))
    h=hashlib.sha256()
    for p in files:h.update(p.name.encode());h.update(p.read_bytes())
    return dict(application_version='0.7.0',source_sha256=h.hexdigest(),python=sys.version,numpy=np.__version__,scipy=scipy.__version__,platform=platform.platform(),random_seed=None)

def evidence(name,error,tol,config,units='dimensionless',reference='Independent balance reconstruction',notes='',category='solution_verification'):
    return Evidence(test_id=name,category=category,status='VERIFIED' if error is not None and error<=tol else 'FAILED',configuration=config,reference_source=reference,units=units,tolerance=tol,observed_error=error,reproducibility=environment(),notes=notes).model_dump()

# Independent equation evaluation: no production residual, bubble/dew solver or
# enthalpy routine is called. Correlation constants ARE shared (not independent data).
def pressures(t):
    b=4894*np.exp(562.02/t*np.dot(np.array(N),(1-t/562.02)**np.array(POWERS)))
    a,bb,c=COMPONENTS[1].antoine
    return np.array([b,100*np.power(10.,a-bb/(t+c))])

def enthalpy(t,x,phase):
    result=[]
    for c in COMPONENTS:
        a,alpha,beta,tc=c.latent_parameters
        def hvap(v):return 1000*a*np.exp(-alpha*v/tc)*(1-v/tc)**beta
        h=hvap(298.15)
        for j,(lo,hi) in enumerate(((298.15,300.),(300.,400.))):
            dt=max(0,min(t,hi)-lo);slope=(c.gas_cp[j+1]-c.gas_cp[j])/(hi-lo)
            h+=c.gas_cp[j]*dt+slope*dt*dt/2
        result.append(h if phase=='vapor' else h-hvap(t))
    return float(np.dot([x,1-x],result))

def mesh_check(s):
    cfg=SolveRequest.model_validate(s['configuration']);f=cfg.feed.flow_kmol_h;z=cfg.feed.benzene_fraction
    nodes=s['stages']+[s['kettle']];d=s['products']['distillate_kmol_h'];b=s['products']['bottoms_kmol_h']
    xd=s['products']['distillate_benzene'];xb=1-s['products']['bottoms_toluene'];reflux=s['condenser']['reflux_kmol_h']
    hc=enthalpy(s['condenser']['temperature_K'],xd,'liquid');hf=enthalpy(s['feed']['temperature_K'],z,'liquid')
    rows=[]
    for j,n in enumerate(nodes):
        x=n['x_benzene'];y=n['y_benzene'];l=n['liquid_flow_kmol_h'];v=n['vapor_flow_kmol_h'];t=n['temperature_K']
        prev=nodes[j-1] if j else None
        li=prev['liquid_flow_kmol_h'] if prev else reflux;xi=prev['x_benzene'] if prev else xd
        hi=enthalpy(prev['temperature_K'],xi,'liquid') if prev else hc
        nxt=nodes[j+1] if j<20 else None
        vi=nxt['vapor_flow_kmol_h'] if nxt else 0;yi=nxt['y_benzene'] if nxt else 0
        hvi=enthalpy(nxt['temperature_K'],yi,'vapor') if nxt else 0
        feed=f if j==cfg.column.feed_stage-1 else 0
        mass=li+vi+feed-l-v;benz=li*xi+vi*yi+feed*z-l*x-v*y
        energy=li*hi+vi*hvi+feed*hf-l*enthalpy(t,x,'liquid')-v*enthalpy(t,y,'vapor')+(s['duties']['reboiler_kW']*3600 if j==20 else 0)
        eq=np.array([y,1-y])-np.array([x,1-x])*pressures(t)/n['pressure_kPa']
        sums=max(abs(sum(n['liquid_composition'])-1),abs(sum(n['vapor_composition'])-1),abs(n['liquid_composition'][0]-x),abs(n['vapor_composition'][0]-y))
        rows.append(dict(stage=j+1,total=mass/f,benzene=benz/f,toluene=(mass-benz)/f,energy=energy/(f*35000),vle=float(max(abs(eq))),summation=sums))
    top=nodes[0];qc=s['duties']['condenser_kW']*3600;qr=s['duties']['reboiler_kW']*3600
    condenser=dict(total=(top['vapor_flow_kmol_h']-reflux-d)/f,
        benzene=(top['vapor_flow_kmol_h']*top['y_benzene']-(reflux+d)*xd)/f,
        energy=(top['vapor_flow_kmol_h']*enthalpy(top['temperature_K'],top['y_benzene'],'vapor')+qc-(reflux+d)*hc)/(f*35000),
        bubble=float(np.dot([xd,1-xd],pressures(s['condenser']['temperature_K']))/cfg.pressure.top_kPa-1))
    condenser['toluene']=condenser['total']-condenser['benzene']
    overall=dict(total=(f-d-b)/f,benzene=(f*z-d*xd-b*xb)/f,toluene=(f*(1-z)-d*(1-xd)-b*(1-xb))/f,
        energy=(f*hf+qr+qc-d*hc-b*enthalpy(nodes[-1]['temperature_K'],xb,'liquid'))/(f*35000))
    maximum=max([abs(v) for row in rows for k,v in row.items() if k!='stage']+[abs(v) for v in condenser.values()]+[abs(v) for v in overall.values()])
    physical=all(308.52<=n['temperature_K']<=384.66 and n['liquid_flow_kmol_h']>0 and n['vapor_flow_kmol_h']>0 and 0<=n['x_benzene']<=1 and 0<=n['y_benzene']<=1 for n in nodes)
    if not physical:maximum=max(1.,maximum)
    return dict(stages=rows,condenser=condenser,overall=overall,physical_bounds=physical,
        evidence=evidence('mesh.independent',maximum,1e-7,cfg.model_dump(),notes='Independent balance/enthalpy code; shared property coefficients. Energy scale F*35000 kJ/h, flow scale F; VLE and sums dimensionless. Not experimental validation.'))

def thermo_checks():
    p=ColumnProperties();rows=[];cfg={'pressure_kPa':101.325,'model':MODEL}
    for name,x,ref,tol in [('benzene',1.,353.3,.2),('toluene',0.,383.8,.3)]:
        pred=p.bubble_point(101.325,(x,1-x)).temperature_K
        row=evidence('thermo.boiling.'+name,abs(pred-ref),tol,cfg,'K','NIST SRD69 normal boiling point; docs/SOURCES.md',category='model_validation',notes='Reference comparison at a single pure-component condition; engineering acceptance band, not a confidence interval. Does not validate binary VLE.')
        row['status']='INCONCLUSIVE' if row['status']=='VERIFIED' else 'FAILED'
        rows.append(dict(evidence=row,predicted=pred,reference=ref))
    for dew in (False,True):
        fn=lambda t:sum(.5*101.325/pressures(t)) -1 if dew else sum(.5*pressures(t))/101.325-1
        ref=brentq(fn,308.52,384.66,xtol=1e-11)
        pred=(p.dew_point if dew else p.bubble_point)(101.325,(.5,.5)).temperature_K
        rows.append(dict(predicted=pred,reference=ref,evidence=evidence('thermo.'+('dew' if dew else 'bubble'),abs(pred-ref),1e-7,cfg,'K','Independent Brent root and correlation evaluation',notes='Shares correlation constants; implementation cross-check only.')))
    for i,c in enumerate(COMPONENTS):
        errors=[]
        for t in (298.15,333.,370.,384.):
            for phase in ('liquid','vapor'):errors.append(abs(enthalpy(t,1-i,phase)-pure_enthalpy(c,t,phase)))
            errors.append(abs(pure_enthalpy(c,t,'vapor')-pure_enthalpy(c,t,'liquid')-latent_heat(c,t)))
        rows.append(dict(predicted=None,reference=None,evidence=evidence('thermo.enthalpy.'+c.name,max(errors),1e-7,{'T_K':[298.15,333,370,384]},'kJ/kmol',notes='Independent analytical Cp integral; shared caloric parameters. hL(298.15)=0.')))
    # Separate historical data, not used to fit the production caloric parameters.
    for t,ref in [(313,33000),(328,32200),(343,31400),(353,30900)]:
        pred=latent_heat(COMPONENTS[0],t)
        e=evidence('thermo.latent.benzene.'+str(t),abs(pred/ref-1),.02,{'T_K':t},'relative error','NIST SRD69 / Svoboda, Vesely et al. 1973; C71432 Mask=4',category='model_validation',notes='Published uncertainty ±100 kJ/kmol; 2% engineering criterion is not uncertainty-normalized validation. Correlation discrepancy and measurement uncertainty remain distinct.')
        e['status']='INCONCLUSIVE' if e['status']=='VERIFIED' else 'FAILED'
        rows.append(dict(predicted=pred,reference=ref,evidence=e))
    return rows

class ValidationRequest(StrictModel):
    steady:SolveRequest=Field(default_factory=SolveRequest)
    include_dynamic:bool=True
    include_controls:bool=False
    duration_s:float=Field(30,ge=10,le=120)
    optimized:SolveRequest|None=None


def dynamic_study(c):
    from .dynamic import DynamicRequest,Trajectory,Disturbance
    req=DynamicRequest(steady=c.steady);req.integration.duration_s=c.duration_s
    ss=solve(c.steady);hold=Trajectory(req,ss).run();first=hold[0]
    drift={k:max(abs(a[k]-b[k]) for frame in hold for a,b in zip(frame['stages'],first['stages'])) for k in ['temperature_K','x_benzene','liquid_holdup_kmol']}
    for frame in hold:
        for k in drift:
            drift[k]=max(drift[k],abs(frame['kettle'][k]-first['kettle'][k]))
        drift['temperature_K']=max(drift['temperature_K'],abs(frame['condenser']['temperature_K']-first['condenser']['temperature_K']))
        drift['liquid_holdup_kmol']=max(drift['liquid_holdup_kmol'],abs(frame['condenser']['liquid_holdup_kmol']-first['condenser']['liquid_holdup_kmol']))
        drift['x_benzene']=max(drift['x_benzene'],abs(frame['products']['distillate_benzene']-first['products']['distillate_benzene']))
    scenarios=[]
    for variable,value in [('feed_flow_kmol_h',c.steady.feed.flow_kmol_h*1.1),('reflux_flow_kmol_h',ss['condenser']['reflux_kmol_h']*1.05),('reboiler_kW',ss['duties']['reboiler_kW']*1.05)]:
        r=req.model_copy(deep=True);r.disturbances=[Disturbance(time_s=c.duration_s/3,variable=variable,value=value)]
        frames=Trajectory(r,ss).run();event=next(f for f in frames if abs(f['time_s']-c.duration_s/3)<1e-8)
        maximum=max(max(f['diagnostics']['material_residual'],f['diagnostics']['energy_residual']) for f in frames)
        scenarios.append(dict(variable=variable,frames=frames,evidence=evidence('dynamic.disturbance.'+variable,maximum if event['controls'][variable]==value else 1.,1e-6,r.model_dump(),notes='Conservation and exact scheduled-event application; not experimental response validation.')))
    runs=[]
    for method,tol,step,sample in [('BDF',1e-6,2,5),('BDF',1e-8,1,5),('Radau',1e-8,1,5),('BDF',1e-8,1,2)]:
        r=req.model_copy(deep=True);r.integration.method=method;r.integration.rtol=tol;r.integration.atol=tol/100;r.integration.max_step_s=step;r.integration.sample_interval_s=sample
        r.disturbances=[Disturbance(time_s=c.duration_s/3,variable='feed_benzene_fraction',value=.4)]
        frames=Trajectory(r,ss).run();runs.append(dict(settings=r.integration.model_dump(),frames=frames))
    ref=np.array([[n['temperature_K'],n['x_benzene'],n['liquid_holdup_kmol']] for n in runs[2]['frames'][-1]['stages']])
    for r in runs:
        a=np.array([[n['temperature_K'],n['x_benzene'],n['liquid_holdup_kmol']] for n in r['frames'][-1]['stages']]);r['endpoint_error']=np.max(abs(a-ref),axis=0).tolist()
        r['max_material_residual']=max(f['diagnostics']['material_residual'] for f in r['frames']);r['max_energy_residual']=max(f['diagnostics']['energy_residual'] for f in r['frames'])
    return dict(hold=hold,drift=drift,runs=runs,scenarios=scenarios,evidence=[v['evidence'] for v in scenarios]+[evidence('dynamic.hold.'+k,v,{'temperature_K':1e-6,'x_benzene':1e-8,'liquid_holdup_kmol':1e-7}[k],req.model_dump(),{'temperature_K':'K','x_benzene':'mol/mol','liquid_holdup_kmol':'kmol'}[k],notes='Undisturbed numerical stationarity, not experimental validation.') for k,v in drift.items()]+[
        evidence('dynamic.method_tolerance',max(max(np.array(r['endpoint_error'])/np.array([1e-3,1e-5,1e-5])) for r in runs),1.,req.model_dump(),'scaled error',notes='Endpoint errors scaled by 0.001 K, 1e-5 mole fraction, 1e-5 kmol. Includes BDF/Radau, tolerance and output-grid changes; finite-horizon evidence only.')])

def optimization_check(base,optimized):
    from .optimization import Study,constraints,accounting
    cb=base.model_dump();co=optimized.model_dump();cb.pop('operating');co.pop('operating')
    if cb!=co:raise ValueError('Fixed configurations differ; savings comparison rejected')
    cfg=Study(steady=base);bounds=lambda s:all(a<=v<=b for a,v,b in zip(cfg.lower,[s.operating.reflux_ratio,s.operating.distillate_kmol_h],cfg.upper))
    a=solve(base);b=solve(optimized);checks=[mesh_check(s) for s in (a,b)]
    feasible=all(min(constraints(s,cfg))>=-1e-8 for s in (a,b)) and bounds(base) and bounds(optimized) and all(v['evidence']['status']=='VERIFIED' for v in checks)
    savings=100*(a['duties']['reboiler_kW']-b['duties']['reboiler_kW'])/a['duties']['reboiler_kW'] if feasible else None
    return dict(baseline=accounting(a),optimized=accounting(b),feasible=feasible,savings_percent=savings,checks=checks,criteria=cfg.model_dump(),reported_previous_percent=9.586102581016275,discrepancy_percentage_points=None if savings is None else savings-9.586102581016275)


def run_validation(c):
    meta=environment();s=solve(c.steady);mesh=mesh_check(s);thermo=thermo_checks();events=[mesh['evidence']]+[v['evidence'] for v in thermo]
    alternate=solve(c.steady,initialization='uniform');delta=max(abs(a['temperature_K']-b['temperature_K']) for a,b in zip(s['stages'],alternate['stages']))
    events.append(evidence('mesh.initialization',delta,1e-5,c.steady.model_dump(),'K',notes='Linear versus uniform composition initialization.'))
    tolerance_runs=[]
    for tol in (1e-8,1e-10):
        try:
            v=solve(c.steady,nonlinear_tolerance=tol);err=max(abs(a['temperature_K']-b['temperature_K']) for a,b in zip(s['stages'],v['stages']));e=evidence('mesh.tolerance.'+str(tol),err,1e-4,dict(configuration=c.steady.model_dump(),nonlinear_tolerance=tol),'K',notes='Acceptance residual gates unchanged; nonlinear stopping tolerances varied.')
            tolerance_runs.append(dict(tolerance=tol,evidence=e,diagnostics=v['diagnostics']));events.append(e)
        except ValueError as exc:
            e=evidence('mesh.tolerance.'+str(tol),1.,0.,{'nonlinear_tolerance':tol},notes=str(exc));events.append(e);tolerance_runs.append(dict(tolerance=tol,evidence=e))
    report=dict(nonlinear_sensitivity=tolerance_runs,configuration=c.model_dump(),environment=meta,snapshot=s,mesh=mesh,thermodynamics=thermo,evidence=events,
        hysys={'status':'NOT PERFORMED — REFERENCE DATA UNAVAILABLE'},experimental={'status':'NOT PERFORMED — REFERENCE DATA UNAVAILABLE'},operational_qualification={'status':'NOT TESTED','scope':'No industrial intended-use qualification'})
    if c.include_dynamic:
        report['dynamic']=dynamic_study(c);events.extend(report['dynamic']['evidence'])
    if c.include_controls:
        from .control_benchmark import benchmark,BenchmarkRequest
        from .dynamic import DynamicRequest
        report['controllers']=benchmark(BenchmarkRequest(duration_s=max(60,c.duration_s),dynamic=DynamicRequest(steady=c.steady)))
        events.append(evidence('controllers.identical_scenario',0 if report['controllers']['comparison_valid'] else 1,0,c.steady.model_dump(),notes='Real manual/PID/MPC benchmark; performance metrics do not establish physical-model validity.'))
    if c.optimized:report['optimization']=optimization_check(c.steady,c.optimized)
    for name,category in [('hysys','benchmark_comparison'),('experimental_column','model_validation'),('industrial_intended_use','operational_qualification')]:
        events.append(Evidence(test_id=name,category=category,status='NOT TESTED',configuration=c.steady.model_dump(),reference_source='Unavailable',units='not applicable',tolerance=None,observed_error=None,reproducibility=meta,notes='No external dataset or intended-use qualification protocol supplied.').model_dump())
    report['summary']={status:sum(e['status']==status for e in events) for status in ['VERIFIED','VALIDATED','BENCHMARKED','INCONCLUSIVE','FAILED','NOT TESTED']}
    report['limitations']=['Independent residual code shares property coefficients; no independent full-column experimental dataset.', 'Pure-property reference comparisons do not validate binary ideal VLE or the complete process.', 'Property-parameter uncertainty and operational qualification are not executed by this suite.', 'Optional surrogate validation and robust optimization remain unavailable; no probability distributions are invented.']
    return report

class IntervalStudy(StrictModel):
    steady:SolveRequest=Field(default_factory=SolveRequest)
    parameter:Literal['feed_flow_kmol_h','feed_benzene_fraction','reflux_ratio']='feed_benzene_fraction'
    lower:float
    upper:float
    points:int=Field(5,ge=2,le=11)
    assumption_source:str=Field(min_length=8,max_length=1000)

def interval_study(c):
    if not c.lower<c.upper:raise ValueError('Interval must be ordered')
    rows=[]
    for v in np.linspace(c.lower,c.upper,c.points):
        d=c.steady.model_dump();group,key={'feed_flow_kmol_h':('feed','flow_kmol_h'),'feed_benzene_fraction':('feed','benzene_fraction'),'reflux_ratio':('operating','reflux_ratio')}[c.parameter];d[group][key]=float(v)
        try:
            s=solve(SolveRequest.model_validate(d));from .optimization import accounting
            a=accounting(s);rows.append(dict(input=float(v),status='VERIFIED',outputs=a,quality_violation=a['distillate_benzene']<.99 or a['bottoms_benzene']>.01))
        except ValueError as e:rows.append(dict(input=float(v),status='FAILED',error=str(e)))
    good=[r for r in rows if 'outputs' in r]
    return dict(configuration=c.model_dump(),environment=environment(),rows=rows,
        ranges={k:[min(r['outputs'][k] for r in good),max(r['outputs'][k] for r in good)] for k in good[0]['outputs']} if good else {},
        scenario_violation_fraction=sum(r.get('quality_violation',True) for r in rows)/len(rows),
        interpretation='User-specified deterministic interval, not a probability distribution. Failed cases counted as unqualified. No confidence or probability-of-failure claim.')

class AlgorithmStudy(StrictModel):
    steady:SolveRequest=Field(default_factory=SolveRequest)
    budget:int=Field(8,ge=8,le=48)
    seeds:list[int]=Field(default_factory=lambda:[42,43],min_length=2,max_length=3)

def algorithm_study(c):
    from .optimization import Study,run_study
    if len(set(c.seeds))!=len(c.seeds) or any(v<0 for v in c.seeds):raise ValueError('Distinct nonnegative seeds required')
    rows=[]
    for algorithm in ['slsqp','bayesian','pareto']:
        for seed in c.seeds:
            r=run_study(Study(steady=c.steady,algorithm=algorithm,budget=c.budget,seed=seed))
            rows.append(dict(algorithm=algorithm,seed=seed,status=r['status'],objective=r['best']['energy']['reboiler_kW'] if r['best'] else None,search_evaluations=r['search_evaluations'],verification_evaluations=r['verification_evaluations'],wall_seconds=r['wall_seconds'],maximum_violation=max([max(0.,-min(v['constraints'])) for v in r['verified_candidates']],default=None),verified_candidates=r['verified_candidates']))
    distributions={}
    for name in ['slsqp','bayesian','pareto']:
        rr=[r for r in rows if r['algorithm']==name];a=[r['objective'] for r in rr if r['objective'] is not None]
        distributions[name]=dict(minimum=min(a) if a else None,maximum=max(a) if a else None,mean=float(np.mean(a)) if a else None,std=float(np.std(a)) if a else None,no_feasible_fraction=sum(r['objective'] is None for r in rr)/len(rr))
    return dict(configuration=c.model_dump(),environment=environment(),runs=rows,distributions=distributions,interpretation='Same search budget, independently counted verification cost. Pareto has a different objective tradeoff. Finite seed sample and host-load-dependent runtimes; no superiority or global-optimum claim.')
