"""Budgeted physical optimization; no surrogate result is an accepted candidate."""
from typing import Literal
from time import perf_counter
import numpy as np
from scipy.optimize import minimize
from scipy.stats import qmc, norm
from scipy.linalg import cho_factor, cho_solve
from pydantic import Field, model_validator
from .steady import StrictModel, SolveRequest, solve

class Study(StrictModel):
    steady: SolveRequest = Field(default_factory=SolveRequest)
    algorithm: Literal['slsqp','pareto','bayesian'] = 'slsqp'
    lower: tuple[float,float] = (1.2,48.)
    upper: tuple[float,float] = (3.,52.)
    minimum_distillate: float = Field(.99,gt=0,lt=1)
    maximum_bottoms_benzene: float = Field(.01,gt=0,lt=1)
    minimum_recovery: float = Field(.98,ge=0,le=1)
    maximum_duty_kW: float = Field(3000,gt=0)
    maximum_internal_flow_kmol_h: float = Field(500,gt=0)
    budget: int = Field(32,ge=8,le=120)
    seed: int = Field(42,ge=0)
    @model_validator(mode='after')
    def domain(self):
        if not (0<self.lower[0]<self.upper[0]<=20 and 0<self.lower[1]<self.upper[1]<self.steady.feed.flow_kmol_h):
            raise ValueError('Bounds must satisfy 0<R<=20 and 0<D<F')
        x=(self.steady.operating.reflux_ratio,self.steady.operating.distillate_kmol_h)
        if any(a<v or a>w for a,v,w in zip(x,self.lower,self.upper)):
            raise ValueError('Baseline must lie inside study bounds')
        return self

def accounting(s):
    d=s['products'];q=s['duties'];f=s['feed']; recovered=d['distillate_kmol_h']*d['distillate_benzene']
    return dict(reboiler_kW=q['reboiler_kW'],condenser_kW=q['condenser_kW'],
        specific_distillate_kWh_kmol=q['reboiler_kW']/d['distillate_kmol_h'],
        specific_recovered_benzene_kWh_kmol=q['reboiler_kW']/recovered,
        recovery=recovered/(f['flow_kmol_h']*f['benzene_fraction']),
        distillate_benzene=d['distillate_benzene'],bottoms_benzene=1-d['bottoms_toluene'])

def constraints(s,c):
    a=accounting(s)
    return [a['distillate_benzene']-c.minimum_distillate,c.maximum_bottoms_benzene-a['bottoms_benzene'],
        a['recovery']-c.minimum_recovery,1-a['reboiler_kW']/c.maximum_duty_kW,
        1-s['diagnostics']['flow_max_kmol_h']/c.maximum_internal_flow_kmol_h]

def pareto(rows):
    good=[r for r in rows if r['feasible']]
    return [r for r in good if not any((s['energy']['reboiler_kW']<=r['energy']['reboiler_kW'] and s['energy']['recovery']>=r['energy']['recovery']) and
        (s['energy']['reboiler_kW']<r['energy']['reboiler_kW'] or s['energy']['recovery']>r['energy']['recovery']) for s in good)]

def improvement(base,candidate):
    if not base['feasible'] or not candidate['feasible']:return None
    return 100*(1-candidate['energy']['reboiler_kW']/base['energy']['reboiler_kW'])

class GaussianProcess:
    """Fixed RBF kernel on unit box; statistical uncertainty, not physical error bounds."""
    def __init__(self,x,y):
        self.x=np.asarray(x);y=np.asarray(y);self.mean=y.mean(axis=0);self.scale=np.maximum(y.std(axis=0),1e-6)
        self.factor=cho_factor(self.kernel(self.x,self.x)+np.eye(len(x))*1e-6)
        self.alpha=cho_solve(self.factor,(y-self.mean)/self.scale)
    @staticmethod
    def kernel(a,b):return np.exp(-np.sum((a[:,None,:]-b[None,:,:])**2,axis=2)/(2*.25**2))
    def predict(self,x):
        x=np.asarray(x)
        if not np.all(np.isfinite(x)) or np.any((x<0)|(x>1)):raise ValueError('Out of training domain')
        k=self.kernel(x,self.x);v=np.maximum(1-np.sum(k*cho_solve(self.factor,k.T).T,axis=1),1e-12)
        return self.mean+(k@self.alpha)*self.scale,np.sqrt(v)[:,None]*self.scale

class BudgetEnd(Exception):pass

