from copy import deepcopy
import numpy as np
import pytest
from scipy.integrate import solve_ivp
from distilltwin.control import PID,PIDConfig,SensorBank,Sensors,ControlConfig,ControlRuntime,ControlError,MV,outputs
from distilltwin.dynamic import DynamicRequest,Trajectory,Disturbance
from distilltwin.steady import solve,SolveRequest
from distilltwin.sessions import Session
from distilltwin.control_benchmark import BenchmarkRequest,benchmark
from distilltwin.control_metrics import metrics

@pytest.fixture(scope='module')
def steady():return solve(SolveRequest())
@pytest.fixture(scope='module')
def base(steady):
    t=Trajectory(DynamicRequest(),steady)
    return t.model,ControlRuntime(t.model,ControlConfig())

def test_pid_proportional_integral_direct_and_tracking():
    p=PID(PIDConfig(kp=2,ti_s=10));p.track(0,0,5)
    assert p.demand(1,0,1)==pytest.approx(7.2)
    assert p.demand(1,0,1)==pytest.approx(7.4)
    p.feedback(6);assert p.integral==pytest.approx(4)
    p.track(2,1,12);assert p.raw==12
    d=PID(PIDConfig(kp=2,ti_s=10,action='direct'));d.track(0,0,5)
    assert d.demand(0,1,1)>5

def test_derivative_filter_no_setpoint_kick_and_antiwindup():
    p=PID(PIDConfig(kp=2,ti_s=1000,td_s=3,filter_s=2,kind='PID'));p.track(0,0,0)
    assert p.demand(1,0,1)==pytest.approx(2.002)
    assert p.derivative==0
    p.demand(1,1,1);assert p.derivative==pytest.approx(1/3)
    for _ in range(500):p.demand(10,0,1);p.feedback(1)
    assert abs(p.integral)<100
    p.track(0,0,1);assert p.demand(0,0,1)==pytest.approx(1)

def test_sensor_delay_noise_seed_filter_and_availability():
    c=Sensors(delay_samples=2,noise_std=[.01]*4,seed=4,sample_every=2,filter_s=5,available=[True,False,True,True])
    a=SensorBank(c,[0]*4,5);b=SensorBank(c,[0]*4,5)
    vals=[]
    for i in range(10):
        v,available=a.sample([1]*4);np.testing.assert_array_equal(v,b.sample([1]*4)[0]);vals.append(v)
    assert vals[0][0]==0 and vals[3][0]==0 and 0<vals[4][0]<1
    assert not available[1]

def test_linear_prediction_matches_nonlinear_small_step(base):
    model,c=base;l=c.linear;u=l.u0.copy();u[2]+=.01
    controls=model.base|dict(zip(MV,u))
    out=solve_ivp(lambda t,x:model.rhs(t,x,controls),(0,5),model.initial,method='BDF',rtol=1e-9,atol=1e-11,max_step=.5)
    pred=l.y0+l.C@(l.B@(u-l.u0))
    np.testing.assert_allclose(outputs(model,out.y[:,-1]),pred,atol=1e-7,rtol=1e-6)
    assert c.spectral_radius<1
    assert c.tuning['composition_fits'][0]['gain']>0

def test_mpc_hard_constraints_and_warm_start(base):
    model,original=base;c=deepcopy(original);c.switch('mpc',0)
    c.sp[2]+=.001;c.sp[3]+=.001
    c.tick(5,model.initial,model.base)
    for t in [10,15]:
        old=c.actual.copy();c.tick(t,model.initial,model.base)
        assert c.mpc.last['success']
        assert np.all(c.actual>=c.config.lower) and np.all(c.actual<=c.config.upper)
        assert np.all(abs(c.actual-old)<=np.array(c.config.rate_per_s)*5+1e-7)
    assert c.mpc.warm is not None

