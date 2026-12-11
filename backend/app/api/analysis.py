"""Surveillance, anomalies, localisation, maintenance, évaluation, tableau de bord."""
import json
from pathlib import Path

import numpy as np
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ai.detection.residuals import compute_residuals
from ai.maintenance.interventions import compare_interventions
from backend.app.api.serializers import row
from backend.app.database.session import get_db
from backend.app.models.models import (Anomaly, Intervention, LeakCandidate, MaintenanceRisk, NetworkAsset,
                                       NetworkNode, NetworkPipe, Sensor, SensorReading, SimulationRun)
from backend.app.schemas.schemas import DetectRequest, LocalizeRequest, PriorityParams, SimulateInterventionRequest
from backend.app.services.ai_service import get_ai
from backend.app.services.network_service import get_meta

ROOT = Path(__file__).resolve().parents[3]
monitoring = APIRouter(prefix="/api/monitoring", tags=["Surveillance"])
anomalies = APIRouter(prefix="/api/anomalies", tags=["Anomalies"])
leaks = APIRouter(prefix="/api/leaks", tags=["Localisation"])
maintenance = APIRouter(prefix="/api/maintenance", tags=["Maintenance"])
evaluation = APIRouter(prefix="/api", tags=["Évaluation / tableau de bord"])


def _last_run(db, completed=True):
    q = select(SimulationRun).order_by(SimulationRun.id.desc())
    if completed:
        q = q.where(SimulationRun.status == "completed")
    return db.scalars(q.limit(1)).first()


@monitoring.get("/current")
def current(db: Session = Depends(get_db)):
    """Dernières valeurs validées de chaque capteur, prédiction du jumeau et résidu."""
    r = _last_run(db)
    if not r:
        return {"run_id": None, "sensors": []}
    obs, tw = r.series["observed"], r.series["twin"]
    out = []
    for s in db.scalars(select(Sensor).order_by(Sensor.id)):
        o = next((v for v in reversed(obs.get(s.id, [])) if v is not None), None)
        t = tw.get(s.id, [None])[-1]
        out.append({"sensor_id": s.id, "asset_id": s.asset_id, "measurement_type": s.measurement_type, "unit": s.unit,
                    "health": s.health, "observed": o, "twin": t,
                    "residual": None if o is None or t is None else round(o - t, 4)})
    return {"run_id": r.id, "timestamp": r.series["timestamps"][-1], "sensors": out}


@monitoring.get("/history")
def history(sensor_id: str, run_id: int | None = None, limit_runs: int = 7, db: Session = Depends(get_db)):
    """Série temporelle d'un capteur : observations (perturbées / imputées), vérité simulée et jumeau."""
    if not db.get(Sensor, sensor_id):
        raise HTTPException(404, "Capteur inconnu")
    runs = [db.get(SimulationRun, run_id)] if run_id else list(db.scalars(
        select(SimulationRun).where(SimulationRun.status == "completed").order_by(SimulationRun.id.desc()).limit(limit_runs)))[::-1]
    pts = []
    for r in runs:
        if not r or r.status != "completed":
            continue
        for i, ts in enumerate(r.series["timestamps"]):
            pts.append({"ts": ts, "run_id": r.id, "observed": r.series["observed"].get(sensor_id, [None] * 99)[i],
                        "twin": r.series["twin"].get(sensor_id, [None] * 99)[i]})
    raw = db.execute(select(SensorReading.ts, SensorReading.value, SensorReading.quality_status, SensorReading.origin)
                     .where(SensorReading.sensor_id == sensor_id, SensorReading.run_id.in_([r.id for r in runs if r]))
                     .order_by(SensorReading.ts)).all()
    quality = [{"ts": t.isoformat(), "value": v, "quality_status": q, "origin": o} for t, v, q, o in raw
               if q != "ok" or o == "simulator"]
    return {"sensor_id": sensor_id, "points": pts, "quality_and_truth": quality}


@anomalies.get("")
def list_anomalies(status: str | None = None, db: Session = Depends(get_db)):
    q = select(Anomaly).order_by(Anomaly.id.desc())
    if status:
        q = q.where(Anomaly.status == status)
    return [row(a) for a in db.scalars(q)]


@anomalies.get("/{anomaly_id}")
def anomaly(anomaly_id: int, db: Session = Depends(get_db)):
    a = db.get(Anomaly, anomaly_id)
    if not a:
        raise HTTPException(404, "Anomalie inconnue")
    out = row(a)
    out["candidates"] = [row(c) for c in db.scalars(select(LeakCandidate).where(LeakCandidate.anomaly_id == a.id)
                                                     .order_by(LeakCandidate.rank))]
    out["interventions"] = [row(i) for i in db.scalars(select(Intervention).where(Intervention.anomaly_id == a.id))]
    return out


def _residuals_for_run(db, r):
    import pandas as pd
    obs = pd.DataFrame(r.series["observed"]).astype(float)
    tw = pd.DataFrame(r.series["twin"]).astype(float)
    return compute_residuals(obs, tw)


