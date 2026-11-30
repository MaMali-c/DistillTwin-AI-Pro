# Dynamic MESH model, v0.4

## Scope and scientific status
A reduced stiff ODE implements genuine material **and internal-energy** storage
for 20 equilibrium trays, a well-mixed reflux drum, and an equilibrium kettle.
The total condenser has no separate storage; all condensed liquid enters the
drum. Stage numbering is unchanged: drum 0, trays 1–20 top-to-bottom, kettle 21.
This is not a sequence of independent steady solves. The steady solver runs
once per initialization; transient RHS evaluations do not call it.

Numerical verification does not establish experimental validity. The model is
appropriate for investigating the consequences of its stated assumptions, not
for predicting plant operating limits or claiming calibrated residence times.
No PID, MPC, optimization, CFD, vapor pressure dynamics, metal thermal storage,
finite condenser UA, actual weir geometry or tray efficiency is implemented.

## Explicit illustrative assumptions
Every value below is editable in Dynamic Simulation → assumptions and in API:

| Assumption | Default | Meaning |
|---|---:|---|
| Tray liquid holdup | 0.5 kmol each | Assumed, not measured |
| Drum / kettle holdup | 5 / 5 kmol | Assumed inventories |
| Liquid hydraulic time constant | 10 s | Local linearization, not a fitted weir law |
| Constant liquid molar volume | 0.1 m³/kmol | Illustrative incompressible approximation |
| Lower inventory limit | 0.1 × initial | Illustrative cutoff, not dryout rating |
| Upper inventory limit | 3 × initial | Illustrative cutoff, not flooding rating |
| Maximum stream flow | 5000 kmol/h | Illustrative limit, not equipment capacity |
| Maximum absolute duty | 10000 kW | Illustrative limit, not exchanger rating |
| Pressure | Imported fixed profile | No pressure-control dynamics |
| Vapor holdup / energy | Neglected | Quasi-steady vapor phase |

The hydraulic closure for trays is
L_j = L_j,ss + (M_j − M_j,0) × 3600/τ_L, with L in kmol/h and τ in seconds.
The intercept is taken from the accepted steady model, not an arbitrary extra
parameter. Choosing M_j,0 makes that accepted solution satisfy the hydraulic
law exactly; its compositions, flows and duties are not altered. Negative flows
are rejected rather than clipped. No vapor-flow correction to the liquid
hydraulics is assumed without data. Sensitivity runs vary inventories and τ.

## Independent manipulated variables
Dynamic inputs: feed flow F, benzene fraction zF, liquid feed thermal condition,
reflux flow L0, reboiler heat QR, distillate D, bottoms B. Pressure and feed stage
remain fixed throughout a session. R=L0/D is a **derived** displayed ratio.
Condenser duty is an algebraic output maintaining a saturated total-condensation
boundary condition; it is not an additional manipulated input. Product purities
are outputs. No hidden level controllers alter D or B. F≠D+B therefore causes
real total accumulation. Even when F=D+B, drum/kettle inventories can redistribute
and hit limits. A feasible new steady state is not guaranteed in open loop.

## State and algebraic reduction
For each of 22 liquid-containing nodes, integrate M_j (kmol) and N_j=M_j x_j
(kmol benzene). The 44 stored states are normalized by their initial holdups.
Three additional scaled quadrature states integrate external total-mole,
benzene-mole and energy fluxes for independent cumulative conservation checks.
All derivatives are converted from hourly fluxes to per-second rates.

At specified P_j, solve the bubble equation
x_j Psat_B(T_j)+(1−x_j) Psat_T(T_j)=P_j.
Then y_j=x_j Psat_B/P_j and the complementary fractions are 1−x_j, 1−y_j.
The exact existing column-v2 pressure and Phase-1 enthalpy functions are reused.
Each bubble root uses bracketed Brent solving over 308.52–384.66 K, xtol=1e-10 K.
This common interval can reject otherwise plausible high-pressure conditions.

Liquid internal energy is **U_j=M_j u_j**, where
u_j=hL(T_j,x_j)−P_j vL (kPa·m³/kmol = kJ/kmol).
A fixed equipment control volume is assumed, with zero shaft/boundary work,
neglected vapor storage and negligible kinetic/potential energies. Incoming and
outgoing flows carry enthalpy (including flow work). Liquid displacement changes
the modeled liquid contribution to U. Vapor displacement/storage is omitted,
not claimed exactly resolved. Pressure-independent caloric properties and
constant volume are an explicit low-pressure approximation, not a full EOS.

Since T is constrained by bubble equilibrium, u=u(x,P). Define
b_j=du_j/dx_j and a_j=u_j−x_j b_j. At fixed P and vL:

    dU_j/dt = a_j dM_j/dt + b_j dN_j/dt.

Compute dT/dx analytically from the bubble equation:

    dT/dx = −(Psat_B−Psat_T) / [x dPsat_B/dT+(1−x)dPsat_T/dT]
    b = hL_B−hL_T + CpL_mix dT/dx.

Both pressure derivatives are analytic derivatives of the sourced correlations.
A centered directional finite-difference test independently verifies dU/dt.
Enthalpy accumulation has **not** been silently substituted for internal energy.

Material equations on tray j:

    dM_j/dt = (L_(j−1)+V_(j+1)+F_j−L_j−V_j)/3600
    dN_j/dt = (L_(j−1)x_(j−1)+V_(j+1)y_(j+1)+F_j zF−L_j x_j−V_j y_j)/3600

