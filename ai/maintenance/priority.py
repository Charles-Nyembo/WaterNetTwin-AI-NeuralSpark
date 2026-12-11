"""Module D — criticité hydraulique, coûts et priorisation des interventions.

Criticité (par conduite) : on ferme la conduite dans le jumeau (WNTR, demande dépendante de la
pression, pression requise 20 m) et on mesure
   - la part de demande non desservie sur 24 h,
   - le nombre de nœuds sous 20 m,
puis Criticality = poids_zone × (0,2 + 0,8 × impact normalisé) ; le poids de zone traduit la
criticité du service (A alimentation 1,0 ; C commercial 0,8 ; B résidentiel 0,6 ; D 0,4).
Coût (hypothèse indicative, USD) : réparation = 900 + 6 × D_mm ; renouvellement =
L × (60 + 0,9 × D_mm). Coût inconnu -> médiane, signalé.

Priorité configurable :
   Priority(i) = Risk_n(i)^w_r × Criticality_n(i)^w_c / Cost_n(i)^w_k
avec chaque variable normalisée sur [0,05 ; 1] (le plancher évite les divisions par ~0 et les
priorités nulles). Disponibilité des ressources : les `crews` premières recommandations sont
« planifiables », les suivantes « en attente de ressources ».
"""
from __future__ import annotations

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import wntr

from simulation.services import simulator as simsvc

ROOT = Path(__file__).resolve().parents[2]
CRIT_CACHE = ROOT / "ai" / "models" / "pipe_criticality.json"
REQ_P = 20.0


def _closure_impact(pipe_id):
    wn = simsvc.twin_network(24)
    if pipe_id is not None:
        wn.get_link(pipe_id).initial_status = wntr.network.LinkStatus.Closed
    res = simsvc.simulate(wn, pdd=True)
    junc = [n for n in wn.junction_name_list]
    dem = res.node["demand"][junc].clip(lower=0).sum().sum()
    p = res.node["pressure"][junc]
    return pipe_id, float(dem), int((p.min() < REQ_P).sum())


def compute_criticality(workers=4):
    wn = simsvc.twin_network(24)
    pipes = list(wn.pipe_name_list)
    _, d0, low0 = _closure_impact(None)
    with ProcessPoolExecutor(workers) as ex:
        outs = list(ex.map(_closure_impact, pipes))
    meta = simsvc.load_metadata()
    crit = {}
    for pid, d, low in outs:
        unmet = max(0.0, (d0 - d) / d0)
        crit[pid] = {"unmet_demand_frac": unmet, "low_pressure_nodes": max(0, low - low0)}
    max_u = max(c["unmet_demand_frac"] for c in crit.values()) or 1.0
    max_l = max(c["low_pressure_nodes"] for c in crit.values()) or 1
    for pid, c in crit.items():
        zone = meta["pipes"][pid]["zone"]
        w = meta["zones"][zone]["criticality"]
        impact = 0.6 * c["unmet_demand_frac"] / max_u + 0.4 * c["low_pressure_nodes"] / max_l
        c.update({"zone": zone, "zone_weight": w, "hydraulic_impact": impact,
                  "criticality": w * (0.2 + 0.8 * impact)})
    CRIT_CACHE.write_text(json.dumps(crit, indent=1))
    return crit


def load_criticality():
    if CRIT_CACHE.exists():
        return json.loads(CRIT_CACHE.read_text())
    return compute_criticality()


def costs(static: pd.DataFrame) -> pd.DataFrame:
    d = static["diameter_mm"].astype(float)
    L = static["length_m"].astype(float)
    return pd.DataFrame({"repair_cost": 900 + 6 * d, "renewal_cost": L * (60 + 0.9 * d)}, index=static.index)


def _norm(x: pd.Series, floor=0.05):
    lo, hi = float(x.min()), float(x.max())
    if hi - lo < 1e-12:
        return pd.Series(1.0, index=x.index)
    return floor + (1 - floor) * (x - lo) / (hi - lo)


DEFAULT_WEIGHTS = {"risk": 1.0, "criticality": 1.0, "cost": 1.0}


def prioritize(risk_df: pd.DataFrame, crit: dict, cost_df: pd.DataFrame, weights: dict | None = None,
               crews: int = 3, suspected: dict | None = None, action: str = "renewal") -> pd.DataFrame:
    """Classe les conduites. `suspected` : pipe -> probabilité de fuite (boost du risque immédiat)."""
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    df = pd.DataFrame(index=risk_df.index)
    df["risk"] = risk_df["risk_score"]
    if suspected:
        # une fuite suspectée rend une intervention immédiate : risque effectif = max(risque, P(fuite))
        df["leak_probability"] = pd.Series(suspected).reindex(df.index).fillna(0.0)
        df["risk"] = np.maximum(df["risk"], df["leak_probability"])
    else:
        df["leak_probability"] = 0.0
    df["criticality"] = pd.Series({k: v["criticality"] for k, v in crit.items()}).reindex(df.index)
    cost_col = "repair_cost" if action == "repair" else "renewal_cost"
    cost = cost_df[cost_col].reindex(df.index)
    df["cost_unknown"] = cost.isna()
    df["cost"] = cost.fillna(cost.median())
    rn, cn, kn = _norm(df["risk"]), _norm(df["criticality"].fillna(df["criticality"].median())), _norm(df["cost"])
    df["priority"] = rn ** w["risk"] * cn ** w["criticality"] / kn ** w["cost"]
    df["priority"] = df["priority"] / df["priority"].max()
    # part de chaque facteur (décomposition logarithmique relative à la conduite médiane)
    lr, lc, lk = np.log(rn) * w["risk"], np.log(cn) * w["criticality"], -np.log(kn) * w["cost"]
    lr, lc, lk = lr - lr.median(), lc - lc.median(), lk - lk.median()
    df["factor_risk"], df["factor_criticality"], df["factor_cost"] = lr, lc, lk
    df = df.sort_values("priority", ascending=False)
    df["rank"] = np.arange(1, len(df) + 1)
    df["resource_status"] = np.where(df["rank"] <= crews, "planifiable", "en attente de ressources")
    df["rationale"] = [_rationale(r) for _, r in df.iterrows()]
    return df


def _rationale(r):
    parts = []
    if r["leak_probability"] > 0.2:
        parts.append(f"fuite suspectée (P={r['leak_probability']:.0%})")
    f = {"risque de défaillance": r["factor_risk"], "criticité du service": r["factor_criticality"],
         "coût d'intervention": r["factor_cost"]}
    top = sorted(f.items(), key=lambda kv: -kv[1])
    for name, v in top:
        if v > 0.15:
            parts.append(f"{name} élevé(e)" if name != "coût d'intervention" else "coût modéré")
    if r["cost_unknown"]:
        parts.append("coût inconnu (médiane utilisée)")
    return ", ".join(parts) if parts else "profil moyen"