@anomalies.post("/detect")
def detect(req: DetectRequest, db: Session = Depends(get_db)):
    """Ré-exécute la détection sur les observations d'un run (sans rien modifier)."""
    r = db.get(SimulationRun, req.run_id)
    if not r or r.status != "completed":
        raise HTTPException(404, "Run inexistant ou non terminé")
    E, P = _residuals_for_run(db, r)
    det = get_ai().detect(E, P)
    det["alarm_time"] = r.series["timestamps"][det["alarm_idx"]] if det.get("alarm_idx") is not None else None
    return det


@leaks.post("/localize")
def localize(req: LocalizeRequest, db: Session = Depends(get_db)):
    """Localisation indépendante sur un run : classement des conduites candidates + incertitude."""
    r = db.get(SimulationRun, req.run_id)
    if not r or r.status != "completed":
        raise HTTPException(404, "Run inexistant ou non terminé")
    E, P = _residuals_for_run(db, r)
    ai = get_ai()
    alarm = r.detection.get("alarm_idx")
    if alarm is None:
        alarm = len(E) - 8
    cands = None
    if req.zone:
        cands = [p.id for p in db.scalars(select(NetworkPipe).where(NetworkPipe.zone == req.zone,
                                                                     NetworkPipe.link_type == "pipe"))]
    return ai.loc.localize(E, alarm_idx=min(alarm + 4, len(E) - 1), t_end=len(E), candidates=cands)


@leaks.get("/candidates")
def candidates(anomaly_id: int | None = None, db: Session = Depends(get_db)):
    if anomaly_id is None:
        anomaly_id = db.scalar(select(func.max(LeakCandidate.anomaly_id)))
        if anomaly_id is None:
            return {"anomaly": None, "candidates": []}
    a = db.get(Anomaly, anomaly_id)
    cs = [row(c) for c in db.scalars(select(LeakCandidate).where(LeakCandidate.anomaly_id == anomaly_id)
                                     .order_by(LeakCandidate.rank))]
    pipes = {p.id: p for p in db.scalars(select(NetworkPipe))}
    for c in cs:
        p = pipes[c["pipe_id"]]
        c.update({"zone": p.zone, "material": p.material, "diameter_mm": p.diameter_mm, "length_m": p.length_m,
                  "start_node": p.start_node, "end_node": p.end_node})
    return {"anomaly": row(a) if a else None, "candidates": cs}


def _latest_batch(db):
    return db.scalar(select(MaintenanceRisk.batch_id).order_by(MaintenanceRisk.id.desc()).limit(1))


@maintenance.get("/risks")
def risks(db: Session = Depends(get_db)):
    """Score expérimental de vulnérabilité (données de défaillance SYNTHÉTIQUES)."""
    b = _latest_batch(db)
    ai = get_ai()
    if b is None:
        rdf, pr = ai.priorities()
        rows_ = [{"pipe_id": pid, "risk_score": float(rdf.loc[pid, "risk_score"]), "risk_class": rdf.loc[pid, "risk_class"],
                  "explanation": rdf.loc[pid, "explanation"]} for pid in rdf.index]
    else:
        rows_ = [row(m) for m in db.scalars(select(MaintenanceRisk).where(MaintenanceRisk.batch_id == b))]
    pipes = {p.id: p for p in db.scalars(select(NetworkPipe))}
    for r_ in rows_:
        p = pipes[r_["pipe_id"]]
        r_.update({"zone": p.zone, "material": p.material, "install_year": p.install_year,
                   "diameter_mm": p.diameter_mm, "length_m": p.length_m})
    rows_.sort(key=lambda x: -x["risk_score"])
    return {"batch_id": b, "model": ai.risk.name, "horizon_years": 1, "data_origin": "synthétique",
            "metrics": ai.risk.metrics["models"][ai.risk.name]["test"], "risks": rows_}


