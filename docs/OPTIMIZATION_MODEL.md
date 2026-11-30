# Phase 06 — operating optimization

## Readiness audit
The existing Python property, steady MESH, dynamic accumulation, PID/MPC, session,
export and frontend modules were inspected. Before changes, the complete suite
passed: 78 Python tests and 22 subtests, 36 frontend tests, TypeScript and Vite build.
See `reports/optimization-baseline-checks.txt`. No scientific engine was replaced.
The original thermodynamic reference states and numerical acceptance gates remain.
SciPy, NumPy, Pydantic and FastAPI suffice; no extra runtime dependency was added.

## Degrees of freedom and physical evaluation
Fixed: feed flow/composition/thermal condition, pressure profile, 20 trays, feed
stage, property package. Decisions: reflux ratio R and distillate D. B=F−D;
reboiler/condenser duties and all purities are outputs, never independent decisions.
The baseline must lie in the configured bounds. Default targets are xD≥.99,
xB(benzene)≤.01 and benzene recovery≥.98. These are editable design targets.

Each evaluation invokes the simultaneous MESH solver. Acceptance independently
requires convergence, property-domain validity and maximum scaled MESH/material/
energy residuals <1e−7; constraint slack ≥−1e−8. Existing solver checks all physical
flow/composition domains. A failed solve is logged and cannot be a feasible point.
The final selected candidate(s), and baseline, are independently solved again.
Verification solves are separately counted, outside the search evaluation budget.
The finite budget does not establish global optimality. `best` means best accepted
candidate found, not a proved mathematical minimum. An infeasible baseline gives
no savings percentage even if the search finds a feasible point.

## Energy accounting
QR>0 is heat supplied; QC<0 is heat rejected (kW). QR/D has units kWh/kmol
of distillate. QR/(D xD) has units kWh/kmol of recovered benzene.
Recovery = D xD/(F zF). Report cooling duty separately: QR+QC is not utility
consumption. Utility flow, fuel, electricity, tariffs and total plant savings
are unavailable. Improvement =100(1−QR_candidate/QR_baseline), only when both
are feasible and freshly verified. Negative values mean increased duty.

Maximum internal flow and QR are editable operating caps. They are **not** flooding,
weeping, diameter or equipment capacity verification: geometry is unavailable.
Pressure and feed-stage optimization are deliberately outside this operating study.

## Algorithms
All decisions use a [0,1] box. Duties are scaled by the duty cap; fraction constraints
are already dimensionless. SLSQP uses finite differences (normalized step 1e−4),
ftol1e−9 and three reproducible starts (baseline plus seeded Latin hypercube).
Iteration limits share the finite budget. Infeasible starts may fail; failures and
termination reasons are retained. Up to six evaluations are reserved for segment bisection from a lower-duty infeasible point toward the feasible baseline, restoring feasibility without loosening constraints. Cache keys round normalized coordinates to10digits.

Multiobjective search uses epsilon constraints on recovery, minimizing QR at four
recovery thresholds between configured minimum and .999. Only feasible physical
points enter dominance filtering (min QR, max recovery); final points are re-solved.
This is a sampled approximate Pareto set, not the complete frontier.

Bayesian search uses five seeded Latin-hypercube points plus the baseline; a small
exact Gaussian process uses SciPy Cholesky, a fixed RBF length scale .25 on the unit
box, output standardization and 1e−6 nugget. Each iteration scores 512 seeded uniform
candidates using expected improvement times the product of marginal feasibility
probabilities. Before finding feasibility it prioritizes feasibility plus uncertainty.
No failed physical output enters regression. The model does not explicitly learn a
failure classifier; failure regions may consume budget. GP uncertainty is model-based,
not calibrated experimental uncertainty; independent output probabilities neglect
correlation. No surrogate prediction is shown as a physically verified result.
Standalone surrogate training, split-dataset validation and robust optimization are
unavailable. Do not interpret this acquisition model as industrially validated ML.
Reference: https://docs.scipy.org/doc/scipy/reference/optimize.minimize-slsqp.html

## Dynamic assessment
Selected verified operating points initialize the unchanged reduced dynamic MESH.
API supports a finite hold or feed-composition (.4)/feed-flow (+10%) step at one third
of the requested horizon, and optional existing ControlConfig (manual/PID/MPC).
Default dashboard assessment is a 30s manual hold. A successful hold is not proof
of disturbance rejection, stability over an indefinite horizon or controllability.
Controller bounds must be consistent with the optimized operating point; failures
are returned explicitly. Full assessments retain actual final state and residuals.

## API and resource model
POST `/api/optimization/studies` accepts `Study`; GET same path/{id} returns progress
and results. POST /{id}/cancel stops after the current physical evaluation; final
verification may still run. DELETE /{id} releases a finished study. POST /{id}/assess
accepts candidate_id, duration_s10–300, scenario and optional control. GET
/{id}/export/{json,csv,xlsx} exports actual results (CSV/XLSX verified candidates;
JSON includes failed search attempts, assumptions, diagnostics and assessments).
At most120search evaluations, four retained studies, one optimization worker.
Completed studies expire after1h on creation of the next study. Use **one** ASGI
worker; process restart discards studies. Pause/resume of optimization is unavailable.

Frontend polls wall-clock progress independently of physics. Inspecting a verified
candidate clears the previous dynamic session and shows a **static steady** snapshot
in the existing 3D twin. No hypothetical dynamic animation is generated.

## Remaining limitations
No HYSYS or experimental benchmark, calibrated equipment hydraulics, standalone ML
validation, uncertainty distributions, robust optimization or economic optimizer.
Browser WebGL availability is environment dependent. Scientific correctness of the
implemented approximations is distinct from numerical conservation verification.

## Benchmark interpretation
The script uses the same physical search budget (48) and seed (42) for each method.
Independent final verification has a separate count, especially for Pareto sets.
Physical high-recovery anchors at fixed D augment Pareto initialization. The three
algorithms pursue different search policies, so one case is not a general ranking.
Wall times were measured on a shared development host with concurrent verification;
do not interpret these timings as a controlled speed benchmark.

Stored BO proposals include mean and marginal standard deviations before the physical
evaluation, when that proposal came from the GP acquisition step. This information is
not a validated engineering result. Initial design points have no GP prediction.

The optimized deterministic point was also tested with a feed composition step
0.5→0.4 at20s over60s in manual/PID/MPC modes. See
`scripts/optimization_assessments.py`. These are feasibility/conservation tests;
no comparison of long-term controller performance or robust guarantee is claimed.
