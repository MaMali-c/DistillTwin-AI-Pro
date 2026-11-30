> Historical phase document. Current implementation and revised property scope: [STEADY_STATE.md](STEADY_STATE.md).

# Phase 2 engineering specification — implementation gated

## Topology and degrees of freedom
One continuous column, 20 theoretical trays, top tray 1 and bottom tray 20.
Condenser/drum is node 0 (not an equilibrium tray); equilibrium kettle is node 21.
L_j flows downward from j; V_j upward from j. L_0 is reflux, V_21 boilup.
20 trays plus kettle represent 21 equilibrium stages, NOT 20 including kettle.
Binary compositions eliminate summation equations via x_T=1−x_B and y_T=1−y_B.

Feed F=100 kmol/h, z_B=.5, top P=101.325 kPa and reflux ratio R=2
are the user's initial assumptions. Additional editable assumptions in
config/reference_case.json: feed tray 10; saturated liquid feed at its stage
pressure; D=50 kmol/h; zero pressure drop; zero heat losses;
saturated condenser liquid, no subcooling. These are specifications, not results.
Prescribing R and D supplies the two operating specifications; duties are
unknown outputs. Do not simultaneously impose both duties or both purities.
When duty becomes a decision variable, replace an operating specification.

P_j=P_top+(j−1) deltaP for j=1..21; condenser at P_top.
The positive-drop alternative is a sensitivity case, not a hydraulic solution.
Pure Raoult model must be assessed again if pressure is changed.

## Tray equations
For each tray j and component i:
0=L_(j−1)x_(j−1,i)+V_(j+1)y_(j+1,i)+F_j z_i−L_j x_(j,i)−V_j y_(j,i).
Total material is the sum over components.
0=y_(j,i)−K_i(T_j,P_j)x_(j,i).
0=L_(j−1)hL_(j−1)+V_(j+1)hV_(j+1)+F_j hF−L_j hL_j−V_j hV_j.
Use kJ/h throughout these equations. Feed is zero off the feed tray.
Each binary tray has five unknowns T,x_B,y_B,L,V and five residuals:
total material, benzene material, two equilibrium residuals, energy.
No constant molar overflow assumption is permitted.

## Total condenser and drum
V_1=L_0+D; V_1 y_(1,i)=(L_0+D)x_(D,i).
L_0=R D. Saturated outlet: sum_i x_Di P_sat_i(T_C)/P_C=1.
Q_C=(L_0+D)hL_D−V_1 hV_1; Q_C<0 means cooling.
No y_D=K x_D equilibrium is imposed on this total condenser.
Drum is well mixed and shares the condenser liquid state in steady state.

## Equilibrium kettle
L_20=V_21+B.
L_20 x_(20,i)=V_21 y_(21,i)+B x_(21,i).
y_(21,i)=K_i(T_21,P_21)x_(21,i).
Q_R=V_21 hV_21+B hL_21−L_20 hL_20; Q_R>0 adds heat.
Bottoms composition equals kettle liquid composition.

## Numerical design
Use SciPy bounded least_squares or a suitable sparse root/continuation solver.
Positive flows, x/y in [0,1], T within ALL required property domains.
Scale material residuals by F and energy by F×35000 kJ/kmol.
The enthalpy scale is a numerical scale only, never a substituted property.
Record raw and scaled residuals, evaluations and termination message.

Initialize with bounded monotonic composition guesses and local bubble points,
then continuation in reflux/feed/specifications. Initial guesses are not output
profiles and must not be labeled operating results.
Accept only solver success AND max scaled residual <1e-8 AND feasible states,
composition sums, component balances and domain checks.
Global relative total/component mass error <=1e-8.
Global energy residual |FhF+QR+QC−DhD−BhB| divided by
max(|FhF|,|QR|,|QC|,|DhD|,|BhB|,1 kJ/h) <=1e-7.
Reject negative or vanishing required internal flows and underspecified cases.

## Dynamic model prerequisites (Phase 3, not implemented)
Provisional liquid holdups: .5 kmol per tray, 5 kmol drum, 5 kmol kettle.
They are editable placeholders requiring geometry or measurement, not calibrated
hydraulics. No tray diameter, weir dimensions, discharge coefficients or vapor
holdup are invented. Establish a liquid-flow/holdup closure, density model,
volume geometry and vapor-flow/pressure closure before dynamic implementation.

States must account for d(M x_i)/dt and dU/dt, with algebraic VLE and
consistent M,T,composition recovery. H=U+PV; do not silently substitute
enthalpy accumulation for internal energy without a documented reduction.
Specify heat capacities of metal only if data are available.
Start from a physically accepted steady state; no initial operating state yet.
Test no-disturbance equilibrium, integrated component/energy conservation,
tolerance/step sensitivity, disturbance reproducibility and solver failures.
BDF/Radau only after a valid reduced ODE derivation; otherwise use a DAE solver.

## Required sensitivity runs
Config includes feed-stage 8/10/12, reflux 1.5/2/3, D 45/50/55,
per-stage pressure drop 0/.2/.5 kPa and holdup factors .5/1/2.
These are queued study designs, not executed column results.
Property pressure sensitivity and root-tolerance sensitivity are tested now.
Revalidate every case and flag domain failures; never silently clamp.

## Gate to Phase 2
HOLD: extend benzene vapor pressure past 373.5 K using a traceable
validated source covering toluene-rich bottoms; validate binary VLE and
caloric model over the operating envelope. Do not bridge missing ranges
with an undocumented fit. Full column benchmarking is a later independent gate.

