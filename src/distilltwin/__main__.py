import json
from dataclasses import asdict
from .thermo import IdealRaoult
p = IdealRaoult()
print(json.dumps({
    "phase": 1,
    "phase2_gate": "HOLD: extend and validate benzene vapor-pressure coverage above 373.5 K",
    "bubble": asdict(p.bubble_point(101.325, (.5, .5))),
    "dew": asdict(p.dew_point(101.325, (.5, .5))),
    "liquid_enthalpy_at_360K_kJ_per_kmol": p.enthalpy(360, (.5,.5), "liquid"),
    "vapor_enthalpy_at_360K_kJ_per_kmol": p.enthalpy(360, (.5,.5), "vapor"),
}, indent=2))

