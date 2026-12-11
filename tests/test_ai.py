"""Tests 6-10 : résidus, détection, localisation, risque, priorisation (modèles entraînés requis)."""
from datetime import datetime, timezone

import numpy as np
import pytest

from ai.detection.residuals import FEATURES, compute_residuals
from ai.maintenance.interventions import compare_interventions
from ai.maintenance.priority import prioritize
from backend.app.services.ai_service import get_ai
from simulation.services import simulator as simsvc
from simulation.services.observations import observe, true_values, validate_readings

START = datetime(2026, 12, 10, tzinfo=timezone.utc)


@pytest.fixture(scope="module")
def ai():
    return get_ai()


def residuals(sc):
    real, twin, _ = simsvc.run_scenario(sc)
    tv = true_values(twin)
    fault = None
    if sc.scenario_type == "sensor_fault":
        fault = {"sensor_id": sc.sensor_id, "mode": sc.mode, "magnitude": sc.magnitude, "start_idx": int(sc.start_h * 2)}
    _, _, readings = observe(real, START, "t", sc.seed, fault=fault)
    clean, _ = validate_readings(readings, reference=tv)
    return compute_residuals(clean, tv)


def test_residuals_are_zero_for_twin_vs_itself():
    twin = true_values(simsvc.simulate(simsvc.twin_network(24)))
    E, P = compute_residuals(twin, twin)
    assert E.shape[1] == len(FEATURES) == 21
    assert np.allclose(E, 0) and np.all(P == 0)


def test_detection_normal_vs_large_leak(ai):
    # taux de fausses alarmes sur 20 journées normales indépendantes (attendu ≈ 2-5 %)
    false_alarms = sum(ai.detect(*residuals(simsvc.Scenario("normal", seed=s)))["alarm_idx"] is not None
                       for s in range(900, 920))
    assert false_alarms <= 3
    E, P = residuals(simsvc.Scenario("leak", seed=778, pipe_id="PC05", leak_lps=10, start_h=6))
    d = ai.detect(E, P)
    assert d["alarm_idx"] is not None and d["alarm_idx"] >= 12
    assert d["type"] == "leak"
    assert d["contributions"]


def test_detection_distinguishes_pump_failure(ai):
    E, P = residuals(simsvc.Scenario("pump_failure", seed=779, asset_id="PU1", start_h=8))
    d = ai.detect(E, P)
    assert d["type"] == "pump_failure"


def test_localization_ranks_true_pipe_with_uncertainty(ai):
    E, P = residuals(simsvc.Scenario("leak", seed=780, pipe_id="PD04", leak_lps=6, start_h=6))
    d = ai.detect(E, P)
    loc = ai.localize(E, d["alarm_idx"])
    ranked = [r["pipe_id"] for r in loc["ranking"]]
    assert "PD04" in ranked[:5]
    probs = [r["probability"] for r in loc["ranking"]]
    assert probs == sorted(probs, reverse=True)
    assert loc["credible_set_size"] >= 1 and loc["uncertainty_note"]


def test_risk_scores_and_priorities(ai):
    rdf, pr = ai.priorities()
    assert rdf["risk_score"].between(0, 1).all()
    assert len(pr) == 53 and pr["rank"].tolist() == list(range(1, 54))
    # une fuite suspectée remonte la conduite dans le classement
    base_rank = int(pr.loc["PB13", "rank"])
    _, pr2 = ai.priorities(suspected={"PB13": 0.9})
    assert int(pr2.loc["PB13", "rank"]) < base_rank
    # coût plus élevé -> priorité plus faible, toutes choses égales par ailleurs
    costs = ai.costs.copy()
    costs.loc["PB13", "renewal_cost"] *= 10
    pr3 = prioritize(rdf, ai.crit, costs)
    assert pr3.loc["PB13", "priority"] < prioritize(rdf, ai.crit, ai.costs).loc["PB13", "priority"]


def test_intervention_simulation_compares_options():
    r = compare_interventions("PB13", 4.0)
    opts = {o["option"]: o for o in r["options"]}
    assert opts["repair"]["leak_volume_m3_horizon"] < opts["none"]["leak_volume_m3_horizon"]
    assert opts["pressure_reduction"]["leak_rate_end_lps"] <= opts["none"]["leak_rate_end_lps"] + 1e-6
    assert sum(o["recommended"] for o in r["options"]) == 1
