"""Module C — maintenance prédictive : score de vulnérabilité des conduites (EXPÉRIMENTAL).

AVERTISSEMENT : il n'existe aucun historique réel de casses pour ce réseau simulé.
L'historique utilisé est SYNTHÉTIQUE, généré par la loi documentée ci-dessous. Les modèles
apprennent donc à retrouver cette loi ; ils ne prédisent pas une durée de vie réelle.
La sortie est une probabilité de casse sur un horizon H = 1 an *au sens du générateur
synthétique*, présentée comme un « score expérimental de vulnérabilité ».

Variables :
  - issues du modèle hydraulique (WNTR) : diamètre, longueur, pression moyenne, écart-type de
    pression sur 24 h ;
  - issues des métadonnées synthétiques du réseau : matériau, année de pose (âge), zone ;
  - synthétiques supplémentaires : corrosivité du sol (champ spatial), trafic (zone C = fort) ;
  - historiques : casses des 5 dernières années, casses totales, interventions récentes.

Loi génératrice (hypothèse, coefficients inventés mais plausibles) — taux de casse annuel :
  λ = L_km · l0[mat] · (âge/40)^k[mat] · exp(0,04 (Pmoy − 40) + 0,25 σP + 0,6 sol_fort
        + 0,3 sol_moyen + 0,3 trafic − 0,004 (D_mm − 150)) · (1 + 0,3 · min(casses_5ans, 5))
  casses(année) ~ Poisson(λ), simulées de 2006 à 2025, pour 16 historiques indépendants
  (réplicats Monte-Carlo, 16) du même réseau : 53 conduites seules donneraient trop peu de casses.
Pas de repondération des classes : les probabilités restent calibrées sur le taux de casse ;
le seuil de décision (alerte) est choisi sur la validation (F1 maximal).
Évaluation : apprentissage = réplicats 0-9, années 2006-2019 ; validation = réplicats 0-9,
2020-2022 ; test = réplicats 10-15 (historiques jamais vus), 2023-2025.
Le réplicat 0 sert d'historique « officiel » du réseau pour l'inférence.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

from simulation.services import simulator as simsvc

MAT_L0 = {"Fonte grise": 0.14, "Amiante-ciment": 0.11, "Acier": 0.08, "Fonte ductile": 0.04, "PVC": 0.05}
MAT_K = {"Fonte grise": 1.6, "Amiante-ciment": 1.4, "Acier": 1.3, "Fonte ductile": 1.0, "PVC": 0.8}
MATERIALS = list(MAT_L0)
YEARS = list(range(2006, 2026))
NOW = 2026
FEATURES = ["age", "diameter_mm", "length_m", "pressure_mean", "pressure_std", "soil_high", "soil_med",
            "traffic", "breaks_5y", "breaks_total"] + [f"mat_{m}" for m in MATERIALS]
FEATURE_LABELS = {"age": "Âge", "diameter_mm": "Diamètre", "length_m": "Longueur",
                  "pressure_mean": "Pression moyenne", "pressure_std": "Variabilité de pression",
                  "soil_high": "Sol très corrosif", "soil_med": "Sol moyennement corrosif",
                  "traffic": "Trafic routier", "breaks_5y": "Casses (5 ans)", "breaks_total": "Casses (total)",
                  **{f"mat_{m}": f"Matériau {m}" for m in MATERIALS}}


def pipe_static_table(seed: int = 7) -> pd.DataFrame:
    """Attributs statiques des conduites (hydrauliques WNTR + synthétiques)."""
    rng = np.random.default_rng(seed)
    meta = simsvc.load_metadata()
    wn = simsvc.twin_network(24)
    res = simsvc.simulate(wn)
    p = res.node["pressure"]
    rows = []
    centers = rng.uniform([0, 300], [3800, 2800], size=(4, 2))
    amps = rng.normal(0, 1, 4)
    for name, pipe in wn.pipes():
        a, b = pipe.start_node_name, pipe.end_node_name
        ends = [n for n in (a, b) if n in p.columns and n.startswith("J")]
        pm = float(p[ends].mean().mean()) if ends else 40.0
        ps = float(p[ends].std().mean()) if ends else 1.0
        xy = (np.array(wn.get_node(a).coordinates) + np.array(wn.get_node(b).coordinates)) / 2
        f = sum(am * np.exp(-np.sum((xy - c) ** 2) / 900.0 ** 2) for am, c in zip(amps, centers)) + rng.normal(0, 0.3)
        pm_meta = meta["pipes"][name]
        rows.append({"pipe_id": name, "zone": pm_meta["zone"], "material": pm_meta["material"],
                     "install_year": pm_meta["install_year"], "diameter_mm": pm_meta["diameter_mm"],
                     "length_m": pm_meta["length_m"], "pressure_mean": pm, "pressure_std": ps,
                     "soil": "fort" if f > 0.5 else ("moyen" if f > -0.3 else "faible"),
                     "traffic": 1.0 if pm_meta["zone"] == "C" else 0.0})
    return pd.DataFrame(rows).set_index("pipe_id")


def true_rate(row, age, breaks_5y):
    mat = row["material"]
    return (row["length_m"] / 1000 * MAT_L0[mat] * (max(age, 1) / 40) ** MAT_K[mat]
            * np.exp(0.04 * (row["pressure_mean"] - 40) + 0.25 * row["pressure_std"]
                     + 0.6 * (row["soil"] == "fort") + 0.3 * (row["soil"] == "moyen")
                     + 0.3 * row["traffic"] - 0.004 * (row["diameter_mm"] - 150))
            * (1 + 0.3 * min(breaks_5y, 5)))


def features_for(row, year, history: list[int]):
    """history : casses par année pour les années < year (liste alignée sur YEARS[:...])."""
    age = year - row["install_year"]
    b5 = int(sum(history[-5:]))
    f = {"age": age, "diameter_mm": row["diameter_mm"], "length_m": row["length_m"],
         "pressure_mean": row["pressure_mean"], "pressure_std": row["pressure_std"],
         "soil_high": float(row["soil"] == "fort"), "soil_med": float(row["soil"] == "moyen"),
         "traffic": row["traffic"], "breaks_5y": b5, "breaks_total": int(sum(history))}
    for m in MATERIALS:
        f[f"mat_{m}"] = float(row["material"] == m)
    return f


N_REPLICAS = 16


def synth_history(static: pd.DataFrame, seed: int = 11, replica: int = 0):
    """Historique synthétique de casses 2006-2025 (panel conduite x année) d'un réplicat."""
    rng = np.random.default_rng(seed + 1000 * replica)
    rows, hist = [], {}
    for pid, row in static.iterrows():
        h = []
        for y in YEARS:
            if y < row["install_year"]:
                h.append(0)
                continue
            f = features_for(row, y, h)
            lam = true_rate(row, y - row["install_year"], f["breaks_5y"])
            n = int(rng.poisson(lam))
            rows.append({"pipe_id": pid, "replica": replica, "year": y, **f, "breaks": n, "y": int(n > 0),
                         "true_rate": lam})
            h.append(n)
        hist[pid] = h
    return pd.DataFrame(rows), hist


