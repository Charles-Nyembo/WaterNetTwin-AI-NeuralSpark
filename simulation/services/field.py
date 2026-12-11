"""Réseau « terrain » persistant et configuration opérationnelle partagée.

- `field`  : défauts physiques présents dans le réseau simulé (fuites actives, pompes en panne,
             vannes bloquées, capteurs défaillants). Un défaut persiste d'une journée à l'autre
             jusqu'à ce qu'une intervention l'élimine sur le terrain (exécutée par l'opérateur).
- `config` : actions d'exploitation exécutées (conduites sectionnées, consigne PRV abaissée,
             PU2 arrêtée). Elles s'appliquent au terrain ET au modèle du jumeau, puisque le jumeau
             connaît les manœuvres qui ont été effectivement réalisées.
Le jumeau, lui, ne connaît jamais les défauts du terrain : il doit les inférer des observations.
"""
from __future__ import annotations

import wntr
from wntr.network.controls import Control, ControlAction, SimTimeCondition

from . import simulator as simsvc


def apply_config(wn, config: dict):
    closed = wntr.network.LinkStatus.Closed
    for lid in config.get("closed_links", []):
        for name in (lid, f"{lid}_b"):
            if name in wn.link_name_list:
                wn.get_link(name).initial_status = closed
                for c in list(wn.control_name_list):
                    if wn.get_link(name) in wn.get_control(c).requires():
                        wn.remove_control(c)
    off = float(config.get("prv_offset_m", 0.0) or 0.0)
    if off:
        v = wn.get_link("V-D1")
        v.initial_setting = float(v.initial_setting) + off
        v.setting = v.initial_setting
    if config.get("pu2_disabled"):
        pu2 = wn.get_link("PU2")
        for c in list(wn.control_name_list):
            if pu2 in wn.get_control(c).requires():
                wn.remove_control(c)
        pu2.initial_status = closed
    return wn


def twin_model(config: dict, duration_h=24):
    return apply_config(simsvc.twin_network(duration_h), config)


def field_model(sc: simsvc.Scenario, field: dict, config: dict):
    """Réseau terrain : incertitudes + défaut du scénario + défauts persistants + manœuvres."""
    wn, info = simsvc.build_real_network(sc)
    closed_cfg = set(config.get("closed_links", []))
    for lk in field.get("active_leaks", []):
        if lk["pipe_id"] == sc.pipe_id and sc.scenario_type == "leak":
            continue
        if lk["pipe_id"] in closed_cfg:
            continue  # tronçon sectionné : la fuite ne débite plus
        pn = simsvc.pipe_nominal_pressure(wn, lk["pipe_id"])
        simsvc.add_pipe_leak(wn, lk["pipe_id"], lk["leak_lps"], 0.0, pn)
    for pf in field.get("pump_failures", []):
        if not (sc.scenario_type == "pump_failure" and sc.asset_id == pf["asset_id"]):
            simsvc._close_from(wn, pf["asset_id"], 0, "PERSIST")
    for vf in field.get("valve_faults", []):
        if not (sc.scenario_type == "valve_malfunction" and sc.asset_id == vf["asset_id"]):
            v = wn.get_link(vf["asset_id"])
            if vf["mode"] == "stuck_closed":
                act = ControlAction(v, "setting", 1.0e4) if v.valve_type == "TCV" else \
                    ControlAction(v, "status", wntr.network.LinkStatus.Closed)
            else:
                act = ControlAction(v, "status", wntr.network.LinkStatus.Open)
            wn.add_control(f"PERSIST_{vf['asset_id']}", Control(SimTimeCondition(wn, "=", simsvc.STEP_S), act))
    if sc.scenario_type == "leak" and sc.pipe_id in closed_cfg:
        raise ValueError(f"La conduite {sc.pipe_id} est sectionnée : impossible d'y simuler une fuite")
    apply_config(wn, config)
    return wn, info


def sensor_faults(sc: simsvc.Scenario, field: dict):
    """Défaut capteur à appliquer aux observations (scénario prioritaire, sinon persistant)."""
    if sc.scenario_type == "sensor_fault":
        return {"sensor_id": sc.sensor_id, "mode": sc.mode, "magnitude": sc.magnitude,
                "start_idx": int((sc.start_h or 0) * 3600 // simsvc.STEP_S)}
    for f in field.get("sensor_faults", []):
        return {"sensor_id": f["sensor_id"], "mode": f["mode"], "magnitude": f.get("magnitude"), "start_idx": 0}
    return None


def register_scenario_fault(sc: simsvc.Scenario, field: dict) -> dict:
    """Après une journée simulée, le défaut injecté reste présent sur le terrain."""
    f = {k: list(v) for k, v in field.items()}
    if sc.scenario_type == "leak":
        f["active_leaks"] = [x for x in f.get("active_leaks", []) if x["pipe_id"] != sc.pipe_id] + [
            {"pipe_id": sc.pipe_id, "leak_lps": sc.leak_lps}]
    elif sc.scenario_type == "pump_failure":
        f["pump_failures"] = [x for x in f.get("pump_failures", []) if x["asset_id"] != sc.asset_id] + [
            {"asset_id": sc.asset_id}]
    elif sc.scenario_type == "valve_malfunction":
        f["valve_faults"] = [x for x in f.get("valve_faults", []) if x["asset_id"] != sc.asset_id] + [
            {"asset_id": sc.asset_id, "mode": sc.mode}]
    elif sc.scenario_type == "sensor_fault":
        f["sensor_faults"] = [x for x in f.get("sensor_faults", []) if x["sensor_id"] != sc.sensor_id] + [
            {"sensor_id": sc.sensor_id, "mode": sc.mode, "magnitude": sc.magnitude}]
    return f
