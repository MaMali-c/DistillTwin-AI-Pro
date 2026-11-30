# Steady-state MESH implementation — v0.3

## Scope and status
The implementation solves simultaneous material, equilibrium, summation and
enthalpy balances for 20 ideal trays and a separate equilibrium kettle. It is
rigorous **within the explicitly approximate ideal thermodynamic model**. It is
not an experimentally validated plant model. No CFD, tray efficiency, hydraulic
rating, holdup estimation, dynamics, control or optimization is implemented.
The original Phase 1 `data.py`, `thermo.py` and their tests are unchanged.

## Specifications and degrees of freedom
Tray 1 is the top, tray 20 the bottom. Total condenser/well-mixed reflux drum is
node 0, not an equilibrium stage. Kettle is node 21. L_j leaves downward; V_j
leaves upward. B leaves the kettle. No side draws or heat losses.

Reference assumptions: F=100 kmol/h, benzene z=.5, feed tray 10, top pressure
101.325 kPa, zero pressure drop, saturated liquid feed, R=L0/D=2 and D=50 kmol/h.
R and D are the two independent operating specifications. B=F-D, L0=RD;
product purities and both duties are **outputs**, never additional specifications.
Editable pressure is P_j=P_top+(j-1)ΔP for j=1..21; condenser at P_top.
This is a specified profile, not a hydraulic calculation. Feed is either
saturated liquid at its tray pressure or specified subcooled liquid. Above-bubble
liquid input is rejected; two-phase/vapor feed modes are not implemented.
The GUI's optional reboiler duty is reserved for future dynamics and is never
sent as a steady-state specification. Holdup outputs are null, not guessed.

## Equations
Let x_j and y_j denote benzene mole fractions; the toluene fractions are exactly
1-x_j and 1-y_j, eliminating two summation equations algebraically.
For tray j=1..20 (F_j is zero except at the feed tray):

- Total: L_(j-1)+V_(j+1)+F_j-L_j-V_j=0.
- Benzene: L_(j-1)x_(j-1)+V_(j+1)y_(j+1)+F_j z-L_j x_j-V_j y_j=0.
- Equilibrium: y_j-x_j Psat_B(T_j)/P_j=0 and
  (1-y_j)-(1-x_j)Psat_T(T_j)/P_j=0.
- Energy: L_(j-1)hL_(j-1)+V_(j+1)hV_(j+1)+F_j hF-L_j hL_j-V_j hV_j=0.

For the total condenser, x_D=y_1 and saturated T_C satisfies
x_D Psat_B(T_C)+(1-x_D)Psat_T(T_C)=P_top.
The reflux has composition x_D and enthalpy hC. V1=L0+D follows from the
combined total balances and is independently checked after the solve.
Q_C=(L0+D)hC-V1 hV1 (negative for heat removal).

For the kettle: L20=V21+B; L20 x20=V21 y21+B x21; both VLE equations apply.
Q_R=V21 hV21+B hL21-L20 hL20 (positive for heat addition).
Kettle energy determines its unknown duty, so it is exactly eliminated from
the nonlinear unknowns, not replaced by a constant-flow approximation.
Condenser energy similarly determines Q_C. The drum shares the condenser state.

Unknown vector: 21 sets of (x,y,T,L,V), plus T_C = 106 variables.
Residuals: 100 tray equations, four kettle equations, L21=B, condenser bubble
closure = 106 equations. L21 is the bottoms withdrawal in this notation.
Toluene stage balances follow from total minus benzene and are reported/tested.

## Thermodynamics: explicit extension, not silent extrapolation
The original Phase 1 Antoine interval for benzene (333.4–373.5 K) cannot
cover the reference kettle. The column uses a **separately versioned package**
`ideal-raoult-column-v2`. Its benzene pressure is the saturation-pressure
ancillary published with CoolProp **v7.2.0**; toluene retains the original NIST
Antoine coefficients. It does not splice or extrapolate the old Antoine fit.
Both packages use the same unchanged Phase 1 enthalpy and heat-capacity functions.

Source: https://raw.githubusercontent.com/CoolProp/CoolProp/v7.2.0/dev/fluids/Benzene.json
Official documentation: https://coolprop.org/fluid_properties/fluids/Benzene.html
EOS attribution in that file: Thol-HTHP-2012. This code uses the ancillary only,
not the full Helmholtz EOS. Coefficients are recorded in column_thermo.py.

