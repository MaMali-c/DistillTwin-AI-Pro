# Phase 07: evidence-based verification and benchmark comparison

## Repository audit and readiness
Existing modules inspected: data.py/thermo.py, column_thermo.py, steady.py,
dynamic.py, sessions.py, control.py, control_benchmark.py, optimization.py,
FastAPI routers, frontend shared store/contracts/charts and previous reports.
The original property engine and separately versioned column package coexist.
Column VLE uses CoolProp benzene ancillary and NIST toluene Antoine; the ideal
low-pressure caloric approximation uses a shared liquid reference at298.15K.
There is no binary experimental column, plant hydraulic calibration or licensed
HYSYS connector in this repository. No claimed prior result is reference truth.

The initial Python regression passed89tests and22subtests. The frontend run overlapped
the new validation UI and caught loss of the old current-state status label (39/40);
that regression was corrected by restoring the scoped current-process status. See
`reports/validation-baseline-checks.txt`; do not present that run as a fully passed
pre-change frontend audit. The final full-suite log is `reports/validation-checks.txt`.

All scientific equations/defaults were preserved. The sole change to the production
steady solver is an optional keyword `nonlinear_tolerance` (default1e-12, bounded
1e-14…1e-6) used by SciPy ftol/xtol/gtol. Acceptance gates are unchanged. Other
engines are used directly. No synthetic physics response replaces them.

## Evidence taxonomy
Each Evidence records ID, category, status, configuration, model version, units,
tolerance, observed error, reference source, UTC timestamp and reproducibility.
Reproducibility includes SHA256 over sorted backend Python source filenames/bytes,
application version0.7.0, Python/NumPy/SciPy versions and host platform. This source
hash is not a git commit; git revision is unavailable. Seeded algorithm studies
record their seeds explicitly in study configuration. JSON is the authoritative
replay specification; rerun the saved configuration through the matching endpoint.

VERIFIED: the named numerical acceptance check passed. FAILED: it did not.
INCONCLUSIVE: evidence insufficient for the proposed validation claim.
BENCHMARKED: a declared independent-simulator dataset was compared; it does NOT
mean agreement, authenticity verification or physical validation. VALIDATED is never
automatically assigned by this release. NOT TESTED means no relevant study exists.
No whole-application percentage or experimental validation badge is generated.

## Independent equations
`verification.py` does not call MeshSystem.residual or the production enthalpy
routine. It reconstructs each of20trays and the kettle from exported T,P,x,y,L,V:

- Total: Lin+Vin+F−Lout−Vout.
- Benzene: Lin*xin+Vin*yin+F*z−Lout*x−Vout*y.
- Toluene: total−benzene residual.
- Energy: Lin*hLin+Vin*hVin+F*hF+Q−Lout*hL−Vout*hV.
- Equilibrium: yi−xi*Psat_i/P, for both components.
- Both phase sums and consistency with exported scalar mole fractions.

Flow residuals are divided by F. Energy is divided by F*35000kJ/kmol.
VLE/summation are already dimensionless. Maximum acceptance threshold1e-7.
Condenser balances and bubble residual, overall product balances and signed duties
are separately reconstructed. Bounds checks reject nonpositive flows and invalid
T/composition. Caloric integrals are analytically reimplemented, with the SAME
published constants. Vapor-pressure evaluation shares coefficient data, but not the
production evaluation/root code. These are independent implementation cross-checks,
not independent physical observations or independent property model validation.

Bubble/dew roots use Brent on a separate correlation evaluator. Pure boiling values
and benzene latent heat points are compared with NIST SRD69; see SOURCES.md:
https://webbook.nist.gov/cgi/cbook.cgi?ID=C71432&Mask=4
https://webbook.nist.gov/cgi/cbook.cgi?ID=C108883&Mask=4
The latent reference is Svoboda, Vesely et al.1973. Published ±0.1kJ/mol is recorded;
the2% engineering band is NOT treated as a confidence interval. Passing these
sparse comparisons remains INCONCLUSIVE for model validation, especially binary VLE.
Normal boiling bands0.2K/0.3K are explicit engineering choices, not uncertainty fits.

## Dynamic and control evidence
BDF and Radau are compared at a shared final time. Tightening rtol1e-6→1e-8,
atol=rtol/100, max step2→1s, and output interval5→2s produces recorded endpoint
errors (temperature, benzene fraction, holdup), scaled by0.001K,1e-5,1e-5kmol.
Stationarity includes trays, kettle and drum. All numerical studies are short,
10–120s; no long-horizon stability conclusion is justified.
Feed composition, feed flow, reflux and duty events use actual transient balances.
Integrated conservation diagnostics are the dynamic engine's quadrature checks:
they share the production RHS and are not claimed to be an independent energy
integrator. The original dynamic tests also exercise reproducibility and sessions.

Manual/PID/MPC use the existing identical-scenario benchmark. Its raw IAE/ISE/ITAE,
settling/overshoot definitions, control movement, limits and integrated heat duties
are preserved in JSON. The existing controller unit tests cover anti-windup,
bumpless transfer, linear prediction and fallback. Additional10s sampling benchmark
is stored alongside the5s baseline. This does not prove MPC superiority or broad
model-mismatch robustness. No genuine pressure controller is claimed.

## Optimization reproduction and algorithm studies
Previously reported operating point R=1.7059739641433656,D=49.99999470448815kmol/h
is freshly solved alongside R=2,D=50. Fixed feed, pressure, trays, feed-stage and
property configuration must match exactly. Both points must pass the same purity,
recovery, operating caps, decision bounds and independently recomputed balances.
Savings are calculated directly from the fresh signed QR outputs. An infeasible
case receives no savings percentage. This is not an external benchmark.

The bounded algorithm study executes SLSQP, Bayesian and Pareto at identical search
budgets and multiple specified seeds, and stores all verified final candidates.
Verification costs are separately counted. Small default budget8 and two seeds
are a reproducibility exercise, not sufficient evidence for distributional accuracy,
algorithm superiority or global optimality. Host runtime depends on concurrent load.

## Interval analysis
Only user-specified intervals with an explicit source/justification are accepted.
Grid samples vary one parameter and keep the operating policy R,D fixed. Output
ranges and the fraction of tested scenarios violating xD≥.99 or xB≤.01 are shown.
Failed solves count as unqualified. This fraction is NOT a probability, reliability
certificate or measured uncertainty distribution. Thermodynamic coefficient
perturbation, sensor uncertainty propagation and multi-parameter sensitivity ranking
are not implemented; no statistical confidence bounds are invented.

## API and reports
POST /api/validation/studies: ValidationRequest (optional dynamic, controls, optimized).
POST /api/validation/uncertainty: IntervalStudy with assumption_source.
POST /api/validation/algorithms: AlgorithmStudy, seeds2–3, budget8–48.
GET /api/validation/status and /thermodynamics.
GET /api/validation/studies/{id}; DELETE finished study.
GET /api/validation/studies/{id}/export/{json,md,csv,xlsx}.
POST /api/validation/benchmarks/import and /benchmarks/compare.
GET /api/validation/benchmarks/template.csv.

One background verification worker and four retained studies; completed studies
expire after1h when another starts. Run one ASGI worker. Restart loses sessions.
No cancellation of in-progress verification. JSON/Markdown include all evidence;
CSV/XLSX contain the evidence index with metadata. Report generation is reproducible
in numerical content; UUID/timestamp/runtime naturally differ. Native PDF generation
is unavailable; no PDF is claimed. Benchmark exchange is documented separately.
