import json
from pathlib import Path
from distilltwin.steady import SolveRequest,solve,ConvergenceError
from distilltwin.thermo import DomainError
cases={'reference':{},'feed_8':{'column':{'feed_stage':8}},'reflux_3':{'operating':{'reflux_ratio':3}},
       'distillate_55':{'operating':{'distillate_kmol_h':55}},
       'drop_0.2':{'pressure':{'drop_per_stage_kPa':.2}},'drop_0.5':{'pressure':{'drop_per_stage_kPa':.5}}}
rows=[]
for name,config in cases.items():
    try:
        r=solve(SolveRequest.model_validate(config))
        row={'case':name,'status':'accepted','input':config,'products':r['products'],'duties':r['duties'],'diagnostics':r['diagnostics']}
    except (DomainError,ConvergenceError) as e:
        row={'case':name,'status':'rejected','input':config,'reason':str(e)}
    rows.append(row); print(name,row['status'],flush=True)
(Path(__file__).resolve().parents[1]/'reports/steady-sensitivity.json').write_text(json.dumps(rows,indent=2))
