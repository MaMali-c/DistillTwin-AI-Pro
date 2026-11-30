"""Sampled control of the existing nonlinear MESH plant; no surrogate plant.
Orders: CV=[drum kmol,kettle kmol,xD benzene,xB toluene];
MV=[D kmol/h,B kmol/h,L0 kmol/h,QR kW]. See docs/CONTROL_MODEL.md.
"""
from collections import deque
from copy import deepcopy
from typing import Literal
import numpy as np
from scipy.linalg import expm
from scipy.optimize import minimize, LinearConstraint, least_squares
from pydantic import Field, model_validator
from .steady import StrictModel

MV=['distillate_kmol_h','bottoms_kmol_h','reflux_flow_kmol_h','reboiler_kW']
CV=['drum_kmol','kettle_kmol','distillate_benzene','bottoms_toluene']
SCALE=np.array([5.,5.,.005,.005])
USCALE=np.array([50.,50.,100.,1300.])
class ControlError(ValueError): pass
class PIDConfig(StrictModel):
    kp:float=Field(ge=0,le=1e7)
    ti_s:float=Field(default=300,gt=0,le=1e6)
    td_s:float=Field(default=0,ge=0,le=1000)
    filter_s:float=Field(default=2,gt=0,le=1000)
    action:Literal['direct','reverse']='reverse'
    kind:Literal['PI','PID']='PI'
    @property
    def gain(self):return self.kp*(1 if self.action=='reverse' else -1)
class Sensors(StrictModel):
    noise_std:list[float]=Field(default_factory=lambda:[0.]*4,min_length=4,max_length=4)
    delay_samples:int=Field(default=0,ge=0,le=100)
    filter_s:float=Field(default=0,ge=0,le=1000)
    sample_every:int=Field(default=1,ge=1,le=100)
    available:list[bool]=Field(default_factory=lambda:[True]*4,min_length=4,max_length=4)
    seed:int=Field(default=42,ge=0,le=2**32-1)
    @model_validator(mode='after')
    def valid(self):
        if any(not np.isfinite(n) or n<0 for n in self.noise_std):raise ValueError('Noise standard deviations must be finite and nonnegative')
        return self
class MPCConfig(StrictModel):
    horizon:int=Field(default=24,ge=2,le=80)
    moves:int=Field(default=4,ge=1,le=10)
    weights:list[float]=Field(default_factory=lambda:[2.,2.,1.,1.],min_length=4,max_length=4)
    move_penalties:list[float]=Field(default_factory=lambda:[.1,.1,.2,.2],min_length=4,max_length=4)
    output_min:list[float]=Field(default_factory=lambda:[1.,1.,0.,0.],min_length=4,max_length=4)
    output_max:list[float]=Field(default_factory=lambda:[14.,14.,1.,1.],min_length=4,max_length=4)
    validity_radius:float=Field(default=.3,gt=.001,le=1)
    @model_validator(mode='after')
    def valid(self):
        vals=self.weights+self.move_penalties+self.output_min+self.output_max
        if not all(np.isfinite(vals)) or min(self.weights+self.move_penalties)<=0:raise ValueError('Weights and penalties must be finite and positive')
        if self.moves>self.horizon or any(a>=b for a,b in zip(self.output_min,self.output_max)):raise ValueError('Invalid horizon or output bounds')
        return self
class ControlConfig(StrictModel):
    mode:Literal['manual','pid','mpc']='manual'
    sample_s:float=Field(default=5,ge=1,le=30)
    setpoints:list[float]|None=Field(default=None,min_length=4,max_length=4)
    lower:list[float]=Field(default_factory=lambda:[10.,10.,50.,1000.],min_length=4,max_length=4)
    upper:list[float]=Field(default_factory=lambda:[100.,100.,180.,1650.],min_length=4,max_length=4)
    rate_per_s:list[float]=Field(default_factory=lambda:[.5,.5,.5,5.],min_length=4,max_length=4)
    pid:list[PIDConfig]|None=Field(default=None,min_length=4,max_length=4)
    sensors:Sensors=Field(default_factory=Sensors)
    mpc:MPCConfig=Field(default_factory=MPCConfig)
    @model_validator(mode='after')
    def valid(self):
        if not all(np.isfinite(self.lower+self.upper+self.rate_per_s+(self.setpoints or []))):raise ValueError('Finite control parameters required')
        if any(a<=0 or a>=b for a,b in zip(self.lower,self.upper)) or min(self.rate_per_s)<=0:raise ValueError('Positive ordered actuator bounds and rates required')
        if self.setpoints and (min(self.setpoints[:2])<=0 or any(not 0<v<1 for v in self.setpoints[2:])):raise ValueError('Invalid inventory/purity targets')
        return self

