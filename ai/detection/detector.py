"""Module A — détection et caractérisation des anomalies.

1. Score statistique multivarié (exigence du sujet) :
     a(t) = e(t)ᵀ Σ⁻¹ e(t)
   e(t) est recentré par le biais moyen μ_k du pas de la journée k (appris sur des journées
   normales) ; Σ est la covariance de Ledoit-Wolf (régularisée) des résidus normaux.
   Pour réduire le bruit on utilise aussi le score de fenêtre glissante (W pas) :
     a_W(t) = W · ēᵀ Σ⁻¹ ē,   ē = moyenne des résidus sur la fenêtre.
   Seuil : quantile empirique sur des journées normales de validation (taux de fausse alarme visé).
   Une alarme exige `persistence` pas consécutifs au-dessus du seuil, ou un écart d'état de pompe.
2. Classification du type (RandomForest / XGBoost, comparés) : normal, fuite, panne de pompe,
   anomalie de vanne, défaillance de capteur, sur les résidus blanchis de la fenêtre.
"""
from __future__ import annotations

import numpy as np
from sklearn.covariance import LedoitWolf

from .residuals import FEATURES, SENSOR_OF_FEATURE

CLASSES = ["normal", "leak", "pump_failure", "valve_malfunction", "sensor_fault"]


class ResidualDetector:
    def __init__(self, window: int = 4, persistence: int = 2):
        self.window = window
        self.persistence = persistence

    # --- apprentissage sur journées normales ---------------------------------------------
    def fit(self, normal_residuals: list[np.ndarray]):
        T = max(len(r) for r in normal_residuals)
        stack = np.full((len(normal_residuals), T, normal_residuals[0].shape[1]), np.nan)
        for i, r in enumerate(normal_residuals):
            stack[i, : len(r)] = r
        self.mu = np.nan_to_num(np.nanmean(stack, axis=0))           # (T, m) biais par pas
        centered = np.vstack([np.nan_to_num(r - self.mu[: len(r)]) for r in normal_residuals])
        lw = LedoitWolf().fit(centered)
        self.cov = lw.covariance_
        self.shrinkage = float(lw.shrinkage_)
        self.prec = np.linalg.inv(self.cov)
        L = np.linalg.cholesky(self.cov)
        self.Linv = np.linalg.inv(L)
        self.m = self.cov.shape[0]
        return self

    def center(self, E: np.ndarray, offset: int = 0) -> np.ndarray:
        T = len(self.mu)
        idx = (np.arange(len(E)) + offset) % T
        return np.nan_to_num(E - self.mu[idx])

    def whiten(self, E, offset=0):
        return self.center(E, offset) @ self.Linv.T

    def score_instant(self, E, offset=0):
        Ec = self.center(E, offset)
        return np.einsum("ti,ij,tj->t", Ec, self.prec, Ec)

    def score_window(self, E, offset=0):
        Ec = self.center(E, offset)
        W = self.window
        out = np.zeros(len(Ec))
        cs = np.cumsum(np.vstack([np.zeros(Ec.shape[1]), Ec]), axis=0)
        for t in range(len(Ec)):
            a = max(0, t - W + 1)
            n = t + 1 - a
            mbar = (cs[t + 1] - cs[a]) / n
            out[t] = n * mbar @ self.prec @ mbar
        return out

    def calibrate(self, normal_val: list[np.ndarray], target_fpr: float = 0.005):
        s = np.concatenate([self.score_window(E)[self.window:] for E in normal_val])
        self.threshold = float(np.quantile(s, 1 - target_fpr))
        self.target_fpr = target_fpr
        return self.threshold

    # --- détection ------------------------------------------------------------------------
    def alarms(self, E, P=None, offset=0):
        """Indices d'alarme (persistance) et score de fenêtre."""
        s = self.score_window(E, offset)
        above = s > self.threshold
        run = np.zeros(len(s), int)
        for t in range(len(s)):
            run[t] = run[t - 1] + 1 if above[t] and t > 0 else int(above[t])
        alarm = run >= self.persistence
        if P is not None:
            alarm |= np.abs(P).sum(axis=1) > 0
        return alarm, s

    def first_alarm(self, E, P=None, offset=0, after=0):
        alarm, s = self.alarms(E, P, offset)
        idx = np.where(alarm & (np.arange(len(alarm)) >= after))[0]
        return (int(idx[0]) if len(idx) else None), s

    def contributions(self, E, t, offset=0):
        """Part de chaque composante dans a_W(t) : c_k = ē_k (Σ⁻¹ ē)_k (normalisé, peut être <0)."""
        Ec = self.center(E, offset)
        a = max(0, t - self.window + 1)
        mbar = Ec[a: t + 1].mean(axis=0)
        c = mbar * (self.prec @ mbar)
        tot = c.sum() if c.sum() > 0 else 1.0
        return {FEATURES[k]: {"share": float(c[k] / tot), "residual": float(mbar[k]),
                              "sensor_id": SENSOR_OF_FEATURE[FEATURES[k]]}
                for k in np.argsort(-c)}

    # --- caractéristiques pour la classification ------------------------------------------
    def window_features(self, E, P, t, offset=0):
        Z = self.whiten(E, offset)
        a = max(0, t - self.window + 1)
        zbar = Z[a: t + 1].mean(axis=0)
        zmax = np.abs(Z[a: t + 1]).max(axis=0)
        s = self.score_window(E, offset)[t]
        # dominance d'un seul capteur (signature d'un défaut capteur)
        sq = zbar ** 2
        dom = sq.max() / (sq.sum() + 1e-9)
        pm = P[a: t + 1].mean(axis=0)
        return np.concatenate([zbar, zmax, pm, [np.log1p(s), dom]])


def severity(score: float, threshold: float, kind: str, leak_lps: float | None = None) -> str:
    if kind == "pump_failure":
        return "critical"
    if kind == "leak" and leak_lps is not None:
        return "critical" if leak_lps >= 8 else "high" if leak_lps >= 4 else "medium" if leak_lps >= 2 else "low"
    r = score / max(threshold, 1e-9)
    return "critical" if r > 20 else "high" if r > 5 else "medium" if r > 2 else "low"