With θ=1-T/562.02:
Psat[kPa]=4894 exp[(562.02/T) Σ n_i θ^t_i].
The source's ancillary interval is 278.674–562.02 K (upper endpoint excluded
by its stored floating-point limit). Its stated maximum fit error 0.090965%
is against the parent EOS, **not experimental uncertainty or mixture accuracy**.
The application uses the common binary interval 308.52–384.66 K only, and the
Phase 1 caloric range 298.15–400 K. No extrapolation. Pressure remains 1–150 kPa,
but that range does not guarantee a feasible bubble point for every composition.

hL_i(298.15 K)=0; hV_i=latent_i(298.15)+integral CpV_i dT;
hL_i=hV_i-latent_i(T). Ideal mixing; pressure dependence and excess enthalpy
are neglected. See THERMODYNAMICS.md for the derivation and limitations.
The solver returns K, kPa, kmol/h, kJ/kmol and duties in kW. Balance energy
uses kJ/h; divide by 3600 for kW.

## Numerics and acceptance
SciPy bounded trust-region reflective least_squares, numerical Jacobian,
x_scale='jac'. Temperatures normalized by 100 K; flows by F. Residual scales:
F for total/component balances, F*35000 kJ/kmol for tray energy, one for VLE.
35000 is a numerical scale only. Fractions bounded 1e-10..1-1e-10, positive
normalized flows 1e-10..50, temperatures inside property limits. The 50F upper
bound is a numerical guard, never an equipment capacity or flooding criterion.

Initialization uses local bubble points and a linear composition profile; a
flat-composition initialization is tested independently. Initial flow estimates
are constant-flow guesses only; final L and V are independent unknowns.
No homotopy is needed for the tested cases. Global convergence/uniqueness is not
proven. A failed solve says “no accepted solution”, not “physically impossible”.

Acceptance requires optimizer success AND max scaled residual <1e-8,
overall component and condenser material errors/F <1e-8, overall relative
energy error <1e-7, positive internal flows, valid domains and Q_R>0, Q_C<0.
Overall energy denominator is max of absolute FhF, QR, QC, DhD, BhB and 1 kJ/h.
The diagnostics expose raw stage residuals as well as scaled residuals.
Kettle energy residual zero is an exact duty elimination, explicitly labelled.
Independent tests reconstruct every tray's component and energy balance from
returned streams and re-evaluate VLE, condenser/kettle and overall balances.
SciPy exposes nfev/njev, not accepted-iteration count: iteration_count is null,
with an explanatory note; function evaluations are not relabelled iterations.

## Validation boundaries
The 30 original tests remain. Additional checks compare benzene pressure with
the original NIST Antoine over its overlap (<1% criterion), normal boiling
point (0.2 K criterion), full-composition bubble/dew closure and unchanged
caloric values. These are property comparisons and numerical verification,
not independent full-column validation. Existing caloric comparisons are limited
checkpoints, not error bounds over the full operating envelope.

A relevant experimental paper was located: Klara et al., J. Chem. Eng. Data
32 (1987), 143–147, https://doi.org/10.1021/je00048a004 . The full table could
not be retrieved reliably in this session, so no purported experimental
benchmark was transcribed from ambiguous search snippets. Binary experimental
validation remains open. No HYSYS data were supplied; no direct HYSYS comparison
or superiority claim is made. No statistical uncertainty interval is available.
Dynamic/control/optimization development gates remain closed.

## API and execution
POST /api/steady-state/solve accepts config/steady_reference.json and returns
an accepted result or HTTP 422 with schema/domain/convergence details. No failed
candidate is returned as engineering state. /api/capabilities advertises only
steady-state; /health and the original property endpoint remain available.
No shared mutable last-run state: /api/simulation/state returns HTTP 409; each
client retains its own explicit solve response. Reloading the browser clears it.
`validated:true` is a legacy UI contract field scoped by
`validation_scope: numerical_conservation_only`; the interface says numerically
verified. It must never be interpreted as experimental/industrial validation.

The production frontend is served by FastAPI from frontend/dist, using one
origin. Development Vite proxies /api and /health to port 8000. A static-only
Python HTTP server cannot run calculations. Use the commands in README.md.
