"""Run actual tests and emit reproducible diagnostics; no column validation claim."""
import json
import platform
from pathlib import Path
import unittest
from dataclasses import asdict
from distilltwin import IdealRaoult
from distilltwin.data import BENZENE, TOLUENE
from distilltwin.thermo import psat, pure_cp, cp_vapor, latent_heat

ROOT = Path(__file__).resolve().parents[1]
suite=unittest.defaultTestLoader.discover(str(ROOT/"tests"))
result=unittest.TextTestRunner(verbosity=2).run(suite)
p=IdealRaoult()
checks=[]
for name, calculated, reference, tolerance, provenance in [
    ("benzene_psat_at_normal_boiling_kPa", psat(BENZENE,353.3),101.325,.002,"NIST normal boiling temperature"),
    ("toluene_psat_at_normal_boiling_kPa", psat(TOLUENE,383.8),101.325,.002,"NIST normal boiling temperature"),
    ("benzene_liquid_cp_298K",pure_cp(BENZENE,298.15,"liquid"),135.69,.02,"Grolier et al. 1993"),
    ("toluene_liquid_cp_298K",pure_cp(TOLUENE,298.15,"liquid"),157.026,.02,"Fortier and Benson 1976"),
    ("benzene_vapor_cp_333K",cp_vapor(BENZENE,333.15),93.32,.02,"Todd 1978"),
    ("toluene_vapor_cp_371K",cp_vapor(TOLUENE,371.2),130.08,.02,"Scott 1962"),
    ("benzene_latent_353K_kJ_kmol",latent_heat(BENZENE,353),30900,.02,"Svoboda et al. 1973"),
    ("toluene_latent_380K_kJ_kmol",latent_heat(TOLUENE,380),33500,.02,"Natarajan and Viswanath 1985"),
]:
    error=abs(calculated/reference-1)
    checks.append(dict(name=name,calculated=calculated,reference=reference,
        relative_error=error,acceptance_relative=tolerance,passed=error<tolerance,
        source=provenance))
report=dict(python=platform.python_version(),test_runner="unittest (pytest unavailable)",
    tests_run=result.testsRun,failures=len(result.failures),errors=len(result.errors),
    skipped=len(result.skipped),reference_checks=checks,
    example_bubble=asdict(p.bubble_point(101.325,(.5,.5))),
    example_dew=asdict(p.dew_point(101.325,(.5,.5))),
    phase2_gate="HOLD",
    blockers=["Benzene Antoine range ends at 373.5 K; toluene-rich atmospheric bottoms unsupported",
        "Binary experimental VLE validation absent",
        "Caloric model uses ideal-gas/saturation approximation; broad-range liquid Cp validation pending",
        "Starter download failed; source audit unavailable",
        "Git initialization blocked: macOS Command Line Tools absent",
        "SciPy/pytest/FastAPI installation blocked by network DNS; API unexecuted"],
    column_validation="NOT IMPLEMENTED",dynamic_validation="NOT IMPLEMENTED")
out=ROOT/"reports"/"validation.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(report,indent=2)+"\n")
raise SystemExit(0 if result.wasSuccessful() and all(c["passed"] for c in checks) else 1)

