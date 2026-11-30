import json
import numpy as np
import pytest
from pydantic import ValidationError
from distilltwin.optimization import Study,run_study,GaussianProcess,pareto,improvement,accounting
from distilltwin.steady import solve,SolveRequest

@pytest.fixture(scope='module')
def study():return run_study(Study(budget=12))

def test_specification_bounds():
    for kw in ({'lower':(3,48),'upper':(2,52)},{'upper':(3,101)},{'budget':121},{'minimum_recovery':1.1}):
        with pytest.raises(ValidationError):Study(**kw)

def test_energy_and_verification(study):
    assert study['baseline']['feasible'] and study['baseline']['verified']
    for c in study['verified_candidates']:
        assert min(c['constraints'])>=-1e-8
        assert c['snapshot']['diagnostics']['max_scaled_mesh_residual']<1e-7
        e=c['energy'];assert e['specific_distillate_kWh_kmol']==pytest.approx(e['reboiler_kW']/c['operating']['distillate_kmol_h'])
    assert study['search_evaluations']<=12
    assert study['verification_evaluations']>=2

def test_no_false_savings(study):
    bad={**study['baseline'],'feasible':False}
    assert improvement(bad,study['best']) is None
    assert improvement(study['best'],study['best'])==0

def test_dominance():
    def c(q,r):return dict(feasible=True,energy=dict(reboiler_kW=q,recovery=r))
    a,b,d=c(1,.9),c(2,.8),c(2,1)
    assert pareto([a,b,d])==[a,d]

def test_gp_domain_and_fit():
    x=np.array([[0,0],[1,0],[0,1],[1,1]])
    gp=GaussianProcess(x,np.array([[1,2],[2,3],[2,3],[3,4]]))
    mu,sd=gp.predict(x)
    assert np.max(abs(mu-np.array([[1,2],[2,3],[2,3],[3,4]])))<1e-4
    assert np.all(sd>0)
    with pytest.raises(ValueError):gp.predict([[1.1,0]])

@pytest.mark.parametrize('algorithm',['slsqp','bayesian','pareto'])
def test_reproducibility(algorithm):
    a=run_study(Study(algorithm=algorithm,budget=8));b=run_study(Study(algorithm=algorithm,budget=8))
    assert [c['operating'] for c in a['candidates']]==[c['operating'] for c in b['candidates']]
    assert a['best']['energy']==b['best']['energy']

def test_failures(monkeypatch):
    def fail(*a,**kw):raise ValueError('infeasible')
    monkeypatch.setattr('distilltwin.optimization.solve',fail)
    r=run_study(Study(budget=8))
    assert r['best'] is None and r['savings_percent'] is None
    assert all(not c['feasible'] for c in r['candidates'])

def test_dynamic_and_export(study):
    from distilltwin.optimization_api import jobs,assess,Assessment,export,state
    from threading import Event
    jobs['test']=dict(result=study,status='completed',cancel=Event())
    try:
        a=assess('test',Assessment(candidate_id=study['best']['id'],duration_s=10))
        assert a['maximum_energy_residual']<1e-7 and a['maximum_material_residual']<1e-7
        assert export('test','csv').body.startswith(b'candidate,R,D_kmol_h')
        import io,zipfile
        z=zipfile.ZipFile(io.BytesIO(export('test','xlsx').body));assert 'xl/worksheets/sheet1.xml' in z.namelist()
        assert b'<v>True</v>' not in z.read('xl/worksheets/sheet1.xml')
    finally:del jobs['test']

def test_api_validation():
    from fastapi.testclient import TestClient
    from distilltwin.api import app
    c=TestClient(app)
    assert c.post('/api/optimization/studies',json={'budget':0}).status_code==422
    assert c.get('/api/optimization/studies/nonexistent').status_code==404
