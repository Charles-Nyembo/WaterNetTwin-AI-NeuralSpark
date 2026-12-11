"""Tests 1-3 : chargement du réseau WNTR, simulation normale, simulation des fuites et défauts."""
import networkx as nx
import numpy as np
import pytest

from simulation.services import simulator as simsvc
from simulation.services.observations import true_values


@pytest.fixture(scope="module")
def normal():
    sc = simsvc.Scenario("normal", seed=1)
    return simsvc.run_scenario(sc)


def test_network_loads_and_is_coherent():
    wn = simsvc.load_network()
    assert 30 <= wn.num_nodes <= 50
    assert wn.num_junctions == 38 and wn.num_tanks == 2 and wn.num_reservoirs == 1
    assert wn.num_pipes == 53 and wn.num_pumps == 2 and wn.num_valves == 2
    G = wn.to_graph().to_undirected()
    assert nx.is_connected(G)
    # chaque jonction a un chemin hydraulique vers la source R1
    for j in wn.junction_name_list:
        assert nx.has_path(G, j, "R1")
    meta = simsvc.load_metadata()
    assert set(meta["zones"]) == {"A", "B", "C", "D"}
    assert meta["synthetic"] is True


def test_normal_simulation_is_physically_plausible(normal):
    real, twin, _ = normal
    h = simsvc.hydraulic_summary(twin)
    assert h["negative_pressure_nodes"] == 0
    assert 25 <= h["pressure_min_m"] and h["pressure_max_m"] <= 80
    assert h["velocity_max_ms"] < 2.0
    lv = twin.node["pressure"][["T1", "T2"]]
    assert (lv.min() > 0.5).all() and (lv.max() <= 9.01).all()
    # bilan de masse : production - demande = variation de stockage des réservoirs
    q = twin.link["flowrate"]
    supply = (q["PU1"] + q["PU2"]).to_numpy()
    demand = twin.node["demand"][[c for c in twin.node["demand"].columns if c.startswith("J")]].sum(axis=1).to_numpy()
    dV = 0.0
    for t, d in (("T1", 18.0), ("T2", 14.0)):
        dV += (lv[t].iloc[-1] - lv[t].iloc[0]) * np.pi * d ** 2 / 4
    dt = simsvc.STEP_S
    imbalance = (np.sum((supply - demand)[:-1]) * dt - dV) / (np.sum(demand) * dt)
    assert abs(imbalance) < 0.02


def test_scenarios_are_reproducible():
    sc = simsvc.Scenario("leak", seed=5, pipe_id="PC05", leak_lps=5.0, start_h=4)
    a, _, _ = simsvc.run_scenario(sc)
    b, _, _ = simsvc.run_scenario(sc)
    assert np.allclose(a.node["pressure"].to_numpy(), b.node["pressure"].to_numpy())


def test_leak_is_pressure_dependent_and_observable():
    sc = simsvc.Scenario("leak", seed=2, pipe_id="PB13", leak_lps=6.0, start_h=6, demand_node_sd=0, demand_time_sd=0,
                         roughness_sd=0)
    real, twin, info = simsvc.run_scenario(sc)
    q = np.array(info["leak_flow_lps"])
    assert np.all(q[:12] == 0)                       # avant le début
    assert 5.0 < q[14:].mean() < 7.0                  # ~6 L/s à pression nominale
    assert q[14:].std() > 0.01                        # varie avec la pression (L = C·P^α)
    dp = real.node["pressure"]["JB08"].iloc[20:] - twin.node["pressure"]["JB08"].iloc[20:]
    assert dp.mean() < -0.3                           # chute de pression observable près de la fuite


def test_pump_failure_and_valve_malfunction_change_hydraulics():
    pf, twin, _ = simsvc.run_scenario(simsvc.Scenario("pump_failure", seed=3, asset_id="PU1", start_h=8))
    st = true_values(pf)["S-S-PU1"]
    assert st.iloc[0] == 1 and st.iloc[-1] == 0
    vf, _, _ = simsvc.run_scenario(simsvc.Scenario("valve_malfunction", seed=4, asset_id="V-D1", mode="stuck_open",
                                                   start_h=8))
    assert vf.node["pressure"]["JD08"].iloc[-1] > twin.node["pressure"]["JD08"].iloc[-1] + 5
