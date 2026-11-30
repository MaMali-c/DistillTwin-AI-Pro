"""Process-local, bounded simulation sessions. One worker per active session.
Use one Uvicorn worker. IDs are unguessable capability tokens, not authentication.
"""
from collections import deque
from copy import deepcopy
from threading import RLock, Event, Thread
from time import monotonic
from uuid import uuid4
from .dynamic import Trajectory, DynamicRequest, DynamicsError

class SessionError(ValueError): pass
class Session:
    def __init__(self,request,steady=None):
        self.id=uuid4().hex;self.request=request;self.trajectory=Trajectory(request,steady)
        self.lock=RLock();self.wake=Event();self.closed=False;self.status='idle';self.error=None
        self.records=deque([deepcopy(self.trajectory.latest)],maxlen=1000)
        self.control_config=None
        self.last_access=monotonic();self.dropped=0;self.thread=None;self.wall_started=None
    def response(self,frame=None):
        with self.lock:
            self.last_access=monotonic()
            r=deepcopy(frame if frame is not None else self.trajectory.latest)
            r.update(session_id=self.id,status=self.status,session_error=self.error,
                     speed=self.request.integration.speed,history=[x['point'] for x in self.records],
                     history_dropped=self.dropped,duration_s=self.request.integration.duration_s,
                     scheduled_disturbances=[d.model_dump() for d in self.trajectory.events],
                     solver_metadata=dict(nfev=self.trajectory.nfev,njev=self.trajectory.njev,nlu=self.trajectory.nlu,
                                          elapsed_wall_s=monotonic()-self.wall_started if self.wall_started else 0))
            if self.trajectory.controller:r['controller']=self.trajectory.controller.response()
            if self.status=='failed':r['validated']=False
            return r
    def step(self):
        with self.lock:
            if self.status!='running':return
            try:
                if self.trajectory.advance():
                    if len(self.records)==self.records.maxlen:self.dropped+=1
                    self.records.append(deepcopy(self.trajectory.latest))
                if self.trajectory.time>=self.request.integration.duration_s:self.status='completed'
            except Exception as exc:
                self.status='failed';self.error=f'{type(exc).__name__}: {exc}'
    def _worker(self):
        while not self.closed:
            with self.lock:active=self.status=='running';speed=self.request.integration.speed;old=self.trajectory.time
            if not active:self.wake.wait(.5);self.wake.clear();continue
            before=monotonic();self.step()
            with self.lock:delta=self.trajectory.time-old
            self.wake.wait(max(0,delta/speed-(monotonic()-before)));self.wake.clear()
    def command(self,action,launch=True):
        with self.lock:
            allowed={'start':{'idle'},'pause':{'running'},'resume':{'paused'},
                     'stop':{'running','paused','idle'},'reset':{'idle','paused','stopped','completed','failed'}}
            if action not in allowed or self.status not in allowed[action]:
                raise SessionError(f'Cannot {action} session in {self.status} state')
            if action=='reset':
                # Same accepted steady point, assumptions, schedule and tolerances.
                self.trajectory=Trajectory(self.request,self.trajectory.model.steady)
                if self.control_config:
                    from .control import ControlRuntime
                    self.trajectory.controller=ControlRuntime(self.trajectory.model,self.control_config)
                self.records.clear();self.records.append(deepcopy(self.trajectory.latest));self.dropped=0
                self.error=None;self.status='idle';self.wall_started=None
            elif action in ('start','resume'):
                self.status='running'
                if self.wall_started is None:self.wall_started=monotonic()
                if launch and self.thread is None:
                    self.thread=Thread(target=self._worker,daemon=True,name='distill-'+self.id[:8]);self.thread.start()
            else:self.status={'pause':'paused','stop':'stopped'}[action]
            self.wake.set()
            return self.response()
    def add(self,event):
        with self.lock:
            if self.trajectory.controller and event.variable in ('distillate_kmol_h','bottoms_kmol_h','reflux_flow_kmol_h','reboiler_kW'):raise SessionError('Use controller manual targets or constraints for owned actuators')
            if self.status in ('failed','stopped','completed'):raise SessionError('Reset before changing a finished session')
            if event.time_s<self.trajectory.time-1e-9:raise SessionError('Cannot apply disturbances in the recorded past')
            if event.time_s>self.request.integration.duration_s:raise SessionError('Event exceeds duration')
            events=self.trajectory.events
            if len(events)>=100:raise SessionError('Disturbance limit is 100')
            if any(e.time_s==event.time_s and e.variable==event.variable for e in events):raise SessionError('Duplicate event variable/time')
            trial=events+[event]
            if abs(event.time_s-self.trajectory.time)<1e-9:
                controls=self.trajectory.model.controls_at(self.trajectory.time,trial)
                if self.trajectory.controller:
                    from .control import MV
                    controls.update(zip(MV,self.trajectory.controller.actual))
                snapshot=self.trajectory.model.snapshot(self.trajectory.time,self.trajectory.state,controls,self.status)
                self.trajectory.latest=snapshot;self.records[-1]=deepcopy(snapshot)
            self.trajectory.events=trial
            self.request=self.request.model_copy(update={'disturbances':list(trial)})
            return self.response()
    def close(self):
        self.closed=True;self.wake.set()

class SessionManager:
    def __init__(self,capacity=4,ttl_s=1800):
        self.sessions={};self.lock=RLock();self.capacity=capacity;self.ttl_s=ttl_s;self.pending=0
    def create(self,request):
        with self.lock:
            for key,s in list(self.sessions.items()):
                if monotonic()-s.last_access>self.ttl_s:
                    s.close();del self.sessions[key]
            if len(self.sessions)+self.pending>=self.capacity:raise SessionError('Session capacity reached; delete an unused session')
            self.pending+=1
        try:
            session=Session(request)
            with self.lock:self.sessions[session.id]=session
            return session
        finally:
            with self.lock:self.pending-=1
    def get(self,session_id):
        with self.lock:
            s=self.sessions.get(session_id)
            if s is None:raise KeyError('Unknown or expired session')
            if monotonic()-s.last_access>self.ttl_s:
                s.close();del self.sessions[session_id];raise KeyError('Expired session')
            s.last_access=monotonic();return s
    def delete(self,session_id):
        with self.lock:
            s=self.get(session_id);s.close();del self.sessions[session_id]
    def close(self):
        with self.lock:
            for s in self.sessions.values():s.close()
            self.sessions.clear()