def test_mpc_optimizer_failure_fallback_and_invalid_region(base,monkeypatch):
    model,original=base;c=deepcopy(original);c.switch('mpc',0);c.tick(5,model.initial,model.base)
    def fail(*args):raise ControlError('forced infeasible test')
    monkeypatch.setattr(c.mpc,'compute',fail);c.sp[2]+=.001;c.tick(10,model.initial,model.base)
    assert c.last['status'].startswith('MPC fallback PID')
    assert np.all(c.actual>=c.config.lower)
    with pytest.raises(ControlError):original.mpc.compute(model.initial+1,original.sp,original.sp,original.actual,model.base,original.config)

def test_manual_rate_limits_and_bumpless_switch(base):
    model,original=base;c=deepcopy(original);c.manual[2]=160
    initial=c.actual.copy();c.tick(5,model.initial,model.base);np.testing.assert_array_equal(c.actual,initial)
    c.tick(10,model.initial,model.base);assert c.actual[2]==initial[2]+2.5
    for mode in ['pid','mpc','manual']:
        old=c.actual.copy();c.switch(mode,c.last_time);c.tick(c.next_time,model.initial,model.base);np.testing.assert_array_equal(old,c.actual)
    assert len(c.transitions)==4

def test_missing_sensor_holds_actuators(base):
    model,original=base;c=deepcopy(original);c.mode='pid';c.sensor.cfg.available[1]=False;c.pending_transfer=False
    before=c.actual.copy();c.sp[2]+=.001;c.tick(5,model.initial,model.base)
    np.testing.assert_array_equal(before,c.actual);assert 'unavailable' in c.last['status']

def test_unstable_and_invalid_tuning_rejected(base):
    model,c=base;cfg=c.config.model_copy(deep=True);cfg.pid[0].kp=1e7
    with pytest.raises(ControlError,match='unstable'):ControlRuntime(model,cfg)
    with pytest.raises(ValueError):ControlConfig(rate_per_s=[0,1,1,1])
    with pytest.raises(ValueError):Sensors(noise_std=[-1,0,0,0])
    with pytest.raises(ControlError):ControlRuntime(model,ControlConfig(upper=[100,100,180,1100]))

@pytest.mark.parametrize('mode',['manual','pid','mpc'])
def test_closed_loop_sampling_conservation_and_reproducibility(steady,mode):
    request=DynamicRequest.model_validate({'integration':{'duration_s':40,'sample_interval_s':7},'disturbances':[{'time_s':12.5,'variable':'feed_flow_kmol_h','value':110}]})
    def run():
        t=Trajectory(request,steady);t.controller=ControlRuntime(t.model,ControlConfig(mode=mode));frames=t.run();return t,frames
    a,frames=run();b,_=run();np.testing.assert_array_equal(a.state,b.state)
    assert [p['time_s'] for p in a.controller.log]==list(range(0,41,5))
    assert any(f['time_s']==12.5 for f in frames)
    assert max(f['diagnostics']['energy_residual'] for f in frames)<1e-6
    assert max(f['diagnostics']['material_residual'] for f in frames)<1e-10
    assert frames[-1]['validated']

def test_session_pause_reset_keeps_controller(steady):
    s=Session(DynamicRequest(),steady);c=ControlConfig(mode='pid');s.control_config=c;s.trajectory.controller=ControlRuntime(s.trajectory.model,c)
    s.command('start',launch=False);s.step();s.command('pause');t=s.trajectory.time;s.step();assert s.trajectory.time==t
    s.command('resume',launch=False);s.step();assert s.trajectory.time>t
    s.command('pause');s.command('reset');assert s.trajectory.time==0 and s.trajectory.controller.mode=='pid'
    with pytest.raises(ValueError):s.add(Disturbance(time_s=10,variable='reboiler_kW',value=1400))
    s.close()

