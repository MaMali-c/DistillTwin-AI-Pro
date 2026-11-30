> Historical phase document. Current implementation and revised property scope: [STEADY_STATE.md](STEADY_STATE.md).

# Thermodynamic model specification

## Scope and units
Binary ideal liquid / ideal vapor; no reaction, excess enthalpy, fugacity,
Poynting factor, or pressure correction to enthalpy. Component order:
benzene, toluene. Temperatures K, pressures kPa, flows kmol/h, molar enthalpy
kJ/kmol, heat capacities kJ/(kmol K). J/(mol K) is numerically equal to
kJ/(kmol K). Divide flow × molar enthalpy by 3600 to obtain kW.
No automatic composition normalization or extrapolation.

The pressure scope 1–150 kPa is an explicit engineering restriction, NOT an
empirically established accuracy envelope. Available temperature ranges further
restrict feasible roots. The reference column cannot yet be solved over all
compositions. Pure toluene is supported to 384.66 K; any nonzero benzene
requires its correlation, so binary calculations stop at 373.5 K.

## Equilibrium
Antoine: P_sat[kPa] = 100 × 10^(A − B/(T+C)), with coefficients in data.py.
K_i = P_sat_i/P. Bubble solve: sum(x_i K_i) − 1 = 0, y_i=x_i K_i.
Dew solve: sum(y_i/K_i) − 1 = 0, x_i=y_i/K_i.
Bracket is the intersection of active-component data ranges. A missing bracket
raises DomainError; no fallback guess is returned. Pure-component endpoints
use the active component's range only.

Monotone scalar equations use bounded bisection (at most 200 iterations).
This is a deliberate dependency-free scalar algorithm, not a substitute for
a future nonlinear MESH solver. Default temperature tolerance 1e-10 K;
returned dimensionless closure residual <=1e-11. Inputs must sum to one within
1e-10. Raw output closure is retained. Requested tolerance must be 1e-12–1e-5 K.

## Caloric model and reference
Vapor Cp is piecewise-linear interpolation of sourced ideal-gas values at
298.15, 300 and 400 K; no extrapolation. Integrate each segment analytically
using its trapezoidal area. This interpolation is our approximation, not a
published continuous correlation.

Lambda_i(T)=1000 A exp(−alpha T/Tc)(1−T/Tc)^beta.
Use the published saturation latent-heat fits within their ranges.
hV_i(T)=Lambda_i(298.15)+integral[298.15,T] CpV_i dT.
hL_i(T)=hV_i(T)−Lambda_i(T).
CpL_i=CpV_i−dLambda_i/dT.
dLambda/dT=Lambda[−alpha/Tc−beta/(Tc−T)].
Thus hL_i(298.15)=0 for BOTH components, hV−hL=Lambda,
and dh/dT equals the implemented Cp. Mixture h=sum(z_i h_i);
mixture Cp uses the same phase composition.

This is a consistent **low-pressure caloric approximation**: saturation
enthalpy differences are combined with ideal-gas Cp and pressure-independent
liquid enthalpy. Real-vapor departure enthalpy and liquid pressure/saturation-path
corrections are neglected. It is not an exact EOS-consistent thermodynamic
potential, and no exact Clapeyron consistency is claimed for separate empirical
vapor-pressure and latent-heat fits. Liquid Cp is derived, not directly fitted.
Entire caloric API is restricted to 298.15–400 K. It does not infer phase stability.
Caller explicitly chooses phase; metastable pure-liquid reference properties
can appear in mixture calculations.

## Verification versus validation
Algebraic identities and round trips verify software. Normal boiling points,
alternative Antoine overlap, and separately sourced calorimetry provide limited
property comparisons. Latent heat evaluated at the same compilation's boiling
point is only a consistency check. Separate references may share underlying
data; these are not blind independent experiments.

Acceptance limits are engineering test criteria, NOT measurement uncertainties:
0.2% normal-boiling pressure, 1% alternate vapor pressure, 2% independent Cp
and latent heat; same-source latent checkpoints 0.5%. The code does not claim
accuracy at those limits across the full domain. No statistical uncertainty
interval is estimated. Broader liquid Cp and binary experimental VLE validation
remain required. Stage, total-column material/energy, dynamic, integration
step-size, control, optimization and HYSYS comparisons have not been performed.

## Extension interface
PropertyPackage is a Python Protocol with bubble_point, dew_point, enthalpy and
heat_capacity methods. A future gamma–phi package must add documented parameter
sets, fugacity/activity expressions and consistent excess/departure enthalpies,
with its own domain and validation status. No arbitrary activity coefficients
are present.

