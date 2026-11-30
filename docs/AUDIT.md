# Phase 1 inspection and architecture audit

The working directory contained no visible project source files at first inspection.
The known distilltwin-ai-starter.zip reference was resolved, but its byte download
failed. Consequently its files, dependencies, tests and thermodynamic formulas
were NOT inspected. No claims about its correctness or functionality are made.
No existing source was overwritten. This separate directory is a clean foundation;
the original archive remains unchanged. Reconcile the starter when accessible.

Architecture:
- src/distilltwin/data.py: immutable sourced component parameters.
- src/distilltwin/thermo.py: pure thermodynamics, scalar solver, domain errors,
  and extension protocol; no web or presentation dependencies.
- src/distilltwin/api.py: optional thin FastAPI adapter, not executed here.
- src/distilltwin/__main__.py: actual property demonstration.
- config/reference_case.json: editable assumptions and future sensitivity cases.
- tests/test_thermo.py: unittest tests also discoverable by pytest.
- scripts/validate.py: runs tests, writes machine-readable results and gate status.
- docs/: governing equations, references, MESH specification and limitations.
- reports/validation.json and reports-test-output.txt: actual local run evidence.

No frontend dependencies are introduced in Phase 1.
NumPy/SciPy are reserved as optional solver dependencies; FastAPI/Uvicorn are
optional API dependencies. No machine learning, CFD, PID/MPC, optimization,
steady-state column, dynamics or deployment is represented as implemented.

The shell Python was 3.14.10. Creating a venv succeeded; installation from
PyPI failed because DNS lookup was unavailable. The bundled runtime lookup
also failed. Tests therefore ran with Python's standard unittest, not pytest.
FastAPI could not be imported or integration-tested. Its adapter is provisional.
No dependency lockfile is claimed: ranges in pyproject.toml need resolution
and locking in an environment with network access before a release.


Git initialization was also blocked: macOS Command Line Tools are absent. Source files exist, but no initialized Git repository or commit is claimed.
