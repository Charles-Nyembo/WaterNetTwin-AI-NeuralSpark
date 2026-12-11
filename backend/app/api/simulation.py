from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.serializers import row
from backend.app.database.session import get_db
from backend.app.models.models import Anomaly, SimulationRun, SimulationScenario
from backend.app.schemas.schemas import RunRequest, ScenarioIn
from backend.app.services.pipeline_service import create_run, execute_run
from simulation.services import simulator as simsvc

router = APIRouter(prefix="/api/simulation", tags=["Simulation"])


def _scenario(s: ScenarioIn) -> simsvc.Scenario:
    d = s.model_dump(exclude_none=True)
    d.pop("name", None)
    if "seed" not in d:
        import random
        d["seed"] = random.randint(1, 10**6)
    return simsvc.Scenario.from_dict(d)


@router.post("/scenarios")
def create_scenario(s: ScenarioIn, db: Session = Depends(get_db)):
    sc = _scenario(s)
    obj = SimulationScenario(name=s.name or sc.label(), scenario_type=sc.scenario_type, params=sc.to_dict(),
                             seed=sc.seed, duration_h=sc.duration_h, is_template=True)
    db.add(obj)
    db.commit()
    return row(obj)


@router.get("/scenarios")
def list_scenarios(templates_only: bool = True, db: Session = Depends(get_db)):
    q = select(SimulationScenario).order_by(SimulationScenario.id)
    if templates_only:
        q = q.where(SimulationScenario.is_template.is_(True))
    return [row(s) for s in db.scalars(q)]


@router.post("/run", status_code=202)
def run(req: RunRequest, bg: BackgroundTasks, db: Session = Depends(get_db)):
    """Lance une journée simulée (WNTR) et toute la chaîne jumeau + IA. Opération longue :
    renvoie immédiatement le run (statut queued) ; interroger GET /runs/{id}."""
    if req.scenario_id is not None:
        s = db.get(SimulationScenario, req.scenario_id)
        if not s:
            raise HTTPException(404, "Scénario inconnu")
        r = create_run(db, simsvc.Scenario.from_dict(s.params), scenario_id=s.id)
    else:
        sc = _scenario(req.scenario)
        r = create_run(db, sc, name=req.scenario.name)
    if req.run_async:
        bg.add_task(execute_run, r.id)
    else:
        execute_run(r.id)
        db.refresh(r)
    return _run_out(db, r)


def _run_out(db, r: SimulationRun, full=False):
    out = row(r, exclude=() if full else ("series",))
    s = db.get(SimulationScenario, r.scenario_id)
    out["scenario"] = row(s)
    out["anomalies"] = [row(a) for a in db.scalars(select(Anomaly).where(Anomaly.run_id == r.id))]
    return out


@router.get("/runs")
def runs(limit: int = 50, db: Session = Depends(get_db)):
    q = select(SimulationRun).order_by(SimulationRun.id.desc()).limit(min(limit, 500))
    return [_run_out(db, r) for r in db.scalars(q)]


@router.get("/runs/{run_id}")
def run_detail(run_id: int, include_series: bool = True, db: Session = Depends(get_db)):
    r = db.get(SimulationRun, run_id)
    if not r:
        raise HTTPException(404, "Run inconnu")
    return _run_out(db, r, full=include_series)
