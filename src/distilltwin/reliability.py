"""Assumption-labelled uncertainty and fixed-predictor closed-loop studies.

No fit to external data and no experimental validation claim. Every uncertainty
sample is solved by the production MESH solver and independently checked.
"""
from typing import Literal
import numpy as np
from scipy.stats import spearmanr, truncnorm
from pydantic import Field, model_validator
from .steady import StrictModel, SolveRequest, solve
from .verification import environment, mesh_check
from .optimization import accounting

PARAMETERS = {
    'feed_flow_kmol_h': ('feed', 'flow_kmol_h'),
    'feed_benzene_fraction': ('feed', 'benzene_fraction'),
    'feed_temperature_K': ('feed', 'temperature_K'),
    'reflux_ratio': ('operating', 'reflux_ratio'),
    'distillate_kmol_h': ('operating', 'distillate_kmol_h'),
}

class UncertainParameter(StrictModel):
    name: Literal['feed_flow_kmol_h','feed_benzene_fraction','feed_temperature_K','reflux_ratio','distillate_kmol_h']
    distribution: Literal['uniform','triangular','truncated_normal']
    lower: float
    upper: float
    center: float | None = None
    std: float | None = Field(default=None, gt=0)
    source: str = Field(min_length=12, max_length=1000)
    basis: Literal['engineering_assumption','measured']

    @model_validator(mode='after')
    def bounds(self):
        if self.lower >= self.upper: raise ValueError('Ordered bounds required')
        if self.name == 'feed_benzene_fraction' and not 0 < self.lower < self.upper < 1:
            raise ValueError('Composition support must be inside (0,1)')
        if self.name != 'feed_benzene_fraction' and self.lower <= 0: raise ValueError('Positive support required')
        if self.distribution != 'uniform' and (self.center is None or not self.lower < self.center < self.upper):
            raise ValueError('Interior center required for triangular/normal distribution')
        if self.distribution == 'truncated_normal' and self.std is None: raise ValueError('Normal standard deviation required')
        if self.distribution == 'uniform' and (self.center is not None or self.std is not None): raise ValueError('Uniform accepts bounds only')
        if self.distribution == 'triangular' and self.std is not None: raise ValueError('Triangular accepts bounds and center only')
        return self

class UncertaintyStudy(StrictModel):
    steady: SolveRequest = Field(default_factory=SolveRequest)
    parameters: list[UncertainParameter] = Field(min_length=1, max_length=4)
    samples: int = Field(default=16, ge=4, le=128)
    seed: int = Field(default=42, ge=0, le=2**32-1)
    independence_justification: str = Field(min_length=12, max_length=1000)
    minimum_distillate_benzene: float = Field(default=.99, gt=0, lt=1)
    maximum_bottoms_benzene: float = Field(default=.01, gt=0, lt=1)

    @model_validator(mode='after')
    def distinct(self):
        if len({p.name for p in self.parameters}) != len(self.parameters): raise ValueError('Duplicate uncertain parameter')
        if any(p.name == 'feed_temperature_K' for p in self.parameters) and self.steady.feed.condition != 'subcooled-liquid':
            raise ValueError('Temperature sampling requires an explicitly subcooled-liquid feed')
        return self

def sample_inputs(c):
    rng = np.random.default_rng(c.seed)
    columns = {}
    for p in c.parameters:
        if p.distribution == 'uniform': v = rng.uniform(p.lower,p.upper,c.samples)
        elif p.distribution == 'triangular': v = rng.triangular(p.lower,p.center,p.upper,c.samples)
        else: v = truncnorm.rvs((p.lower-p.center)/p.std,(p.upper-p.center)/p.std,loc=p.center,scale=p.std,size=c.samples,random_state=rng)
        columns[p.name] = v.tolist()
    return [{k:v[i] for k,v in columns.items()} for i in range(c.samples)]

