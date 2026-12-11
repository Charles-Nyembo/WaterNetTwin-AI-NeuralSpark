"""Service de simulation hydraulique (WNTR).

- `load_network()` charge le fichier EPANET `.inp` et les métadonnées du réseau.
- `Scenario` décrit un scénario reproductible (type, paramètres, graine, durée).
- `build_real_network()` construit le réseau « terrain » simulé : modèle nominal + incertitudes
  (demandes, rugosités) + défaut du scénario (fuite, panne de pompe, vanne bloquée).
- `simulate()` exécute WNTR (WNTRSimulator : il gère les fuites dépendantes de la pression
  avec heure de début).

Modèle de fuite (WNTR) : L = Cd · A · sqrt(2 g) · max(P, 0)^α avec α = 0,5 (orifice), soit
L = C · max(P,0)^α avec C = Cd · A · sqrt(2g). La taille d'une fuite est donnée en L/s à la
pression nominale du point de fuite ; on en déduit l'aire A. Le débit réel dépend ensuite de
la pression simulée (une baisse de pression réduit la fuite).
"""
from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field, asdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import wntr
from wntr.network.controls import Control, ControlAction, SimTimeCondition

ROOT = Path(__file__).resolve().parents[2]
INP_PATH = ROOT / "simulation" / "network" / "municipal_network.inp"
META_PATH = ROOT / "simulation" / "network" / "network_metadata.json"

G = 9.81
CD = 0.75
LEAK_ALPHA = 0.5
STEP_S = 1800

SCENARIO_TYPES = ["normal", "leak", "pump_failure", "valve_malfunction", "sensor_fault"]
LEAK_SIZES = {"small": (1.0, 2.5), "medium": (2.5, 6.0), "large": (6.0, 14.0)}  # L/s à pression nominale


@dataclass
class Scenario:
    """Scénario reproductible. Tous les tirages aléatoires dépendent de `seed`."""
    scenario_type: str = "normal"
    seed: int = 0
    duration_h: int = 24
    # fuite
    pipe_id: str | None = None
    leak_lps: float | None = None
    start_h: float | None = None
    # pompe / vanne
    asset_id: str | None = None
    mode: str | None = None          # vanne : "stuck_open" | "stuck_closed" ; capteur : "bias" | "stuck" | "drift"
    sensor_id: str | None = None
    magnitude: float | None = None   # amplitude du défaut capteur
    # incertitudes du « terrain » (écarts au modèle du jumeau)
    demand_node_sd: float = 0.05
    demand_time_sd: float = 0.03
    roughness_sd: float = 0.03
    name: str | None = None
    extra: dict = field(default_factory=dict)

    def to_dict(self):
        return asdict(self)

    @classmethod
    def from_dict(cls, d):
        keys = cls.__dataclass_fields__.keys()
        return cls(**{k: v for k, v in d.items() if k in keys})

    def label(self):
        if self.scenario_type == "leak":
            return f"Fuite {self.leak_lps:.1f} L/s sur {self.pipe_id} à t={self.start_h} h"
        if self.scenario_type == "pump_failure":
            return f"Panne de la pompe {self.asset_id} à t={self.start_h} h"
        if self.scenario_type == "valve_malfunction":
            return f"Vanne {self.asset_id} {self.mode} à t={self.start_h} h"
        if self.scenario_type == "sensor_fault":
            return f"Capteur {self.sensor_id} défaillant ({self.mode}) à t={self.start_h} h"
        return "Fonctionnement normal"


@lru_cache(maxsize=1)
def _base_network_cached():
    return wntr.network.WaterNetworkModel(str(INP_PATH))


def load_network() -> wntr.network.WaterNetworkModel:
    """Copie indépendante du modèle nominal (le jumeau)."""
    return copy.deepcopy(_base_network_cached())


@lru_cache(maxsize=1)
def load_metadata() -> dict:
    return json.loads(META_PATH.read_text())


def set_duration(wn, hours):
    wn.options.time.duration = int(hours * 3600)
    wn.options.time.hydraulic_timestep = STEP_S
    wn.options.time.report_timestep = STEP_S


def leak_area_for_flow(q_lps: float, pressure_m: float) -> float:
    """Aire d'orifice (m²) donnant q_lps L/s à la pression pressure_m (m)."""
    p = max(pressure_m, 5.0)
    return (q_lps / 1000.0) / (CD * np.sqrt(2 * G * p ** (2 * LEAK_ALPHA)))


def add_pipe_leak(wn, pipe_id: str, q_lps: float, start_h: float, nominal_pressure: float,
                  end_h: float | None = None) -> str:
    """Coupe la conduite en son milieu et y place une fuite (orifice) active à partir de start_h."""
    node_id = f"LK_{pipe_id}"
    wntr.morph.split_pipe(wn, pipe_id, f"{pipe_id}_b", node_id, split_at_point=0.5, return_copy=False)
    area = leak_area_for_flow(q_lps, nominal_pressure)
    wn.get_node(node_id).add_leak(wn, area=area, discharge_coeff=CD, start_time=int(start_h * 3600),
                                  end_time=None if end_h is None else int(end_h * 3600))
    return node_id


@lru_cache(maxsize=1)
def nominal_pressures() -> dict:
    """Pression moyenne de chaque jonction sur 24 h, réseau nominal (sert à dimensionner les fuites)."""
    wn = load_network()
    set_duration(wn, 24)
    res = simulate(wn)
    return res.node["pressure"].mean().to_dict()