Energy flux (kJ/h):

    E_j = L_(j−1)hL_(j−1)+V_(j+1)hV_(j+1)+F_j hF−L_j hL_j−V_j hV_j+Q_j
    E_j = a_j (3600 dM_j/dt)+b_j (3600 dN_j/dt).

For each tray and kettle these equations are linear in the vapor flows. The
coefficient of outgoing V_j is hV_j−a_j−b_j y_j, and the incoming V_(j+1)
coefficient is its negative using the incoming enthalpy/composition. The resulting
upper-bidiagonal 21×21 system is solved by back substitution, starting at the
kettle with QR specified. A near-zero denominator (<1 kJ/kmol), nonpositive vapor
flow or excessive algebraic residual stops the solve. Constant molar overflow
is never imposed; vapor and liquid flows vary across stages and with time.

Drum: dM0/dt=(V1−L0−D)/3600 and dN0/dt=(V1 y1−(L0+D)x0)/3600.
Its saturated liquid temperature follows x0, which need not equal incoming y1
during a transient. Qc is calculated from the drum energy equation. The combined
zero-storage total condenser plus drum may therefore have composition dynamics.
An exchanger thermal response or finite cooling-water capacity is not resolved.

## Integration, events and acceptance
SciPy BDF (default) or Radau integrates this **reduced ODE**, not an unreduced DAE.
Defaults rtol=1e-7, atol=1e-9 on normalized states; maximum internal step 2 s.
Reporting checkpoints default to 5 s; every scheduled event is an exact separate
integration boundary. The pre-event controls are held over the left interval,
then new controls are applied at the boundary and algebraic variables updated.
No interpolation smooths away an input step. Conflicting same-variable/same-time
steps are rejected. No requests may rewrite recorded history.

Integration restarts at predetermined reporting checkpoints/events. This is a
performance/accuracy tradeoff documented and tested by step/tolerance/method
sensitivity. Checkpoint spacing is a numerical setting; rendering and playback
speed do not change it. Newton trial states violating physical domains fail
conservatively instead of being clipped. Thus a rejected numerical trajectory
is not proof that all mathematical trajectories are infeasible.

Continuous terminal event: lower/upper inventory margin crossing. The candidate
interval is rejected on an event; its located crossing time is included in the
error, while the last fully accepted checkpoint is retained. Composition,
property range, positive flow, duty and algebraic checks run on every RHS call.
A failed candidate is never labelled accepted or shown as a new result.

Acceptance: instantaneous energy residual / max(F×35000,1) <1e-8;
VLE bubble residual <1e-9; cumulative material/component and energy relative
errors <1e-5, plus physical-domain checks. Material normalization uses initial
total inventory; energy uses max(abs(initial U)/35000,1) in the scaled check.
The cumulative energy integral uses external enthalpy flux + QR + QC, consistent
with total stored U. Toluene accumulation is total minus benzene accumulation.
The 35000 scaling constant is numerical only, not substituted thermodynamics.

## Session architecture and performance
Each session owns its trajectory, schedule, status, worker, lock and history.
Four sessions maximum, 1000 recorded full frames per session, 100 events per
session, maximum duration 86400 s. Older history is discarded with an explicit
counter; cumulative conservation integrals still cover the full simulation.
Exports contain the retained window, not silently fabricated complete history.
Sessions idle to the client for 1800 s expire on lookup/capacity cleanup.
Sessions are in-memory and do not survive server restart. Use **one Uvicorn
worker**. IDs are unguessable tokens but not a public-deployment authentication
system; the documented server binds to localhost.

A worker integrates one fixed checkpoint under a session lock. Pause takes
effect at that checkpoint; no partially integrated state is committed. Resume
continues from exactly that state; reset reconstructs the original accepted
steady initialization with the saved schedule. Stop requires reset before
starting again. Manual event additions are retained on reset for reproducibility.
Integration failures remain inspectable and resettable. DELETE releases a session.

Speed controls only wall-clock pacing between checkpoints; internal step sizes,
tolerances, schedules and physical time do not depend on it. Computation can be
slower than requested pacing. Frontend polls at 1.5 s while running; no integration
is triggered by GET. Frame inspection uses recorded time, not backward integration.
At most three comparison traces are retained in the browser. Profiling records
RHS evaluations/time and integrator nfev/njev/nlu; these are not renamed iterations.

## Verification and external validation
Tests cover undisturbed 300-s hold, every balance, directional energy derivative,
VLE, bounds, four disturbances, off-grid events, reproducibility, BDF/Radau,
step/tolerance sensitivity, assumptions sensitivity, pause/resume/reset/speed,
session isolation/capacity, API/export and frontend live/replay synchronization.
Scripts/dynamic_scenarios.py saves real 300-s scenarios plus sensitivity reports.
No settling-time or new-steady-state claim is inferred from a finite trajectory.

Primary methodological reference inspected:
https://skoge.folk.ntnu.no/book/matlab_m/cola/cola.html . Skogestad's Column A
also illustrates fixed-pressure, negligible-vapor-holdup and linearized liquid
inventory dynamics, but uses different stages and constant-relative-volatility/
constant-molar-flow assumptions. It is **not** a matching numerical benchmark
for this benzene–toluene variable-enthalpy model. No experimental dynamic data
or controlled HYSYS result was provided. External dynamic model validation
remains outstanding; no experimental accuracy or HYSYS superiority is claimed.
SciPy integrator reference: https://docs.scipy.org/doc/scipy/reference/generated/scipy.integrate.solve_ivp.html
