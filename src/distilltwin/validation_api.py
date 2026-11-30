"""Bounded scientific evidence jobs, strict benchmark uploads and exports."""
import base64,copy,json,time,zipfile,sqlite3
import xml.etree.ElementTree as ET
from threading import RLock,Thread
from uuid import uuid4
from typing import Literal
from fastapi import APIRouter,HTTPException,Response
from pydantic import Field
from .steady import StrictModel,SolveRequest
from .verification import ValidationRequest,IntervalStudy,run_validation,interval_study,thermo_checks,AlgorithmStudy,algorithm_study
from .benchmark_import import Benchmark,parse_file,compare,template
from .exports import export_table
from .reliability import UncertaintyStudy, uncertainty_study, RobustnessStudy, robustness_study
from . import study_archive
router=APIRouter(prefix='/api/validation');jobs={};lock=RLock()

def job(fn,config,kind='verification'):
    with lock:
        for k in list(jobs):
            if jobs[k]['status']!='running' and time.time()-jobs[k]['created']>3600:del jobs[k]
        if any(v['status']=='running' for v in jobs.values()):raise HTTPException(409,'A validation job is already running')
        if len(jobs)>=4:
            oldest=min(jobs,key=lambda k:jobs[k]['created']);del jobs[oldest]
        key=str(uuid4());jobs[key]=dict(id=key,kind=kind,status='running',created=time.time(),configuration=config,result=None)
    def work():
        try:r=fn()
        except Exception as e:
            with lock:jobs[key].update(status='failed',error=str(e))
        else:
            with lock:jobs[key].update(status='completed',result=r)
        with lock:
            try:study_archive.save(jobs[key])
            except (OSError,ValueError,sqlite3.Error) as e:jobs[key]['archive_warning']=str(e)
    Thread(target=work,daemon=True).start();return dict(id=key,status='running')

@router.post('/studies')
def create(c:ValidationRequest):return job(lambda:run_validation(c),c.model_dump())
@router.post('/uncertainty')
def uncertainty(c:IntervalStudy):return job(lambda:interval_study(c),c.model_dump(),'interval')
@router.post('/algorithms')
def algorithms(c:AlgorithmStudy):return job(lambda:algorithm_study(c),c.model_dump(),'algorithms')
@router.post('/uncertainty/monte-carlo')
def monte_carlo(c:UncertaintyStudy):return job(lambda:uncertainty_study(c),c.model_dump(),'monte_carlo')
@router.post('/controllers/robustness')
def robustness(c:RobustnessStudy):return job(lambda:robustness_study(c),c.model_dump(),'robustness')
@router.get('/saved')
def saved():return study_archive.listing()
@router.get('/thermodynamics')
def thermo():return thermo_checks()
@router.get('/status')
def status():return dict(hysys='NOT PERFORMED — REFERENCE DATA UNAVAILABLE',experimental='NOT PERFORMED — REFERENCE DATA UNAVAILABLE',operational_qualification='NOT TESTED',scope='Per-study evidence only; no global accuracy percentage')
@router.get('/studies/{key}')
def state(key:str):
    with lock:
        if key not in jobs:
            try:return study_archive.get(key)
            except KeyError:raise HTTPException(404,'Unknown evidence study')
        return copy.deepcopy(jobs[key])
@router.delete('/studies/{key}')
def delete(key:str):
    with lock:
        if state(key)['status']=='running':raise HTTPException(409,'Study is still running')
        jobs.pop(key,None);study_archive.delete(key)
    return {'deleted':True}
class Upload(StrictModel):
    format:Literal['csv','xlsx']
    content_base64:str=Field(max_length=2_700_000)
@router.post('/benchmarks/import')
def import_data(c:Upload):
    try:return parse_file(base64.b64decode(c.content_base64,validate=True),c.format).model_dump()
    except (ValueError,KeyError,TypeError,IndexError,zipfile.BadZipFile,UnicodeError,ET.ParseError) as e:raise HTTPException(422,str(e)) from e
@router.get('/benchmarks/template.csv')
def benchmark_template():return Response(template(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="benchmark-template.csv"'})
class Comparison(StrictModel):
    benchmark:Benchmark
    configuration:SolveRequest=Field(default_factory=SolveRequest)
@router.post('/benchmarks/compare')
def comparison(c:Comparison):return job(lambda:compare(c.benchmark,c.configuration),c.model_dump(),'comparison')
@router.post('/studies/{key}/rerun')
def rerun(key:str):
    old=state(key)
    choices={'verification':(ValidationRequest,run_validation),'interval':(IntervalStudy,interval_study),'algorithms':(AlgorithmStudy,algorithm_study),'monte_carlo':(UncertaintyStudy,uncertainty_study),'robustness':(RobustnessStudy,robustness_study),'comparison':(Comparison,lambda c:compare(c.benchmark,c.configuration))}
    kind=old.get('kind','verification');schema,fn=choices[kind];c=schema.model_validate(old['configuration'])
    return job(lambda:fn(c),c.model_dump(),kind)
@router.get('/studies/{key}/export/{format}')
def export(key:str,format:str):
    j=state(key)
    if format=='json':return Response(json.dumps(j,allow_nan=False),media_type='application/json',headers={'Content-Disposition':'attachment; filename="validation.json"'})
    if j['status']!='completed':raise HTTPException(409,'Report not complete')
    r=j['result'];items=r.get('evidence',[])
    if format=='pdf':
        from .scientific_report import pdf_report
        try:data=pdf_report(j)
        except ImportError:raise HTTPException(503,'Install the reports extra: pip install -e .[reports]')
        return Response(data,media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="validation.pdf"'})
    if format=='md':
        body='# DistillTwin scientific evidence report\n\n'+ '\n\n'.join('## '+k+'\n\n```json\n'+json.dumps(v,indent=2,ensure_ascii=False)+'\n```' for k,v in r.items())
        return Response(body,media_type='text/markdown',headers={'Content-Disposition':'attachment; filename="validation.md"'})
    if format not in ('csv','xlsx'):raise HTTPException(422,'Use json, md, csv, xlsx or pdf')
    cols=['test_id','category','status','units','tolerance','observed_error','reference_source','timestamp']
    rows=[cols]+[[e.get(k) if e.get(k) is not None else '' for k in cols] for e in items]
    if not items:
        rows=[['result_path','value']]
        def flatten(value,path='result'):
            if isinstance(value,dict):
                for k,v in value.items():flatten(v,path+'.'+str(k))
            elif isinstance(value,list):
                for i,v in enumerate(value):flatten(v,path+f'[{i}]')
            else:
                text='' if value is None else value
                if isinstance(text,str) and len(text)>30000:
                    for i in range(0,len(text),30000):rows.append([path+f'.part{i//30000}',text[i:i+30000]])
                else:rows.append([path,text])
        flatten(r)
    data,mime=export_table(rows,[['Configuration',json.dumps(j['configuration'])],['Environment',json.dumps(r.get('environment',{}))]],format)
    return Response(data,media_type=mime,headers={'Content-Disposition':f'attachment; filename="validation.{format}"'})
