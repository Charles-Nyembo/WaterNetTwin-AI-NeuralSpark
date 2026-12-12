"""Chaîne opérationnelle complète d'une journée simulée :

WNTR (terrain) -> capteurs virtuels -> validation -> jumeau numérique -> analyse IA (détection,
type, localisation, risque) -> alertes -> recommandations d'interventions -> mise à jour du jumeau.
"""
from __future__ import annotations

import logging
import threading
import traceback
from datetime import datetime, timedelta

import numpy as np
from sqlalchemy import func, insert, select
from sqlalchemy.orm import Session

from ai.detection.residuals import compute_residuals
from ai.maintenance.interventions import compare_interventions
from backend.app.core.config import TWIN_EPOCH, DEFAULT_CREWS, utcnow
from backend.app.database.session import SessionLocal
from backend.app.models.models import (Anomaly, Intervention, LeakCandidate, MaintenanceRisk, NetworkAsset,
                                       SensorReading, Sensor, SimulationRun, SimulationScenario)
from backend.app.services import twin_service as twin
from backend.app.services.ai_service import get_ai
from backend.app.services.network_service import get_meta, set_meta
from simulation.services import field as fieldsvc
from simulation.services import simulator as simsvc
from simulation.services.observations import SENSORS, perturb, to_readings, true_values, validate_readings

log = logging.getLogger("pipeline")
_RUN_LOCK = threading.Lock()  # une seule journée simulée à la fois (horloge et terrain partagés)


def next_twin_start(db: Session):
    last = db.scalar(select(func.max(SimulationRun.twin_end)).where(SimulationRun.status != "failed"))
    return last or TWIN_EPOCH


def create_run(db: Session, sc: simsvc.Scenario, name: str | None = None, purpose="scenario",
               scenario_id: int | None = None) -> SimulationRun:
    if scenario_id is None:
        s = SimulationScenario(name=name or sc.label(), scenario_type=sc.scenario_type, params=sc.to_dict(),
                               seed=sc.seed, duration_h=sc.duration_h)
        db.add(s)
        db.flush()
        scenario_id = s.id
    start = next_twin_start(db)
    run = SimulationRun(scenario_id=scenario_id, purpose=purpose, status="queued", twin_start=start,
                        twin_end=start + timedelta(hours=sc.duration_h))
    db.add(run)
    db.commit()
    return run


def execute_run(run_id: int, verify_intervention_id: int | None = None):
    """Exécution (tâche de fond). Toute erreur est enregistrée sur le run (statut failed)."""
    with _RUN_LOCK:
        _execute_run(run_id, verify_intervention_id)


def _execute_run(run_id: int, verify_intervention_id: int | None = None):
    db = SessionLocal()
    try:
        run = db.get(SimulationRun, run_id)
        run.status = "running"
        db.commit()
        _pipeline(db, run, verify_intervention_id)
        run.status = "completed"
        run.finished_at = utcnow()
        db.commit()
        log.info("Run %s terminé", run_id)
    except Exception as exc:  # noqa: BLE001 - erreur journalisée et exposée via l'API
        db.rollback()
        run = db.get(SimulationRun, run_id)
        run.status = "failed"
        run.error = f"{type(exc).__name__}: {exc}"
        run.finished_at = utcnow()
        db.commit()
        log.error("Run %s en échec : %s\n%s", run_id, exc, traceback.format_exc())
    finally:
        db.close()


def _series_dict(df):
    return {c: [None if (v is None or (isinstance(v, float) and np.isnan(v))) else round(float(v), 4)
                for v in df[c].to_numpy()] for c in df.columns}


