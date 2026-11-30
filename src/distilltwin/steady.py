"""Bounded simultaneous MESH model. No constant molar overflow approximation."""
from datetime import datetime, timezone
from uuid import uuid4
from typing import Literal
import numpy as np
from scipy.optimize import least_squares
from pydantic import BaseModel, ConfigDict, Field, model_validator
from .column_thermo import ColumnProperties, LIMITS, MODEL
from .thermo import DomainError

class StrictModel(BaseModel):
    model_config = ConfigDict(extra='forbid', allow_inf_nan=False)
class Feed(StrictModel):
    flow_kmol_h: float = Field(default=100, gt=0, le=10000)
    benzene_fraction: float = Field(default=.5, gt=0, lt=1)
    condition: Literal['saturated-liquid','subcooled-liquid'] = 'saturated-liquid'
    temperature_K: float | None = Field(default=None, ge=298.15, le=384.66)
    @model_validator(mode='after')
    def thermal(self):
        if (self.condition=='subcooled-liquid') != (self.temperature_K is not None):
            raise ValueError('Only subcooled-liquid feed requires temperature_K')
        return self
class Column(StrictModel):
    trays: Literal[20] = 20
    feed_stage: int = Field(default=10, ge=1, le=20)
class Pressure(StrictModel):
    top_kPa: float = Field(default=101.325, ge=1, le=150)
    drop_per_stage_kPa: float = Field(default=0, ge=0, le=2)
class Operating(StrictModel):
    reflux_ratio: float = Field(default=2, gt=0, le=20)
    distillate_kmol_h: float = Field(default=50, gt=0)
class SolveRequest(StrictModel):
    feed: Feed = Field(default_factory=Feed)
    column: Column = Field(default_factory=Column)
    pressure: Pressure = Field(default_factory=Pressure)
    operating: Operating = Field(default_factory=Operating)
    thermodynamic_model: Literal['ideal-raoult-column-v2'] = MODEL
    @model_validator(mode='after')
    def specifications(self):
        if self.operating.distillate_kmol_h >= self.feed.flow_kmol_h:
            raise ValueError('Distillate must be less than feed; both products must be positive')
        if self.pressure.top_kPa+20*self.pressure.drop_per_stage_kPa > 150:
            raise ValueError('Kettle pressure exceeds ideal-model scope of 150 kPa')
        return self

class ConvergenceError(ValueError):
    def __init__(self, message, diagnostics):
        super().__init__(message)
        self.diagnostics = diagnostics

