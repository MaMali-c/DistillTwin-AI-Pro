"""Bounded in-process studies. Run one ASGI worker; retained studies expire after 1h."""
import copy,json,time
from uuid import uuid4
from threading import RLock,Thread,Event,Lock
from fastapi import APIRouter,HTTPException,Response
from .optimization import Study,run_study
from .exports import export_table
from .dynamic import DynamicRequest,Trajectory
from .control import ControlConfig,ControlRuntime
from .steady import StrictModel
from pydantic import Field
from typing import Literal
router=APIRouter(prefix='/api/optimization');lock=RLock();jobs={};assessment_lock=Lock()

def get(key):
    with lock:
        if key not in jobs:raise HTTPException(404,'Unknown study')
        return jobs[key]

@router.post('/studies')
def create(c:Study):
    with lock:
        for k in list(jobs):
            if jobs[k]['status']!='running' and time.time()-jobs[k]['created']>3600:del jobs[k]
        if any(j['status']=='running' for j in jobs.values()):raise HTTPException(409,'One optimization worker is already active')
        if len(jobs)>=4:raise HTTPException(429,'Four retained studies; delete a finished study')
        key=str(uuid4());job=dict(id=key,status='running',created=time.time(),progress={},result=None,cancel=Event());jobs[key]=job
    def work():
        try:
            def progress(p):
                with lock:job['progress']=p
            result=run_study(c,progress,job['cancel'].is_set)
            with lock:job.update(result=result,status='cancelled' if job['cancel'].is_set() else result['status'])
        except Exception as e:
            with lock:job.update(status='failed',error=str(e))
    Thread(target=work,daemon=True).start()
    return dict(id=key,status='running')

@router.get('/studies/{key}')
def state(key:str):
    with lock:return copy.deepcopy({k:v for k,v in get(key).items() if k!='cancel'})

@router.post('/studies/{key}/cancel')
def cancel(key:str):get(key)['cancel'].set();return {'status':'cancellation_requested'}

@router.delete('/studies/{key}')
def delete(key:str):
    with lock:
        if get(key)['status']=='running':raise HTTPException(409,'Cancel and wait before deleting')
        del jobs[key]
    return {'deleted':True}

class Assessment(StrictModel):
    candidate_id:int
    duration_s:float=Field(60,ge=10,le=300)
    control:ControlConfig|None=None
    scenario:Literal["hold","feed_composition","feed_flow"]="hold"

@router.post('/studies/{key}/assess')
def assess(key:str,a:Assessment):
    j=state(key);r=j.get('result')
    if not r:raise HTTPException(409,'Study has no finished results')
    selected=next((v for v in r['verified_candidates'] if v['id']==a.candidate_id),None)
    if selected is None:raise HTTPException(404,'Select a verified feasible candidate')
    from .steady import SolveRequest
    req=DynamicRequest(steady=SolveRequest.model_validate(selected['snapshot']['configuration']))
    req.integration.duration_s=a.duration_s
    if a.scenario!='hold':
        from .dynamic import Disturbance
        req.disturbances=[Disturbance(time_s=a.duration_s/3,variable='feed_benzene_fraction' if a.scenario=='feed_composition' else 'feed_flow_kmol_h',value=.4 if a.scenario=='feed_composition' else req.steady.feed.flow_kmol_h*1.1)]
    if not assessment_lock.acquire(blocking=False):raise HTTPException(409,"Another dynamic assessment is active")
    try:
        tr=Trajectory(req,steady=selected['snapshot'])
        if a.control:tr.controller=ControlRuntime(tr.model,a.control)
        frames=tr.run()
        report=dict(status='completed',scope='finite_horizon_'+a.scenario,duration_s=a.duration_s,
            mode=a.control.mode if a.control else 'manual',final=frames[-1],
            maximum_energy_residual=max(f['diagnostics']['energy_residual'] for f in frames),
            maximum_material_residual=max(f['diagnostics']['material_residual'] for f in frames),
            warning='Hold test does not establish disturbance robustness or global closed-loop stability.')
        with lock:get(key).setdefault('assessments',{})[str(a.candidate_id)]=report
        return report
    except (ValueError,RuntimeError) as e:raise HTTPException(422,str(e)) from e
    finally:assessment_lock.release()

@router.get('/studies/{key}/export/{format}')
def export(key:str,format:str):
    j=state(key)
    if format=='json':return Response(json.dumps(j,allow_nan=False),media_type='application/json')
    if format not in ('csv','xlsx'):raise HTTPException(422,'Use json, csv or xlsx')
    r=j.get('result')
    if not r:raise HTTPException(409,'Study unfinished')
    rows=[['candidate','R','D_kmol_h','verified','feasible','QR_kW','QC_kW','recovery','xD','xB']]
    for v in r['verified_candidates']:
        e=v['energy'];rows.append([v['id'],v['operating']['reflux_ratio'],v['operating']['distillate_kmol_h'],str(v['verified']),str(v['feasible']),e['reboiler_kW'],e['condenser_kW'],e['recovery'],e['distillate_benzene'],e['bottoms_benzene']])
    data,mime=export_table(rows,[['Configuration',json.dumps(r['configuration'])],['Limits','; '.join(r['limitations'])]],format)
    return Response(data,media_type=mime,headers={'Content-Disposition':f'attachment; filename="optimization.{format}"'})
