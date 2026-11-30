"""Property API plus numerically verified steady-state MESH endpoint."""
from dataclasses import asdict
from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict
from .thermo import IdealRaoult, DomainError

app = FastAPI(title="DistillTwin — dynamic MESH and process control", version="0.7.0")
package = IdealRaoult()

class EquilibriumRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    pressure_kPa: float
    composition: tuple[float, float]
    calculation: Literal["bubble", "dew"]

@app.get("/health")
def health():
    return {"status": "ok", "phase": 7, "phase2_gate": "NUMERICAL_VERIFICATION_ONLY", "experimental_validation": False}

@app.post("/api/properties/equilibrium")
def equilibrium(request: EquilibriumRequest):
    try:
        fn = package.bubble_point if request.calculation == "bubble" else package.dew_point
        return asdict(fn(request.pressure_kPa, request.composition))
    except DomainError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


# Phase 2 is opt-in by explicit POST, with no shared mutable last-run state.
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from .steady import SolveRequest, solve, ConvergenceError

class StageResponse(BaseModel):
    model_config = ConfigDict(extra='allow', allow_inf_nan=False)
    stage: int
    temperature_K: float
    pressure_kPa: float
    x_benzene: float
    y_benzene: float
    liquid_flow_kmol_h: float
    vapor_flow_kmol_h: float
    liquid_holdup_kmol: None = None

class SteadyResponse(BaseModel):
    model_config = ConfigDict(extra='allow', allow_inf_nan=False)
    schema_version: Literal[1]
    converged: bool
    validated: bool
    validation_scope: Literal['numerical_conservation_only']
    status: Literal['completed']
    stages: list[StageResponse]
    kettle: StageResponse
    diagnostics: dict
    products: dict[str,float]
    duties: dict[str,float]
    warnings: list[str] = []

@app.get('/api/capabilities')
def capabilities():
    return dict(schema_version=1,steady_state=True,dynamics=True,pid=True,mpc=True,optimization=True)

@app.get('/api/simulation/state')
def state():
    raise HTTPException(409,detail='No shared run state. POST /api/steady-state/solve and retain its response in your workspace.')

@app.post('/api/steady-state/solve',response_model=SteadyResponse)
def steady_state(request: SolveRequest):
    try:
        result=solve(request)
        result['warnings']=result['diagnostics']['warnings']
        return result
    except DomainError as exc:
        raise HTTPException(422,detail=dict(code='PROPERTY_DOMAIN',message=str(exc))) from exc
    except ConvergenceError as exc:
        raise HTTPException(422,detail=dict(code='NO_ACCEPTED_SOLUTION',message=str(exc),diagnostics=exc.diagnostics)) from exc

from .dynamic_api import router as dynamic_router
app.include_router(dynamic_router)
from .control_api import router as control_router
app.include_router(control_router)

from .optimization_api import router as optimization_router
app.include_router(optimization_router)

from .validation_api import router as validation_router
app.include_router(validation_router)

# One origin for the packaged production dashboard and API; no CORS needed.
static_path=Path(__file__).resolve().parents[2]/'frontend'/'dist'
if static_path.is_dir():
    app.mount('/',StaticFiles(directory=static_path,html=True),name='dashboard')