def pipe_nominal_pressure(wn, pipe_id):
    p = nominal_pressures()
    link = wn.get_link(pipe_id)
    vals = [p.get(n) for n in (link.start_node_name, link.end_node_name)]
    vals = [v for v in vals if v is not None]
    return float(np.mean(vals)) if vals else 30.0


def _perturb_uncertainties(wn, sc: Scenario, rng):
    """Écarts entre le terrain et le modèle : demandes (statique + horaire) et rugosités."""
    for name, j in wn.junctions():
        f = max(0.5, rng.normal(1.0, sc.demand_node_sd))
        for d in j.demand_timeseries_list:
            d.base_value *= f
    for pname in ("RES", "COM"):
        pat = wn.get_pattern(pname)
        mult = np.asarray(pat.multipliers, float)
        pat.multipliers = list(mult * np.clip(rng.normal(1.0, sc.demand_time_sd, len(mult)), 0.8, 1.2))
    for name, p in wn.pipes():
        p.roughness = float(p.roughness * np.clip(rng.normal(1.0, sc.roughness_sd), 0.9, 1.1))


def _close_from(wn, link_id, t_s, tag):
    """Force la fermeture d'un organe à partir de t_s (supprime les commandes ultérieures)."""
    link = wn.get_link(link_id)
    for cname in list(wn.control_name_list):
        ctrl = wn.get_control(cname)
        if link in ctrl.requires():
            # commandes horaires de programmation : on retire celles postérieures à la panne
            cond = ctrl.condition
            if isinstance(cond, SimTimeCondition) and cond._threshold >= t_s:
                wn.remove_control(cname)
    if t_s <= 0:
        link.initial_status = wntr.network.LinkStatus.Closed
    else:
        wn.add_control(f"{tag}_{link_id}", Control(SimTimeCondition(wn, "=", int(t_s)),
                                                   ControlAction(link, "status", wntr.network.LinkStatus.Closed)))


def build_real_network(sc: Scenario, with_uncertainty: bool = True):
    """Réseau « terrain » pour un scénario. Retourne (wn, info)."""
    rng = np.random.default_rng(sc.seed)
    wn = load_network()
    set_duration(wn, sc.duration_h)
    info = {}
    if with_uncertainty:
        _perturb_uncertainties(wn, sc, rng)
    t0 = int((sc.start_h or 0) * 3600)
    if sc.scenario_type == "leak":
        pn = pipe_nominal_pressure(wn, sc.pipe_id)
        info["leak_node"] = add_pipe_leak(wn, sc.pipe_id, sc.leak_lps, sc.start_h or 0, pn)
        info["nominal_pressure_m"] = pn
    elif sc.scenario_type == "pump_failure":
        _close_from(wn, sc.asset_id, t0, "FAIL")
    elif sc.scenario_type == "valve_malfunction":
        v = wn.get_link(sc.asset_id)
        if sc.mode == "stuck_closed":
            if v.valve_type == "TCV":
                act = ControlAction(v, "setting", 1.0e4)       # TCV quasi fermée (perte de charge énorme)
            else:
                act = ControlAction(v, "status", wntr.network.LinkStatus.Closed)
        else:  # stuck_open : le régulateur ne régule plus (pleine ouverture)
            act = ControlAction(v, "status", wntr.network.LinkStatus.Open)
        wn.add_control(f"VALVE_{sc.asset_id}", Control(SimTimeCondition(wn, "=", max(t0, STEP_S)), act))
    return wn, info


def simulate(wn, pdd: bool = False):
    wn = copy.deepcopy(wn)
    if pdd:
        wn.options.hydraulic.demand_model = "PDD"
        wn.options.hydraulic.required_pressure = 20.0
        wn.options.hydraulic.minimum_pressure = 0.0
    sim = wntr.sim.WNTRSimulator(wn)
    return sim.run_sim()


def twin_network(duration_h: int = 24):
    """Modèle du jumeau : réseau nominal, sans incertitude ni défaut."""
    wn = load_network()
    set_duration(wn, duration_h)
    return wn


def run_scenario(sc: Scenario):
    """Exécute le scénario terrain et la prédiction du jumeau. Retourne (res_terrain, res_jumeau, info)."""
    wn, info = build_real_network(sc)
    real = simulate(wn)
    twin = simulate(twin_network(sc.duration_h))
    info["leak_flow_lps"] = None
    if sc.scenario_type == "leak":
        q = real.node["leak_demand"][info["leak_node"]] * 1000
        info["leak_flow_lps"] = q.round(3).tolist()
    return real, twin, info


def hydraulic_summary(res, wn=None) -> dict:
    """Indicateurs de cohérence hydraulique d'une simulation."""
    p = res.node["pressure"]
    junc = [c for c in p.columns if c.startswith("J")]
    q = res.link["flowrate"] * 1000
    d = res.node["demand"] * 1000
    return {
        "pressure_min_m": float(p[junc].min().min()),
        "pressure_mean_m": float(p[junc].mean().mean()),
        "pressure_max_m": float(p[junc].max().max()),
        "negative_pressure_nodes": int((p[junc].min() < 0).sum()),
        "low_pressure_nodes_20m": int((p[junc].min() < 20).sum()),
        "supply_lps_mean": float(q[["PU1", "PU2"]].sum(axis=1).mean()),
        "demand_lps_mean": float(d[junc].sum(axis=1).mean()),
        "tank_levels_end_m": {t: float(p[t].iloc[-1]) for t in ("T1", "T2") if t in p},
        "velocity_max_ms": float(res.link["velocity"].abs().max().max()),
    }
