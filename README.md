<div align="center">

# DistillTwin AI Pro
### One column. Connected physics. Explainable results.

**An interactive chemical engineering workspace for benzene–toluene distillation.**

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-00B8FF?logo=react&logoColor=white)
![Physics](https://img.shields.io/badge/Model-MESH%20%2B%20VLE-2563EB)
![Scope](https://img.shields.io/badge/Scope-Education%20%26%20Research-14B8A6)

[Quick start](#quick-start) · [Explore the workspace](#explore-the-workspace) · [Scientific evidence](#scientific-evidence) · [فارسی](README_FA.md)

</div>

![Actual DistillTwin dashboard with a solved reference case](docs/media/dashboard.jpg)

*Actual application capture, 30 November 2026. Values are calculated by the backend. The column is a stagewise schematic, not CFD.*

## Why this project

DistillTwin connects topics often studied separately: **phase equilibrium → stage balances → transient response → feedback control → constrained optimization**. Change an operating assumption, inspect the stages, apply a disturbance, compare controllers, and trace the numerical evidence behind the result.

Built for university demonstrations and reproducible engineering studies. **Numerical verification is not experimental validation.** No direct HYSYS benchmark or experimental column dataset is included, and no superiority over commercial simulators is claimed.

## Explore the workspace

| Workspace | What you can do |
|---|---|
| **Process Overview** | Solve the reference case; inspect product purity, flow rates, duties and stage profiles. |
| **3D Digital Twin** | Select individual trays, switch temperature/composition colors, toggle shell and labels, orbit the camera. An interactive SVG schematic works without WebGL. |
| **Operating Conditions** | Edit feed, thermal condition, feed tray, pressure profile, reflux ratio and distillate withdrawal. Save, then solve. |
| **Stage Profiles** | Explore calculated temperature and liquid/vapor composition with Plotly zoom, hover and image export. |
| **Dynamic Simulation** | Initialize from steady state; start, pause, resume, stop, reset; schedule disturbances and inspect recorded frames. |
| **Process Control** | Run manual, PI/PID or constrained local linear MPC; configure sensor assumptions and actuator limits; compare identical scenarios. |
| **Energy Optimization** | Search with multistart SLSQP, constrained Bayesian acquisition or energy–recovery epsilon-constraint Pareto studies. Re-solve final candidates physically. |
| **Validation & Diagnostics** | Inspect independent MESH residuals, property checks, numerical sensitivity, assumed uncertainty and controller model mismatch. Import external benchmarks. |
| **Data Export** | Export configuration, snapshots, stage profiles and trends; study-specific CSV, Excel, JSON and validation PDF reports. |
| **Documentation** | Read units, conventions, equations, assumptions, reproducibility instructions and limitations. |

<table>
<tr><td width="50%"><img src="docs/media/stage-profiles.jpg" alt="Calculated stage profiles"/><br/><b>See the separation develop</b><br/>Liquid and vapor compositions from the same accepted state.</td><td width="50%"><img src="docs/media/optimization-setup.jpg" alt="Actual optimization configuration screen"/><br/><b>Define a feasible search</b><br/>Real setup interface; this image is not an optimization result.</td></tr>
</table>

## Visual concept gallery

> **Design concepts supplied by the project author — not application screenshots or calculated results.** Numbers, curves, equipment dimensions and labels in these illustrations are illustrative. The workflow artwork mentions NRTL, which is **not implemented** in this version; the current model uses ideal Raoult equilibrium. Use the equations, screenshots and evidence linked elsewhere in this repository for implementation claims.

![Concept illustration of the DistillTwin dashboard, not solver output](docs/media/concept-dashboard.png)

*Visual design direction: a connected industrial engineering workspace.*

![Concept illustration of a simulation workflow, including future NRTL scope](docs/media/concept-workflow.png)

*Conceptual workflow artwork. Its thermodynamic equations and operating values are not the authoritative specification of this code.*

## The process

**Feed → 20 equilibrium trays → total condenser → reflux drum → distillate.** Reflux returns to tray 1; the kettle sends vapor to tray 20 and withdraws bottoms.

| Reference specification | Value |
|---|---|
| Components | Benzene / toluene |
| Feed | 100 kmol/h; benzene mole fraction 0.50 |
| Equilibrium trays | 20, numbered top to bottom |
| Feed tray | 10 (editable assumption) |
| Top pressure | 101.325 kPa |
| Reflux ratio / distillate rate | 2.0 / 50 kmol/h |
| Condenser / reboiler | Total / kettle |
| Units | K, kPa, kmol/h, kJ/kmol, kW |

**Degrees of freedom matter:** steady state specifies R and D. Product compositions and heat duties are outputs, not additional independent specifications. Condenser cooling is negative. Stage x/y values refer to benzene; the main bottoms-purity card refers to toluene.

## Inside the engine

```mermaid
flowchart TB
  UI["React workspace · Plotly · Three.js"] --> API["FastAPI · typed requests"]
  API --> SS["Steady MESH · property package"]
  SS --> DY["Reduced dynamic MESH · BDF / Radau"]
  DY <--> CT["Sampled PID / local MPC"]
  SS <--> OP["Constrained optimization"]
  SS --> EV["Independent residuals · evidence reports"]
  DY --> EV
  OP --> EV
  EV --> UI
```

- **Thermodynamics:** ideal Raoult-law equilibrium, sourced vapor-pressure correlations, bubble/dew calculations and consistent low-pressure caloric references. The column-v2 package extends benzene vapor pressure; see the current [steady model](docs/STEADY_STATE.md).
- **Steady state:** simultaneous nonlinear MESH, explicit scaling and bounds, physical checks and residual acceptance beyond the solver flag.
- **Dynamics:** material/component inventories and consistent energy accumulation in a reduced stiff ODE. Fixed pressure, negligible vapor storage and illustrative linear hydraulics are explicit approximations.
- **Control:** sampled PID with anti-windup and limits; MPC derived locally from the nonlinear simulator. Exact internal-state feedback is an assumption, not a plant observer.
- **Optimization:** physical evaluation is authoritative. The Gaussian process assists Bayesian search; standalone ML training is not implemented.

## Quick start

### macOS / Linux — run the bundled dashboard

Install Python 3.11+ and run from a terminal:

```bash
git clone https://github.com/MaMali-c/DistillTwin-AI-Pro.git
cd DistillTwin-AI-Pro
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[solver,api,dev,reports]"
python -m uvicorn distilltwin.api:app --host 127.0.0.1 --port 8003
```

Open **http://127.0.0.1:8003/**. API documentation: **http://127.0.0.1:8003/docs**.
Keep the terminal running; Ctrl+C stops the server. Use one worker. The committed `frontend/dist` provides the built interface; Node is needed only to develop/rebuild it. Do not copy virtual environments between computers.

### Windows PowerShell

```powershell
git clone https://github.com/MaMali-c/DistillTwin-AI-Pro.git
cd DistillTwin-AI-Pro
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[solver,api,dev,reports]"
.\.venv\Scripts\python.exe -m uvicorn distilltwin.api:app --host 127.0.0.1 --port 8003
```

Windows instructions are provided for portability; Windows execution has not been verified in this release.

### First five minutes

1. **Operating Conditions → Save draft → Solve saved steady state.**
2. Select trays 1, 10 and 20; compare temperature, x and y.
3. **Dynamic Simulation:** review inventories and integration settings; add a feed-composition event at 20 s if desired.
4. **Initialize from steady state → Start.** Pause before changing controller configuration.
5. **Process Control:** activate PID or MPC, then resume. Use the comparison studio for independent runs with identical initial conditions.
6. Export results before closing the server. Timeline replay displays recorded states; it does not rewind integration.

See the [university demonstration guide](docs/DEMO_GUIDE.md).

### Frontend development

```bash
cd frontend
npm install
npm test
npm run build
npm run dev
```

The Vite development proxy targets a backend on **8002** (not the bundled-app port 8003). Run a separate backend on 8002 when using Vite. `pnpm-lock.yaml` records the original frontend dependency resolution; npm installation is supported but is not the same frozen resolution.

## Scientific evidence

These are **recorded local runs**, not a live CI badge or a claim of experimental accuracy:

| Evidence | Recorded outcome | Trace |
|---|---|---|
| Full backend suite, publication check | 108 tests + 22 subtests passed | [log](reports/github-release-python.txt) |
| Frontend, publication check | 49 tests passed | [log](reports/github-release-frontend.txt) |
| Targeted controller/session regression | 22 tests passed | [log](reports/workflow-backend.txt) |
| TypeScript + production build | Passed | [log](reports/github-release-build.txt) |
| Browser workflow | Solve, dynamic transport, PID/MPC activation and schematic selection exercised | [report](docs/WORKFLOW_COMPLETION_FA.md) |
| Real 3D capture | Column rendering observed for this gallery; full camera/browser matrix remains open | [image provenance](docs/media/README.md) |
| HYSYS / experimental column validation | **Not performed — independent data unavailable** | [exchange specification](docs/BENCHMARK_EXCHANGE.md) |

Run the tests yourself:

```bash
python -m pytest -q
cd frontend
npm test
npm run build
```

### A reproducible optimization example

The archived reference study reported reboiler duty decreasing from approximately **1302.71 kW to 1177.83 kW (9.586%)**, with fixed feed/design and specified product constraints. This is a model-specific, finite-budget result—not a global optimum or measured plant saving. Bayesian and Pareto outputs are also archived; their outcomes do not establish general algorithm superiority.

[Study results](reports/optimization/summary.json) · [Physical candidates](reports/optimization/verified-candidates.csv) · [Method and constraints](docs/OPTIMIZATION_MODEL.md)

Reproduce studies from the repository root:

```bash
python scripts/solve_reference.py
python scripts/dynamic_scenarios.py
python scripts/control_benchmarks.py
python scripts/optimization_studies.py
python scripts/reliability_studies.py
```

These runs can take several minutes and write reports. Input configurations and seeds are recorded. Wall-clock times depend on the machine.

## Assumptions & honest boundaries

- Educational/research scope: not qualified for operating an industrial plant.
- Ideal equilibrium and low-pressure caloric approximations; common column VLE domain 308.52–384.66 K.
- Fixed-pressure dynamics; no genuine pressure controller, CFD, calibrated tray efficiency, flooding/weeping or equipment-capacity certification.
- Local MPC, soft output constraints, finite-horizon tests; no global stability or universal PID/MPC ranking.
- Optional standalone ML and robust optimization remain unavailable. Uncertainty **propagation** is available under declared assumptions.
- Dynamic/control and optimization sessions are memory-resident. Finished validation studies have a bounded SQLite archive; restart is not a resume mechanism for active simulations.
- Local single-user service; no authentication or verified public deployment.
- The Operating Conditions duty field is not an independent steady-state input. Use the dynamic scheduler/manual controls for actual duty changes.
- PDF summaries are English. Historical phase reports describe earlier milestones; use this README and the latest workflow/readiness reports for current status.

## Documentation map

| Topic | Read |
|---|---|
| Current steady model & property extension | [STEADY_STATE](docs/STEADY_STATE.md) |
| Dynamic equations | [DYNAMIC_MODEL](docs/DYNAMIC_MODEL.md) |
| PID/MPC formulation & tuning | [CONTROL_MODEL](docs/CONTROL_MODEL.md) |
| Optimization & verification | [OPTIMIZATION_MODEL](docs/OPTIMIZATION_MODEL.md) |
| V&V methodology | [VALIDATION_ENGINEERING](docs/VALIDATION_ENGINEERING.md) |
| Reference-data format | [BENCHMARK_EXCHANGE](docs/BENCHMARK_EXCHANGE.md) |
| Reliability studies (فارسی) | [READINESS_REPORT_FA](docs/READINESS_REPORT_FA.md) |
| Property sources | [SOURCES](docs/SOURCES.md) |
| Roadmap | [ROADMAP](docs/ROADMAP.md) |

## Project & attribution

A chemical engineering portfolio project by **Mohammad Ali Shamshiri** ([MaMali-c](https://github.com/MaMali-c)), developed with AI-assisted coding tools. The scientific assumptions, executable code and evidence are exposed for review. No affiliation with AspenTech is implied.

Third-party notices are retained, including [CoolProp attribution](docs/COOLPROP_LICENSE.txt). No project-wide open-source license has been selected yet; public source availability should not be interpreted as an unrestricted reuse grant. Dependencies retain their own licenses.

---
<div align="center"><b>Understand the process. Inspect the equations. Question the result.</b></div>
