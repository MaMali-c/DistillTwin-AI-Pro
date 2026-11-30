"""Reduced dynamic equilibrium column; units s, kmol, kJ, K, kPa.
State: liquid M and benzene N at drum+20 trays+kettle, plus boundary integrals.
See docs/DYNAMIC_MODEL.md for the algebraic energy reduction and limitations.
"""
from copy import deepcopy
from datetime import datetime, timezone
from time import perf_counter
from typing import Literal
import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import brentq
from pydantic import Field, model_validator
from .steady import StrictModel, SolveRequest, solve
from .thermo import DomainError, pure_enthalpy
from .data import COMPONENTS
from .column_thermo import ColumnProperties, LIMITS, N, POWERS

class DynamicsError(ValueError): pass
class DynamicAssumptions(StrictModel):
    tray_holdup_kmol: float = Field(default=.5,gt=.02,le=20)
    drum_holdup_kmol: float = Field(default=5,gt=.02,le=100)
    kettle_holdup_kmol: float = Field(default=5,gt=.02,le=100)
    hydraulic_time_s: float = Field(default=10,ge=1,le=300)
    liquid_molar_volume_m3_kmol: float = Field(default=.1,gt=.01,le=1)
    minimum_inventory_fraction: float = Field(default=.1,gt=0,lt=1)
    maximum_inventory_factor: float = Field(default=3,gt=1,le=10)
    maximum_flow_kmol_h: float = Field(default=5000,gt=0,le=100000)
    maximum_duty_kW: float = Field(default=10000,gt=0,le=100000)
class Integration(StrictModel):
    method: Literal['BDF','Radau']='BDF'
    rtol: float = Field(default=1e-7,ge=1e-10,le=1e-4)
    atol: float = Field(default=1e-9,ge=1e-12,le=1e-6)
    max_step_s: float = Field(default=2,gt=0,le=10)
    duration_s: float = Field(default=120,gt=0,le=86400)
    sample_interval_s: float = Field(default=5,ge=.5,le=30)
    speed: float = Field(default=5,ge=.25,le=100)
class Disturbance(StrictModel):
    time_s: float = Field(ge=0,le=86400)
    variable: Literal['feed_flow_kmol_h','feed_benzene_fraction','feed_temperature_K',
                      'reflux_flow_kmol_h','reboiler_kW','distillate_kmol_h','bottoms_kmol_h']
    value: float
    @model_validator(mode='after')
    def valid(self):
        if self.variable=='feed_benzene_fraction':
            if not 0<self.value<1: raise ValueError('Feed fraction must be inside (0,1)')
        elif self.variable=='feed_temperature_K':
            if not 298.15<=self.value<=384.66: raise ValueError('Temperature outside caloric/column range')
        elif not 0<self.value<=100000: raise ValueError('Flow/duty must be positive and <=100000')
        return self
class DynamicRequest(StrictModel):
    steady: SolveRequest = Field(default_factory=SolveRequest)
    assumptions: DynamicAssumptions = Field(default_factory=DynamicAssumptions)
    integration: Integration = Field(default_factory=Integration)
    disturbances: list[Disturbance] = Field(default_factory=list,max_length=100)
    @model_validator(mode='after')
    def events(self):
        keys=[(d.time_s,d.variable) for d in self.disturbances]
        if len(keys)!=len(set(keys)): raise ValueError('Duplicate variable/time disturbance')
        if any(d.time_s>self.integration.duration_s for d in self.disturbances):
            raise ValueError('Disturbance exceeds simulation duration')
        return self