def outputs(model,state):
    return np.array([state[0]*model.mref[0],state[21]*model.mref[21],state[22]/state[0],1-state[43]/state[21]])

class PID:
    """Positional PI/PID, derivative on filtered measurement, external tracking AW."""
    def __init__(self,cfg):self.cfg=cfg;self.integral=0.;self.previous=None;self.derivative=0.;self.raw=0.
    def track(self,sp,pv,actual):
        self.integral=actual-self.cfg.gain*(sp-pv);self.previous=pv;self.derivative=0.;self.raw=actual
    def demand(self,sp,pv,dt):
        c=self.cfg;k=c.gain
        slope=0. if self.previous is None else (pv-self.previous)/dt
        self.derivative=(c.filter_s*self.derivative+dt*slope)/(c.filter_s+dt)
        self.integral+=k*(sp-pv)*dt/c.ti_s
        self.raw=k*(sp-pv)+self.integral-(k*c.td_s*self.derivative if c.kind=='PID' else 0.)
        self.previous=pv
        return self.raw
    def feedback(self,actual):self.integral+=actual-self.raw

class SensorBank:
    def __init__(self,cfg,initial,dt):
        self.cfg=cfg;self.rng=np.random.default_rng(cfg.seed);self.queue=deque([np.array(initial)]*(cfg.delay_samples+1),maxlen=cfg.delay_samples+1)
        self.value=np.array(initial);self.count=0;self.dt=dt
    def sample(self,actual):
        c=self.cfg
        if self.count%c.sample_every==0:
            noisy=np.array(actual)+self.rng.normal(0,c.noise_std)
            self.queue.append(noisy);delayed=self.queue[0]
            alpha=self.dt*c.sample_every/(c.filter_s+self.dt*c.sample_every)
            self.value=self.value+alpha*(delayed-self.value)
        self.count+=1
        return self.value.copy(),np.array(c.available)

