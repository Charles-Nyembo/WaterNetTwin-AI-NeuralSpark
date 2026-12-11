from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.api.serializers import row
from backend.app.database.session import get_db
from backend.app.models.models import NetworkAsset, NetworkNode, NetworkPipe, Sensor
from simulation.services.simulator import load_metadata

router = APIRouter(prefix="/api/network", tags=["Réseau"])


@router.get("")
def network(db: Session = Depends(get_db)):
    """Graphe complet G=(V,E) avec l'état courant du jumeau pour chaque actif."""
    assets = {a.id: a for a in db.scalars(select(NetworkAsset))}
    meta = load_metadata()

    def st(i):
        a = assets[i]
        return {"operational_status": a.operational_status, "risk_score": a.risk_score, "risk_level": a.risk_level,
                "state": a.state, "version": a.version}
    nodes = [{**row(n), **st(n.id)} for n in db.scalars(select(NetworkNode).order_by(NetworkNode.id))]
    links = [{**row(l), **st(l.id)} for l in db.scalars(select(NetworkPipe).order_by(NetworkPipe.id))]
    sensors = [row(s) for s in db.scalars(select(Sensor).order_by(Sensor.id))]
    return {"nodes": nodes, "links": links, "sensors": sensors, "zones": meta["zones"],
            "synthetic": True, "name": meta["name"]}


@router.get("/nodes")
def nodes(db: Session = Depends(get_db)):
    return [row(n) for n in db.scalars(select(NetworkNode).order_by(NetworkNode.id))]


@router.get("/pipes")
def pipes(db: Session = Depends(get_db)):
    return [row(p) for p in db.scalars(select(NetworkPipe).order_by(NetworkPipe.id))]


@router.get("/assets")
def assets(asset_type: str | None = None, db: Session = Depends(get_db)):
    q = select(NetworkAsset).order_by(NetworkAsset.id)
    if asset_type:
        q = q.where(NetworkAsset.asset_type == asset_type)
    return [row(a) for a in db.scalars(q)]


@router.get("/assets/{asset_id}")
def asset(asset_id: str, db: Session = Depends(get_db)):
    a = db.get(NetworkAsset, asset_id)
    if not a:
        raise HTTPException(404, "Actif inconnu")
    out = row(a)
    out["node"] = row(db.get(NetworkNode, a.node_id)) if a.node_id else None
    out["link"] = row(db.get(NetworkPipe, a.link_id)) if a.link_id else None
    out["sensors"] = [row(s) for s in db.scalars(select(Sensor).where(Sensor.asset_id == asset_id))]
    return out
