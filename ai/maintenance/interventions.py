"""Simulation et comparaison d'interventions sur une conduite suspecte (WNTR, 24 h).

Le jumeau simule l'état « réseau + fuite estimée » (débit estimé par la localisation) puis
chaque option d'intervention :
  - none               : ne rien faire, la fuite continue ;
  - pressure_reduction : gestion de pression (zone D : consigne du PRV abaissée de 6 m ;
                         ailleurs : arrêt de la pompe d'appoint PU2) — réduit la fuite sans la supprimer ;
  - isolate            : fermeture de la conduite (sectionnement) — fuite stoppée, clients impactés ;
  - repair             : réparation planifiée (sectionnement pendant `repair_hours`, puis remise en
                         service sans fuite) ;
  - renewal            : renouvellement (sectionnement plus long, coût plus élevé, risque futur réduit).
Indicateurs (demande dépendante de la pression, 20 m requis) : volume perdu, demande non
desservie, pression minimale, nœuds sous 20 m, coût direct indicatif.
Score d'aide à la décision (hypothèses économiques documentées, modifiables) :
  coût équivalent = coût direct + 0,8 USD/m³ × volume perdu + 4 USD/m³ × demande non desservie,
  volumes extrapolés sur un horizon de décision de 30 jours (une fuite non réparée, ou un
  sectionnement sans réparation, persistent ; une réparation est un impact ponctuel).
L'option recommandée minimise ce coût équivalent ; l'opérateur reste décisionnaire.
"""
from __future__ import annotations

import copy

import numpy as np
import wntr
from wntr.network.controls import Control, ControlAction, SimTimeCondition

from simulation.services import simulator as simsvc
from .priority import costs as cost_table

WATER_VALUE = 0.8      # USD / m³ perdu (hypothèse)
UNMET_PENALTY = 4.0    # USD / m³ non desservi (hypothèse)
REQ_P = 20.0

OPTIONS = {
    "none": "Ne rien faire (surveillance)",
    "pressure_reduction": "Gestion de pression",
    "isolate": "Sectionnement (sans réparation)",
    "repair": "Réparation planifiée",
    "renewal": "Renouvellement de la conduite",
}


def _at(wn, t_s, link, attr, value, tag):
    wn.add_control(tag, Control(SimTimeCondition(wn, "=", int(t_s)), ControlAction(link, attr, value)))


