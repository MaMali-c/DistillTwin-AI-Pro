"""Reproduce solver output and sensitivity runs. Run from repository root."""
import json
from pathlib import Path
from distilltwin.steady import SolveRequest, solve
root=Path(__file__).resolve().parents[1]
request=SolveRequest.model_validate_json((root/'config/steady_reference.json').read_text())
r=solve(request)
(root/'reports/steady-reference.json').write_text(json.dumps(r,indent=2))
print(json.dumps({'products':r['products'],'duties':r['duties'],'diagnostics':r['diagnostics']},indent=2))
