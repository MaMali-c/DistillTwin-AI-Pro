"""Ideal low-pressure model. Public units K, kPa, kJ/kmol, kJ/(kmol K).
Component order is always benzene, toluene. See docs/THERMODYNAMICS.md.
"""
from dataclasses import dataclass
from math import exp, isfinite
from typing import Protocol
from .data import COMPONENTS, Component

T_REF = 298.15

class DomainError(ValueError):
    """Requested state lies outside the explicitly supported model domain."""

def finite(value, label):
    if isinstance(value, bool):
        raise DomainError(f"{label} must be a finite real number")
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise DomainError(f"{label} must be a finite real number") from exc
    if not isfinite(result):
        raise DomainError(f"{label} must be finite")
    return result

def temperature(t, limits):
    t = finite(t, "temperature_K")
    if not limits[0] <= t <= limits[1]:
        raise DomainError(f"temperature {t} K outside {limits}; extrapolation disabled")
    return t

def composition(z):
    try:
        values = tuple(finite(v, "mole fraction") for v in z)
    except TypeError as exc:
        raise DomainError("composition must contain two mole fractions") from exc
    if len(values) != 2 or any(v < 0 or v > 1 for v in values):
        raise DomainError("two mole fractions in [0,1] required")
    if abs(sum(values)-1) > 1e-10:
        raise DomainError("mole fractions must sum to one; no automatic normalization")
    return values

def pressure(p):
    p = finite(p, "pressure_kPa")
    # Engineering scope, not a documented accuracy guarantee.
    if not 1 <= p <= 150:
        raise DomainError("ideal-model pressure scope is 1–150 kPa")
    return p

def psat(component: Component, t):
    t = temperature(t, component.vapor_pressure_range)
    a, b, c = component.antoine
    return 100 * 10**(a-b/(t+c))

def latent_heat(component: Component, t):
    t = temperature(t, component.latent_range)
    a, alpha, beta, tc = component.latent_parameters
    tr = t/tc
    return 1000*a*exp(-alpha*tr)*(1-tr)**beta

def latent_derivative(component, t):
    h = latent_heat(component, t)
    _, alpha, beta, tc = component.latent_parameters
    return h*(-alpha/tc-beta/(tc-t))

def cp_vapor(component, t):
    t = temperature(t, (T_REF, 400.))
    knots = (T_REF, 300., 400.)
    j = 0 if t <= 300 else 1
    lo, hi = knots[j:j+2]
    c0, c1 = component.gas_cp[j:j+2]
    return c0+(c1-c0)*(t-lo)/(hi-lo)

def vapor_sensible(component, t):
    t = temperature(t, (T_REF, 400.))
    total = 0.
    for lo, hi in ((T_REF, 300.), (300., 400.)):
        end = min(t, hi)
        if end > lo:
            total += .5*(cp_vapor(component, lo)+cp_vapor(component, end))*(end-lo)
    return total

def pure_enthalpy(component, t, phase):
    # Single shared reference: hL_i(298.15 K)=0.
    hv = latent_heat(component, T_REF)+vapor_sensible(component, t)
    if phase == "vapor":
        return hv
    if phase == "liquid":
        return hv-latent_heat(component, t)
    raise DomainError("phase must be liquid or vapor")

def pure_cp(component, t, phase):
    cv = cp_vapor(component, t)
    if phase == "vapor":
        return cv
    if phase == "liquid":
        return cv-latent_derivative(component, t)
    raise DomainError("phase must be liquid or vapor")

@dataclass(frozen=True)
class Equilibrium:
    temperature_K: float
    pressure_kPa: float
    liquid: tuple[float, float]
    vapor: tuple[float, float]
    residual: float
    iterations: int
    model: str = "ideal-raoult-v1"
    validation_status: str = "numerically_verified_not_binary_experimentally_validated"

class PropertyPackage(Protocol):
    """Future gamma–phi implementations must retain units and error semantics."""
    def bubble_point(self, p, x) -> Equilibrium: ...
    def dew_point(self, p, y) -> Equilibrium: ...
    def enthalpy(self, t, z, phase) -> float: ...
    def heat_capacity(self, t, z, phase) -> float: ...

class IdealRaoult:
    def _limits(self, z):
        active = [c.vapor_pressure_range for c, zi in zip(COMPONENTS, z) if zi > 0]
        return max(a for a, _ in active), min(b for _, b in active)

    def _weights(self, t, p, z, dew):
        return tuple(0. if zi == 0 else
                     zi*p/psat(c, t) if dew else zi*psat(c, t)/p
                     for c, zi in zip(COMPONENTS, z))

    def _solve(self, p, z, dew, tolerance):
        p, z = pressure(p), composition(z)
        tol = finite(tolerance, "tolerance_K")
        if not 1e-12 <= tol <= 1e-5:
            raise DomainError("temperature tolerance must be 1e-12 to 1e-5 K")
        lo, hi = self._limits(z)
        def f(t):
            return sum(self._weights(t, p, z, dew))-1
        flo, fhi = f(lo), f(hi)
        if flo*fhi > 0:
            raise DomainError(f"no root in supported temperature interval [{lo}, {hi}] K")
        iteration = 0
        if abs(flo) <= 1e-14:
            root = lo
        elif abs(fhi) <= 1e-14:
            root = hi
        else:
            for iteration in range(1, 201):
                root = (lo+hi)/2
                fr = f(root)
                if abs(fr) < 1e-14 or (hi-lo <= tol and abs(fr) <= 1e-11):
                    break
                if flo*fr > 0:
                    lo, flo = root, fr
                else:
                    hi = root
            else:
                raise RuntimeError("bisection failed to converge")
        residual = f(root)
        if abs(residual) > 1e-11:
            raise RuntimeError("equilibrium residual gate failed")
        other = self._weights(root, p, z, dew)
        # Preserve residual; never hide it by normalizing compositions.
        return Equilibrium(root, p, other if dew else z,
                           z if dew else other, residual, iteration)

    def bubble_point(self, p, x, tolerance_K=1e-10):
        return self._solve(p, x, False, tolerance_K)

    def dew_point(self, p, y, tolerance_K=1e-10):
        return self._solve(p, y, True, tolerance_K)

    def enthalpy(self, t, z, phase):
        z = composition(z)
        return sum(zi*pure_enthalpy(c, t, phase) for c, zi in zip(COMPONENTS, z))

    def heat_capacity(self, t, z, phase):
        z = composition(z)
        return sum(zi*pure_cp(c, t, phase) for c, zi in zip(COMPONENTS, z))

