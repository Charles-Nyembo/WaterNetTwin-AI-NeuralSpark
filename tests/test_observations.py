"""Tests 4-5 : génération des observations et validation des données."""
from datetime import datetime, timedelta, timezone

import numpy as np

from simulation.services import simulator as simsvc
from simulation.services.observations import (SENSORS, observe, perturb, to_readings, true_values,
                                              validate_readings)

START = datetime(2026, 12, 10, tzinfo=timezone.utc)
FIELDS = {"sensor_id", "asset_id", "timestamp", "measurement_type", "value", "unit", "quality_status", "scenario_id"}


def _sim():
    real, twin, _ = simsvc.run_scenario(simsvc.Scenario("normal", seed=9))
    return real, twin


def test_observation_contract():
    real, _ = _sim()
    truth, obs, readings = observe(real, START, "S1", seed=9)
    assert len(readings) == len(truth) * len(SENSORS)
    assert FIELDS <= set(readings[0])
    assert {r["origin"] for r in readings} == {"perturbed"}
    # bruit présent mais borné
    d = (obs["S-P-JB05"] - truth["S-P-JB05"]).dropna()
    assert 0.03 < d.abs().median() < 0.3


def test_validation_flags_bad_data():
    real, twin = _sim()
    truth = true_values(real)
    obs = perturb(truth, 1, missing_rate=0, spike_rate=0)
    obs.loc[obs.index[10], "S-P-JB05"] += 25.0               # pic aberrant
    obs.loc[obs.index[12], "S-P-JB08"] = np.nan              # valeur manquante
    obs.loc[obs.index[5]:, "S-P-JC02"] = 40.0                # capteur figé
    readings = to_readings(obs, START, "S1")
    readings[0]["unit"] = "bar"                              # unité invalide
    readings[1]["timestamp"] = "2030-01-01T00:00:00+00:00"   # horodatage hors fenêtre
    clean, rep = validate_readings(readings, START, START.replace(day=11), reference=true_values(twin))
    st = {(r["sensor_id"], r["timestamp"]): r["quality_status"] for r in readings}
    def ts(i):
        return (START + timedelta(seconds=int(obs.index[i]))).isoformat()
    assert st[("S-P-JB05", ts(10))] == "outlier"
    assert st[("S-P-JB08", ts(12))] == "missing"
    assert "S-P-JC02" in rep["faulty_sensors"]
    assert readings[0]["quality_status"] == "invalid_unit"
    assert readings[1]["quality_status"] == "invalid_timestamp"
    # imputation guidée par le jumeau : plus de trou, pic retiré
    assert not np.isnan(clean["S-P-JB08"].iloc[12])
    assert abs(clean["S-P-JB05"].iloc[10] - truth["S-P-JB05"].iloc[10]) < 1.0
