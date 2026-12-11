"""Chargement des modèles IA entraînés (ai/models) et fonctions d'inférence."""
from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

import joblib
import numpy as np

from ai.detection.detector import CLASSES, severity
from ai.localization.localizer import LeakLocalizer, load_signatures
from ai.maintenance import priority as prio
from ai.maintenance.risk import RiskModel

ROOT = Path(__file__).resolve().parents[3]
MODELS = ROOT / "ai" / "models"
log = logging.getLogger("ai")


class AIService:
    def __init__(self):
        d = joblib.load(MODELS / "detection.joblib")
        self.det = d["detector"]
        self.clf = d["classifier"]
        self.clf_name = d["classifier_name"]
        pipes, S = load_signatures()
        self.loc = LeakLocalizer(self.det, pipes, S, tau=joblib.load(MODELS / "localization.joblib")["tau"])
        r = joblib.load(MODELS / "risk.joblib")
        self.risk = RiskModel(r["name"], r["model"], r["threshold"], r["static"], r["hist"], r["metrics"])
        self.crit = prio.load_criticality()
        self.costs = prio.costs(self.risk.static)
        log.info("Modèles IA chargés (classifieur=%s, tau=%.2f, risque=%s)", self.clf_name, self.loc.tau, r["name"])

    def detect(self, E, P):
        alarm_idx, s_win = self.det.first_alarm(E, P, after=self.det.window)
        s_inst = self.det.score_instant(E)
        out = {"threshold": self.det.threshold, "score_window": s_win.tolist(), "score_instant": s_inst.tolist(),
               "alarm_idx": alarm_idx, "max_score": float(np.max(s_win)), "window_steps": self.det.window}
        if alarm_idx is None:
            return out
        # type : moyenne des probabilités du classifieur sur les fenêtres suivant l'alarme
        ts = range(alarm_idx, min(len(E), alarm_idx + 6))
        X = np.array([self.det.window_features(E, P, t) for t in ts])
        proba = self.clf.predict_proba(X).mean(axis=0)
        probs = {CLASSES[int(c)]: float(p) for c, p in zip(self.clf.classes_, proba)}
        if np.abs(P[alarm_idx]).sum() > 0:
            kind = "pump_failure"  # écart d'état de pompe mesuré : panne avérée
        else:
            ab = {k: v for k, v in probs.items() if k != "normal"}
            kind = max(ab, key=ab.get)
        t_ev = min(len(E) - 1, alarm_idx + 2)
        out.update({"type": kind, "type_probabilities": probs,
                    "contributions": dict(list(self.det.contributions(E, t_ev).items())[:6]),
                    "score_at_alarm": float(s_win[alarm_idx])})
        return out

    def localize(self, E, alarm_idx, candidates=None):
        t_end = len(E)
        return self.loc.localize(E, alarm_idx=min(alarm_idx + 4, t_end - 1), t_end=t_end, candidates=candidates)

    def severity(self, score, kind, leak_lps=None):
        return severity(score, self.det.threshold, kind, leak_lps)

    def priorities(self, extra_breaks=None, suspected=None, weights=None, crews=3, action="renewal"):
        rdf = self.risk.predict(extra_breaks=extra_breaks)
        pr = prio.prioritize(rdf, self.crit, self.costs, weights=weights, crews=crews, suspected=suspected,
                             action=action)
        return rdf, pr


@lru_cache(maxsize=1)
def get_ai() -> AIService:
    return AIService()
