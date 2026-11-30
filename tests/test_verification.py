import base64,csv,io,json,zipfile
from copy import deepcopy
import numpy as np
import pytest
from fastapi.testclient import TestClient
from distilltwin.verification import mesh_check,thermo_checks,ValidationRequest,dynamic_study,optimization_check,environment,MODEL
from distilltwin.steady import SolveRequest,solve
from distilltwin.benchmark_import import *
from distilltwin.exports import export_table

@pytest.fixture(scope='module')
def snapshot():return solve(SolveRequest())

def test_independent_balances_detect_corruption(snapshot):
    assert mesh_check(snapshot)['evidence']['status']=='VERIFIED'
    for field,delta in [('liquid_flow_kmol_h',1),('temperature_K',.1),('x_benzene',.001)]:
        s=deepcopy(snapshot);s['stages'][5][field]+=delta
        assert mesh_check(s)['evidence']['status']=='FAILED'
    s=deepcopy(snapshot);s['duties']['reboiler_kW']+=1
    assert mesh_check(s)['evidence']['status']=='FAILED'

def test_properties_and_evidence_scope():
    rows=thermo_checks()
    assert all(v['evidence']['status'] in ('VERIFIED','INCONCLUSIVE') for v in rows)
    assert all(v['evidence']['reproducibility']['source_sha256'] for v in rows)
    assert not any(v['evidence']['status']=='VALIDATED' for v in rows)

@pytest.mark.parametrize('value,unit,kind,expected',[(80,'C','temperature',353.15),(1.01325,'bar','pressure',101.325),(10,'mol/s','flow',36),(1.3,'MW','duty',1300)])
def test_unit_conversions(value,unit,kind,expected):assert convert(value,unit,kind)==pytest.approx(expected)

def test_metrics_zero_and_units():
    r=metrics([0,2,4],[0,1,3]);assert r['mae']==pytest.approx(2/3);assert r['rmse']==pytest.approx(np.sqrt(2/3));assert r['relative_excluded']==1
    assert metrics([0],[0])['mean_absolute_relative'] is None
    with pytest.raises(ValueError):convert(1,'psi','pressure')
    with pytest.raises(ValueError):metrics([float('nan')],[1])

def exchange(snapshot):
    source=Source(case_id='fixture',simulator='DistillTwin',version='test',provenance='Synthetic parser test fixture; not external evidence',property_method=MODEL,caloric_model='pressure-independent-cp-latent-v1',enthalpy_reference='hL_i(298.15 K)=0 kJ/kmol',converged=True)
    result=dict(distillate_benzene=snapshot['products']['distillate_benzene'],bottoms_benzene=1-snapshot['products']['bottoms_toluene'],distillate_kmol_h=50,bottoms_kmol_h=50,**snapshot['duties'])
    rows=[HEADERS]
    for i,n in enumerate(snapshot['stages']):rows.append([source.model_dump_json() if not i else '',json.dumps(snapshot['configuration']) if not i else '',json.dumps(result) if not i else '',json.dumps(UNITS) if not i else '',n['stage'],n['temperature_K'],n['pressure_kPa'],n['x_benzene'],n['y_benzene'],n['liquid_flow_kmol_h'],n['vapor_flow_kmol_h']])
    return rows

def test_csv_excel_roundtrip(snapshot):
    rows=exchange(snapshot);raw=io.StringIO();csv.writer(raw).writerows(rows)
    a=parse_file(raw.getvalue().encode(),'csv');b=parse_file(export_table(rows,[],'xlsx')[0],'xlsx')
    assert a==b
    r=compare(a,SolveRequest());assert r['status']=='INCONCLUSIVE';assert r['series']['temperature_K']['statistics']['max_absolute']<1e-9
    spec=SolveRequest();spec.operating.reflux_ratio=2.1
    assert not compare(a,spec)['comparison_performed']
    a.source.property_method='Peng-Robinson'
    assert 'property_method' in str(compare(a,SolveRequest())['differences'])

def test_bad_imports(snapshot):
    with pytest.raises(ValueError):parse_file(template().encode(),'csv')
    with pytest.raises(ValueError):parse_file(b'x'*2000001,'csv')
    rows=exchange(snapshot);rows[-1][4]=1
    with pytest.raises(ValueError):parse_file(export_table(rows,[],'xlsx')[0],'xlsx')
    data=export_table(exchange(snapshot),[],'xlsx')[0];stream=io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(data)) as z,zipfile.ZipFile(stream,'w') as w:
        for n in z.namelist():w.writestr(n,z.read(n).replace(b'<v>1</v>',b'<f>1+1</f><v>2</v>') if n.endswith('sheet1.xml') else z.read(n))
    with pytest.raises(ValueError,match='Formula'):parse_file(stream.getvalue(),'xlsx')

def test_dynamic_method_sensitivity():
    r=dynamic_study(ValidationRequest(duration_s=10))
    assert all(e['status']=='VERIFIED' for e in r['evidence'])
    assert all(v['max_energy_residual']<1e-6 for v in r['runs'])

def test_optimization_reproduction():
    spec=SolveRequest();spec.operating.reflux_ratio=1.7059739641433656;spec.operating.distillate_kmol_h=49.99999470448815
    r=optimization_check(SolveRequest(),spec)
    assert r['feasible'] and abs(r['savings_percent']-9.586102581016275)<1e-7
    spec.feed.benzene_fraction=.4
    with pytest.raises(ValueError):optimization_check(SolveRequest(),spec)

def test_api_missing_reference_and_invalid_upload():
    from distilltwin.api import app
    c=TestClient(app)
    assert 'REFERENCE DATA UNAVAILABLE' in c.get('/api/validation/status').json()['hysys']
    assert c.post('/api/validation/benchmarks/import',json={'format':'csv','content_base64':base64.b64encode(b'bad').decode()}).status_code==422
    assert c.get('/api/validation/studies/missing').status_code==404
    assert c.get('/api/validation/benchmarks/template.csv').status_code==200
