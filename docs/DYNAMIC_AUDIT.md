# Prompt 04 audit
Existing source inspected: original properties and versioned column extension,
106-variable steady MESH system, API, Zustand state, charts, 3D and tests.
Baseline rerun: 48 Python tests passed (18 subtests); 24 frontend tests passed.
One nonblocking Starlette TestClient deprecation warning.

Missing equipment data: tray geometry, liquid density, weirs, valve laws, vapor
volumes, metal thermal capacity, pressure-control capacity, condenser UA and
inventory limits. No experimental dynamic dataset or independently validated
full-column benchmark is available. These cannot be inferred from a steady solve.

Implementation choice: fixed-pressure, negligible-vapor-storage equilibrium
model; liquid inventories and benzene amounts are integrated. Internal energy is
U=M(hL-P*vL), with explicit illustrative constant molar volume. Trays have an
editable linear liquid-flow/holdup law anchored to the accepted steady solution.
Drum and kettle withdrawals and reflux are independent open-loop flows. Saturated
total condensation has algebraically calculated duty; pressure profile is fixed.
Energy constraints determine vapor flows at every RHS evaluation. See DYNAMIC_MODEL.md.
This is a genuine reduced dynamic MESH model, not an animation of steady solves.
It does not establish experimentally validated industrial transients. No new
property correlations, PID/MPC or optimization are introduced in this phase.
