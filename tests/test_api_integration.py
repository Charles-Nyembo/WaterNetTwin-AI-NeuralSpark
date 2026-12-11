"""Tests 11-16 (intégration) : API FastAPI + PostgreSQL, synchronisation du jumeau, persistance,
validation humaine et démonstration complète.

Utilise une base dédiée (TEST_DATABASE_URL, défaut : waternettwin_test sur localhost), recréée
à chaque session. Le test est ignoré si PostgreSQL n'est pas joignable.
"""
import os

import pytest
from sqlalchemy import create_engine, text

TEST_URL = os.getenv("TEST_DATABASE_URL", "postgresql+psycopg2://wnt:wnt@localhost:5432/waternettwin_test")


def _recreate_db():
    admin_url = TEST_URL.rsplit("/", 1)[0] + "/postgres"
    name = TEST_URL.rsplit("/", 1)[1]
    eng = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with eng.connect() as c:
        c.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        c.execute(text(f'CREATE DATABASE "{name}"'))
    eng.dispose()


@pytest.fixture(scope="module")
def client():
    try:
        _recreate_db()
    except Exception as exc:  # noqa: BLE001
        pytest.skip(f"PostgreSQL indisponible : {exc}")
    os.environ["DATABASE_URL"] = TEST_URL
    import importlib
    import backend.app.core.config as cfg
    importlib.reload(cfg)
    import backend.app.database.session as sess
    importlib.reload(sess)
    import backend.app.models.models as models
    importlib.reload(models)
    from fastapi.testclient import TestClient
    import backend.app.services.network_service as ns
    import backend.app.services.pipeline_service as ps
    import backend.app.services.intervention_service as isvc
    import backend.app.api.network, backend.app.api.simulation, backend.app.api.analysis, backend.app.api.operations
    for m in (ns, ps, isvc, backend.app.api.network, backend.app.api.simulation, backend.app.api.analysis,
              backend.app.api.operations):
        importlib.reload(m)
    import backend.app.main as main
    importlib.reload(main)
    with TestClient(main.app) as c:
        yield c


def test_health_and_network(client):
    assert client.get("/api/health").json()["database"] == "ok"
    net = client.get("/api/network").json()
    assert len(net["nodes"]) == 41 and len(net["links"]) == 57 and len(net["sensors"]) == 25


def test_input_validation(client):
    r = client.post("/api/simulation/run", json={"scenario": {"scenario_type": "leak", "pipe_id": "NOPE", "leak_lps": 3}})
    assert r.status_code == 422
    r = client.post("/api/simulation/run", json={"scenario": {"scenario_type": "leak", "pipe_id": "PB13", "leak_lps": 99}})
    assert r.status_code == 422


def test_end_to_end_demo(client):
    # 1. journée normale
    r = client.post("/api/simulation/run", json={"scenario": {"scenario_type": "normal", "seed": 11}, "run_async": False}).json()
    assert r["status"] == "completed" and r["anomalies"] == []
    # 2-4. fuite -> transmission -> détection
    r = client.post("/api/simulation/run", json={"scenario": {"scenario_type": "leak", "pipe_id": "PB13", "leak_lps": 4,
                                                              "start_h": 6, "seed": 12}, "run_async": False}).json()
    assert r["status"] == "completed", r.get("error")
    assert r["anomalies"] and r["anomalies"][0]["anomaly_type"] == "leak"
    an_id = r["anomalies"][0]["id"]
    # persistance des observations (perturbées + vérité simulateur), horodatées avec unités
    hist = client.get("/api/monitoring/history", params={"sensor_id": "S-P-JB08", "limit_runs": 2}).json()
    assert len(hist["points"]) == 98
    # 5. localisation
    c = client.get("/api/leaks/candidates", params={"anomaly_id": an_id}).json()
    assert len(c["candidates"]) == 10 and "PB13" in [x["pipe_id"] for x in c["candidates"] if x["in_credible_set"]]
    # 6. risque
    risks = client.get("/api/maintenance/risks").json()
    assert len(risks["risks"]) == 53
    # 7. interventions simulées
    sim = client.post("/api/maintenance/simulate", json={"pipe_id": "PB13", "leak_lps": 3}).json()
    assert len(sim["options"]) == 5
    # 8. décision opérateur sur la recommandation (inspection ciblée ou action directe)
    ivs = client.get("/api/interventions").json()
    iv = ivs[0]
    assert iv["status"] == "proposed"
    assert client.post(f"/api/interventions/{iv['id']}/execute", json={"operator": "t"}).status_code == 409
    assert client.post(f"/api/interventions/{iv['id']}/validate", json={"decision": "accept", "operator": "t",
                                                                        "comment": "ok"}).json()["status"] == "accepted"
    st = client.get(f"/api/network/assets/{iv['asset_id']}").json()
    assert st["operational_status"] == "under_repair"          # planifiée != exécutée
    out = client.post(f"/api/interventions/{iv['id']}/execute", json={"operator": "t"}).json()
    if iv["intervention_type"] == "inspection":
        assert out["status"] == "verified" and "PB13" in out["verification"]["found"]
        repair = [x for x in client.get("/api/interventions").json() if x["source"] == "field_inspection"][0]
        client.post(f"/api/interventions/{repair['id']}/validate", json={"decision": "accept", "operator": "t"})
        client.post(f"/api/interventions/{repair['id']}/execute", json={"operator": "t"})
        iv = repair
    assert client.get(f"/api/network/assets/PB13").json()["operational_status"] == "awaiting_verification"
    # 9. actualisation : la vérification repose sur de nouvelles observations
    v = client.post(f"/api/interventions/{iv['id']}/verify", params={"run_async": False}).json()
    final = client.get(f"/api/interventions/{iv['id']}").json()
    assert final["status"] == "verified", final["verification"]
    assert client.get(f"/api/anomalies/{an_id}").json()["status"] == "resolved"
    assert client.get("/api/network/assets/PB13").json()["operational_status"] == "normal"
    events = client.get("/api/digital-twin/history", params={"asset_id": "PB13"}).json()
    types = {e["event_type"] for e in events}
    assert {"leak_localization", "intervention_executed", "intervention_verified"} <= types
    assert v["run_id"] > r["id"]


def test_wrong_repair_is_not_confirmed(client):
    """Réparer la mauvaise conduite ne fait pas disparaître l'anomalie : statut « non confirmée »."""
    r = client.post("/api/simulation/run", json={"scenario": {"scenario_type": "leak", "pipe_id": "PC10", "leak_lps": 10,
                                                              "start_h": 4, "seed": 21}, "run_async": False}).json()
    assert r["anomalies"]
    iv = client.post("/api/interventions", json={"asset_id": "PD07", "intervention_type": "repair",
                                                  "title": "Réparation au mauvais endroit"}).json()
    client.post(f"/api/interventions/{iv['id']}/validate", json={"decision": "accept", "operator": "t"})
    client.post(f"/api/interventions/{iv['id']}/execute", json={"operator": "t"})
    client.post(f"/api/interventions/{iv['id']}/verify", params={"run_async": False})
    assert client.get(f"/api/interventions/{iv['id']}").json()["status"] == "not_confirmed"