def _models():
    return {
        "logistic_regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000, C=0.5)),
        "random_forest": RandomForestClassifier(n_estimators=300, min_samples_leaf=10, random_state=0, n_jobs=-1),
        "xgboost": XGBClassifier(n_estimators=250, max_depth=3, learning_rate=0.05, subsample=0.8,
                                 colsample_bytree=0.8, random_state=0, eval_metric="logloss"),
    }


def _metrics(y, p, thr):
    pred = (p >= thr).astype(int)
    out = {"precision": float(precision_score(y, pred, zero_division=0)),
           "recall": float(recall_score(y, pred, zero_division=0)),
           "f1": float(f1_score(y, pred, zero_division=0)), "threshold": float(thr),
           "positives": int(y.sum()), "n": int(len(y))}
    out["roc_auc"] = float(roc_auc_score(y, p)) if 0 < y.sum() < len(y) else None
    return out


def train_and_evaluate():
    static = pipe_static_table()
    panels, hist = [], None
    for r in range(N_REPLICAS):
        p, h = synth_history(static, replica=r)
        panels.append(p)
        if r == 0:
            hist = h
    panel = pd.concat(panels, ignore_index=True)
    tr = panel[(panel.replica < 10) & (panel.year <= 2019)]
    va = panel[(panel.replica < 10) & (panel.year >= 2020) & (panel.year <= 2022)]
    te = panel[(panel.replica >= 10) & (panel.year >= 2023)]
    results, fitted = {}, {}
    for name, m in _models().items():
        m.fit(tr[FEATURES], tr["y"])
        pv = m.predict_proba(va[FEATURES])[:, 1]
        # seuil choisi sur la validation (max F1)
        grid = np.unique(np.quantile(pv, np.linspace(0.3, 0.95, 30)))
        thr = max(grid, key=lambda t: f1_score(va["y"], (pv >= t).astype(int), zero_division=0))
        pt = m.predict_proba(te[FEATURES])[:, 1]
        results[name] = {"validation": _metrics(va["y"].to_numpy(), pv, thr),
                         "test": _metrics(te["y"].to_numpy(), pt, thr)}
        fitted[name] = (m, thr)
    best = max(results, key=lambda k: results[k]["validation"]["roc_auc"] or 0)
    # baseline : âge seul (classement)
    age_auc = roc_auc_score(te["y"], te["age"]) if 0 < te["y"].sum() < len(te) else None
    summary = {
        "data_origin": "SYNTHÉTIQUE (loi génératrice documentée dans ai/maintenance/risk.py)",
        "horizon_years": 1, "replicas": N_REPLICAS,
        "split": "train : réplicats 0-9 / 2006-2019 ; val : réplicats 0-9 / 2020-2022 ; test : réplicats 10-15 / 2023-2025",
        "n_pipe_years": {"train": len(tr), "val": len(va), "test": len(te)},
        "break_rate_train": float(tr["y"].mean()),
        "models": results, "selected_model": best, "baseline_age_only_test_auc": age_auc,
    }
    return summary, fitted[best], static, hist


