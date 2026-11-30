# Reliability extension — reproducible numerical studies

See [completion report (فارسی)](docs/READINESS_REPORT_FA.md) and [macOS execution](docs/VALIDATION_MACOS.md).
Added physical Monte Carlo propagation, fixed-predictor PID/MPC hydraulic mismatch, persistent evidence archive and PDF reports. Actual studies are in `reports/reliability/`. These are numerical verification and explicitly assumed scenarios, not experimental validation. HYSYS comparison awaits genuine data; WebGL visual acceptance remains blocked in the test environment.

# DistillTwin AI Pro — Phase 07 scientific evidence

See [Validation report](docs/VALIDATION_REPORT_FA.md), [methodology](docs/VALIDATION_ENGINEERING.md), [benchmark format](docs/BENCHMARK_EXCHANGE.md) and [macOS instructions](docs/VALIDATION_MACOS.md). HYSYS and experimental column validation are not performed without genuine reference data.

# Phase 06 — physics-verified optimization

Energy Optimization now runs physical MESH studies: SLSQP, energy/recovery Pareto and Bayesian acquisition. Final candidates are independently re-solved. See [model and limitations](docs/OPTIMIZATION_MODEL.md), [macOS instructions](docs/OPTIMIZATION_MACOS.md), and `reports/optimization/`. Optional standalone ML, robust optimization and equipment hydraulic validation remain unavailable.

# Process control extension (v0.5)

PID and constrained local linear MPC now control the real nonlinear dynamic MESH
plant. Start the same server on port8002, initialize **Dynamic Simulation**, open
**Process Control**, choose PID/MPC and **Activate controller**, then **Start**.
Pause before changing mode, targets or tuning. Controller Comparison Studio runs
separate reproducible manual/PID/MPC scenarios. No AI energy optimization.

Read [control model and tuning](docs/CONTROL_MODEL.md),
[audit](docs/CONTROL_AUDIT.md) and [گزارش کنترل](docs/CONTROL_REPORT_FA.md).
Run `python scripts/control_benchmarks.py` to reproduce comparisons and
`python -m pytest -q` for all Python tests. Frontend: `cd frontend`, `npm test`,
`npm run build` (installation instructions below). This is numerical verification,
not plant/experimental validation. WebGL visual QA remains environment-dependent.

# Dynamic extension (v0.4)

The complete application now includes open-loop dynamic MESH. Start the same
local server below, open **Dynamic Simulation**, review the explicit assumptions,
add a disturbance if desired, and click **Initialize from steady state** → **Start**.
Pause/resume/stop/reset, pacing, recorded-frame inspection, synchronized charts,
comparison traces and CSV/Excel/JSON export are available. PID/MPC
are implemented in v0.5; AI optimization remains disabled. This is numerically verified, not experimentally validated.

Run reproducible dynamic examples:
```bash
source .venv/bin/activate
python scripts/dynamic_scenarios.py
python -m pytest -q
```
See [dynamic equations and assumptions](docs/DYNAMIC_MODEL.md),
[audit](docs/DYNAMIC_AUDIT.md), and [گزارش دینامیکی](docs/DYNAMIC_REPORT_FA.md).
Use **one server worker**, localhost only. Sessions are memory-resident and reset
on server restart. 1000 frames/session retained; exports state discarded counts.

# DistillTwin AI Pro — steady-state and dynamic MESH + 3D dashboard

A continuous benzene–toluene column with 20 equilibrium trays, total condenser,
reflux drum and separate equilibrium kettle. Real simultaneous MESH calculations;
no synthetic engineering data. Numerically verified, not experimentally validated.

## macOS: run the complete application
Requires Python 3.11 or newer. From this repository folder:
```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[solver,api,dev]"
python -m pytest -q
python -m uvicorn distilltwin.api:app --host 127.0.0.1 --port 8002
```
Open http://127.0.0.1:8002 and press **Solve steady state (حل پایا)**.
Keep Terminal running. API documentation: http://127.0.0.1:8002/docs .
The archive includes frontend/dist, so Node is not needed to run the dashboard.
A static-only http.server preview cannot execute the solver.

If .venv already exists on this Mac, activate it and run uvicorn. Do not copy
virtual environments between machines. Use a free port if 8002 is occupied.
The application is local; no public deployment is claimed.

## Reproduce calculations
```bash
source .venv/bin/activate
python scripts/solve_reference.py
python scripts/sensitivity.py
python -m pytest -q
```
Input: config/steady_reference.json. Outputs: reports/steady-reference.json and
reports/steady-sensitivity.json. Run IDs and timestamps vary; computed values
are reproducible within numerical tolerances. Reference data is never loaded
as live dashboard results; the browser must call the solver.

## Frontend development
Use Node 22+ and the package manager supported by your Node version:
```bash
cd frontend
npm install
npm test
npm run build
npm run dev -- --port 5186
```
The Vite development server proxies API requests to port 8002. For exact frontend
dependencies use pnpm 12.18.0 and `pnpm install --frozen-lockfile`.
`requirements-tested.txt` records the Python environment used for verification;
the pyproject specifies compatible ranges for other Python versions.

## Model contract
R and D are specified. Product purities, both duties and all internal flows are
calculated. Feed tray, liquid thermal condition and pressure profile are editable.
Units: K, kPa, kmol/h, kJ/kmol, kW. Cooling duty is negative. Holdups are unknown.
The existing Phase 1 property package remains unchanged; the column uses a
versioned pressure extension with sourced coefficients (see engineering docs).

- [Governing equations, degrees of freedom, sources and limitations](docs/STEADY_STATE.md)
- [گزارش تکمیل و اعتبارسنجی عددی](docs/STEADY_REPORT_FA.md)
- [Frontend / API contract](frontend/API_CONTRACT.md)
- [Original thermodynamic derivation](docs/THERMODYNAMICS.md)

PID, MPC and optimization remain disabled. Convergence does
not establish experimental accuracy. Binary experimental and full-column/HYSYS
benchmarks remain outstanding. Original phase reports are historical records.

## Phase 07 — scientific evidence
Use Validation & Diagnostics → Validation & Benchmark Center. See
[engineering methodology](docs/VALIDATION_ENGINEERING.md),
[benchmark CSV/Excel schema](docs/BENCHMARK_EXCHANGE.md) and
[macOS execution](docs/VALIDATION_MACOS.md).
No licensed HYSYS access or experimental column dataset is included. Independent
residual checks, reference comparisons and uploaded benchmark comparisons have
separate evidence categories; none implies whole-application experimental validity.
