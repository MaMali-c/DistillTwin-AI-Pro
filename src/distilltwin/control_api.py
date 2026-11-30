from threading import Lock
from fastapi import APIRouter,HTTPException
from pydantic import Field
from .steady import StrictModel
from .dynamic_api import session
from .control import ControlConfig,ControlRuntime,ControlError,MV
from .control_metrics import metrics
from .control_benchmark import BenchmarkRequest,benchmark
router=APIRouter(prefix='/api/control',tags=['process control'])
benchmark_lock=Lock()
class Mode(StrictModel):
    mode:str
class Values(StrictModel):
    values:list[float]=Field(min_length=4,max_length=4)

def runtime(s):
    if s.trajectory.controller is None:raise HTTPException(409,detail='Configure a controller first')
    return s.trajectory.controller

def checkpoint(s):
    if s.status not in ('idle','paused'):raise HTTPException(409,detail='Pause or initialize before changing control settings')

@router.post('/sessions/{sid}/configure')
def configure(sid:str,config:ControlConfig):
    s=session(sid)
    with s.lock:
        checkpoint(s)
        if any(e.variable in MV for e in s.trajectory.events):raise HTTPException(409,detail='Remove MV disturbances; controller owns D/B/L/QR')
        try:
            tr=s.trajectory;actual=[tr.latest['controls'][k] for k in MV]
            c=ControlRuntime(tr.model,config,tr.time,tr.state,actual)
            tr.controller=c;s.control_config=c.config.model_copy(deep=True)
            tr.latest['control_energy_kWh']=tr.energy_integrals.tolist();s.records[-1]['control_energy_kWh']=tr.energy_integrals.tolist()
            return c.response()
        except (ValueError,ControlError) as e:raise HTTPException(422,detail=str(e)) from e

@router.get('/sessions/{sid}')
def state(sid:str):
    s=session(sid)
    with s.lock:return runtime(s).response()

@router.post('/sessions/{sid}/mode')
def mode(sid:str,request:Mode):
    s=session(sid)
    with s.lock:
        checkpoint(s)
        try:runtime(s).switch(request.mode,s.trajectory.time);return runtime(s).response()
        except ControlError as e:raise HTTPException(422,detail=str(e)) from e

@router.post('/sessions/{sid}/setpoints')
def setpoints(sid:str,request:Values):
    s=session(sid)
    with s.lock:
        checkpoint(s);c=runtime(s)
        try:ControlConfig.model_validate(c.config.model_dump()|{'setpoints':request.values})
        except ValueError as e:raise HTTPException(422,detail=str(e)) from e
        import numpy as np
        c.sp=np.array(request.values);return c.response()

@router.post('/sessions/{sid}/manual')
def manual(sid:str,request:Values):
    import numpy as np
    s=session(sid)
    with s.lock:
        checkpoint(s);c=runtime(s)
        if c.mode!='manual':raise HTTPException(409,detail='Manual mode required')
        v=np.array(request.values)
        if not np.all(np.isfinite(v)) or np.any(v<c.config.lower) or np.any(v>c.config.upper):raise HTTPException(422,detail='Manual targets outside actuator limits')
        c.manual=v;return c.response()

@router.get('/sessions/{sid}/metrics')
def performance(sid:str):
    s=session(sid)
    with s.lock:
        c=runtime(s)
        return metrics(list(s.records),list(c.log),c.config)

@router.get('/sessions/{sid}/tuning')
def tuning(sid:str):
    s=session(sid)
    with s.lock:
        c=runtime(s);return dict(pid=[p.model_dump() for p in c.config.pid],method=c.tuning)

@router.post('/benchmark')
def compare(request:BenchmarkRequest):
    if not benchmark_lock.acquire(blocking=False):raise HTTPException(409,detail='A benchmark is already running')
    try:return benchmark(request)
    except ValueError as e:raise HTTPException(422,detail=str(e)) from e
    finally:benchmark_lock.release()

# Bounded in-memory asynchronous comparison jobs; no HTTP timeout-driven cancellation.
from uuid import uuid4
from threading import Thread
from time import monotonic
from fastapi import Response
from .exports import export_table
import json
jobs={};jobs_lock=Lock()
@router.post('/benchmarks')
def start_comparison(request:BenchmarkRequest):
    with jobs_lock:
        for key,v in list(jobs.items()):
            if v['status']!='running' and monotonic()-v['created']>1800:del jobs[key]
        if any(v['status']=='running' for v in jobs.values()):raise HTTPException(409,detail='A comparison is running')
        while len(jobs)>=2:del jobs[next(iter(jobs))]
        key=uuid4().hex;jobs[key]={'status':'running','created':monotonic(),'result':None,'error':None}
    def work():
        try:
            result=compare(request)
            with jobs_lock:jobs[key].update(status='completed',result=result)
        except Exception as exc:
            with jobs_lock:jobs[key].update(status='failed',error=str(exc))
    Thread(target=work,daemon=True,name='control-benchmark').start()
    return {'id':key,'status':'running'}
@router.get('/benchmarks/{key}')
def comparison_state(key:str):
    with jobs_lock:
        if key not in jobs:raise HTTPException(404,detail='Unknown or expired comparison')
        return {'id':key,**{k:v for k,v in jobs[key].items() if k!='created'}}
@router.get('/benchmarks/{key}/export/{format}')
def comparison_export(key:str,format:str):
    r=comparison_state(key)['result']
    if r is None:raise HTTPException(409,detail='Comparison not completed')
    if format=='json':return Response(json.dumps(r,allow_nan=False),media_type='application/json')
    if format not in ('csv','xlsx'):raise HTTPException(422,detail='Use csv/xlsx/json')
    rows=[['mode','time_s']+['actual_'+c for c in ['drum_kmol','kettle_kmol','xD','xB_toluene']]+['sp_drum_kmol','sp_kettle_kmol','sp_xD','sp_xB_toluene']+['D_kmol_h','B_kmol_h','L_kmol_h','QR_kW','status']]
    for run in r['runs']:
        rows.extend([[run['mode'],p['time_s']]+p['actual']+p['setpoints']+p['actuators']+[p['status']] for p in run['control_history']])
    metadata=[['configuration',json.dumps(r['request'])],['comparison_valid',str(r['comparison_valid'])]]+[[run['mode'],json.dumps(run['metrics'])] for run in r['runs']]
    body,mime=export_table(rows,metadata,format)
    return Response(body,media_type=mime,headers={'Content-Disposition':f'attachment; filename="control-comparison.{format}"'})