class RiskModel:
    """Modèle retenu + données nécessaires à l'inférence pour l'année courante."""

    def __init__(self, name, model, threshold, static, hist, metrics):
        self.name, self.model, self.threshold = name, model, threshold
        self.static, self.hist, self.metrics = static, hist, metrics
        panel = []
        for pid, row in static.iterrows():
            panel.append(features_for(row, NOW, hist[pid]))
        self.ref_mean = pd.DataFrame(panel)[FEATURES].mean()

    def predict(self, extra_breaks: dict | None = None, pressure_override: dict | None = None) -> pd.DataFrame:
        """Score pour l'année courante. extra_breaks : casses/fuites confirmées par le jumeau (pipe -> n)."""
        extra_breaks = extra_breaks or {}
        rows = []
        for pid, row in self.static.iterrows():
            r = row.copy()
            if pressure_override and pid in pressure_override:
                r["pressure_mean"] = pressure_override[pid]
            h = list(self.hist[pid]) + [extra_breaks.get(pid, 0)]
            rows.append({"pipe_id": pid, **features_for(r, NOW, h)})
        X = pd.DataFrame(rows).set_index("pipe_id")
        p = self.model.predict_proba(X[FEATURES])[:, 1]
        out = X.copy()
        out["risk_score"] = p
        out["risk_class"] = np.where(p >= self.threshold * 1.5, "high", np.where(p >= self.threshold, "medium", "low"))
        out["explanation"] = [self.explain(X.loc[[pid], FEATURES]) for pid in X.index]
        out["material"] = self.static["material"]
        out["install_year"] = self.static["install_year"]
        out["zone"] = self.static["zone"]
        out["soil"] = self.static["soil"]
        return out

    def explain(self, x: pd.DataFrame, k: int = 4):
        """Contribution de chaque variable = P(x) − P(x avec cette variable remplacée par sa valeur
        moyenne sur le réseau) : explication par ablation, identique pour les trois modèles."""
        X = x[FEATURES]
        p0 = float(self.model.predict_proba(X)[:, 1][0])
        rows = []
        for f in FEATURES:
            if f.startswith("mat_"):
                continue
            Xa = X.copy()
            Xa[f] = self.ref_mean[f]
            rows.append(Xa)
        # matériau : variable catégorielle -> remplacée par le matériau le plus courant
        Xm = X.copy()
        for m in MATERIALS:
            Xm[f"mat_{m}"] = float(m == "Fonte ductile")
        rows.append(Xm)
        pa = self.model.predict_proba(pd.concat(rows)[FEATURES])[:, 1]
        names = [f for f in FEATURES if not f.startswith("mat_")] + ["material"]
        contrib = p0 - pa
        order = np.argsort(-np.abs(contrib))[:k]
        mat = next((m for m in MATERIALS if X[f"mat_{m}"].iloc[0] == 1), "?")
        out = []
        for i in order:
            n = names[i]
            out.append({"feature": n, "label": "Matériau" if n == "material" else FEATURE_LABELS[n],
                        "value": mat if n == "material" else float(X[n].iloc[0]), "contribution": float(contrib[i])})
        return out