def test_benchmark_same_inputs_metrics_and_reproducibility():
    req=BenchmarkRequest(duration_s=60,modes=['manual','pid'],scenario='feed_flow')
    a=benchmark(req);b=benchmark(req);assert a['comparison_valid'] and b['comparison_valid']
    for r,q in zip(a['runs'],b['runs']):
        assert r['metrics']==q['metrics'];assert r['control_history']==q['control_history']
        assert r['metrics']['reboiler_energy_kWh']>0
    assert a['runs'][0]['frames'][0]['stages']==a['runs'][1]['frames'][0]['stages']
    assert a['runs'][0]['frames'][-1]['feed']==a['runs'][1]['frames'][-1]['feed']

def test_control_api(steady):
    from fastapi.testclient import TestClient
    from distilltwin.api import app
    from distilltwin.dynamic_api import manager
    s=Session(DynamicRequest(),steady);manager.sessions[s.id]=s;client=TestClient(app);url='/api/control/sessions/'+s.id
    try:
        assert client.get(url).status_code==409
        r=client.post(url+'/configure',json={'mode':'pid'});assert r.status_code==200,r.text
        assert len(r.json()['configuration']['pid'])==4
        assert client.get(url+'/tuning').status_code==200
        assert client.post(url+'/mode',json={'mode':'mpc'}).status_code==200
        assert client.post(url+'/manual',json={'values':[50,50,100,1400]}).status_code==409
        assert client.post(url+'/setpoints',json={'values':[5,5,1.1,.99]}).status_code==422
        s.command('start',launch=False);s.step()
        assert client.post(url+'/configure',json={}).status_code==409
        assert client.get(url).json()['history'][-1]['time_s']==5
        assert client.get(url+'/metrics').json()['available']
        assert client.get('/api/control/sessions/missing').status_code==404
    finally:manager.delete(s.id)

def test_comparison_export_and_api_configuration_guards(steady):
    import json
    from zipfile import ZipFile
    from io import BytesIO
    from fastapi.testclient import TestClient
    from distilltwin.api import app
    from distilltwin.control_api import jobs
    from pathlib import Path
    r=json.loads((Path(__file__).parents[1]/'reports/control/feed_flow.json').read_text())
    jobs['fixture']={'status':'completed','created':0,'result':r,'error':None}
    client=TestClient(app)
    try:
        assert client.get('/api/control/benchmarks/fixture').json()['result']['comparison_valid']
        csv=client.get('/api/control/benchmarks/fixture/export/csv');assert csv.status_code==200 and b'sp_xD' in csv.content
        xlsx=client.get('/api/control/benchmarks/fixture/export/xlsx');assert xlsx.status_code==200
        with ZipFile(BytesIO(xlsx.content)) as z:assert b'mpc' in z.read('xl/worksheets/sheet1.xml')
        assert client.get('/api/control/benchmarks/no-such-job').status_code==404
        assert client.post('/api/control/benchmarks',json={'duration_s':-1}).status_code==422
    finally:jobs.pop('fixture',None)

def test_rate_limit_conflict_rejected(base):
    model,original=base;c=deepcopy(original);c.pending_transfer=False;c.config.upper[3]=1000
    with pytest.raises(ControlError,match='conflict'):c.tick(5,model.initial,model.base)

def test_duty_energy_quadrature_respects_held_actuators(steady):
    req=DynamicRequest.model_validate({'integration':{'duration_s':25}})
    tr=Trajectory(req,steady);tr.controller=ControlRuntime(tr.model,ControlConfig(mode='manual'));tr.controller.manual[3]+=50
    frames=tr.run();m=metrics(frames,list(tr.controller.log),tr.controller.config)
    expected=sum(a['duties']['reboiler_kW']*(b['time_s']-a['time_s'])/3600 for a,b in zip(frames,frames[1:]))
    assert m['reboiler_energy_kWh']==pytest.approx(expected,abs=1e-9)
    assert frames[-1]['diagnostics']['energy_residual']<1e-6
