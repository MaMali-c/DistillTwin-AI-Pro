"""Physical disturbance assessment at the selected deterministic candidate."""
import json
from pathlib import Path
from threading import Event
from distilltwin.optimization_api import jobs,assess,Assessment
from distilltwin.control import ControlConfig
out=Path('reports/optimization')
r=json.loads((out/'slsqp.json').read_text())
jobs['assessment']=dict(result=r,status='completed',cancel=Event())
for mode in ['manual','pid','mpc']:
    try:
        a=assess('assessment',Assessment(candidate_id=r['best']['id'],duration_s=60,scenario='feed_composition',control=ControlConfig(mode=mode)))
    except Exception as e:a={'status':'failed','error':str(e)}
    (out/f'feed-composition-{mode}.json').write_text(json.dumps(a,indent=2))
    print(mode,a['status'],a.get('maximum_energy_residual'),a.get('error'),flush=True)
