"""Service de comparaison de deux simulations (ex. terrain vs jumeau, ou scénario vs référence)."""
from __future__ import annotations

import pandas as pd


def compare_results(res_a, res_b, start_idx: int = 0) -> dict:
    """Écarts a − b sur les pressions des nœuds et les débits des arcs communs (à partir de start_idx)."""
    pa, pb = res_a.node["pressure"], res_b.node["pressure"]
    nodes = [c for c in pb.columns if c in pa.columns]
    dP = (pa[nodes] - pb[nodes]).iloc[start_idx:]
    qa, qb = res_a.link["flowrate"] * 1000, res_b.link["flowrate"] * 1000
    links = [c for c in qb.columns if c in qa.columns]
    dQ = (qa[links] - qb[links]).iloc[start_idx:]
    node_tbl = pd.DataFrame({"mean_dp_m": dP.mean(), "min_dp_m": dP.min(), "max_abs_dp_m": dP.abs().max()})
    link_tbl = pd.DataFrame({"mean_dq_lps": dQ.mean(), "max_abs_dq_lps": dQ.abs().max()})
    return {
        "nodes": node_tbl.round(4),
        "links": link_tbl.round(4),
        "most_affected_nodes": node_tbl["mean_dp_m"].sort_values().head(5).round(3).to_dict(),
        "most_affected_links": link_tbl["max_abs_dq_lps"].sort_values(ascending=False).head(5).round(3).to_dict(),
        "rmse_pressure_m": float(((dP ** 2).mean().mean()) ** 0.5),
    }
