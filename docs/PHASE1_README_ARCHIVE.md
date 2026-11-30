# Frontend workspace added

The integrated dashboard is in [frontend](frontend/README.md).
A ready-built browser preview is in frontend/dist. Start it from this directory:

```bash
python3 -m http.server 5186 --bind 127.0.0.1 --directory frontend/dist
```

Open http://127.0.0.1:5186. This is a frontend foundation; simulation actions
remain disabled without a validated computational service.
See [گزارش فارسی](docs/FRONTEND_REPORT_FA.md).

---

# DistillTwin AI Pro — Phase 1

Executable benzene–toluene property foundation. **Phase 2 gate: HOLD.**
This is not yet a column simulator or deployed browser application.

Python >=3.11 required. Tested here with Python 3.14.10.

## macOS: execute the tested core without installing packages
Open Terminal in this project directory, then:
```bash
PYTHONPATH=src python3 scripts/validate.py
PYTHONPATH=src python3 -m distilltwin
```
The first command runs 30 automated tests and rewrites reports/validation.json.
The second prints calculated bubble/dew points and example enthalpies.
A nonzero validation exit code indicates a failed test/reference check.
Numerical tests passing does not open the scientific Phase 2 gate.

## Optional install, pytest and property API (requires internet)
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev,api]"
python -m pytest -q
python -m uvicorn distilltwin.api:app --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000/docs while the server remains running.
This is local API documentation, not the planned dashboard or a public URL.
The API was not executed in the authoring environment because dependencies
could not be downloaded. Use POST /api/properties/equilibrium with:
```json
{"pressure_kPa":101.325,"composition":[0.5,0.5],"calculation":"bubble"}
```

## Implemented
- Domain-checked Antoine vapor pressures and ideal Raoult bubble/dew solver.
- Sourced latent-heat models, interpolated vapor Cp, reference-consistent
  liquid/vapor enthalpy and derivative-consistent liquid Cp approximation.
- Verification, limited reference comparisons and machine-readable diagnostics.
- Editable engineering assumptions and a detailed stagewise MESH specification.

Read docs/PHASE1_REPORT.md, docs/THERMODYNAMICS.md and docs/MESH_SPECIFICATION.md.
Source data and provenance: docs/SOURCES.md.
No silent extrapolation; toluene-rich binary atmospheric bottoms are unsupported.
No experimental binary VLE, complete-column, dynamics or HYSYS validation claim.