class MeshSystem:
    def __init__(self, spec):
        self.spec=spec; self.props=ColumnProperties()
        self.F=spec.feed.flow_kmol_h; self.z=spec.feed.benzene_fraction
        self.D=spec.operating.distillate_kmol_h; self.B=self.F-self.D
        self.L0=spec.operating.reflux_ratio*self.D
        self.p=spec.pressure.top_kPa+np.arange(21)*spec.pressure.drop_per_stage_kPa
        self.f=spec.column.feed_stage-1
        sat=self.props.bubble_point(self.p[self.f],(self.z,1-self.z)).temperature_K
        self.tf=sat if spec.feed.condition=='saturated-liquid' else spec.feed.temperature_K
        if self.tf > sat+1e-8:
            raise DomainError('Specified liquid feed is above its bubble point; two-phase/vapor feeds are not implemented')
        self.hf=self.props.enthalpy(self.tf,(self.z,1-self.z),'liquid')
        self.calls=0
    def unpack(self,u):
        a=u[:-1].reshape(21,5)
        return a[:,0],a[:,1],a[:,2]*100,a[:,3]*self.F,a[:,4]*self.F,u[-1]*100
    def properties(self,u):
        x,y,t,l,v,tc=self.unpack(u)
        k=np.array([self.props.vapor_pressures(ti) for ti in t])/self.p[:,None]
        hl=np.array([self.props.enthalpy(ti,(xi,1-xi),'liquid') for ti,xi in zip(t,x)])
        hv=np.array([self.props.enthalpy(ti,(yi,1-yi),'vapor') for ti,yi in zip(t,y)])
        hc=self.props.enthalpy(tc,(y[0],1-y[0]),'liquid')
        return x,y,t,l,v,tc,k,hl,hv,hc
    def residual(self,u):
        self.calls+=1
        x,y,t,l,v,tc,k,hl,hv,hc=self.properties(u)
        r=np.zeros((21,5))
        r[:,2]=y-k[:,0]*x
        r[:,3]=(1-y)-k[:,1]*(1-x)
        for j in range(20):
            lin=self.L0 if j==0 else l[j-1]
            xin=y[0] if j==0 else x[j-1]
            hin=hc if j==0 else hl[j-1]
            f=self.F if j==self.f else 0
            r[j,0]=(lin+v[j+1]+f-l[j]-v[j])/self.F
            r[j,1]=(lin*xin+v[j+1]*y[j+1]+f*self.z-l[j]*x[j]-v[j]*y[j])/self.F
            r[j,4]=(lin*hin+v[j+1]*hv[j+1]+f*self.hf-l[j]*hl[j]-v[j]*hv[j])/(self.F*35000)
        r[20,0]=(l[19]-l[20]-v[20])/self.F
        r[20,1]=(l[19]*x[19]-l[20]*x[20]-v[20]*y[20])/self.F
        r[20,4]=(l[20]-self.B)/self.F
        pc=self.props.vapor_pressures(tc)
        bubble=(y[0]*pc[0]+(1-y[0])*pc[1])/self.p[0]-1
        return np.r_[r.ravel(),bubble]
    def initial(self,style='linear'):
        x=np.linspace(.95,.05,21) if style=='linear' else np.full(21,self.z)
        a=np.empty((21,5))
        for j in range(21):
            eq=self.props.bubble_point(self.p[j],(x[j],1-x[j]))
            a[j]=x[j],eq.vapor[0],eq.temperature_K/100,(self.L0+(self.F if j>=self.f else 0))/self.F,(self.L0+self.D)/self.F
        a[20,3]=self.B/self.F
        tc=self.props.bubble_point(self.p[0],(a[0,1],1-a[0,1])).temperature_K
        return np.r_[a.ravel(),tc/100]