def simulate_option(pipe_id: str, leak_lps: float, option: str, repair_hours: float = 4.0,
                    start_h: float = 2.0, base_wn=None, horizon_days: int = 30):
    wn = copy.deepcopy(base_wn) if base_wn is not None else simsvc.twin_network(24)
    simsvc.set_duration(wn, 24)
    pn = simsvc.pipe_nominal_pressure(wn, pipe_id)
    zone = simsvc.load_metadata()["pipes"][pipe_id]["zone"]
    t0 = int(start_h * 3600)
    leak_end = None
    duration = 0.0
    closed = wntr.network.LinkStatus.Closed
    opened = wntr.network.LinkStatus.Open
    if option in ("repair", "renewal"):
        duration = repair_hours if option == "repair" else 2 * repair_hours
        leak_end = start_h  # le sectionnement arrête la fuite au début des travaux
    if option == "isolate":
        leak_end = start_h
    node = simsvc.add_pipe_leak(wn, pipe_id, max(leak_lps, 0.05), 0.0, pn,
                                end_h=leak_end)
    halves = [wn.get_link(pipe_id), wn.get_link(f"{pipe_id}_b")]
    if option in ("isolate", "repair", "renewal"):
        for i, h in enumerate(halves):
            _at(wn, t0, h, "status", closed, f"ISO{i}")
            if option != "isolate":
                _at(wn, t0 + int(duration * 3600), h, "status", opened, f"REOPEN{i}")
    elif option == "pressure_reduction":
        if zone == "D":
            v = wn.get_link("V-D1")
            _at(wn, t0, v, "setting", float(v.initial_setting) - 6.0, "PRV_DOWN")
        else:
            pu2 = wn.get_link("PU2")
            for cname in list(wn.control_name_list):
                if pu2 in wn.get_control(cname).requires():
                    wn.remove_control(cname)
            pu2.initial_status = closed
    res = simsvc.simulate(wn, pdd=True)
    junc = [j for j in wn.junction_name_list if not j.startswith("LK_")]
    dt = simsvc.STEP_S
    leak = res.node["leak_demand"][node].clip(lower=0) if node in res.node["leak_demand"] else 0 * res.node["demand"][junc[0]]
    leak_m3 = float(leak.sum() * dt)
    # demande non desservie = demande nominale - demande servie (PDD)
    wn_nom = simsvc.twin_network(24)
    expected = {j: wn_nom.get_node(j).demand_timeseries_list for j in junc}
    served = res.node["demand"][junc].clip(lower=0)
    tvec = served.index.to_numpy()
    exp_mat = np.column_stack([
        np.array([sum(d.at(int(t)) for d in expected[j]) for t in tvec]) for j in junc])
    unmet = np.clip(exp_mat - served.to_numpy(), 0, None)
    unmet_m3 = float(unmet.sum() * dt)
    p = res.node["pressure"][junc]
    st = cost_table(simsvc_static_row(pipe_id))
    direct = {"none": 0.0, "pressure_reduction": 150.0, "isolate": 300.0,
              "repair": float(st["repair_cost"].iloc[0]), "renewal": float(st["renewal_cost"].iloc[0])}[option]
    # extrapolation à l'horizon de décision : la fuite (ou le sectionnement) persiste tant
    # qu'aucune réparation n'est faite ; une réparation est un impact ponctuel.
    if option in ("none", "pressure_reduction"):
        leak_h = leak_m3 + float(leak.iloc[-1]) * 86400 * (horizon_days - 1)
        unmet_h = unmet_m3 * horizon_days
    elif option == "isolate":
        leak_h = leak_m3
        unmet_h = unmet_m3 * horizon_days
    else:
        leak_h, unmet_h = leak_m3, unmet_m3
    equiv = direct + WATER_VALUE * leak_h + UNMET_PENALTY * unmet_h
    return {
        "option": option, "label": OPTIONS[option], "pipe_id": pipe_id,
        "leak_volume_m3_24h": round(leak_m3, 2),
        "leak_rate_end_lps": round(float(leak.iloc[-1] * 1000), 3),
        "unmet_demand_m3": round(unmet_m3, 2),
        "min_pressure_m": round(float(p.min().min()), 2),
        "nodes_below_20m": int((p.min() < REQ_P).sum()),
        "leak_volume_m3_horizon": round(leak_h, 1),
        "unmet_demand_m3_horizon": round(unmet_h, 1),
        "horizon_days": horizon_days,
        "direct_cost_usd": round(direct, 0),
        "work_duration_h": duration,
        "equivalent_cost_usd": round(equiv, 0),
        "removes_leak": option in ("isolate", "repair", "renewal"),
        "reduces_future_risk": option == "renewal",
    }


def simsvc_static_row(pipe_id):
    import pandas as pd
    m = simsvc.load_metadata()["pipes"][pipe_id]
    return pd.DataFrame([{"diameter_mm": m["diameter_mm"], "length_m": m["length_m"]}], index=[pipe_id])


def compare_interventions(pipe_id: str, leak_lps: float, options=None, repair_hours=4.0):
    options = options or list(OPTIONS)
    rows = [simulate_option(pipe_id, leak_lps, o, repair_hours) for o in options]
    best = min(rows, key=lambda r: r["equivalent_cost_usd"])
    for r in rows:
        r["recommended"] = r is best
    return {"pipe_id": pipe_id, "leak_lps_assumed": leak_lps, "options": rows,
            "recommended_option": best["option"],
            "assumptions": {"water_value_usd_m3": WATER_VALUE, "unmet_penalty_usd_m3": UNMET_PENALTY,
                            "required_pressure_m": REQ_P, "horizon_h": 24, "start_h": 2.0,
                            "repair_hours": repair_hours}}
