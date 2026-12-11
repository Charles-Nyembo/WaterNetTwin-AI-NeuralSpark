"""Interventions (validation humaine) et jumeau numérique (état, historique, événements)."""
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.serializers import row
from backend.app.database.session import get_db
from backend.app.models.models import (Intervention, NetworkAsset, OperatorFeedback, SimulationRun,
                                       SimulationScenario, TwinEvent)
from backend.app.schemas.schemas import CommentIn, DecisionIn, ExecuteIn, InterventionIn, TwinEventIn
from backend.app.services import intervention_service as isvc
from backend.app.services import twin_service as twin
from backend.app.services.network_service import get_meta
from backend.app.services.pipeline_service import create_run, execute_run, next_twin_start
from simulation.services import simulator as simsvc

interventions = APIRouter(prefix="/api/interventions", tags=["Interventions"])
twin_router = APIRouter(prefix="/api/digital-twin", tags=["Jumeau numérique"])


def _iv_out(db, iv):
    out = row(iv)
    out["feedback"] = [row(f) for f in db.scalars(select(OperatorFeedback).where(
        OperatorFeedback.intervention_id == iv.id).order_by(OperatorFeedback.id))]
    return out


def _get(db, iid):
    iv = db.get(Intervention, iid)
    if not iv:
        raise HTTPException(404, "Intervention inconnue")
    return iv


@interventions.get("")
def list_interventions(status: str | None = None, db: Session = Depends(get_db)):
    q = select(Intervention).order_by(Intervention.id.desc())
    if status:
        q = q.where(Intervention.status == status)
    return [_iv_out(db, i) for i in db.scalars(q)]


@interventions.get("/{iid}")
def get_intervention(iid: int, db: Session = Depends(get_db)):
    return _iv_out(db, _get(db, iid))


@interventions.post("", status_code=201)
def create(body: InterventionIn, db: Session = Depends(get_db)):
    if not db.get(NetworkAsset, body.asset_id):
        raise HTTPException(404, "Actif inconnu")
    iv = Intervention(asset_id=body.asset_id, intervention_type=body.intervention_type, title=body.title,
                      rationale=body.rationale, anomaly_id=body.anomaly_id, priority=body.priority,
                      status="proposed", source="operator")
    db.add(iv)
    db.flush()
    twin.log_event(db, next_twin_start(db), "intervention_proposed", "operator",
                   {"intervention_id": iv.id, "operator": body.operator}, asset_id=body.asset_id)
    db.commit()
    return _iv_out(db, iv)


@interventions.post("/{iid}/validate")
def validate(iid: int, body: DecisionIn, db: Session = Depends(get_db)):
    """Décision de l'opérateur : accepter (intervention planifiée) ou rejeter, avec commentaire."""
    iv = isvc.decide(db, _get(db, iid), body.decision, body.operator, body.comment)
    return _iv_out(db, iv)


@interventions.post("/{iid}/execute")
def execute(iid: int, body: ExecuteIn, db: Session = Depends(get_db)):
    """Déclare l'intervention réalisée. Son efficacité reste à vérifier par de nouvelles observations."""
    return _iv_out(db, isvc.execute(db, _get(db, iid), body.operator, body.comment))


@interventions.post("/{iid}/verify", status_code=202)
def verify(iid: int, bg: BackgroundTasks, run_async: bool = True, db: Session = Depends(get_db)):
    """Simule une journée de surveillance après intervention ; le jumeau confirme ou non le résultat."""
    iv = _get(db, iid)
    isvc._check(iv, "verify")
    sc = simsvc.Scenario("normal", seed=50000 + iid * 7 + (iv.id or 0))
    r = create_run(db, sc, name=f"Vérification intervention #{iid}", purpose="verification")
    if run_async:
        bg.add_task(execute_run, r.id, iid)
    else:
        execute_run(r.id, iid)
    return {"run_id": r.id, "intervention_id": iid, "status": "queued" if run_async else "completed"}


@interventions.post("/{iid}/comment")
def comment(iid: int, body: CommentIn, db: Session = Depends(get_db)):
    iv = _get(db, iid)
    db.add(OperatorFeedback(intervention_id=iv.id, operator=body.operator, decision="comment", comment=body.comment))
    twin.log_event(db, next_twin_start(db), "operator_comment", "operator",
                   {"intervention_id": iv.id, "comment": body.comment}, asset_id=iv.asset_id)
    db.commit()
    return _iv_out(db, iv)


@twin_router.get("/state")
def state(asset_id: str | None = None, db: Session = Depends(get_db)):
    q = select(NetworkAsset).order_by(NetworkAsset.id)
    if asset_id:
        q = q.where(NetworkAsset.id == asset_id)
    assets = [row(a) for a in db.scalars(q)]
    last = db.scalars(select(SimulationRun).where(SimulationRun.status == "completed")
                      .order_by(SimulationRun.id.desc()).limit(1)).first()
    return {"twin_time": next_twin_start(db).isoformat(), "last_run_id": last.id if last else None,
            "config": get_meta(db, "config"), "assets": assets,
            "note": "L'état du terrain simulé (défauts réels) n'est pas exposé : le jumeau ne le connaît pas."}


@twin_router.get("/history")
def history(asset_id: str | None = None, event_type: str | None = None, limit: int = 200,
            db: Session = Depends(get_db)):
    q = select(TwinEvent).order_by(TwinEvent.id.desc()).limit(min(limit, 2000))
    if asset_id:
        q = q.where(TwinEvent.asset_id == asset_id)
    if event_type:
        q = q.where(TwinEvent.event_type == event_type)
    return [row(e) for e in db.scalars(q)]


@twin_router.post("/events", status_code=201)
def post_event(body: TwinEventIn, db: Session = Depends(get_db)):
    """Événement externe (observation terrain, note opérateur, changement d'état déclaré)."""
    tw = next_twin_start(db)
    if body.asset_id:
        a = db.get(NetworkAsset, body.asset_id)
        if not a:
            raise HTTPException(404, "Actif inconnu")
        x = {"field_note": body.payload} if body.payload else {}
        if body.operational_status == "failed":
            x["failed"] = True
        elif body.operational_status == "isolated":
            x["isolated"] = True
        elif body.operational_status == "suspect":
            x["suspect"] = True
        elif body.operational_status == "normal":
            x.update({"failed": False, "isolated": False, "suspect": None})
        twin.update_asset(db, a, tw, "operator", body.event_type, x=x, payload=body.payload, force_event=True)
    else:
        twin.log_event(db, tw, body.event_type, "operator", body.payload)
    db.commit()
    return {"ok": True, "twin_time": tw.isoformat()}


@twin_router.get("/field-debug", include_in_schema=False)
def field_debug(db: Session = Depends(get_db)):
    """Vérité du terrain simulé (évaluation / jury uniquement)."""
    return {"field": get_meta(db, "field"), "config": get_meta(db, "config")}