def solve(spec: SolveRequest, *, initialization='linear', max_nfev=400, nonlinear_tolerance=1e-12):
    if not np.isfinite(nonlinear_tolerance) or not 1e-14 <= nonlinear_tolerance <= 1e-6:
        raise ValueError('Nonlinear tolerance must lie in [1e-14,1e-6]')
    system=MeshSystem(spec)
    # Flows normalized by F. 50F is a numerical guard, not a hydraulic rating.
    lo=np.r_[np.tile([1e-10,1e-10,LIMITS[0]/100,1e-10,1e-10],21),LIMITS[0]/100]
    hi=np.r_[np.tile([1-1e-10,1-1e-10,LIMITS[1]/100,50,50],21),LIMITS[1]/100]
    initial=system.initial(initialization)
    result=least_squares(system.residual,initial,bounds=(lo,hi),x_scale='jac',
                         ftol=nonlinear_tolerance,xtol=nonlinear_tolerance,gtol=nonlinear_tolerance,max_nfev=max_nfev)
    x,y,t,l,v,tc,k,hl,hv,hc=system.properties(result.x)
    raw=system.residual(result.x); mesh=float(np.max(np.abs(raw)))
    F,D,B=system.F,system.D,system.B
    qr=v[20]*hv[20]+B*hl[20]-l[19]*hl[19]
    qc=(system.L0+D)*hc-v[0]*hv[0]
    total=F-D-B
    benz=F*system.z-D*y[0]-B*x[20]
    tol=F*(1-system.z)-D*(1-y[0])-B*(1-x[20])
    energy=F*system.hf+qr+qc-D*hc-B*hl[20]
    escale=max(abs(F*system.hf),abs(qr),abs(qc),abs(D*hc),abs(B*hl[20]),1)
    diag=dict(max_scaled_mesh_residual=mesh,total_balance_kmol_h=float(total),
        benzene_balance_kmol_h=float(benz),toluene_balance_kmol_h=float(tol),
        energy_balance_kJ_h=float(energy),energy_relative_error=float(abs(energy)/escale),
        condenser_material_kmol_h=float(v[0]-system.L0-D),
        temperature_min_K=float(min(t.min(),tc)),temperature_max_K=float(max(t.max(),tc)),
        flow_min_kmol_h=float(min(l.min(),v.min())),flow_max_kmol_h=float(max(l.max(),v.max())),
        function_evaluations=result.nfev,jacobian_evaluations=result.njev,
        residual_evaluations=system.calls,termination_reason=result.message,termination_code=result.status,
        iteration_count=None,iteration_count_note='SciPy least_squares exposes evaluations, not accepted iterations')
    accepted=(result.success and mesh<1e-8 and max(abs(benz),abs(tol),abs(v[0]-system.L0-D))/F<1e-8
              and abs(energy)/escale<1e-7 and qr>0 and qc<0)
    if not accepted:
        raise ConvergenceError('No accepted MESH solution: residual, domain, or physical duty gate failed. This does not prove global infeasibility.',diag)
    def stage(j):
        return dict(stage=j+1,temperature_K=float(t[j]),pressure_kPa=float(system.p[j]),
           x_benzene=float(x[j]),y_benzene=float(y[j]),liquid_flow_kmol_h=float(l[j]),
           vapor_flow_kmol_h=float(v[j]),liquid_holdup_kmol=None,
           liquid_enthalpy_kJ_kmol=float(hl[j]),vapor_enthalpy_kJ_kmol=float(hv[j]),
           liquid_composition=[float(x[j]),float(1-x[j])],vapor_composition=[float(y[j]),float(1-y[j])])
    warnings=['Numerically verified MESH solution; not experimentally validated.',
      'Ideal VLE and approximate pressure-independent caloric model; no statistical uncertainty quantified.',
      'No direct HYSYS or independent full-column benchmark has been performed.',
      'No hydraulics, holdups, pressure dynamics, heat losses or tray efficiency model.']
    stage_res=[]
    for j,row in enumerate(raw[:-1].reshape(21,5)):
        stage_res.append(dict(stage=j+1,total_kmol_h=float(row[0]*F),benzene_kmol_h=float(row[1]*F),
          toluene_kmol_h=float((row[0]-row[1])*F),vle_benzene=float(row[2]),vle_toluene=float(row[3]),
          energy_kJ_h=float(row[4]*F*35000) if j<20 else 0.,
          energy_note='Duty derived from kettle energy equation' if j==20 else 'Adiabatic tray balance',
          max_scaled=float(max(abs(row)))))
    return dict(schema_version=1,run_id=str(uuid4()),timestamp=datetime.now(timezone.utc).isoformat(),
      validated=True,validation_scope='numerical_conservation_only',status='completed',converged=True,
      configuration=spec.model_dump(),thermodynamic_model=MODEL,
      units=dict(temperature='K',pressure='kPa',flow='kmol/h',enthalpy='kJ/kmol',duty='kW',balance_energy='kJ/h'),
      stages=[stage(j) for j in range(20)],kettle=stage(20),
      condenser=dict(temperature_K=float(tc),pressure_kPa=float(system.p[0]),benzene_fraction=float(y[0]),
                     reflux_kmol_h=system.L0,enthalpy_kJ_kmol=float(hc)),
      feed=dict(flow_kmol_h=F,benzene_fraction=system.z,temperature_K=float(system.tf),enthalpy_kJ_kmol=float(system.hf),stage=system.f+1),
      products=dict(distillate_benzene=float(y[0]),bottoms_toluene=float(1-x[20]),
                    distillate_kmol_h=D,bottoms_kmol_h=B),
      duties=dict(reboiler_kW=float(qr/3600),condenser_kW=float(qc/3600)),
      diagnostics=dict(converged=True,material_residual=float(max(abs(benz),abs(tol))/F),
                       energy_residual=float(abs(energy)/escale),property_domain_valid=True,
                       warnings=warnings,benchmark_deviation=None,**diag),
      stagewise_residuals=stage_res,condenser_bubble_residual=float(raw[-1]),
      assumptions=['Tray 1 top; tray 20 bottom; separate equilibrium kettle node 21.',
        'Total condenser: saturated liquid, no subcooling; well-mixed drum.',
        'R and D specified; Q_R, Q_C, product purities calculated.',
        'Prescribed pressure profile, ideal stages, adiabatic trays; flow bound 50F is numerical only.'],history=[])
