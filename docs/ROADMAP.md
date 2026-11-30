# University release roadmap

## Implemented
- Thermodynamics, steady MESH and reduced dynamic MESH.
- Sampled PID/local MPC and reproducible comparison scenarios.
- SLSQP, Bayesian search and epsilon-constraint Pareto studies with physical verification.
- Evidence records, assumed uncertainty propagation, model mismatch studies and exports.
- Interactive Three.js column and SVG fallback.

## Remaining engineering polish
- Complete camera/interaction and browser compatibility acceptance.
- Cold-install checks across macOS, Linux and Windows.
- Durable active dynamic/optimization sessions and explicit restore workflow.
- Extend long-horizon control tests and frontend end-to-end coverage.
- Reconcile historical documentation and expose advanced API options consistently in the UI.

## Requires independent inputs
- Genuine HYSYS cases under equivalent properties and specifications.
- Experimental column data and measurement uncertainty.
- Real equipment geometry/holdups for calibrated hydraulic constraints.

## Optional research extensions
- Standalone surrogate training with separated train/validation/test sets.
- Robust optimization (distinct from uncertainty propagation).
- State estimation, pressure dynamics and nonideal thermodynamics when justified.

No public deployment or industrial qualification is implied by this source release.