@maintenance.get("/priorities")
def priorities(w_risk: float = 1.0, w_criticality: float = 1.0, w_cost: float = 1.0, crews: int = 3,
               db: Session = Depends(get_db)):
    """Classement Priority = Risk^wr × Criticality^wc / Cost^wk (pondérations configurables)."""
    p = PriorityParams(w_risk=w_risk, w_criticality=w_criticality, w_cost=w_cost, crews=crews)
    ai = get_ai()
    suspected = {}
    b = _latest_batch(db)
    if b:
        suspected = {m.pipe_id: m.leak_probability for m in db.scalars(
            select(MaintenanceRisk).where(MaintenanceRisk.batch_id == b, MaintenanceRisk.leak_probability > 0))}
    confirmed = {}
    for iv in db.scalars(select(Intervention).where(Intervention.status == "verified",
                                                    Intervention.intervention_type.in_(["repair", "isolate", "renewal"]))):
        confirmed[iv.asset_id] = confirmed.get(iv.asset_id, 0) + 1
    rdf, pr = ai.priorities(extra_breaks=confirmed, suspected=suspected,
                            weights={"risk": p.w_risk, "criticality": p.w_criticality, "cost": p.w_cost}, crews=p.crews)
    out = []
    for pid, r_ in pr.iterrows():
        out.append({"pipe_id": pid, "rank": int(r_["rank"]), "priority": float(r_["priority"]),
                    "risk": float(r_["risk"]), "risk_score": float(rdf.loc[pid, "risk_score"]),
                    "leak_probability": float(r_["leak_probability"]), "criticality": float(r_["criticality"]),
                    "cost_usd": float(r_["cost"]), "cost_unknown": bool(r_["cost_unknown"]),
                    "resource_status": r_["resource_status"], "rationale": r_["rationale"],
                    "factors": {"risk": float(r_["factor_risk"]), "criticality": float(r_["factor_criticality"]),
                                "cost": float(r_["factor_cost"])},
                    "explanation": rdf.loc[pid, "explanation"], "zone": rdf.loc[pid, "zone"],
                    "material": rdf.loc[pid, "material"], "install_year": int(rdf.loc[pid, "install_year"])})
    return {"weights": p.model_dump(), "formula": "Priority = Risk_n^wr × Criticality_n^wc / Cost_n^wk",
            "priorities": out}


@maintenance.post("/simulate")
def simulate_interventions(req: SimulateInterventionRequest):
    """Simule et compare plusieurs interventions sur une conduite (WNTR, 24 h + horizon 30 j)."""
    return compare_interventions(req.pipe_id, req.leak_lps, req.options, req.repair_hours)


@evaluation.get("/evaluation/metrics")
def metrics():
    p = ROOT / "ai" / "evaluation" / "metrics.json"
    if not p.exists():
        raise HTTPException(404, "Métriques absentes : lancer python -m ai.training.train_all")
    return json.loads(p.read_text())


@evaluation.get("/dashboard/summary")
def dashboard(db: Session = Depends(get_db)):
    r = _last_run(db)
    n_nodes = db.scalar(select(func.count()).select_from(NetworkNode))
    n_pipes = db.scalar(select(func.count()).select_from(NetworkPipe).where(NetworkPipe.link_type == "pipe"))
    n_links = db.scalar(select(func.count()).select_from(NetworkPipe))
    n_sensors = db.scalar(select(func.count()).select_from(Sensor))
    open_an = list(db.scalars(select(Anomaly).where(Anomaly.status == "open").order_by(Anomaly.id.desc())))
    b = _latest_batch(db)
    high = db.scalar(select(func.count()).select_from(MaintenanceRisk).where(
        MaintenanceRisk.batch_id == b, MaintenanceRisk.risk_class == "high")) if b else 0
    suspected = db.scalar(select(func.count()).select_from(NetworkAsset).where(
        NetworkAsset.operational_status == "suspect", NetworkAsset.asset_type == "pipe"))
    pending = list(db.scalars(select(Intervention).where(Intervention.status.in_(["proposed", "accepted", "executed", "not_confirmed"]))
                              .order_by(Intervention.priority.desc().nulls_last(), Intervention.id.desc()).limit(5)))
    status_counts = dict(db.execute(select(NetworkAsset.operational_status, func.count()).group_by(
        NetworkAsset.operational_status)).all())
    kpi = {}
    if r:
        h = r.summary["hydraulics_twin"]
        obs = r.series["observed"]
        pres = [np.nanmean([v for v in obs[s] if v is not None]) for s in obs if s.startswith("S-P-")]
        kpi = {"pressure_mean_observed_m": float(np.mean(pres)),
               "supply_flow_observed_lps": float(np.nanmean([(a or 0) + (b_ or 0) for a, b_ in zip(obs["S-Q-PU1"], obs["S-Q-PU2"])])),
               "supply_flow_twin_lps": h["supply_lps_mean"],
               "tank_levels_m": {t: next((v for v in reversed(obs[f"S-L-{t}"]) if v is not None), None) for t in ("T1", "T2")},
               "data_quality_ratio": r.quality_report.get("quality_ratio"),
               "last_score": r.series["score_window"][-1], "threshold": r.series["threshold"]}
    overall = "critique" if any(a.severity == "critical" for a in open_an) else (
        "alerte" if open_an else "normal")
    return {"network": {"nodes": n_nodes, "links": n_links, "pipes": n_pipes, "sensors": n_sensors},
            "last_run": None if not r else {"id": r.id, "twin_start": r.twin_start.isoformat(),
                                            "twin_end": r.twin_end.isoformat(), "scenario": r.summary.get("scenario"),
                                            "purpose": r.purpose},
            "kpi": kpi, "overall_status": overall, "open_anomalies": [row(a) for a in open_an],
            "suspected_pipes": suspected, "high_risk_pipes": high, "asset_status_counts": status_counts,
            "priority_interventions": [row(i, exclude=("simulation",)) for i in pending],
            "field_note": "réseau simulé : aucune donnée réelle", "config": get_meta(db, "config")}
