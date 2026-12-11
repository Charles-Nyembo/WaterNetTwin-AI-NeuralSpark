"""Cycle de vie des interventions : proposée -> acceptée / rejetée -> exécutée -> vérifiée / non confirmée.

Une intervention n'est jamais considérée comme efficace sur simple clic : l'exécution modifie le
terrain simulé (ex. la fuite est réparée par l'équipe) et la configuration du jumeau, puis une
journée de VÉRIFICATION est simulée ; seules les nouvelles observations permettent de passer à
« vérifiée » (anomalie disparue) ou « non confirmée » (anomalie persistante).
"""
from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.app.core.config import utcnow
from backend.app.models.models import Anomaly, Intervention, NetworkAsset, OperatorFeedback, Sensor
from backend.app.services import twin_service as twin
from backend.app.services.network_service import get_meta, set_meta
from backend.app.services.pipeline_service import next_twin_start

TRANSITIONS = {"accept": ("proposed",), "reject": ("proposed",), "execute": ("accepted",),
               "verify": ("executed", "not_confirmed")}


def _check(iv: Intervention, action: str):
    if iv.status not in TRANSITIONS[action]:
        raise HTTPException(409, f"Transition '{action}' impossible depuis le statut '{iv.status}'")


def decide(db: Session, iv: Intervention, decision: str, operator: str, comment: str | None):
    _check(iv, decision)
    iv.status = "accepted" if decision == "accept" else "rejected"
    iv.validated_at = utcnow()
    db.add(OperatorFeedback(intervention_id=iv.id, operator=operator, decision=decision, comment=comment))
    tw = next_twin_start(db)
    asset = db.get(NetworkAsset, iv.asset_id)
    twin.update_asset(db, asset, tw, "operator", f"intervention_{iv.status}",
                      u={"id": iv.id, "type": iv.intervention_type, "status": iv.status},
                      payload={"operator": operator, "comment": comment}, force_event=True)
    if decision == "reject" and iv.anomaly_id:
        an = db.get(Anomaly, iv.anomaly_id)
        if an and comment and "fausse alarme" in comment.lower():
            an.status = "false_positive"
    db.commit()
    return iv


def execute(db: Session, iv: Intervention, operator: str, comment: str | None):
    """Déclare l'intervention réalisée sur le terrain et applique ses effets physiques simulés."""
    _check(iv, "execute")
    field = get_meta(db, "field")
    config = get_meta(db, "config")
    effect = {}
    t = iv.intervention_type
    if t == "inspection":
        cands = (iv.simulation or {}).get("inspection_candidates") or [iv.asset_id]
        found = [x["pipe_id"] for x in field.get("active_leaks", []) if x["pipe_id"] in cands]
        effect["inspected"] = cands
        effect["found"] = found
    elif t in ("repair", "renewal"):
        before = len(field.get("active_leaks", []))
        field["active_leaks"] = [x for x in field.get("active_leaks", []) if x["pipe_id"] != iv.asset_id]
        effect["leak_removed_on_field"] = before != len(field["active_leaks"])
    elif t == "isolate":
        config["closed_links"] = sorted(set(config.get("closed_links", [])) | {iv.asset_id})
        effect["pipe_closed"] = iv.asset_id
    elif t == "pressure_reduction":
        asset = db.get(NetworkAsset, iv.asset_id)
        if asset.zone == "D":
            config["prv_offset_m"] = float(config.get("prv_offset_m", 0)) - 6.0
            effect["prv_offset_m"] = config["prv_offset_m"]
        else:
            config["pu2_disabled"] = True
            effect["pu2_disabled"] = True
    elif t == "pump_repair":
        field["pump_failures"] = [x for x in field.get("pump_failures", []) if x["asset_id"] != iv.asset_id]
    elif t == "valve_repair":
        field["valve_faults"] = [x for x in field.get("valve_faults", []) if x["asset_id"] != iv.asset_id]
    elif t == "sensor_recalibration":
        sid = (iv.simulation or {}).get("sensor_id")
        field["sensor_faults"] = [x for x in field.get("sensor_faults", []) if x["sensor_id"] != sid]
        if sid and db.get(Sensor, sid):
            db.get(Sensor, sid).health = "ok"
    # NB : l'effet sur le terrain n'est PAS connu du jumeau ; seule la manœuvre l'est (config).
    set_meta(db, "field", field)
    set_meta(db, "config", config)
    iv.status = "executed"
    iv.executed_at = utcnow()
    iv.verification = {"declared_effect": {k: v for k, v in effect.items() if k != "leak_removed_on_field"}}
    db.add(OperatorFeedback(intervention_id=iv.id, operator=operator, decision="executed", comment=comment))
    tw = next_twin_start(db)
    if t == "inspection":
        _inspection_result(db, iv, effect, tw)
    asset = db.get(NetworkAsset, iv.asset_id)
    twin.update_asset(db, asset, tw, "operator", "intervention_executed",
                      u={"id": iv.id, "type": t, "status": "executed"},
                      payload={"operator": operator, "comment": comment, "config": config}, force_event=True)
    db.commit()
    return iv


def _inspection_result(db: Session, iv: Intervention, effect: dict, tw):
    """Compte rendu d'inspection (simulé) : la fuite est trouvée si elle est sur une conduite inspectée.
    Le résultat est une observation de terrain transmise au jumeau."""
    from ai.maintenance.interventions import compare_interventions
    found = effect["found"]
    iv.verification = {"inspected": effect["inspected"], "found": found}
    iv.verified_at = utcnow()
    for pid in effect["inspected"]:
        a = db.get(NetworkAsset, pid)
        x = {"leak_probability": 1.0, "suspect": True, "inspection": "fuite confirmée"} if pid in found else \
            {"leak_probability": None, "suspect": None, "anomaly": None, "inspection": "rien détecté"}
        twin.update_asset(db, a, tw, "field_inspection", "inspection_report", x=x,
                          payload={"intervention_id": iv.id})
    iv.status = "verified" if found else "not_confirmed"
    twin.update_asset(db, db.get(NetworkAsset, iv.asset_id), tw, "field_inspection", "inspection_closed",
                      u={"id": iv.id, "type": "inspection", "status": iv.status}, force_event=True)
    if found:
        pid = found[0]
        leak = (iv.simulation or {}).get("leak_lps_assumed", 3.0)
        # fuite confirmée : on compare les options qui la traitent (le sectionnement seul n'est qu'une
        # mesure conservatoire, la gestion de pression ne fait que la réduire)
        comp = compare_interventions(pid, leak, options=["none", "pressure_reduction", "repair", "renewal"])
        rec = comp["recommended_option"]
        rec = "repair" if rec in ("none", "pressure_reduction") else rec
        db.add(Intervention(anomaly_id=iv.anomaly_id, asset_id=pid, intervention_type=rec, status="proposed",
                            source="field_inspection", priority=1.0,
                            title=f"Réparation de la fuite confirmée — {pid}",
                            rationale=(f"Fuite confirmée par l'inspection #{iv.id} sur {pid}. Comparaison des options "
                                       f"simulée par le jumeau (horizon 30 j) ; le sectionnement seul ne supprime pas la casse."),
                            simulation=comp))
