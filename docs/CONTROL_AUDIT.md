# Prompt 05 audit — 2026-11-19

Inspected the complete scientific package, API routing/session lifecycle, exports,
frontend contracts/Zustand/actions/charts/twin, dependency manifests and tests.
Reran the existing baseline: **60 Python tests, 22 subtests; 30 frontend tests;
TypeScript and production build passed**. Evidence: reports/control-baseline-checks.txt.
No fundamental conservation failure was found; existing undisturbed hold,
independent energy derivative, event and tolerance checks passed.

Plant states: 22 liquid inventories and 22 benzene inventories (scaled), plus
three boundary-flux quadratures. Drum index 0, trays 1–20 top-down, kettle 21.
Fixed pressure, ideal VLE, negligible vapor storage, constant liquid molar volume,
illustrative linear tray hydraulics and caloric approximations are retained.
Actual outputs include inventories, compositions, temperatures, flows and duties.
Independent control inputs: D, B, L0 and QR; feed F,z,T remain disturbances.
QC is an algebraic result, not a manipulated input. Pressure has no dynamics.

Missing physical information: vessel geometry for level in metres, actuator laws,
actual flow/duty capacities, sensor calibration, delays/noise, industrial tuning,
and experimental transient records. Therefore inventory loops use kmol and all
actuator/sensor limits are editable illustrative assumptions. No pressure loop,
plant observer, experimental validation or HYSYS comparison is claimed.

Existing sessions: one local worker per session, locked checkpoints, bounded
history, reset from accepted steady state. Extended integration splits exactly
at controller sampling instants while retaining disturbance/report checkpoints.
Controls are independent of browser polling and wall-clock pacing. Session APIs
and shared plant snapshots are retained. No new runtime dependency was needed.
