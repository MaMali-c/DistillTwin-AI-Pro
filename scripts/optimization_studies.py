"""Equal search budgets, seed and fixed physical assumptions; verification separately counted."""
import json
from pathlib import Path
from distilltwin.optimization import Study,run_study
from distilltwin.optimization_api import jobs,assess,Assessment
from threading import Event
out=Path('reports/optimization');out.mkdir(parents=True,exist_ok=True)
summary=[]
for algorithm in ['slsqp','pareto','bayesian']:
    r=run_study(Study(algorithm=algorithm,budget=48))
    (out/f'{algorithm}.json').write_text(json.dumps(r,indent=2))
    if r['best']:
        jobs['benchmark']=dict(result=r,status='completed',cancel=Event())
        a=assess('benchmark',Assessment(candidate_id=r['best']['id'],duration_s=60))
        (out/f'{algorithm}-hold.json').write_text(json.dumps(a,indent=2))
        del jobs['benchmark']
    summary.append(dict(algorithm=algorithm,status=r['status'],savings_percent=r['savings_percent'],best=r['best']['energy'] if r['best'] else None,search_evaluations=r['search_evaluations'],verification_evaluations=r['verification_evaluations'],wall_seconds=r['wall_seconds'],pareto_count=len(r['verified_candidates'])))
    print(summary[-1],flush=True)
(out/'summary.json').write_text(json.dumps(summary,indent=2))
