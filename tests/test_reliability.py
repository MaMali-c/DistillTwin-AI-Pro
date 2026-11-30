import json
import numpy as np
import pytest
from fastapi.testclient import TestClient
from distilltwin.reliability import UncertainParameter, UncertaintyStudy, sample_inputs, uncertainty_study, RobustnessStudy, robustness_study
from distilltwin import study_archive
from distilltwin.scientific_report import pdf_report

def config(**kwargs):
    return UncertaintyStudy(parameters=[UncertainParameter(name='reflux_ratio',distribution='uniform',lower=1.95,upper=2.05,source='Illustrative test assumption only',basis='engineering_assumption')],samples=4,independence_justification='Single variable; independence is vacuous',**kwargs)

def test_sampling_reproducibility_and_bounds():
    c=config();a=sample_inputs(c);assert a==sample_inputs(c)
    assert a!=sample_inputs(config(seed=43))
    assert all(1.95<=r['reflux_ratio']<=2.05 for r in a)
    for distribution in ['triangular','truncated_normal']:
        c.parameters[0]=UncertainParameter(name='reflux_ratio',distribution=distribution,lower=1.95,upper=2.05,center=2,std=.01 if distribution=='truncated_normal' else None,source='Explicit assumed distribution for test',basis='engineering_assumption')
        assert all(1.95<=r['reflux_ratio']<=2.05 for r in sample_inputs(c))

def test_invalid_uncertainty_is_rejected():
    c=config().model_dump();c['parameters'][0]['lower']=3
    with pytest.raises(ValueError):UncertaintyStudy.model_validate(c)
    c=config().model_dump();c['parameters']*=2
    with pytest.raises(ValueError):UncertaintyStudy.model_validate(c)
    c=config().model_dump();c['parameters'][0]['name']='feed_temperature_K'
    with pytest.raises(ValueError):UncertaintyStudy.model_validate(c)
    with pytest.raises(ValueError):RobustnessStudy(factors=[1,1],assumption_source='Explicit illustrative test')

def test_uncertainty_runs_physics_and_independent_checks():
    r=uncertainty_study(config())
    assert r['solved_samples']==4 and r['failed_samples']==0
    assert all(v['max_scaled_residual']<1e-7 for v in r['rows'])
    v=[row['outputs']['reboiler_kW'] for row in r['rows']]
    assert r['statistics']['reboiler_kW']['mean']==pytest.approx(np.mean(v))
    assert r['statistics']['reboiler_kW']['maximum']>r['statistics']['reboiler_kW']['minimum']

def test_failed_samples_are_not_treated_as_success():
    c=config();c.parameters[0]=UncertainParameter(name='distillate_kmol_h',distribution='uniform',lower=110,upper=120,source='Invalid physical cases for failure accounting',basis='engineering_assumption')
    r=uncertainty_study(c)
    assert r['failed_samples']==4 and r['qualified_fraction']==0 and r['quality_violations']==0
    assert all(v is None for v in r['statistics'].values())

def test_archive_bound_and_injection(tmp_path,monkeypatch):
    monkeypatch.setenv('DISTILLTWIN_STUDY_DB',str(tmp_path/'studies.db'))
    for i in range(52):study_archive.save(dict(id=str(i),status='completed',created=i,result={},configuration={}))
    assert len(study_archive.listing())==50
    assert study_archive.get('51')['id']=='51'
    with pytest.raises(KeyError):study_archive.get("' OR 1=1 --")
    study_archive.delete('51')
    with pytest.raises(KeyError):study_archive.get('51')

def test_pdf_and_archived_api(tmp_path,monkeypatch):
    monkeypatch.setenv('DISTILLTWIN_STUDY_DB',str(tmp_path/'studies.db'))
    from distilltwin.api import app
    from distilltwin.validation_api import jobs
    record=dict(id='report-fixture',kind='monte_carlo',status='completed',created=0,configuration=config().model_dump(),result={'interpretation':'Test report only, not physical evidence','environment':{'source_sha256':'test'},'rows':[]})
    study_archive.save(record);jobs.pop(record['id'],None)
    client=TestClient(app)
    assert client.get('/api/validation/studies/report-fixture').json()==record
    data=client.get('/api/validation/studies/report-fixture/export/pdf')
    assert data.status_code==200 and data.content.startswith(b'%PDF-') and data.content.rstrip().endswith(b'%%EOF')
    assert pdf_report(record)==pdf_report(record)
    assert client.post('/api/validation/uncertainty/monte-carlo',json={}).status_code==422
    assert client.get('/api/validation/saved').json()[0]['kind']=='monte_carlo'

def test_fixed_predictor_mismatch_conserves():
    r=robustness_study(RobustnessStudy(duration_s=60,factors=[1,2],assumption_source='Illustrative hydraulic mismatch; no plant data'))
    assert r['status']=='VERIFIED'
    nominal,mismatch=[v['result'] for v in r['runs']]
    for trial in (nominal,mismatch):
        assert trial['comparison_valid']
        for run in trial['runs']:
            assert run['max_material_residual']<1e-6 and run['max_energy_residual']<1e-6
    assert nominal['runs'][1]['tuning']==mismatch['runs'][1]['tuning']
    assert nominal['runs'][1]['frames'][-1]['stages'][9]['liquid_holdup_kmol']!=mismatch['runs'][1]['frames'][-1]['stages'][9]['liquid_holdup_kmol']