class DynamicModel:
    def __init__(self,request: DynamicRequest, steady=None):
        self.request=request; self.props=ColumnProperties(); self.a=request.assumptions
        # Internal optional steady argument is for verified test/reuse, never accepted from API.
        self.steady=deepcopy(steady if steady is not None else solve(request.steady))
        if not self.steady['diagnostics']['converged'] or self.steady['diagnostics']['max_scaled_mesh_residual']>=1e-8:
            raise DynamicsError('Initialization requires numerically accepted steady MESH')
        r=self.steady
        self.p=np.array([r['condenser']['pressure_kPa']]+[s['pressure_kPa'] for s in r['stages']]+[r['kettle']['pressure_kPa']])
        self.mref=np.array([self.a.drum_holdup_kmol]+[self.a.tray_holdup_kmol]*20+[self.a.kettle_holdup_kmol])
        self.xref=np.array([r['products']['distillate_benzene']]+[s['x_benzene'] for s in r['stages']]+[r['kettle']['x_benzene']])
        self.lref=np.array([s['liquid_flow_kmol_h'] for s in r['stages']])
        self.initial=np.r_[np.ones(22),self.xref,np.zeros(3)]
        self.f=request.steady.column.feed_stage
        self.base=dict(feed_flow_kmol_h=r['feed']['flow_kmol_h'],feed_benzene_fraction=r['feed']['benzene_fraction'],
           feed_temperature_K=None if request.steady.feed.condition=='saturated-liquid' else r['feed']['temperature_K'],
           reflux_flow_kmol_h=r['condenser']['reflux_kmol_h'],reboiler_kW=r['duties']['reboiler_kW'],
           distillate_kmol_h=r['products']['distillate_kmol_h'],bottoms_kmol_h=r['products']['bottoms_kmol_h'])
        self.calls=0;self.rhs_seconds=0.
        e=self.evaluate(self.initial,self.base)
        self.initial_totals=np.array([self.mref.sum(),sum(self.mref*self.xref),sum(self.mref*e['u'])/35000])
        drift=max(abs(e['dm']).max(),abs(e['dn']).max())/3600
        if drift>1e-8: raise DynamicsError(f'Initialization mismatch: {drift} kmol/s')
        self.initial_drift=drift
    def equilibrium(self,x,p):
        def fun(t):
            pb,pt=self.props.vapor_pressures(t)
            return x*pb+(1-x)*pt-p
        try:t=brentq(fun,*LIMITS,xtol=1e-10)
        except ValueError as e:raise DynamicsError('Bubble point outside supported property range') from e
        pb,pt=self.props.vapor_pressures(t)
        theta=1-t/562.02
        S=sum(n*theta**q for n,q in zip(N,POWERS))
        dS=sum(n*q*theta**(q-1) for n,q in zip(N,POWERS))
        dpb=pb*(-562.02*S/t**2-dS/t)
        _,b,c=COMPONENTS[1].antoine
        dpt=pt*np.log(10)*b/(t+c)**2
        tx=-(pb-pt)/(x*dpb+(1-x)*dpt)
        y=x*pb/p
        hl=self.props.enthalpy(t,(x,1-x),'liquid')
        hv=self.props.enthalpy(t,(y,1-y),'vapor')
        hx=(pure_enthalpy(COMPONENTS[0],t,'liquid')-pure_enthalpy(COMPONENTS[1],t,'liquid')
            +self.props.heat_capacity(t,(x,1-x),'liquid')*tx)
        return t,y,hl,hv,hx
    def controls_at(self,time,events):
        c=self.base.copy()
        for d in sorted(events,key=lambda d:d.time_s):
            if d.time_s<=time+1e-10:c[d.variable]=d.value
        return c
    def evaluate(self,state,c):
        m=state[:22]*self.mref;n=state[22:44]*self.mref
        if not np.all(np.isfinite(state)) or np.any(m<=0):raise DynamicsError('Nonfinite state or nonpositive liquid inventory')
        x=n/m
        if np.any(x<=0) or np.any(x>=1):raise DynamicsError('Liquid mole fractions outside (0,1); no clipping')
        props=np.array([self.equilibrium(float(xx),float(pp)) for xx,pp in zip(x,self.p)])
        t,y,hl,hv,hx=props.T
        u=hl-self.p*self.a.liquid_molar_volume_m3_kmol
        aa=u-x*hx
        l=np.r_[c['reflux_flow_kmol_h'],self.lref+(m[1:21]-self.mref[1:21])*3600/self.a.hydraulic_time_s,c['bottoms_kmol_h']]
        if np.any(l<=0) or np.any(l>self.a.maximum_flow_kmol_h):raise DynamicsError('Liquid flow outside positive operating limits')
        F=c['feed_flow_kmol_h'];z=c['feed_benzene_fraction'];D=c['distillate_kmol_h'];B=c['bottoms_kmol_h']
        if max(F,D,B)>self.a.maximum_flow_kmol_h:raise DynamicsError('External flow exceeds configured operating limit')
        tf=self.equilibrium(z,float(self.p[self.f]))[0]
        if c['feed_temperature_K'] is not None:
            if c['feed_temperature_K']>tf+1e-8:raise DynamicsError('Feed is not subcooled liquid at stage pressure')
            tf=c['feed_temperature_K']
        hf=self.props.enthalpy(tf,(z,1-z),'liquid')
        qr=c['reboiler_kW']*3600
        v=np.zeros(22);er=np.zeros(22)
        # Upper bidiagonal energy system solved exactly, kettle upward.
        for j in range(21,0,-1):
            constant=l[j-1]*(hl[j-1]-aa[j]-hx[j]*x[j-1])-l[j]*(hl[j]-aa[j]-hx[j]*x[j])
            if j==self.f:constant+=F*(hf-aa[j]-hx[j]*z)
            if j==21:constant+=qr
            else:constant+=v[j+1]*(hv[j+1]-aa[j]-hx[j]*y[j+1])
            denominator=hv[j]-aa[j]-hx[j]*y[j]
            if not np.isfinite(denominator) or abs(denominator)<1:raise DynamicsError('Singular algebraic energy system')
            v[j]=constant/denominator
        if np.any(v[1:]<=0) or np.any(v[1:]>self.a.maximum_flow_kmol_h):raise DynamicsError('Nonphysical vapor generation or vapor flow limit')
        dm=np.zeros(22);dn=np.zeros(22);energy=np.zeros(22)
        dm[0]=v[1]-l[0]-D;dn[0]=v[1]*y[1]-(l[0]+D)*x[0]
        qc=aa[0]*dm[0]+hx[0]*dn[0]-v[1]*hv[1]+(l[0]+D)*hl[0]
        energy[0]=v[1]*hv[1]-(l[0]+D)*hl[0]+qc
        if qc>0 or max(abs(qc),abs(qr))/3600>self.a.maximum_duty_kW:raise DynamicsError('Condenser/reboiler duty outside configured limits')
        for j in range(1,22):
            vi=v[j+1] if j<21 else 0; yi=y[j+1] if j<21 else 0; hvi=hv[j+1] if j<21 else 0
            ff=F if j==self.f else 0
            dm[j]=l[j-1]+vi+ff-l[j]-v[j]
            dn[j]=l[j-1]*x[j-1]+vi*yi+ff*z-l[j]*x[j]-v[j]*y[j]
            energy[j]=l[j-1]*hl[j-1]+vi*hvi+ff*hf-l[j]*hl[j]-v[j]*hv[j]+(qr if j==21 else 0)
        er=energy-aa*dm-hx*dn
        vle=np.array([sum([xx*ps[0],(1-xx)*ps[1]])/pp-1 for xx,pp,ps in zip(x,self.p,[self.props.vapor_pressures(tt) for tt in t])])
        norm=max(abs(er))/max(F*35000,1)
        if norm>1e-8 or max(abs(vle))>1e-9:raise DynamicsError('Algebraic VLE/energy residual gate failed')
        boundary=np.array([F-D-B,F*z-D*x[0]-B*x[21],(F*hf+qc+qr-D*hl[0]-B*hl[21])/35000])
        return dict(m=m,n=n,x=x,y=y,t=t,hl=hl,hv=hv,u=u,l=l,v=v,dm=dm,dn=dn,energy_rates=energy,
                    energy_residuals=er,algebraic_residual=float(norm),vle_residual=float(max(abs(vle))),boundary=boundary,
                    qc=qc/3600,qr=qr/3600,feed_temperature_K=tf,feed_enthalpy_kJ_kmol=hf)
    def rhs(self,time,state,c,include_duties=False):
        start=perf_counter();e=self.evaluate(state,c);self.calls+=1;self.rhs_seconds+=perf_counter()-start
        rates=np.r_[e['dm']/self.mref,e['dn']/self.mref,e['boundary']/self.initial_totals[0]]/3600
        return np.r_[rates,c['reboiler_kW']/3600,abs(e['qc'])/3600] if include_duties else rates
    def inventory_margin(self,time,state):
        ratio=state[:22]
        return float(min(min(ratio-self.a.minimum_inventory_fraction),min(self.a.maximum_inventory_factor-ratio)))
    def diagnostics(self,state,e):
        totals=np.array([sum(e['m']),sum(e['n']),sum(e['m']*e['u'])/35000])
        residual=totals-self.initial_totals-state[44:47]*self.initial_totals[0]
        rel=np.abs(residual)/np.array([self.initial_totals[0],self.initial_totals[0],max(abs(self.initial_totals[2]),1)])
        if max(rel)>1e-5:raise DynamicsError('Integrated conservation residual exceeds 1e-5 relative gate')
        return dict(total_inventory_kmol=float(totals[0]),benzene_inventory_kmol=float(totals[1]),internal_energy_kJ=float(totals[2]*35000),
          cumulative_total_error_kmol=float(residual[0]),cumulative_benzene_error_kmol=float(residual[1]),
          cumulative_toluene_error_kmol=float(residual[0]-residual[1]),cumulative_energy_error_kJ=float(residual[2]*35000),
          material_residual=float(max(rel[:2])),energy_residual=float(rel[2]),max_algebraic_energy_residual=e['algebraic_residual'],
          max_vle_residual=e['vle_residual'],rhs_evaluations=self.calls,rhs_wall_seconds=self.rhs_seconds,
          initialization_max_rate_kmol_s=self.initial_drift)
    def snapshot(self,time,state,c,status='idle'):
        e=self.evaluate(state,c);diag=self.diagnostics(state,e);r=self.steady
        def stage(j):return dict(stage=j,temperature_K=float(e['t'][j]),pressure_kPa=float(self.p[j]),
           x_benzene=float(e['x'][j]),y_benzene=float(e['y'][j]),liquid_flow_kmol_h=float(e['l'][j]),
           vapor_flow_kmol_h=float(e['v'][j]),liquid_holdup_kmol=float(e['m'][j]),liquid_enthalpy_kJ_kmol=float(e['hl'][j]),
           vapor_enthalpy_kJ_kmol=float(e['hv'][j]),internal_energy_kJ=float(e['m'][j]*e['u'][j]))
        snap=dict(schema_version=1,run_id=r['run_id'],timestamp=datetime.now(timezone.utc).isoformat(),validated=True,
          validation_scope='dynamic_numerical_conservation_only',status=status,time_s=float(time),stages=[stage(j) for j in range(1,21)],kettle=stage(21),
          products=dict(distillate_benzene=float(e['x'][0]),bottoms_toluene=float(1-e['x'][21]),distillate_kmol_h=c['distillate_kmol_h'],bottoms_kmol_h=c['bottoms_kmol_h']),
          duties=dict(reboiler_kW=e['qr'],condenser_kW=e['qc']),condenser=dict(temperature_K=float(e['t'][0]),liquid_holdup_kmol=float(e['m'][0]),reflux_kmol_h=c['reflux_flow_kmol_h']),
          controls=c.copy(),feed=dict(flow_kmol_h=c['feed_flow_kmol_h'],benzene_fraction=c['feed_benzene_fraction'],temperature_K=e['feed_temperature_K']),
          diagnostics=dict(converged=True,property_domain_valid=True,benchmark_deviation=None,warnings=[
            'Numerical conservation only; no experimental dynamic validation.',
            'Illustrative inventories, linear hydraulics and constant molar volume; no plant calibration.',
            'Fixed pressure, negligible vapor/metal energy storage, ideal saturated total condenser.'],**diag),
          assumptions=self.a.model_dump(),units=dict(time='s',flow='kmol/h',holdup='kmol',temperature='K',pressure='kPa',duty='kW',energy='kJ'),history=[])
        snap['point']=dict(time_s=float(time),distillate_benzene=float(e['x'][0]),bottoms_toluene=float(1-e['x'][21]),bottoms_benzene=float(e['x'][21]),
          reboiler_kW=e['qr'],condenser_kW=e['qc'],reflux_ratio=c['reflux_flow_kmol_h']/c['distillate_kmol_h'],reflux_flow_kmol_h=c['reflux_flow_kmol_h'],
          feed_flow_kmol_h=c['feed_flow_kmol_h'],feed_benzene_fraction=c['feed_benzene_fraction'],tray_temperature_K=e['t'][1:21].tolist(),
          tray_holdup_kmol=e['m'][1:21].tolist(),material_residual=diag['material_residual'],energy_residual=diag['energy_residual'])
        return snap