class LinearModel:
    def __init__(self,model,dt):
        self.x0=model.initial[:44].copy();self.u0=np.array([model.base[k] for k in MV]);self.y0=outputs(model,model.initial)
        n=44;A=np.zeros((n,n));B=np.zeros((n,4));E=np.zeros((n,2));C=np.zeros((4,n));c=model.base.copy()
        def rhs(x,u,d=None):
            cc=c|dict(zip(MV,u))
            if d is not None:cc.update(feed_flow_kmol_h=d[0],feed_benzene_fraction=d[1])
            return model.rhs(0,np.r_[x,np.zeros(3)],cc)[:44]
        for j in range(n):
            h=1e-6;xp=self.x0.copy();xm=xp.copy();xp[j]+=h;xm[j]-=h
            A[:,j]=(rhs(xp,self.u0)-rhs(xm,self.u0))/(2*h)
            C[:,j]=(outputs(model,xp)-outputs(model,xm))/(2*h)
        for j in range(4):
            h=USCALE[j]*1e-5;up=self.u0.copy();um=up.copy();up[j]+=h;um[j]-=h
            B[:,j]=(rhs(self.x0,up)-rhs(self.x0,um))/(2*h)
        self.d0=np.array([c['feed_flow_kmol_h'],c['feed_benzene_fraction']])
        for j,h in enumerate([1e-3,1e-5]):
            dp=self.d0.copy();dm=dp.copy();dp[j]+=h;dm[j]-=h
            E[:,j]=(rhs(self.x0,self.u0,dp)-rhs(self.x0,self.u0,dm))/(2*h)
        self.Ac=A;self.Bc=B;self.C=C
        block=np.zeros((50,50));block[:44,:44]=A;block[:44,44:48]=B;block[:44,48:]=E
        z=expm(block*dt);self.A=z[:44,:44];self.B=z[:44,44:48];self.E=z[:44,48:];self.dt=dt
    def tune(self):
        # Inventory integrators: Ki=-1/3600 kmol/s per (kmol/h); IMC lambda=120 s.
        gains=[-15.,-15.];times=[480.,480.];report=[]
        # Local composition step identification with proportional inventory regulation.
        K=np.zeros((4,44));K[0]=15*self.C[0];K[1]=15*self.C[1]
        aa=self.Ac+self.Bc@K
        block=np.zeros((48,48));block[:44,:44]=aa;block[:44,44:]=self.Bc
        step=expm(block*30);x=np.zeros((44,4));ys=[]
        for _ in range(120):x=step[:44,:44]@x+step[:44,44:];ys.append(self.C@x)
        ys=np.array(ys);t=np.arange(1,121)*30.;sensitivity=ys[-1]
        for j in [2,3]:
            response=ys[:,j,j];gain=response[-1]
            if gain<=1e-8:raise ControlError('Pairing sign invalid; automatic tuning unavailable')
            def fit(p):return (p[0]*(1-np.exp(-np.maximum(t-p[2],0)/p[1]))-response)/max(abs(gain),1e-8)
            fitted=least_squares(fit,[gain,300.,10.],bounds=([gain*.1,5.,0.],[gain*5,10000.,1000.]))
            kg,tau,delay=fitted.x;rmse=float(np.sqrt(np.mean(fit(fitted.x)**2)))
            if rmse>.2:raise ControlError('Local FOPDT fit inadequate; provide independently verified tuning')
            lam=max(300.,tau,3*delay)
            gains.append(float(tau/(kg*(lam+delay))));times.append(float(tau))
            report.append(dict(cv=CV[j],mv=MV[j],gain=float(kg),tau_s=float(tau),delay_s=float(delay),lambda_s=float(lam),normalized_rmse=rmse))
        cfg=[PIDConfig(kp=abs(k),ti_s=ti,action='reverse' if k>0 else 'direct') for k,ti in zip(gains,times)]
        return cfg,dict(method='Local linear step-response FOPDT fit, IMC PI; inventory integrating-process IMC',composition_fits=report,sensitivity_3600s=sensitivity.tolist(),limitations='Local model, ideal sensors. Nonlinear verification required; no global stability guarantee.')

