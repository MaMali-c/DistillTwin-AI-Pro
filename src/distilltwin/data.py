"""Source transcription: see docs/SOURCES.md. T: K; psat: kPa.
Antoine: log10(P/bar)=A-B/(T+C). No extrapolation.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Component:
    name: str
    antoine: tuple[float, float, float]
    vapor_pressure_range: tuple[float, float]
    latent_parameters: tuple[float, float, float, float] # A kJ/mol, alpha, beta, Tc
    latent_range: tuple[float, float]
    gas_cp: tuple[float, float, float] # J/mol/K at 298.15, 300, 400 K

BENZENE = Component("benzene", (4.72583, 1660.652, -1.461),
                    (333.4, 373.5), (47.41, .1231, .3602, 562.1),
                    (293., 469.), (82.44, 83.02, 113.52))
TOLUENE = Component("toluene", (4.07827, 1343.943, -53.773),
                    (308.52, 384.66), (53.09, .2774, .2774, 591.7),
                    (298., 410.), (103.7, 104.4, 139.9))
COMPONENTS = (BENZENE, TOLUENE)