class Trajectory:
    """Deterministic fixed reporting checkpoints; event times split integration.
    No dependence on rendering, polling or speed. BDF restarts only at checkpoints/events.
    """
    def __init__(self,request,steady=None):
        self.model=DynamicModel(request,steady);self.request=request
        self.events=list(request.disturbances);self.time=0.;self.state=self.model.initial.copy()
        self.nfev=0;self.njev=0;self.nlu=0;self.controller=None;self.energy_integrals=np.zeros(2)
        self.latest=self.model.snapshot(0,self.state,self.model.controls_at(0,self.events))
    def advance(self):
        cfg=self.request.integration
        if self.time>=cfg.duration_s:return False
        next_grid=(np.floor((self.time+1e-8)/cfg.sample_interval_s)+1)*cfg.sample_interval_s
        future=[d.time_s for d in self.events if d.time_s>self.time+1e-8]
        end=min(next_grid,cfg.duration_s,min(future,default=cfg.duration_s),self.controller.next_time if self.controller else cfg.duration_s)
        controls=self.model.controls_at(self.time,self.events)
        if self.controller:
            from .control import MV
            controls.update(zip(MV,self.controller.actual))
        def event(t,y):return self.model.inventory_margin(t,y)
        event.terminal=True;event.direction=-1
        integrate_energy=self.controller is not None
        initial=np.r_[self.state,self.energy_integrals] if integrate_energy else self.state
        out=solve_ivp(lambda t,y:self.model.rhs(t,y,controls,integrate_energy),(self.time,end),initial,
          method=cfg.method,rtol=cfg.rtol,atol=cfg.atol,max_step=cfg.max_step_s,events=event)
        self.nfev+=out.nfev;self.njev+=out.njev;self.nlu+=out.nlu
        if not out.success:raise DynamicsError('Integrator failed: '+out.message)
        if out.status==1:raise DynamicsError(f'Inventory limit event at {out.t[-1]:.8g} s; last accepted checkpoint retained')
        # Validate before committing; failed candidates never become UI state.
        candidate=out.y[:47,-1];newc=self.model.controls_at(end,self.events)
        if self.controller:
            newc.update(zip(MV,self.controller.actual))
        snap=self.model.snapshot(end,candidate,newc,'completed' if end>=cfg.duration_s else 'running')
        if self.model.inventory_margin(end,candidate)<=0:raise DynamicsError('Inventory outside configured bounds')
        if self.controller and end>=self.controller.next_time-1e-8:
            backup=deepcopy({k:v for k,v in self.controller.__dict__.items() if k!='model'});backup['model']=self.model
            try:
                self.controller.tick(end,candidate,newc)
                newc.update(zip(MV,self.controller.actual))
                snap=self.model.snapshot(end,candidate,newc,'completed' if end>=cfg.duration_s else 'running')
            except Exception:
                self.controller.__dict__.clear();self.controller.__dict__.update(backup)
                raise
        if integrate_energy:
            self.energy_integrals=out.y[47:49,-1];snap['control_energy_kWh']=self.energy_integrals.tolist()
        self.state=candidate;self.time=float(end);self.latest=snap
        return True
    def run(self):
        records=[deepcopy(self.latest)]
        while self.advance():records.append(deepcopy(self.latest))
        return records