class MPC:
    def __init__(self,linear,cfg):
        self.l=linear;self.cfg=cfg;self.warm=None;self.last={}
        n=cfg.horizon;m=cfg.moves;G=[];b=np.zeros((44,4*m))
        for i in range(n):
            b=linear.A@b;b[:,4*min(i,m-1):4*min(i,m-1)+4]+=linear.B*USCALE
            G.append((linear.C@b)/SCALE[:,None])
        self.G=np.vstack(G);self.T=np.eye(4*m)
        for i in range(1,m):self.T[4*i:4*i+4,4*i-4:4*i]=-np.eye(4)
    def compute(self,state,measurement,sp,actual,controls,config):
        l=self.l;c=self.cfg;m=c.moves;n=c.horizon
        if max(abs(state[:44]-l.x0))>c.validity_radius:raise ControlError('Local linear-model validity radius exceeded')
        if controls.get('feed_temperature_K') is not None:raise ControlError('MPC feed-temperature disturbance model unavailable')
        x=state[:44]-l.x0;offset=measurement-(l.y0+l.C@x)
        d=np.array([controls['feed_flow_kmol_h'],controls['feed_benzene_fraction']])-l.d0
        free=[]
        for _ in range(n):x=l.A@x+l.E@d;free.extend((l.y0+l.C@x+offset-sp)/SCALE)
        free=np.array(free);G=self.G;w=np.tile(c.weights,n);pen=np.tile(c.move_penalties,m)
        prev=(actual-l.u0)/USCALE;shift=np.r_[prev,np.zeros(4*(m-1))]
        lo=np.tile((np.array(config.lower)-l.u0)/USCALE,m);hi=np.tile((np.array(config.upper)-l.u0)/USCALE,m)
        rate=np.tile(np.array(config.rate_per_s)*config.sample_s/USCALE,m)
        # Soft output bounds share one nonnegative scaled slack; inputs/rates hard.
        ybase=free+np.tile(sp/SCALE,n)
        ymin=np.tile(np.array(c.output_min)/SCALE,n);ymax=np.tile(np.array(c.output_max)/SCALE,n)
        A=np.vstack([np.c_[self.T,np.zeros(4*m)],np.c_[G,-np.ones(4*n)],np.c_[G,np.ones(4*n)]])
        lower=np.r_[shift-rate,np.full(4*n,-np.inf),ymin-ybase]
        upper=np.r_[shift+rate,ymax-ybase,np.full(4*n,np.inf)]
        def fun(v):
            e=free+G@v[:-1];du=self.T@v[:-1]-shift
            return float(np.sum(w*e*e)+np.sum(pen*du*du)+1e4*v[-1]**2)
        def jac(v):return np.r_[2*G.T@(w*(free+G@v[:-1]))+2*self.T.T@(pen*(self.T@v[:-1]-shift)),2e4*v[-1]]
        start=np.r_[np.tile(prev,m),max(0.,float(np.max(ymin-ybase-G@np.tile(prev,m))),float(np.max(ybase+G@np.tile(prev,m)-ymax)))]
        if self.warm is not None:start[:-1]=np.r_[self.warm[4:-1],self.warm[-5:-1]]
        out=minimize(fun,start,jac=jac,method='SLSQP',bounds=list(zip(lo,hi))+[(0,None)],constraints=[LinearConstraint(A,lower,upper)],options={'maxiter':120,'ftol':1e-8})
        violation=max(float(np.max(lower-A@out.x)),float(np.max(A@out.x-upper)),float(np.max(lo-out.x[:-1])),float(np.max(out.x[:-1]-hi)))
        self.last=dict(success=bool(out.success and violation<1e-6),message=str(out.message),iterations=int(out.nit),constraint_error=max(0.,violation),soft_output_slack=float(out.x[-1]))
        if not self.last['success'] or not np.all(np.isfinite(out.x)):raise ControlError('MPC optimizer failed: '+str(out.message))
        self.warm=out.x.copy()
        return l.u0+out.x[:4]*USCALE

