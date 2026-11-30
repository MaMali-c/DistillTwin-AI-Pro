# Phase 1 completion report — 2026-11-18

Status: executable foundation delivered; scientific release gate remains HOLD.

Implemented: sourced component data, strict domains, bubble/dew root solves,
caloric functions with a common liquid reference, numerical diagnostics,
automated tests, optional unexecuted API, reference-case assumptions and MESH
engineering specification. No decorative dashboard was built.

Actual execution: Python 3.14.10, unittest; **30 tests passed, 0 failed, 0 errors**.
Eight summarized property comparisons also passed their stated engineering
acceptance criteria. Full values are in reports/validation.json.
Additional parameter-grid cases run inside the tests.

At 101.325 kPa and specified benzene fraction .5:
- Bubble calculation (liquid input): 365.212730607 K; vapor benzene .714066715.
- Dew calculation (vapor input): 371.870212938 K; liquid benzene .289832333.
These are distinct equilibrium states, not two temperatures of one tray.
Bubble closure residual −8.03e-13; dew closure −1.80e-13 (dimensionless).

Limitations and unresolved work:
1. Starter download failed; no original-code audit was possible.
2. PyPI DNS/network access failed; pytest, SciPy and FastAPI were not installed.
   Standard-library tests executed; API remains unexecuted.
3. Benzene Antoine coverage ends at 373.5 K. Binary atmospheric toluene-rich
   bottoms require higher temperatures. Those requests raise explicit errors.
4. Gas-Cp interpolation plus saturation latent heat is a documented low-pressure
   caloric approximation. Broader liquid-Cp validation remains outstanding.
5. No independent binary experimental VLE dataset, full-column benchmark,
   statistical uncertainty quantification or HYSYS comparison was obtained.
6. MESH, dynamic, control, optimization, frontend and deployment are not implemented.

Next scientific work: obtain/validate full-envelope properties and binary VLE,
resolve dependencies and test the API; then implement the documented MESH
equations. Do not mark the reference column ready based on these 30 tests.


Git initialization was also blocked: macOS Command Line Tools are absent. Source files exist, but no initialized Git repository or commit is claimed.