def run_study(c:Study,progress=None,cancel=None):
    start=perf_counter();lo=np.array(c.lower);span=np.array(c.upper)-lo;rows=[];cache={};terminations=[];search_limit=c.budget if c.algorithm=='bayesian' else c.budget-min(6,c.budget//4)
    def evaluate(u,force=False):
        u=np.asarray(u);key=tuple(np.round(u,10))
        if not force and key in cache:return cache[key]
        if not force and (len(rows)>=search_limit or (cancel and cancel())):raise BudgetEnd()
        x=lo+u*span;spec=c.steady.model_copy(deep=True)
        spec.operating.reflux_ratio=float(x[0]);spec.operating.distillate_kmol_h=float(x[1])
        t=perf_counter();r=dict(id=len(rows),operating=spec.operating.model_dump(),normalized=u.tolist(),feasible=False,verified=False)
        try:
            s=solve(spec);g=constraints(s,c);d=s['diagnostics']
            accepted=d['converged'] and d['property_domain_valid'] and d['material_residual']<1e-7 and d['energy_residual']<1e-7 and d['max_scaled_mesh_residual']<1e-7
            r.update(energy=accounting(s),constraints=g,feasible=bool(accepted and min(g)>=-1e-8),snapshot=s,verified=bool(force and accepted))
        except (ValueError,RuntimeError,FloatingPointError) as e:r['error']=str(e)
        r['wall_seconds']=perf_counter()-t
        if not force:
            rows.append(r);cache[key]=r
            if progress:progress(dict(evaluations=len(rows),budget=c.budget,feasible=sum(v['feasible'] for v in rows),failures=sum('error' in v for v in rows)))
        return r
    baseline=evaluate((np.array([c.steady.operating.reflux_ratio,c.steady.operating.distillate_kmol_h])-lo)/span)
    rng=np.random.default_rng(c.seed)
    try:
        if c.algorithm=='bayesian':
            for u in qmc.LatinHypercube(2,seed=c.seed).random(5):evaluate(u)
            while len(rows)<c.budget:
                good=[r for r in rows if 'energy' in r]
                pool=rng.random((512,2))
                if len(good)<3:evaluate(pool[0]);continue
                gp=GaussianProcess([r['normalized'] for r in good],[[r['energy']['reboiler_kW']]+r['constraints'] for r in good])
                mu,sd=gp.predict(pool);best=min((r['energy']['reboiler_kW'] for r in good if r['feasible']),default=min(r['energy']['reboiler_kW'] for r in good))
                z=(best-mu[:,0])/sd[:,0];ei=(best-mu[:,0])*norm.cdf(z)+sd[:,0]*norm.pdf(z)
                pf=np.prod(norm.cdf(mu[:,1:]/sd[:,1:]),axis=1)
                score=ei*pf if any(r['feasible'] for r in good) else pf+1e-3*sd[:,0]
                index=int(np.argmax(score));point=evaluate(pool[index]);point['surrogate_prediction']={'mean':mu[index].tolist(),'standard_deviation':sd[index].tolist(),'outputs':['reboiler_kW','purity_slack','bottoms_slack','recovery_slack','duty_slack','flow_slack']}

        else:
            if c.algorithm=='pareto':
                # Physical high-recovery anchors; retain D and fixed process configuration.
                for reflux in np.linspace(baseline['normalized'][0],1.,5)[1:]:
                    evaluate([reflux,baseline['normalized'][1]])
            # Epsilon-constraint scalarizations: minimize duty at increasing recovery targets.
            targets=[c.minimum_recovery] if c.algorithm=='slsqp' else np.linspace(c.minimum_recovery,.999,4)
            seeds=[baseline['normalized'],*[v.tolist() for v in qmc.LatinHypercube(2,seed=c.seed).random(2)]]
            for target in targets:
                for seed in seeds:
                    def objective(u):return evaluate(u).get('energy',{}).get('reboiler_kW',1e8)/c.maximum_duty_kW
                    def cons(u):
                        r=evaluate(u)
                        if 'constraints' not in r:return np.full(6,-1e3)
                        return np.r_[r['constraints'],r['energy']['recovery']-target]
                    result=minimize(objective,seed,method='SLSQP',bounds=[(0,1)]*2,constraints={'type':'ineq','fun':cons},
                        options={'maxiter':max(1,c.budget//(len(targets)*len(seeds)*5)),'ftol':1e-9,'eps':1e-4})
                    terminations.append(dict(success=bool(result.success),message=str(result.message),target_recovery=float(target)))
    except BudgetEnd:terminations.append(dict(message='Evaluation budget reached or study cancelled'))
    # Budgeted feasibility restoration along the segment to a feasible baseline.
    search_limit=c.budget
    if c.algorithm!='bayesian' and baseline['feasible'] and not (cancel and cancel()):
        failed=[r for r in rows if 'constraints' in r and not r['feasible'] and r['energy']['reboiler_kW']<baseline['energy']['reboiler_kW']]
        if failed:
            target=max(failed,key=lambda r:min(r['constraints']))
            inside=np.array(baseline['normalized']);outside=np.array(target['normalized'])
            for _ in range(c.budget-len(rows)):
                middle=(inside+outside)/2
                try:r=evaluate(middle)
                except BudgetEnd:break
                if r['feasible']:inside=middle
                else:outside=middle
    # All reported final points are independently re-solved, outside search budget.
    selected=pareto(rows) if c.algorithm=='pareto' else sorted([r for r in rows if r['feasible']],key=lambda r:r['energy']['reboiler_kW'])[:1]
    verified=[]
    for r in selected:
        v=evaluate(r['normalized'],True);v['id']=r['id']
        if 'surrogate_prediction' in r:v['surrogate_prediction']=r['surrogate_prediction']
        if v['feasible'] and v['verified']:verified.append(v)
    base=evaluate(baseline['normalized'],True);base['id']=0
    best=min(verified,key=lambda r:r['energy']['reboiler_kW'],default=None)
    return dict(configuration=c.model_dump(),baseline=base,candidates=rows,verified_candidates=verified,
        best=best,savings_percent=improvement(base,best) if best else None,
        search_evaluations=len(rows),verification_evaluations=len(selected)+1,wall_seconds=perf_counter()-start,
        termination=terminations,status='completed' if best else 'no_verified_feasible_candidate',
        limitations=['Numerical conservation verification only; no experimental or HYSYS benchmark.',
        'Finite budget; no global optimality guarantee. Fixed feed, pressure, geometry and property model.',
        'Flow caps are user operating bounds, not flooding or equipment validation.',
        'BO uses fixed-kernel Gaussian process; uncertainty is not calibrated physical uncertainty.',
        'Standalone ML validation/training, robust optimization and utility cost unavailable.'])
