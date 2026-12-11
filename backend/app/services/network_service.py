"""Initialisation du registre réseau / actifs / capteurs à partir du modèle WNTR."""
from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.models import NetworkAsset, NetworkNode, NetworkPipe, Sensor, SimulationScenario, TwinMeta
from simulation.services import simulator as simsvc
from simulation.services.observations import SENSORS

log = logging.getLogger("network")

DEFAULT_FIELD = {"active_leaks": [], "pump_failures": [], "valve_faults": [], "sensor_faults": []}
DEFAULT_CONFIG = {"closed_links": [], "prv_offset_m": 0.0, "pu2_disabled": False}

TEMPLATES = [
    {"name": "Journée normale", "scenario_type": "normal", "seed": 1001},
    {"name": "Petite fuite (1,5 L/s) zone B", "scenario_type": "leak", "seed": 1002, "pipe_id": "PB13", "leak_lps": 1.5, "start_h": 6},
    {"name": "Fuite moyenne (4 L/s) zone B", "scenario_type": "leak", "seed": 1003, "pipe_id": "PB13", "leak_lps": 4.0, "start_h": 6},
    {"name": "Fuite importante (10 L/s) zone C", "scenario_type": "leak", "seed": 1004, "pipe_id": "PC10", "leak_lps": 10.0, "start_h": 8},
    {"name": "Fuite moyenne (4 L/s) périphérie D", "scenario_type": "leak", "seed": 1005, "pipe_id": "PD04", "leak_lps": 4.0, "start_h": 5},
    {"name": "Panne de la pompe PU1", "scenario_type": "pump_failure", "seed": 1006, "asset_id": "PU1", "start_h": 9},
    {"name": "PRV V-D1 bloqué ouvert", "scenario_type": "valve_malfunction", "seed": 1007, "asset_id": "V-D1", "mode": "stuck_open", "start_h": 7},
    {"name": "Vanne V-BC bloquée fermée", "scenario_type": "valve_malfunction", "seed": 1008, "asset_id": "V-BC", "mode": "stuck_closed", "start_h": 7},
    {"name": "Capteur S-P-JB05 biaisé", "scenario_type": "sensor_fault", "seed": 1009, "sensor_id": "S-P-JB05", "mode": "bias", "magnitude": 3.0, "start_h": 10},
]


def seed_network(db: Session):
    if db.scalar(select(NetworkNode.id).limit(1)):
        return False
    wn = simsvc.load_network()
    meta = simsvc.load_metadata()
    zones = meta["node_zone"]
    nominal = simsvc.nominal_pressures()
    for name, n in wn.nodes():
        ntype = {"Junction": "junction", "Reservoir": "reservoir", "Tank": "tank"}[n.node_type]
        elev = getattr(n, "elevation", None)
        if elev is None:
            elev = float(n.base_head)
        bd = 0.0
        if ntype == "junction" and n.demand_timeseries_list:
            bd = float(n.demand_timeseries_list[0].base_value * 1000)
        attrs = {}
        if ntype == "tank":
            attrs = {"min_level_m": n.min_level, "max_level_m": n.max_level, "diameter_m": n.diameter, "init_level_m": n.init_level}
        if ntype == "reservoir":
            attrs = {"head_m": float(n.base_head)}
        if ntype == "junction":
            attrs = {"demand_pattern": n.demand_timeseries_list[0].pattern_name if n.demand_timeseries_list else None}
        db.add(NetworkNode(id=name, node_type=ntype, zone=zones[name], x=n.coordinates[0], y=n.coordinates[1],
                           elevation_m=float(elev), base_demand_lps=bd, attributes=attrs))
    db.flush()
    for name, l in wn.links():
        ltype = {"Pipe": "pipe", "Pump": "pump", "Valve": "valve"}.get(l.link_type, "pipe")
        if ltype == "pipe":
            pm = meta["pipes"][name]
            db.add(NetworkPipe(id=name, link_type="pipe", start_node=l.start_node_name, end_node=l.end_node_name,
                               zone=pm["zone"], length_m=l.length, diameter_mm=pm["diameter_mm"], roughness=l.roughness,
                               material=pm["material"], install_year=pm["install_year"]))
        elif ltype == "pump":
            db.add(NetworkPipe(id=name, link_type="pump", start_node=l.start_node_name, end_node=l.end_node_name,
                               zone="A", attributes={"curve_lps_m": meta["pump_curve_lps_m"], **meta["pumps"][name]}))
        else:
            vm = meta["valves"][name]
            db.add(NetworkPipe(id=name, link_type="valve", start_node=l.start_node_name, end_node=l.end_node_name,
                               zone=vm["zone"], diameter_mm=l.diameter * 1000,
                               attributes={"valve_type": vm["type"], "setting": vm["setting"]}))
    db.flush()
    for name, n in wn.nodes():
        ntype = {"Junction": "junction", "Reservoir": "reservoir", "Tank": "tank"}[n.node_type]
        init = {"nominal_pressure_m": round(nominal.get(name, 0.0), 2)}
        db.add(NetworkAsset(id=name, asset_type=ntype, node_id=name, zone=zones[name], initial_state=init,
                            state=dict(init), operational_status="normal"))
    for name, l in wn.links():
        ltype = {"Pipe": "pipe", "Pump": "pump", "Valve": "valve"}.get(l.link_type, "pipe")
        zone = meta["pipes"][name]["zone"] if ltype == "pipe" else ("A" if ltype == "pump" else meta["valves"][name]["zone"])
        init = {"status": "open" if ltype != "pump" else ("on" if name == "PU1" else "scheduled")}
        db.add(NetworkAsset(id=name, asset_type=ltype, link_id=name, zone=zone, initial_state=init, state=dict(init),
                            operational_status="normal"))
    db.flush()
    for s in SENSORS:
        db.add(Sensor(id=s.sensor_id, asset_id=s.asset_id, measurement_type=s.measurement_type, unit=s.unit,
                      noise_sd=s.noise_sd))
    for t in TEMPLATES:
        sc = simsvc.Scenario.from_dict(t)
        db.add(SimulationScenario(name=t["name"], scenario_type=sc.scenario_type, params=sc.to_dict(), seed=sc.seed,
                                  duration_h=24, is_template=True))
    db.add(TwinMeta(key="field", value=dict(DEFAULT_FIELD)))
    db.add(TwinMeta(key="config", value=dict(DEFAULT_CONFIG)))
    db.commit()
    log.info("Réseau initialisé : %d nœuds, %d arcs, %d capteurs", wn.num_nodes, wn.num_links, len(SENSORS))
    return True


def get_meta(db: Session, key: str) -> dict:
    m = db.get(TwinMeta, key)
    return dict(m.value) if m else {}


def set_meta(db: Session, key: str, value: dict):
    m = db.get(TwinMeta, key)
    if m is None:
        db.add(TwinMeta(key=key, value=value))
    else:
        m.value = value
