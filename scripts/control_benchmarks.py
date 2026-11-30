from pathlib import Path
import json
from distilltwin.control_benchmark import BenchmarkRequest,benchmark
root=Path(__file__).resolve().parents[1];out=root/'reports/control';out.mkdir(exist_ok=True)
summary=[]
for scenario in ['feed_composition','feed_flow','setpoint','duty_limit']:
 r=benchmark(BenchmarkRequest(scenario=scenario))
 (out/(scenario+'.json')).write_text(json.dumps(r,indent=2,allow_nan=False))
 rows=[{k:v for k,v in run.items() if k not in ('frames','control_history')} for run in r['runs']]
 summary.append(dict(scenario=scenario,valid=r['comparison_valid'],runs=rows,elapsed_wall_s=r['elapsed_wall_s']))
 print(scenario,[(x['mode'],x['completed'],x['failure'],x['metrics'].get('fallback_samples')) for x in rows],flush=True)
(out/'summary.json').write_text(json.dumps(summary,indent=2,allow_nan=False))