class ControlRuntime:
    def __init__(self,model,config,time=0,state=None,actual=None,prediction_model=None):
        if prediction_model is not None and (not np.array_equal(model.mref,prediction_model.mref) or model.request.steady!=prediction_model.request.steady):
            raise ControlError('Predictor must share state scaling and steady configuration; only hydraulic mismatch is supported')
        self.model=model;self.config=config.model_copy(deep=True);self.linear=LinearModel(prediction_model or model,config.sample_s)
        self.tuning=None
        if config.pid is None:self.config.pid,self.tuning=self.linear.tune()
        self.sp=np.array(config.setpoints or self.linear.y0.tolist());self.actual=np.array(actual if actual is not None else self.linear.u0)
        if np.any(self.actual<config.lower) or np.any(self.actual>config.upper):raise ControlError('Initial actuators outside requested bounds; initialize with compatible bounds')
        if max(config.upper[:3])>model.a.maximum_flow_kmol_h or config.upper[3]>model.a.maximum_duty_kW:raise ControlError('Actuator limits exceed plant limits')
        for j in [0,1]:
            if self.config.pid[j].gain>=0:raise ControlError('Inventory loops require direct action')
        for j in [2,3]:
            if self.config.pid[j].gain<=0:raise ControlError('Composition loops require reverse action for this pairing')
        # Discrete local PID stability screen (unsaturated, ideal measurements).
        l=self.linear;dt=config.sample_s
        kp=np.diag([p.gain for p in self.config.pid]);ki=np.diag([p.gain*dt/p.ti_s for p in self.config.pid])
        kd=np.diag([p.gain*p.td_s if p.kind=='PID' else 0 for p in self.config.pid])
        alpha=np.diag([p.filter_s/(p.filter_s+dt) for p in self.config.pid]);beta=(np.eye(4)-alpha)/dt
        z=np.zeros((4,4));zn=np.zeros((4,44))
        closed=np.block([[l.A-l.B@(kp+ki+kd@beta)@l.C,l.B,-l.B@kd@alpha,l.B@kd@beta],
                         [-ki@l.C,np.eye(4),z,z],[beta@l.C,z,alpha,-beta],[l.C,z,z,z]])
        self.spectral_radius=float(max(abs(np.linalg.eigvals(closed))))
        if self.spectral_radius>1+1e-7:raise ControlError(f'Locally unstable sampled PID tuning (spectral radius {self.spectral_radius:.6g})')
        self.pid=[PID(c) for c in self.config.pid];self.mpc=MPC(self.linear,config.mpc)
        state=model.initial if state is None else state
        pv=outputs(model,state);self.sensor=SensorBank(config.sensors,pv,config.sample_s)
        for j,p in enumerate(self.pid):p.track(self.sp[j],pv[j],self.actual[j])
        self.next_time=time+config.sample_s;self.last_time=time;self.mode=config.mode;self.manual=self.actual.copy()
        self.log=deque(maxlen=1000);self.transitions=deque([dict(time_s=time,mode=self.mode)],maxlen=100)
        self.pending_transfer=True;self.last={};self.samples=0;self.dropped=0
        self.record(time,pv,pv,'initialized',False)
    def record(self,time,truth,measurement,status,saturated):
        self.last=dict(time_s=float(time),mode=self.mode,actual=truth.tolist(),measurement=measurement.tolist(),setpoints=self.sp.tolist(),actuators=self.actual.tolist(),status=status,saturated=bool(saturated),mpc=self.mpc.last,full_state_feedback='Ideal internal state; noisy/delayed outputs used only for bias correction',prediction_validity_radius=self.config.mpc.validity_radius)
        if len(self.log)==self.log.maxlen:self.dropped+=1
        self.log.append(deepcopy(self.last))
    def switch(self,mode,time):
        if mode not in ('manual','pid','mpc'):raise ControlError('Unknown control mode')
        self.mode=mode;self.manual=self.actual.copy();self.pending_transfer=True;self.transitions.append(dict(time_s=time,mode=mode))
    def tick(self,time,state,controls):
        truth=outputs(self.model,state);pv,available=self.sensor.sample(truth);dt=time-self.last_time
        if dt<=0:return
        status='active';desired=self.actual.copy()
        if self.pending_transfer:
            for j,p in enumerate(self.pid):p.track(self.sp[j],pv[j],self.actual[j])
            self.pending_transfer=False;status='bumpless tracking sample'
        elif self.mode=='manual':desired=self.manual.copy()
        elif not available.all():status='measurement unavailable: holding actuators'
        elif self.mode=='pid':desired=np.array([p.demand(self.sp[j],pv[j],dt) for j,p in enumerate(self.pid)])
        else:
            try:desired=self.mpc.compute(state,pv,self.sp,self.actual,controls,self.config)
            except (ControlError,ValueError,np.linalg.LinAlgError) as exc:
                status='MPC fallback PID: '+str(exc);desired=np.array([p.demand(self.sp[j],pv[j],dt) for j,p in enumerate(self.pid)])
        delta=np.array(self.config.rate_per_s)*dt
        lo=np.maximum(self.config.lower,self.actual-delta);hi=np.minimum(self.config.upper,self.actual+delta)
        if np.any(lo>hi):raise ControlError('New actuator bounds conflict with rate limits; trajectory rejected')
        applied=np.clip(desired,lo,hi)
        saturated=bool(np.any(abs(applied-desired)>1e-9));self.actual=applied
        for j,p in enumerate(self.pid):
            if self.mode=='pid' or status.startswith('MPC fallback'):p.feedback(applied[j])
            else:p.track(self.sp[j],pv[j],applied[j])
        self.last_time=time;self.next_time=time+self.config.sample_s;self.samples+=1
        self.record(time,truth,pv,status,saturated)
    def response(self):return dict(configuration=self.config.model_dump(),state=self.last|dict(mode=self.mode,setpoints=self.sp.tolist()),history=list(self.log),history_dropped=self.dropped,transitions=list(self.transitions),tuning=self.tuning,local_pid_spectral_radius=self.spectral_radius)
