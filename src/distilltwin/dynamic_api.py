from fastapi import APIRouter, HTTPException, Response
from pydantic import Field
from .steady import StrictModel,ConvergenceError
from .thermo import DomainError
from .dynamic import DynamicRequest,Disturbance,DynamicsError
from .sessions import SessionManager,SessionError
from .exports import export_history
router=APIRouter(prefix='/api/dynamic',tags=['dynamic'])
manager=SessionManager()
class Speed(StrictModel):value:float=Field(ge=.25,le=100)

def session(sid):
    try:return manager.get(sid)
    except KeyError as e:raise HTTPException(404,detail=str(e)) from e

@router.post('/initialize')
@router.post('/sessions')
def create(request:DynamicRequest):
    try:return manager.create(request).response()
    except SessionError as e:raise HTTPException(409,detail=str(e)) from e
    except (DynamicsError,DomainError,ConvergenceError) as e:raise HTTPException(422,detail=str(e)) from e

@router.get('/sessions/{sid}/state')
def state(sid:str):return session(sid).response()

@router.get('/sessions/{sid}/history')
def history(sid:str):
    r=session(sid).response()
    return dict(session_id=sid,points=r['history'],dropped=r['history_dropped'])

@router.get('/sessions/{sid}/frames/{time_s}')
def frame(sid:str,time_s:float):
    s=session(sid)
    with s.lock:
        found=next((r for r in s.records if abs(r['time_s']-time_s)<1e-8),None)
        if found is None:raise HTTPException(404,detail='Frame not recorded or outside retained history window')
        return s.response(found)

@router.get('/sessions/{sid}/diagnostics')
def diagnostics(sid:str):return session(sid).response()['diagnostics']

@router.post('/sessions/{sid}/disturbances')
def disturbance(sid:str,event:Disturbance):
    try:return session(sid).add(event)
    except SessionError as e:raise HTTPException(409,detail=str(e)) from e
    except (DynamicsError,DomainError) as e:raise HTTPException(422,detail=str(e)) from e

@router.post('/sessions/{sid}/speed')
def speed(sid:str,request:Speed):
    s=session(sid)
    with s.lock:
        s.request.integration.speed=request.value;s.wake.set();return s.response()

@router.delete('/sessions/{sid}')
def delete(sid:str):
    session(sid);manager.delete(sid);return {'deleted':True}

@router.get('/sessions/{sid}/export/{format}')
def export(sid:str,format:str):
    if format not in ('csv','xlsx','json'):raise HTTPException(422,detail='Format must be csv, xlsx or json')
    body,mime=export_history(session(sid).response(),format)
    return Response(body,media_type=mime,headers={'Content-Disposition':f'attachment; filename="distilltwin-{sid}.{format}"'})

@router.post('/sessions/{sid}/{action}')
def command(sid:str,action:str):
    if action not in ('start','pause','resume','stop','reset'):raise HTTPException(404,detail='Unknown command')
    try:return session(sid).command(action)
    except SessionError as e:raise HTTPException(409,detail=str(e)) from e
