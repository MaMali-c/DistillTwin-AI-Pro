"""Strict CSV/XLSX exchange format. Uploaded provenance is a user declaration."""
import base64,csv,io,json,zipfile
import xml.etree.ElementTree as ET
from typing import Literal
import numpy as np
from pydantic import Field,model_validator
from .steady import StrictModel,SolveRequest,solve
from .verification import environment

class Source(StrictModel):
    case_id:str=Field(min_length=1,max_length=120)
    simulator:str=Field(min_length=1,max_length=120)
    version:str=Field(min_length=1,max_length=120)
    provenance:str=Field(min_length=10,max_length=3000)
    kind:Literal['simulator','experimental']='simulator'
    components:tuple[Literal['benzene'],Literal['toluene']]=('benzene','toluene')
    stage_convention:Literal['1-top-20-bottom']='1-top-20-bottom'
    condenser:Literal['total-saturated']='total-saturated'
    reboiler:Literal['equilibrium-kettle']='equilibrium-kettle'
    property_method:str
    caloric_model:str|None=None
    enthalpy_reference:str|None=None
    converged:bool
    measurement_method:str|None=None
    uncertainty_description:str|None=None
    calibration_notes:str|None=None
    @model_validator(mode='after')
    def experimental(self):
        if self.kind=='experimental' and (not self.measurement_method or not self.uncertainty_description):raise ValueError('Experimental data require measurement method and uncertainty description (including unknown, if unknown)')
        return self

class ReferenceStage(StrictModel):
    stage:int=Field(ge=1,le=20)
    temperature_K:float=Field(gt=0)
    pressure_kPa:float=Field(gt=0)
    x_benzene:float=Field(ge=0,le=1)
    y_benzene:float=Field(ge=0,le=1)
    liquid_flow_kmol_h:float=Field(gt=0)
    vapor_flow_kmol_h:float=Field(gt=0)

class ReferenceResult(StrictModel):
    distillate_benzene:float=Field(ge=0,le=1)
    bottoms_benzene:float=Field(ge=0,le=1)
    distillate_kmol_h:float=Field(gt=0)
    bottoms_kmol_h:float=Field(gt=0)
    reboiler_kW:float=Field(gt=0)
    condenser_kW:float=Field(lt=0)

class Benchmark(StrictModel):
    source:Source
    configuration:SolveRequest
    stages:list[ReferenceStage]=Field(min_length=20,max_length=20)
    results:ReferenceResult
    @model_validator(mode='after')
    def stages_unique(self):
        if sorted(s.stage for s in self.stages)!=list(range(1,21)):raise ValueError('Exactly one row for each tray 1–20 required')
        self.stages.sort(key=lambda s:s.stage)
        return self

HEADERS=['source_json','configuration_json','results_json','units_json','stage','temperature','pressure','x_benzene','y_benzene','liquid_flow','vapor_flow']
UNITS={'temperature':'K','pressure':'kPa','flow':'kmol/h','duty':'kW'}

def convert(v,unit,kind):
    scales={'temperature':{'K':(1,0),'C':(1,273.15)},'pressure':{'kPa':(1,0),'bar':(100,0),'Pa':(.001,0)},'flow':{'kmol/h':(1,0),'mol/s':(3.6,0)},'duty':{'kW':(1,0),'MW':(1000,0),'W':(.001,0)}}
    if unit not in scales[kind]:raise ValueError('Unsupported '+kind+' unit '+str(unit))
    a,b=scales[kind][unit];r=float(v)*a+b
    if not np.isfinite(r):raise ValueError('Nonfinite reference value')
    return r

