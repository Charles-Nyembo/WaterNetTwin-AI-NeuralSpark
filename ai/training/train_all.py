"""Entraînement et évaluation de tous les modules IA (reproductible).

Pré-requis : python -m ai.datasets.build_datasets
Usage      : python -m ai.training.train_all
Sorties    : ai/models/*.joblib, ai/models/leak_signatures.npz, ai/models/pipe_criticality.json,
             ai/evaluation/metrics.json (métriques réellement calculées).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score
from xgboost import XGBClassifier

from ai.detection.detector import CLASSES, ResidualDetector
from ai.localization.localizer import LeakLocalizer, calibrate_tau, compute_signatures
from ai.maintenance import priority, risk
from simulation.services import simulator as simsvc

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "ai" / "models"
EVAL = ROOT / "ai" / "evaluation" / "metrics.json"
WARMUP = 2   # pas ignorés après le début d'un défaut pour l'étiquetage des fenêtres (1 h)


def _binary(y_true, y_pred):
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    tn = int(((y_true == 0) & (y_pred == 0)).sum())
    fp = int(((y_true == 0) & (y_pred == 1)).sum())
    return {"precision": float(precision_score(y_true, y_pred, zero_division=0)),
            "recall": float(recall_score(y_true, y_pred, zero_division=0)),
            "f1": float(f1_score(y_true, y_pred, zero_division=0)),
            "false_positive_rate": float(fp / max(1, fp + tn)), "n_windows": int(len(y_true))}


def window_dataset(det, E, P, meta, idxs, stride=2):
    X, y, g = [], [], []
    for i in idxs:
        m = meta[i]
        on = m["onset_idx"]
        for t in range(det.window, E.shape[1], stride):
            if m["scenario_type"] == "normal" or t < on:
                lab = 0
            elif t >= on + WARMUP:
                lab = CLASSES.index(m["scenario_type"])
            else:
                continue
            X.append(det.window_features(E[i], P[i], t))
            y.append(lab)
            g.append(i)
    return np.array(X), np.array(y), np.array(g)


def main():
    t_start = time.time()
    d = np.load(ROOT / "ai" / "datasets" / "episodes.npz")
    E, P = d["E"].astype(float), d["P"].astype(float)
    meta = json.loads((ROOT / "ai" / "datasets" / "episodes_meta.json").read_text())
    split = {s: [i for i, m in enumerate(meta) if m["split"] == s] for s in ("train", "val", "test")}
    normal = {s: [i for i in split[s] if meta[i]["scenario_type"] == "normal"] for s in split}
    metrics = {"dataset": {"episodes": len(meta), "steps_per_episode": int(E.shape[1]), "step_minutes": 30,
                           "by_split": {s: len(v) for s, v in split.items()},
                           "by_type": {t: sum(m["scenario_type"] == t for m in meta) for t in simsvc.SCENARIO_TYPES},
                           "origin": "synthétique (simulations WNTR + bruit capteurs)"}}

    # ---------------- Module A : détection statistique -----------------------------------
    det = ResidualDetector(window=4, persistence=2).fit([E[i] for i in normal["train"]])
    det.calibrate([E[i] for i in normal["val"]], target_fpr=0.002)
    ev = {"threshold": det.threshold, "ledoit_wolf_shrinkage": det.shrinkage, "window_steps": det.window,
          "persistence_steps": det.persistence, "by_type": {}, "leak_by_size": {}}
    # niveau événement sur le test
    fa_days, fa_count = 0, 0
    rows = []
    for i in split["test"]:
        m = meta[i]
        on = m["onset_idx"]
        if m["scenario_type"] == "normal":
            a, _ = det.first_alarm(E[i], P[i], after=det.window)
            fa_days += 1
            fa_count += a is not None
            continue
        a, _ = det.first_alarm(E[i], P[i], after=on)
        pre, _ = det.first_alarm(E[i][:on] if on > det.window else E[i][:det.window + 1],
                                 P[i][:on] if on > det.window else P[i][:det.window + 1], after=det.window)
        rows.append({"type": m["scenario_type"], "size": (m.get("extra") or {}).get("size"),
                     "detected": a is not None, "delay_h": None if a is None else (a - on) / 2,
                     "leak_lps": m.get("leak_lps_actual"), "false_alarm_before": pre is not None})
    for t in simsvc.SCENARIO_TYPES[1:]:
        r = [x for x in rows if x["type"] == t]
        dl = [x["delay_h"] for x in r if x["detected"]]
        ev["by_type"][t] = {"n": len(r), "detection_rate": float(np.mean([x["detected"] for x in r])),
                            "median_delay_h": float(np.median(dl)) if dl else None}
    for s in simsvc.LEAK_SIZES:
        r = [x for x in rows if x["type"] == "leak" and x["size"] == s]
        dl = [x["delay_h"] for x in r if x["detected"]]
        ev["leak_by_size"][s] = {"n": len(r), "range_lps": simsvc.LEAK_SIZES[s],
                                 "detection_rate": float(np.mean([x["detected"] for x in r])),
                                 "median_delay_h": float(np.median(dl)) if dl else None}
    ev["normal_test_days"] = fa_days
    ev["false_alarm_days_rate"] = fa_count / max(1, fa_days)

    # ---------------- comparaison des méthodes au niveau fenêtre ---------------------------
    Xtr, ytr, _ = window_dataset(det, E, P, meta, split["train"])
    Xva, yva, _ = window_dataset(det, E, P, meta, split["val"])
    Xte, yte, _ = window_dataset(det, E, P, meta, split["test"])
    m_ = det.m
    comp = {}
    # 1) seuil statistique a_W (colonne log1p(score))
    s_te = np.expm1(Xte[:, 2 * m_ + 2])
    p_te = (Xte[:, 2 * m_:2 * m_ + 2] != 0).any(axis=1)
    comp["statistical_threshold"] = _binary(yte > 0, (s_te > det.threshold) | p_te)
    # 2) Isolation Forest (non supervisé, appris sur fenêtres normales)
    iso = IsolationForest(n_estimators=300, contamination="auto", random_state=0).fit(Xtr[ytr == 0])
    sv = -iso.score_samples(Xva[yva == 0])
    iso_thr = float(np.quantile(sv, 0.995))
    comp["isolation_forest"] = _binary(yte > 0, -iso.score_samples(Xte) > iso_thr)
    # 3) RF et 4) XGBoost (supervisés, multi-classes)
    rf = RandomForestClassifier(n_estimators=400, min_samples_leaf=2, random_state=0, n_jobs=-1,
                                class_weight="balanced_subsample").fit(Xtr, ytr)
    xgb = XGBClassifier(n_estimators=400, max_depth=5, learning_rate=0.08, subsample=0.9,
                        colsample_bytree=0.8, random_state=0, eval_metric="mlogloss").fit(Xtr, ytr)
    clf_res = {}
    for name, clf in (("random_forest", rf), ("xgboost", xgb)):
        pv, pt = clf.predict(Xva), clf.predict(Xte)
        comp[name] = _binary(yte > 0, pt > 0)
        clf_res[name] = {"val_macro_f1": float(f1_score(yva, pv, average="macro")),
                         "test_macro_f1": float(f1_score(yte, pt, average="macro")),
                         "test_per_class_f1": dict(zip(CLASSES, map(float, f1_score(yte, pt, average=None,
                                                                                    labels=range(len(CLASSES)))))),
                         "confusion_matrix": confusion_matrix(yte, pt, labels=range(len(CLASSES))).tolist()}
    best_clf = max(clf_res, key=lambda k: clf_res[k]["val_macro_f1"])
    ev["window_level_comparison"] = comp
    ev["classification"] = {"classes": CLASSES, "models": clf_res, "selected": best_clf,
                            "note": "fenêtres de 2 h ; séparation par épisode ; étiquette = type du défaut "
                                    "à partir de 1 h après son début"}
    metrics["detection"] = ev
    joblib.dump({"detector": det, "classifier": rf if best_clf == "random_forest" else xgb,
                 "classifier_name": best_clf, "isolation_forest": iso, "iso_threshold": iso_thr},
                MODELS / "detection.joblib")
    print("Détection OK", json.dumps(ev["by_type"]), best_clf)

    # ---------------- Module B : localisation ---------------------------------------------
    pipes, S = compute_signatures()
    loc = LeakLocalizer(det, pipes, S)

    def leak_cases(idxs):
        out = []
        for i in idxs:
            m = meta[i]
            if m["scenario_type"] != "leak":
                continue
            a, _ = det.first_alarm(E[i], P[i], after=m["onset_idx"])
            if a is None:
                continue
            out.append((i, a, m["pipe_id"]))
        return out

    val_cases = leak_cases(split["val"])
    tau = calibrate_tau(loc, [(E[i], min(a + 4, E.shape[1] - 1), p) for i, a, p in val_cases])
    loc.tau = tau
    wn = simsvc.load_network()
    import networkx as nx
    G = wn.to_graph().to_undirected()
    ranks, cover, sizes, per_size = [], [], [], {}
    for i, a, true in leak_cases(split["test"]):
        # localisation 2 h après l'alarme (fenêtre d'observation commune au jumeau)
        t_end = min(a + 4, E.shape[1] - 1)
        r = loc.localize(E[i], alarm_idx=t_end, t_end=E.shape[1], top=len(pipes))
        order = [x["pipe_id"] for x in r["ranking"]]
        rk = order.index(true) + 1
        ranks.append(rk)
        cover.append(true in r["credible_set_90"])
        sizes.append(r["credible_set_size"])
        per_size.setdefault(meta[i]["extra"]["size"], []).append(rk)
    ranks = np.array(ranks)
    metrics["localization"] = {
        "n_detected_test_leaks": int(len(ranks)), "candidates": len(pipes), "tau": tau,
        "top1": float((ranks <= 1).mean()), "top3": float((ranks <= 3).mean()), "top5": float((ranks <= 5).mean()),
        "mrr": float((1 / ranks).mean()), "credible90_coverage": float(np.mean(cover)),
        "credible90_median_size": float(np.median(sizes)),
        "random_baseline_top3": 3 / len(pipes),
        "by_size": {s: {"n": len(v), "top1": float((np.array(v) <= 1).mean()), "top3": float((np.array(v) <= 3).mean()),
                        "mrr": float((1 / np.array(v)).mean())} for s, v in per_size.items()},
    }
    joblib.dump({"tau": tau}, MODELS / "localization.joblib")
    print("Localisation OK", metrics["localization"]["top1"], metrics["localization"]["top3"])

    # ---------------- Module C : risque ----------------------------------------------------
    summary, (model, thr), static, hist = risk.train_and_evaluate()
    metrics["maintenance"] = summary
    joblib.dump({"name": summary["selected_model"], "model": model, "threshold": thr, "static": static,
                 "hist": hist, "metrics": summary}, MODELS / "risk.joblib")
    # ---------------- Module D : criticité -------------------------------------------------
    crit = priority.compute_criticality()
    metrics["prioritization"] = {"pipes_with_service_impact": int(sum(c["unmet_demand_frac"] > 0.001 for c in crit.values())),
                                 "weights_default": priority.DEFAULT_WEIGHTS}
    # ---------------- Simulation : cohérence ------------------------------------------------
    res = simsvc.simulate(simsvc.twin_network(24))
    metrics["simulation"] = simsvc.hydraulic_summary(res)
    metrics["simulation"]["mass_balance_note"] = ("écart offre - demande = variation de stockage des réservoirs "
                                                  "(cf. docs/scientific.md)")
    metrics["training_time_s"] = round(time.time() - t_start, 1)
    EVAL.write_text(json.dumps(metrics, indent=1, ensure_ascii=False))
    print("Écrit", EVAL)


if __name__ == "__main__":
    main()
