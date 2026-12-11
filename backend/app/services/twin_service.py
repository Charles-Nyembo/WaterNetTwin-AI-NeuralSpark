"""Moteur du jumeau numérique : état des actifs, fonction de mise à jour et journal d'événements.

État d'un actif i au temps t :  s(i,t) = Fθ(s(i,t-1), x(i,t), u(i,t-1))
  - x : observations validées (dernières valeurs, résidus, qualité) + analyses IA (anomalie,
        probabilité de fuite, risque) ;
  - u : interventions (proposée / acceptée / exécutée / vérifiée) et manœuvres d'exploitation ;
  - Fθ : règles déterministes ci-dessous (fusion des champs + calcul du statut opérationnel).
Chaque changement d'état crée un `twin_event` (état avant / après), ce qui permet de
reconstruire l'historique complet d'un actif.
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from backend.app.models.models import NetworkAsset, TwinEvent

STATUS_ORDER = ["failed", "isolated", "under_repair", "awaiting_verification", "suspect", "affected", "normal"]
VOLATILE = {"last_obs_ts"}


def operational_status(state: dict) -> str:
    if state.get("failed"):
        return "failed"
    if state.get("isolated"):
        return "isolated"
    if state.get("intervention_status") == "accepted":
        return "under_repair"
    if state.get("intervention_status") == "executed":
        return "awaiting_verification"
    if (state.get("leak_probability") or 0) >= 0.05 or state.get("suspect"):
        return "suspect"
    if state.get("anomaly"):
        return "affected"
    return "normal"


def F(prev: dict, x: dict | None = None, u: dict | None = None) -> dict:
    """Fonction de mise à jour de l'état d'un actif (pure, testable)."""
    s = dict(prev)
    if x:
        for k, v in x.items():
            if v is None and k in ("anomaly", "leak_probability", "suspect"):
                s.pop(k, None)
            else:
                s[k] = v
    if u:
        status = u.get("status")
        s["intervention_id"] = u.get("id")
        s["intervention_type"] = u.get("type")
        s["intervention_status"] = status
        if status == "executed" and u.get("type") == "isolate":
            s["isolated"] = True
        if status == "verified":
            for k in ("anomaly", "leak_probability", "suspect", "failed", "intervention_status"):
                s.pop(k, None)
            if u.get("type") in ("repair", "renewal"):
                s["isolated"] = False
                s["last_repair"] = u.get("time")
        if status in ("rejected", "not_confirmed") or (status == "verified" and u.get("type") == "inspection"):
            s.pop("intervention_status", None)
    return s


def _diff(a: dict, b: dict):
    keys = set(a) | set(b)
    return {k for k in keys if a.get(k) != b.get(k) and k not in VOLATILE}


def update_asset(db: Session, asset: NetworkAsset, twin_time: datetime, source: str, event_type: str,
                 x: dict | None = None, u: dict | None = None, run_id: int | None = None,
                 force_event: bool = False, payload: dict | None = None):
    before = dict(asset.state or {})
    after = F(before, x, u)
    changed = _diff(before, after)
    new_status = operational_status(after)
    status_changed = new_status != asset.operational_status
    asset.state = after
    if changed or status_changed or force_event:
        asset.version = (asset.version or 0) + 1
        sb = {k: before.get(k) for k in changed}
        sa = {k: after.get(k) for k in changed}
        if status_changed:
            sb["operational_status"], sa["operational_status"] = asset.operational_status, new_status
        db.add(TwinEvent(twin_time=twin_time, event_type=event_type, asset_id=asset.id, run_id=run_id,
                         source=source, payload=payload or {}, state_before=sb, state_after=sa))
    asset.operational_status = new_status
    return changed


def log_event(db: Session, twin_time, event_type, source, payload, asset_id=None, run_id=None):
    db.add(TwinEvent(twin_time=twin_time, event_type=event_type, asset_id=asset_id, run_id=run_id,
                     source=source, payload=payload))