def xlsx_rows(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if len(z.infolist())>100 or sum(i.file_size for i in z.infolist())>10_000_000:raise ValueError('Workbook expansion limit exceeded')
        def xml(name):
            raw=z.read(name)
            if b'<!DOCTYPE' in raw.upper() or b'<!ENTITY' in raw.upper():raise ValueError('XML declarations forbidden')
            return ET.fromstring(raw)
        ns={'m':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
        shared=[]
        if 'xl/sharedStrings.xml' in z.namelist():
            shared=[''.join(n.itertext()) for n in xml('xl/sharedStrings.xml').findall('m:si',ns)]
        out=[]
        for row in xml('xl/worksheets/sheet1.xml').findall('.//m:row',ns):
            if len(out)>21:raise ValueError('Only 20 stage rows supported')
            vals=['']*len(HEADERS)
            for cell in row.findall('m:c',ns):
                if cell.find('m:f',ns) is not None:raise ValueError('Formula cells are not accepted')
                address=cell.attrib.get('r','');letters=''.join(c for c in address if c.isalpha());idx=0
                for c in letters:idx=idx*26+ord(c.upper())-64
                if not 1<=idx<=len(HEADERS):raise ValueError('Unexpected workbook column')
                v=cell.find('m:v',ns);t=cell.attrib.get('t')
                text=''.join(cell.find('m:is',ns).itertext()) if t=='inlineStr' else (v.text if v is not None else '')
                if t=='s':text=shared[int(text)]
                vals[idx-1]=text
            out.append(vals)
        return out

def parse_file(data,format):
    if len(data)>2_000_000:raise ValueError('Maximum file size 2 MB')
    if format=='csv':rows=list(csv.reader(io.StringIO(data.decode('utf-8-sig'))))
    elif format=='xlsx':rows=xlsx_rows(data)
    else:raise ValueError('Only csv and xlsx are accepted')
    if not rows or rows[0]!=HEADERS or len(rows)!=21:raise ValueError('Use the provided 20-stage exchange template and exact headers')
    if any(len(r)!=len(HEADERS) for r in rows):raise ValueError('Invalid row width')
    first=rows[1];src=json.loads(first[0]);cfg=json.loads(first[1]);result=json.loads(first[2]);units=json.loads(first[3]);stages=[]
    if set(units)!=set(UNITS):raise ValueError('Explicit temperature, pressure, flow and duty units required')
    for row in rows[1:]:
        for i in range(4):
            if row[i] and json.loads(row[i])!=json.loads(first[i]):raise ValueError('Mixed cases or metadata in one file')
        stages.append(dict(stage=int(row[4]),temperature_K=convert(row[5],units['temperature'],'temperature'),pressure_kPa=convert(row[6],units['pressure'],'pressure'),x_benzene=float(row[7]),y_benzene=float(row[8]),liquid_flow_kmol_h=convert(row[9],units['flow'],'flow'),vapor_flow_kmol_h=convert(row[10],units['flow'],'flow')))
    for k in ['distillate_kmol_h','bottoms_kmol_h']:result[k]=convert(result[k],units['flow'],'flow')
    for k in ['reboiler_kW','condenser_kW']:result[k]=convert(result[k],units['duty'],'duty')
    return Benchmark(source=src,configuration=cfg,stages=stages,results=result)

def metrics(pred,ref,zero=1e-8):
    a=np.array(pred,dtype=float);b=np.array(ref,dtype=float)
    if a.shape!=b.shape or not a.size or not np.all(np.isfinite(a)) or not np.all(np.isfinite(b)):raise ValueError('Finite arrays of equal nonzero length required')
    err=a-b;mask=abs(b)>zero
    return dict(mae=float(np.mean(abs(err))),rmse=float(np.sqrt(np.mean(err**2))),max_absolute=float(max(abs(err))),
        mean_absolute_relative=float(np.mean(abs(err[mask]/b[mask]))) if np.any(mask) else None,relative_excluded=int(np.sum(~mask)),near_zero_threshold=zero)

def compare(data,request):
    reference=data.configuration.model_dump();candidate=request.model_dump();differences=[]
    def walk(a,b,path=''):
        for key in a:
            p=path+'.'+key
            if isinstance(a[key],dict):walk(a[key],b[key],p)
            elif a[key]!=b[key]:differences.append(p)
    walk(reference,candidate)
    if data.source.kind=='simulator' and data.source.caloric_model!='pressure-independent-cp-latent-v1':differences.append('Caloric model equivalence not established')
    if data.source.kind=='simulator' and data.source.enthalpy_reference!='hL_i(298.15 K)=0 kJ/kmol':differences.append('Enthalpy reference equivalence not established')
    if data.source.kind=='simulator' and data.source.property_method!=request.thermodynamic_model:differences.append('property_method/correlation equivalence not established')
    if not data.source.converged:differences.append('Reference did not converge')
    for stage in data.stages:
        expected=request.pressure.top_kPa+(stage.stage-1)*request.pressure.drop_per_stage_kPa
        if abs(expected-stage.pressure_kPa)>1e-6:differences.append('stage pressure '+str(stage.stage))
    if differences:return dict(status='INCONCLUSIVE',differences=differences,comparison_performed=False,source=data.source.model_dump())
    s=solve(request);series={}
    for k in ['temperature_K','x_benzene','y_benzene','liquid_flow_kmol_h','vapor_flow_kmol_h']:
        pred=[v[k] for v in s['stages']];ref=[getattr(v,k) for v in data.stages];series[k]=dict(predicted=pred,reference=ref,statistics=metrics(pred,ref))
    actual={**s['products'],**s['duties'],'bottoms_benzene':1-s['products']['bottoms_toluene']}
    products={k:dict(predicted=actual[k],reference=v,statistics=metrics([actual[k]],[v])) for k,v in data.results.model_dump().items()}
    independent=data.source.kind=='simulator' and 'distilltwin' not in data.source.simulator.lower() and 'synthetic' not in data.source.provenance.lower()
    return dict(status='BENCHMARKED' if independent else 'INCONCLUSIVE',comparison_performed=True,differences=[],series=series,products=products,
        source=data.source.model_dump(),environment=environment(),configuration=request.model_dump(),
        interpretation='User-supplied provenance; authenticity not independently authenticated. BENCHMARKED means compared, not agreement or experimental validation. Experimental uncertainty intervals require a justified uncertainty model; no VALIDATED label is automatically assigned.')

def template():
    stream=io.StringIO();w=csv.writer(stream);w.writerow(HEADERS)
    source=dict(case_id='REPLACE',simulator='REPLACE',version='REPLACE',provenance='REPLACE with traceable source',property_method='REPLACE',caloric_model='REPLACE',enthalpy_reference='REPLACE',converged=False)
    for i in range(1,21):w.writerow([json.dumps(source) if i==1 else '',SolveRequest().model_dump_json() if i==1 else '',json.dumps({k:'' for k in ReferenceResult.model_fields}) if i==1 else '',json.dumps(UNITS) if i==1 else '',i,*(['']*6)])
    return stream.getvalue()
