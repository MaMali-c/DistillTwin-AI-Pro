# v0.5 process control

Typed contracts are in src/controlApi.ts. Control routes, sampled execution and
reset semantics are documented in ../docs/CONTROL_MODEL.md. Controller data is
an optional field on the existing shared snapshot; all plant fields are preserved.

# Dynamic API v0.4

POST /api/dynamic/initialize (alias /sessions) accepts {steady, assumptions,
integration, disturbances}; see config/dynamic_feed_flow.json. It returns an idle
session with a numerically checked initial state. It re-solves the saved design,
never trusting arbitrary client-provided arrays as a validated initial solution.
POST /api/dynamic/sessions/{id}/{start,pause,resume,stop,reset}
POST /api/dynamic/sessions/{id}/disturbances with {time_s,variable,value}
POST /api/dynamic/sessions/{id}/speed with {value}
GET /api/dynamic/sessions/{id}/{state,history,diagnostics}
GET /api/dynamic/sessions/{id}/frames/{recorded_time_s}
GET /api/dynamic/sessions/{id}/export/{csv,xlsx,json}
DELETE /api/dynamic/sessions/{id}

States: idle → running → paused → running → completed; stop → stopped;
invalid trajectory → failed. Reset is available when not running and restores
the initial state/saved schedule. Invalid transitions return 409, unknown/expired
sessions or frames 404, malformed/domain requests 422. GET never advances time.
Failed trajectories expose session_error and last accepted state with validated=false.
History contains at most 1000 points. history_dropped explicitly counts eviction.
The separate liveSnapshot and replayTime state keep historical inspection from
rewinding the worker. 1.5 s polling is independent of physical integration.

# Implemented steady-state contract (v0.3)

`POST /api/steady-state/solve`: see config/steady_reference.json for the exact
nested request. R and D only; independent duties/purities are rejected as unknown
fields. Responses include the existing snapshot fields plus configuration,
validation_scope, kettle, condenser, feed, full stream properties, stagewise
residuals, units and assumptions. Holdup is null; history is empty.
`validated` means numerical conservation only, explicitly labelled in the UI.
ISO timestamps may include a UTC offset. Errors are HTTP 422 with detail.
`GET /api/capabilities`: steady_state=true; all other engines=false.
`GET /api/simulation/state`: HTTP 409 because there is no shared last-run state.
The client retains each explicit solve result; failures or changed drafts clear it.
`GET /health` and `POST /api/properties/equilibrium` remain supported.
Dynamic commands are still unavailable. Proposed contracts below are historical.

# FastAPI integration contract — proposal v1

The existing Python engine has not been modified. Only /health and
/api/properties/equilibrium currently exist. The endpoints below must be
implemented and computationally tested before enabling their capabilities.

All quantities have explicit units in src/contracts.ts. Runtime validation uses
Zod. A malformed response clears live data instead of rendering partial results.
A backend-reported validated snapshot must also report convergence, valid
property domains, and a non-failed run before the UI shows validated status.
This is a presentation gate, not independent scientific validation.

| Endpoint | Purpose | Current status |
|---|---|---|
| GET /health | Reachability | Existing Phase 1 |
| GET /api/capabilities | schema_version=1, booleans steady_state/dynamics/pid/mpc/optimization | Not implemented |
| GET /api/simulation/state | SimulationSnapshot, exactly 20 uniquely numbered stages | Not implemented |
| POST /api/simulation/command | {command, configuration}; returns acknowledged snapshot | Not implemented |

Commands: start, pause, resume, reset. Start from idle/completed; pause only from
running; resume only from paused; reset only while not running.
All require validated state AND dynamics capability. Buttons do not change
run status optimistically. Failed commands clear results and disable capabilities.
Configuration is sent only on explicit command; local saving does not mutate
a remote system and invalidates stale results. Request generations discard late
responses after disconnect/configuration changes. Timeout is 8 seconds.

Snapshot:
- schema_version: 1; run_id; ISO timestamp; validated boolean;
  status: idle/running/paused/completed/failed.
- stages: stage 1..20; temperature_K; pressure_kPa; x_benzene;
  y_benzene; liquid_holdup_kmol.
- products: distillate_benzene, bottoms_toluene (both molar fractions).
- duties: reboiler_kW, condenser_kW (negative for cooling).
- diagnostics: converged, material_residual, energy_residual (dimensionless,
  nonnegative), property_domain_valid, warnings[], benchmark_deviation nullable.
- history: max 10000 ordered points with time_s, distillate_benzene,
  bottoms_toluene, reboiler_kW, reflux_ratio, tray_holdup_kmol[20].
History holdups are indexed by tray number minus one.

Configuration fields:
feedFlow kmol/h; feedFraction benzene mole fraction; feedCondition enum;
feedTemperature K (ignored for saturated-liquid); feedStage integer 1..20;
refluxRatio L/D; reboilerDuty kW nullable (future dynamic setpoint);
pressure kPa; speed requested wall-clock multiplier.
Do not overspecify steady-state operation with all setpoints simultaneously.

PID/MPC/optimization controls are editing shells. They remain disabled even if
a server advertises those capabilities until dedicated adapters and verified
computational models are implemented. No surrogate candidate is presented as
a rigorous optimum.

Tests mock only the service boundary. No mocked engineering data enter the app.
No authentication/session-management model is included; implement one before
exposing mutable multi-user simulation endpoints publicly.