def _pipeline(db: Session, run: SimulationRun, verify_intervention_id: int | None):
    ai = get_ai()
    scen = db.get(SimulationScenario, run.scenario_id)
    sc = simsvc.Scenario.from_dict(scen.params)
    field = get_meta(db, "field")
    config = get_meta(db, "config")
    run.field_state = {"field": field, "config": config}

    # 1. Simulation hydraulique : terrain (inconnu du jumeau) et prédiction du jumeau
    wn_field, info = fieldsvc.field_model(sc, field, config)
    res_field = simsvc.simulate(wn_field)
    res_twin = simsvc.simulate(fieldsvc.twin_model(config, sc.duration_h))

    # 2. Capteurs virtuels -> observations perturbées
    truth = true_values(res_field)
    fault = fieldsvc.sensor_faults(sc, field)
    obs = perturb(truth, sc.seed, fault=fault)
    readings = to_readings(obs, run.twin_start, str(scen.id))
    truth_rows = to_readings(truth, run.twin_start, str(scen.id), origin="simulator")

    # 3. Validation (unités, horodatages, manquants, aberrants, capteurs figés)
    twin_vals = true_values(res_twin)
    clean, qrep = validate_readings(readings, run.twin_start, run.twin_end, reference=twin_vals)
    run.quality_report = qrep
    imputed_mask = clean.notna()
    rows = []
    for r in readings:
        rows.append({"run_id": run.id, "scenario_id": scen.id, "sensor_id": r["sensor_id"], "ts": datetime.fromisoformat(r["timestamp"]),
                     "measurement_type": r["measurement_type"], "value": r["value"], "unit": r["unit"],
                     "quality_status": r["quality_status"], "origin": "perturbed"})
    for r in truth_rows:
        rows.append({"run_id": run.id, "scenario_id": scen.id, "sensor_id": r["sensor_id"], "ts": datetime.fromisoformat(r["timestamp"]),
                     "measurement_type": r["measurement_type"], "value": r["value"], "unit": r["unit"],
                     "quality_status": "ok", "origin": "simulator"})
    # valeurs reconstruites (imputées) : origine "synthetic"
    bad = {(r["sensor_id"], r["timestamp"]) for r in readings if r["quality_status"] in ("missing", "outlier")}
    idx_by_iso = {x.isoformat(): x for x in clean.index}
    for sid, ts in sorted(bad):
        t = idx_by_iso.get(ts)
        if t is not None and not np.isnan(clean.loc[t, sid]):
            s = next(x for x in SENSORS if x.sensor_id == sid)
            rows.append({"run_id": run.id, "scenario_id": scen.id, "sensor_id": sid, "ts": datetime.fromisoformat(ts),
                         "measurement_type": s.measurement_type, "value": float(clean.loc[t, sid]),
                         "unit": s.unit, "quality_status": "imputed", "origin": "synthetic"})
    db.execute(insert(SensorReading), rows)

    # 4. Résidus et détection
    E, P = compute_residuals(clean, twin_vals)
    det = ai.detect(E, P)
    times = [run.twin_start + timedelta(seconds=int(t)) for t in twin_vals.index]
    run.series = {"timestamps": [t.isoformat() for t in times], "twin": _series_dict(twin_vals),
                  "observed": _series_dict(clean.reset_index(drop=True)),
                  "score_window": [round(x, 3) for x in det["score_window"]],
                  "score_instant": [round(x, 3) for x in det["score_instant"]],
                  "threshold": det["threshold"]}
    # impact hydraulique (vérité simulée, pour la comparaison normal / anormal du Simulation Center)
    pf, pt = res_field.node["pressure"], res_twin.node["pressure"]
    common = [c for c in pt.columns if c in pf.columns]
    dP = (pf[common] - pt[common]).iloc[len(pt) // 2:].mean()
    run.summary = {"scenario": sc.label(), "hydraulics_field": simsvc.hydraulic_summary(res_field),
                   "hydraulics_twin": simsvc.hydraulic_summary(res_twin),
                   "pressure_delta_truth_m": {k: round(float(v), 3) for k, v in dP.items()},
                   "leak_flow_lps_truth": info.get("leak_flow_lps"), "field_after": None}
    run.detection = {k: v for k, v in det.items() if k not in ("score_window", "score_instant")}

    tw_end = run.twin_end
    assets = {a.id: a for a in db.scalars(select(NetworkAsset))}

    # 5. Assimilation des observations dans le jumeau (dernière heure)
    last = clean.iloc[-2:].mean()
    tw_last = twin_vals.iloc[-2:].mean()
    for s in SENSORS:
        a = assets[s.asset_id]
        key = {"pressure": "pressure", "flow": "flow", "level": "level", "pump_status": "pump_on",
               "valve_status": "valve_state"}[s.measurement_type]
        x = {f"{key}_obs": None if np.isnan(last[s.sensor_id]) else round(float(last[s.sensor_id]), 3),
             f"{key}_twin": round(float(tw_last[s.sensor_id]), 3), "last_obs_ts": tw_end.isoformat()}
        if s.measurement_type in ("pressure", "flow", "level") and x[f"{key}_obs"] is not None:
            x[f"{key}_residual"] = round(x[f"{key}_obs"] - x[f"{key}_twin"], 3)
        twin.update_asset(db, a, tw_end, "observation", "observations_assimilated", x=x, run_id=run.id)
    # estimation virtuelle (jumeau) des pressions de tous les nœuds non instrumentés
    pmean = res_twin.node["pressure"].iloc[-2:].mean()
    for nid, a in assets.items():
        if a.node_id and nid in pmean:
            st = dict(a.state)
            st["pressure_twin_estimate"] = round(float(pmean[nid]), 2)
            a.state = st
    twin.log_event(db, tw_end, "observations_assimilated", "pipeline",
                   {"readings": len(readings), "quality": qrep["counts"], "faulty_sensors": qrep["faulty_sensors"]},
                   run_id=run.id)
    for sid in qrep["faulty_sensors"]:
        sensor = db.get(Sensor, sid)
        sensor.health = "suspect"

    # 6. Analyse IA -> anomalie, localisation, interventions proposées
    anomaly = None
    suspected = {}
    if det.get("alarm_idx") is not None:
        anomaly = _create_anomaly(db, run, det, times, ai, E, assets, suspected)

    # 7. Risque et priorisation (le jumeau injecte fuites confirmées + suspicions)
    _refresh_risk(db, run, ai, assets, suspected, tw_end)

    # 8. Vérification d'une intervention exécutée
    if verify_intervention_id:
        _verify(db, run, verify_intervention_id, anomaly, assets, tw_end)

    # 9. Le défaut injecté persiste sur le terrain (jusqu'à intervention exécutée)
    if run.purpose == "scenario":
        new_field = fieldsvc.register_scenario_fault(sc, field)
        set_meta(db, "field", new_field)
        run.summary = {**run.summary, "field_after": new_field}
    db.flush()


def _create_anomaly(db, run, det, times, ai, E, assets, suspected):
    kind = det["type"]
    idx = det["alarm_idx"]
    contrib = det["contributions"]
    sensor_assets = []
    for f, c in contrib.items():
        aid = next(s.asset_id for s in SENSORS if s.sensor_id == c["sensor_id"])
        if c["share"] > 0.05 and aid not in sensor_assets:
            sensor_assets.append(aid)
    evidence = {"alarm_time": times[idx].isoformat(), "score": det["score_at_alarm"], "threshold": det["threshold"],
                "contributions": contrib, "type_probabilities": det["type_probabilities"],
                "method": "a_W = W·ēᵀΣ⁻¹ē (Ledoit-Wolf), classifieur " + ai.clf_name}
    loc = None
    est_lps = None
    concerned = list(sensor_assets)
    if kind == "leak" or det["type_probabilities"].get("leak", 0) >= 0.3:
        loc = ai.localize(E, idx)
        est_lps = loc["ranking"][0]["estimated_leak_lps"]
        concerned = loc["credible_set_90"][:8]
        evidence["localization"] = {k: v for k, v in loc.items() if k != "ranking"}
    elif kind == "pump_failure":
        concerned = [s.asset_id for s in SENSORS if s.measurement_type == "pump_status"
                     and abs(run.series["observed"][s.sensor_id][idx] or 0) < 0.5 and run.series["twin"][s.sensor_id][idx] > 0.5] or ["PU1"]
    elif kind == "valve_malfunction":
        zones = [assets[a].zone for a in sensor_assets if a in assets]
        concerned = ["V-D1" if zones and zones[0] == "D" else "V-BC"] + sensor_assets[:3]
    elif kind == "sensor_fault":
        top = next(iter(contrib.values()))["sensor_id"]
        concerned = [top]
    sev = ai.severity(det["score_at_alarm"], kind, est_lps)
    an = Anomaly(run_id=run.id, detected_at=times[idx], anomaly_type=kind, type_probabilities=det["type_probabilities"],
                 score=det["score_at_alarm"], threshold=det["threshold"], severity=sev, status="open",
                 assets=concerned, evidence=evidence)
    db.add(an)
    db.flush()
    twin.log_event(db, run.twin_end, "anomaly_detected", "ai",
                   {"anomaly_id": an.id, "type": kind, "severity": sev, "score": an.score}, run_id=run.id)
    tw = run.twin_end
    if loc:
        for r in loc["ranking"]:
            db.add(LeakCandidate(anomaly_id=an.id, rank=r["rank"], pipe_id=r["pipe_id"], probability=r["probability"],
                                 score=r["score"], estimated_leak_lps=r["estimated_leak_lps"],
                                 in_credible_set=r["pipe_id"] in loc["credible_set_90"]))
            if r["probability"] >= 0.01:
                suspected[r["pipe_id"]] = r["probability"]
        for pid, a in assets.items():
            if a.asset_type == "pipe":
                p = suspected.get(pid)
                twin.update_asset(db, a, tw, "ai", "leak_localization",
                                  x={"leak_probability": round(p, 4) if p else None,
                                     "anomaly": {"id": an.id, "type": kind} if p else None}, run_id=run.id)
        top = loc["ranking"][0]
        comp = compare_interventions(top["pipe_id"], max(top["estimated_leak_lps"], 0.5))
        rec = comp["recommended_option"]
        cred = loc["credible_set_90"][:8]
        why = (f"Fuite estimée {top['estimated_leak_lps']:.1f} L/s ; meilleure candidate {top['pipe_id']} "
               f"(P={top['probability']:.0%}) ; ensemble crédible 90 % : {', '.join(cred)}. " + loc["uncertainty_note"])
        if top["probability"] >= 0.6 and rec != "none":
            label = comp["options"][[o["option"] for o in comp["options"]].index(rec)]["label"]
            db.add(Intervention(anomaly_id=an.id, asset_id=top["pipe_id"], intervention_type=rec, status="proposed",
                                source="system", priority=float(top["probability"]),
                                title=f"{label} — {top['pipe_id']}", rationale=why, simulation=comp))
        else:
            # localisation incertaine : on recommande d'abord une campagne d'inspection ciblée
            db.add(Intervention(anomaly_id=an.id, asset_id=top["pipe_id"], intervention_type="inspection",
                                status="proposed", source="system", priority=float(sum(
                                    r["probability"] for r in loc["ranking"] if r["pipe_id"] in cred)),
                                title=f"Inspection acoustique ciblée — {len(cred)} conduites ({', '.join(cred[:4])}…)",
                                rationale=why + f" Option recommandée si la fuite est confirmée sur {top['pipe_id']} : {rec}.",
                                simulation={**comp, "inspection_candidates": cred}))
    else:
        for aid in concerned:
            if aid in assets:
                x = {"anomaly": {"id": an.id, "type": kind}}
                if kind == "pump_failure" and assets[aid].asset_type == "pump":
                    x["failed"] = True
                if kind in ("valve_malfunction",) and assets[aid].asset_type == "valve":
                    x["suspect"] = True
                twin.update_asset(db, assets[aid], tw, "ai", "anomaly_detected", x=x, run_id=run.id)
        if kind == "sensor_fault":
            s = db.get(Sensor, concerned[0])
            if s:
                s.health = "faulty"
        itype = {"pump_failure": "pump_repair", "valve_malfunction": "valve_repair",
                 "sensor_fault": "sensor_recalibration"}.get(kind, "inspection")
        target = concerned[0] if concerned and concerned[0] in assets else (
            next(s.asset_id for s in SENSORS if s.sensor_id == concerned[0]) if concerned else "JA01")
        labels = {"pump_repair": "Réparer la pompe", "valve_repair": "Inspecter / réparer la vanne",
                  "sensor_recalibration": "Recalibrer ou remplacer le capteur", "inspection": "Inspection"}
        db.add(Intervention(anomaly_id=an.id, asset_id=target, intervention_type=itype, status="proposed",
                            source="system", priority=1.0 if sev in ("high", "critical") else 0.5,
                            title=f"{labels[itype]} — {concerned[0] if concerned else target}",
                            rationale=f"Anomalie {kind} (sévérité {sev}) ; capteurs les plus contributifs : "
                                      + ", ".join(c["sensor_id"] for c in list(contrib.values())[:3]),
                            simulation={"sensor_id": concerned[0]} if kind == "sensor_fault" else {}))
    db.flush()
    return an


def _refresh_risk(db, run, ai, assets, suspected, tw):
    from backend.app.models.models import Intervention as I
    confirmed = {}
    for iv in db.scalars(select(I).where(I.status == "verified", I.intervention_type.in_(["repair", "isolate", "renewal"]))):
        confirmed[iv.asset_id] = confirmed.get(iv.asset_id, 0) + 1
    rdf, pr = ai.priorities(extra_breaks=confirmed, suspected=suspected, crews=DEFAULT_CREWS)
    batch = f"run{run.id}"
    for pid, r in pr.iterrows():
        db.add(MaintenanceRisk(batch_id=batch, pipe_id=pid, risk_score=float(rdf.loc[pid, "risk_score"]),
                               risk_class=str(rdf.loc[pid, "risk_class"]), criticality=float(r["criticality"]),
                               cost_usd=float(r["cost"]), leak_probability=float(r["leak_probability"]),
                               priority=float(r["priority"]), rank=int(r["rank"]), resource_status=r["resource_status"],
                               rationale=r["rationale"], explanation=rdf.loc[pid, "explanation"], model_name=ai.risk.name))
        a = assets[pid]
        a.risk_score = float(rdf.loc[pid, "risk_score"])
        a.risk_level = str(rdf.loc[pid, "risk_class"])
    twin.log_event(db, tw, "risk_updated", "ai", {"batch_id": batch, "model": ai.risk.name,
                                                  "suspected": suspected, "confirmed_breaks": confirmed}, run_id=run.id)


def _verify(db, run, iid, anomaly, assets, tw):
    iv = db.get(Intervention, iid)
    still = anomaly is not None
    if iv.anomaly_id and anomaly is not None:
        prev = db.get(Anomaly, iv.anomaly_id)
        still = anomaly.anomaly_type == prev.anomaly_type if prev else True
    iv.verification = {"run_id": run.id, "anomaly_persists": bool(still),
                       "new_anomaly_id": anomaly.id if anomaly else None,
                       "max_score": run.detection.get("max_score"), "threshold": run.detection.get("threshold")}
    iv.verified_at = utcnow()
    if not still:
        iv.status = "verified"
        if iv.anomaly_id:
            prev = db.get(Anomaly, iv.anomaly_id)
            prev.status = "resolved"
        u = {"id": iv.id, "type": iv.intervention_type, "status": "verified", "time": tw.isoformat()}
        twin.update_asset(db, assets[iv.asset_id], tw, "verification", "intervention_verified", u=u, run_id=run.id,
                          force_event=True)
        # les autres conduites suspectes de cette anomalie redeviennent normales
        for a in assets.values():
            if a.asset_type == "pipe" and (a.state or {}).get("anomaly", {}) and a.state["anomaly"].get("id") == iv.anomaly_id:
                twin.update_asset(db, a, tw, "verification", "suspicion_cleared",
                                  x={"leak_probability": None, "anomaly": None}, run_id=run.id)
    else:
        iv.status = "not_confirmed"
        twin.log_event(db, tw, "intervention_not_confirmed", "verification",
                       {"intervention_id": iv.id, "reason": "l'anomalie persiste après l'intervention"},
                       asset_id=iv.asset_id, run_id=run.id)
