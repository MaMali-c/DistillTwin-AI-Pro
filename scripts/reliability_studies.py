"""Reproduce explicitly illustrative studies; no external data required."""
import json,time
from pathlib import Path
from uuid import uuid4
from distilltwin.reliability import UncertaintyStudy,RobustnessStudy,uncertainty_study,robustness_study
from distilltwin.scientific_report import pdf_report
from distilltwin import study_archive

out=Path('reports/reliability');out.mkdir(parents=True,exist_ok=True)
assumption='Illustrative engineering sensitivity selected during development; no measured uncertainty distribution or plant calibration.'
u=UncertaintyStudy(parameters=[dict(name='feed_benzene_fraction',distribution='uniform',lower=.49,upper=.51,source=assumption,basis='engineering_assumption'),dict(name='feed_flow_kmol_h',distribution='uniform',lower=99,upper=101,source=assumption,basis='engineering_assumption')],samples=16,seed=42,independence_justification='Independent input perturbations assumed for a software demonstration; correlation has not been measured.')
r=RobustnessStudy(duration_s=120,assumption_source=assumption)
for kind,c,fn in [('monte_carlo',u,uncertainty_study),('robustness',r,robustness_study)]:
    study=dict(id=str(uuid4()),kind=kind,status='completed',created=time.time(),configuration=c.model_dump(),result=fn(c))
    (out/(kind+'.json')).write_text(json.dumps(study,indent=2,allow_nan=False))
    (out/(kind+'.pdf')).write_bytes(pdf_report(study))
    study_archive.save(study)
    print(kind,study['id'],study['result'].get('status'),flush=True)
