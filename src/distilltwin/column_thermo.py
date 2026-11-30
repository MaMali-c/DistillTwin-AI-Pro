"""Versioned column property extension; Phase 1 IdealRaoult remains unchanged.
Benzene: CoolProp 7.2.0 ancillary to Thol EOS; toluene: existing NIST Antoine.
Caloric model is inherited without modification. See docs/STEADY_STATE.md.
"""
from math import exp
from dataclasses import replace
from .thermo import IdealRaoult, psat, temperature
from .data import COMPONENTS

MODEL = 'ideal-raoult-column-v2'
LIMITS = (308.52, 384.66)
N = (.005561906558935796, -.08662136922915314, -6.964182734154488,
     1.1249288132278856, -3.961859460597414, -13.106880507410812)
POWERS = (.037, .505, 1.014, 1.469, 3.711, 12.647)

def benzene_pressure(t):
    t = temperature(t, (278.674, 562.0199999999986))
    theta = 1-t/562.02
    return 4894*exp(562.02/t*sum(n*theta**p for n,p in zip(N, POWERS)))

class ColumnProperties(IdealRaoult):
    def _solve(self, p, z, dew, tolerance):
        return replace(super()._solve(p,z,dew,tolerance), model=MODEL)
    def vapor_pressures(self, t):
        temperature(t, LIMITS)
        return (benzene_pressure(t), psat(COMPONENTS[1],t))
    def _limits(self,z):
        return LIMITS
    def _weights(self,t,p,z,dew):
        return tuple(zi*p/pi if dew else zi*pi/p for zi,pi in zip(z,self.vapor_pressures(t)))
