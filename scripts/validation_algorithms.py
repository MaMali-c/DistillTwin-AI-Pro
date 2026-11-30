import json
from pathlib import Path
from distilltwin.verification import AlgorithmStudy,algorithm_study
r=algorithm_study(AlgorithmStudy(budget=8,seeds=[42,43]))
Path('reports/validation/algorithms.json').write_text(json.dumps(r,indent=2))
print(r['distributions'])
