"""Test 11 (partie unitaire) : fonction de mise à jour du jumeau s(t) = F(s(t-1), x(t), u(t-1))."""
from backend.app.services.twin_service import F, operational_status


def test_observation_update_merges_and_clears():
    s0 = {"pressure_obs": 40.0}
    s1 = F(s0, x={"pressure_obs": 39.2, "leak_probability": 0.4, "anomaly": {"id": 1}})
    assert s1["pressure_obs"] == 39.2 and operational_status(s1) == "suspect"
    s2 = F(s1, x={"leak_probability": None, "anomaly": None})
    assert "leak_probability" not in s2 and operational_status(s2) == "normal"
    assert s0 == {"pressure_obs": 40.0}  # F est pure


def test_intervention_lifecycle_planned_vs_executed_vs_verified():
    s = F({"leak_probability": 1.0, "anomaly": {"id": 3}}, u={"id": 7, "type": "repair", "status": "accepted"})
    assert operational_status(s) == "under_repair"          # planifiée, pas réparée
    s = F(s, u={"id": 7, "type": "repair", "status": "executed"})
    assert operational_status(s) == "awaiting_verification"  # exécutée, pas encore confirmée
    s = F(s, u={"id": 7, "type": "repair", "status": "verified", "time": "t"})
    assert operational_status(s) == "normal" and s["last_repair"] == "t"


def test_isolation_and_failure_states():
    s = F({}, u={"id": 1, "type": "isolate", "status": "executed"})
    assert s["isolated"] and operational_status(s) == "isolated"
    assert operational_status(F({}, x={"failed": True})) == "failed"
    s = F({}, u={"id": 2, "type": "repair", "status": "rejected"})
    assert "intervention_status" not in s
