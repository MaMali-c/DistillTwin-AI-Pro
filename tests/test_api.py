from fastapi.testclient import TestClient
from distilltwin.api import app
client=TestClient(app)

def test_properties_preserved():
    r=client.post('/api/properties/equilibrium',json={'pressure_kPa':101.325,'composition':[.5,.5],'calculation':'bubble'})
    assert r.status_code==200
    assert abs(r.json()['residual'])<1e-11

def test_capabilities_and_statelessness():
    c=client.get('/api/capabilities').json()
    assert c['steady_state']
    assert c['dynamics']
    assert c['pid'] and c['mpc'] and c['optimization']
    assert client.get('/api/simulation/state').status_code==409

def test_solve_real_response():
    response=client.post('/api/steady-state/solve',json={})
    assert response.status_code==200,response.text
    r=response.json()
    assert r['validation_scope']=='numerical_conservation_only'
    assert r['diagnostics']['max_scaled_mesh_residual']<1e-8
    assert len(r['stages'])==20 and r['kettle']['stage']==21
    assert r['history']==[] and r['stages'][0]['liquid_holdup_kmol'] is None
    assert r['warnings']

def test_invalid_and_out_of_domain_requests():
    for body in [{'operating':{'distillate_kmol_h':101}},{'pressure':{'top_kPa':150}},
                 {'operating':{'reboiler_kW':1000}},{'feed':{'condition':'subcooled-liquid','temperature_K':380}}]:
        r=client.post('/api/steady-state/solve',json=body)
        assert r.status_code==422,r.text
        assert 'detail' in r.json()
