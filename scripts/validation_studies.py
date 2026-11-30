"""Reproduce Phase 07 numerical evidence; external datasets are never synthesized."""
import json
from pathlib import Path
from distilltwin.verification import *
from distilltwin.control_benchmark import benchmark,BenchmarkRequest
from distilltwin.control import ControlConfig
out=Path('reports/validation');out.mkdir(parents=True,exist_ok=True)
opt=SolveRequest();opt.operating.reflux_ratio=1.7059739641433656;opt.operating.distillate_kmol_h=49.99999470448815
r=run_validation(ValidationRequest(duration_s=30,include_controls=True,optimized=opt));(out/'suite.json').write_text(json.dumps(r,indent=2));print('suite',r['summary'],r['optimization']['savings_percent'],flush=True)
u=interval_study(IntervalStudy(lower=.48,upper=.52,points=3,assumption_source='Illustrative engineering sensitivity interval selected during development; not a measured uncertainty distribution'));(out/'interval.json').write_text(json.dumps(u,indent=2));print('interval',u['scenario_violation_fraction'],flush=True)
sampling=benchmark(BenchmarkRequest(duration_s=60,control=ControlConfig(sample_s=10)));(out/'controller-sampling-10s.json').write_text(json.dumps(sampling,indent=2));print('sampling',sampling['comparison_valid'],flush=True)