def uncertainty_study(c):
    rows=[]
    for i,inputs in enumerate(sample_inputs(c)):
        spec=c.steady.model_dump()
        for key,value in inputs.items():
            group,field=PARAMETERS[key];spec[group][field]=value
        try:
            snapshot=solve(SolveRequest.model_validate(spec));check=mesh_check(snapshot)
            if check['evidence']['status']!='VERIFIED': raise ValueError('Independent conservation check failed')
            outputs=accounting(snapshot)
            violation=outputs['distillate_benzene']<c.minimum_distillate_benzene or outputs['bottoms_benzene']>c.maximum_bottoms_benzene
            rows.append(dict(index=i,inputs=inputs,status='VERIFIED',outputs=outputs,quality_violation=violation,max_scaled_residual=check['evidence']['observed_error']))
        except ValueError as e: rows.append(dict(index=i,inputs=inputs,status='FAILED',error=str(e)))
    good=[r for r in rows if r['status']=='VERIFIED']; failed=len(rows)-len(good)
    stats={};ranking=[]
    for key in ['reboiler_kW','distillate_benzene','bottoms_benzene']:
        v=np.array([r['outputs'][key] for r in good])
        stats[key]=dict(minimum=float(v.min()),maximum=float(v.max()),mean=float(v.mean()),std_sample=float(v.std(ddof=1)) if len(v)>1 else None,p05=float(np.quantile(v,.05)),p95=float(np.quantile(v,.95))) if len(v) else None
        for p in c.parameters:
            x=[r['inputs'][p.name] for r in good]
            rho=float(spearmanr(x,v).statistic) if len(v)>=4 and np.ptp(v)>0 and np.ptp(x)>0 else None
            ranking.append(dict(parameter=p.name,output=key,spearman=rho,absolute_spearman=abs(rho) if rho is not None else None))
    ranking.sort(key=lambda r:r['absolute_spearman'] if r['absolute_spearman'] is not None else -1,reverse=True)
    return dict(configuration=c.model_dump(),environment=environment()|{'random_seed':c.seed},rows=rows,statistics=stats,sensitivity_ranking=ranking,
        solved_samples=len(good),failed_samples=failed,quality_violations=sum(r['quality_violation'] for r in good),
        qualified_fraction=sum(not r['quality_violation'] for r in good)/c.samples,
        interpretation='Independent draws from declared distributions only. Quantiles and ranks conditional on successful solves. Failed samples are unqualified, not demonstrated quality violations. Finite Monte Carlo estimates, not measured plant probabilities; no experimental validation. Spearman ranks are screening, not causal or global sensitivity indices.',
        limitations=['Property coefficients and measurement errors are not inferred from these feed/operating distributions. Supply justified property/sensor data for those studies.'])

class RobustnessStudy(StrictModel):
    duration_s: float = Field(default=120, ge=60, le=600)
    factors: list[float] = Field(default_factory=lambda:[.5,1.,2.],min_length=2,max_length=5)
    assumption_source: str = Field(min_length=12,max_length=1000)
    @model_validator(mode='after')
    def valid(self):
        if len(set(self.factors))!=len(self.factors) or any(not np.isfinite(f) or not .1<=f<=10 for f in self.factors):
            raise ValueError('Distinct finite hydraulic factors within [0.1,10] required')
        return self

def robustness_study(c):
    from .control_benchmark import benchmark,BenchmarkRequest
    from .dynamic import DynamicRequest
    nominal=DynamicRequest();runs=[]
    for factor in c.factors:
        plant=nominal.model_copy(deep=True);plant.assumptions.hydraulic_time_s*=factor
        req=BenchmarkRequest(duration_s=c.duration_s,dynamic=plant,prediction_dynamic=nominal,modes=['pid','mpc'])
        result=benchmark(req)
        runs.append(dict(hydraulic_factor=factor,result=result))
    return dict(configuration=c.model_dump(),environment=environment(),runs=runs,
        status='VERIFIED' if all(r['result']['comparison_valid'] and all(v['max_material_residual']<1e-6 and v['max_energy_residual']<1e-6 for v in r['result']['runs']) for r in runs) else 'FAILED',
        interpretation='Nonlinear plant hydraulic time varies; PID tuning and MPC predictor fixed at nominal 10 s. Same initial steady state, sensors, actuator constraints and disturbance for PID/MPC. Ideal internal state feedback. Finite-horizon model-mismatch screening; no global stability or plant calibration claim.')
