"""Génération du jeu de données SYNTHÉTIQUE d'épisodes étiquetés (journées de 24 h, pas 30 min).

Chaque épisode = un scénario reproductible (graine) exécuté par WNTR sur le réseau « terrain »
(incertitudes de demande et de rugosité + défaut), observé par les capteurs virtuels (bruit,
manques, pics), validé, puis comparé au jumeau -> résidus.
Séparation train / validation / test PAR ÉPISODE : aucune observation d'une même simulation
n'apparaît dans deux ensembles.

Usage : python -m ai.datasets.build_datasets [--n-scale 1.0]
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from simulation.services import simulator as simsvc
from simulation.services.observations import SENSORS, observe, true_values, validate_readings
from ai.detection.residuals import compute_residuals

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "ai" / "datasets" / "episodes.npz"
META_OUT = ROOT / "ai" / "datasets" / "episodes_meta.json"
START = datetime(2026, 1, 1, tzinfo=timezone.utc)

_TWIN = None


def _twin_values():
    global _TWIN
    if _TWIN is None:
        _TWIN = true_values(simsvc.simulate(simsvc.twin_network(24)))
    return _TWIN


def make_scenarios(n_scale=1.0, seed=2026):
    rng = np.random.default_rng(seed)
    pipes = list(simsvc.load_network().pipe_name_list)
    cont = [s.sensor_id for s in SENSORS if s.measurement_type in ("pressure", "flow", "level")]
    out = []
    k = 0

    def nxt():
        nonlocal k
        k += 1
        return 100000 + k

    for _ in range(int(160 * n_scale)):
        out.append(simsvc.Scenario("normal", nxt()))
    for size, (lo, hi) in simsvc.LEAK_SIZES.items():
        for _ in range(int(120 * n_scale)):
            out.append(simsvc.Scenario("leak", nxt(), pipe_id=str(rng.choice(pipes)),
                                       leak_lps=float(np.exp(rng.uniform(np.log(lo), np.log(hi)))),
                                       start_h=float(rng.integers(4, 36) / 2), extra={"size": size}))
    for _ in range(int(40 * n_scale)):
        pump = str(rng.choice(["PU1", "PU2"]))
        st = float(rng.integers(2, 36) / 2) if pump == "PU1" else float(rng.choice([6.5, 7, 8, 9, 16.5, 17, 18, 19]))
        out.append(simsvc.Scenario("pump_failure", nxt(), asset_id=pump, start_h=st))
    for _ in range(int(45 * n_scale)):
        v, mode = [("V-D1", "stuck_open"), ("V-D1", "stuck_closed"), ("V-BC", "stuck_closed")][rng.integers(3)]
        out.append(simsvc.Scenario("valve_malfunction", nxt(), asset_id=v, mode=mode,
                                   start_h=float(rng.integers(4, 36) / 2)))
    for _ in range(int(60 * n_scale)):
        sid = str(rng.choice(cont))
        mode = str(rng.choice(["bias", "stuck", "drift"]))
        s = next(x for x in SENSORS if x.sensor_id == sid)
        mag = float(rng.choice([-1, 1]) * rng.uniform(15, 40) * max(s.noise_sd, 0.05))
        out.append(simsvc.Scenario("sensor_fault", nxt(), sensor_id=sid, mode=mode, magnitude=mag,
                                   start_h=float(rng.integers(4, 36) / 2)))
    # séparation par épisode, stratifiée par type
    split = {}
    for t in simsvc.SCENARIO_TYPES:
        idx = [i for i, s in enumerate(out) if s.scenario_type == t]
        rng.shuffle(idx)
        n = len(idx)
        for j, i in enumerate(idx):
            split[i] = "train" if j < 0.6 * n else ("val" if j < 0.8 * n else "test")
    return out, [split[i] for i in range(len(out))]


def run_episode(sc: simsvc.Scenario):
    """Exécute un épisode complet et renvoie (E, P, infos)."""
    wn, info = simsvc.build_real_network(sc)
    res = simsvc.simulate(wn)
    start_idx = int((sc.start_h or 0) * 3600 // simsvc.STEP_S)
    fault = None
    if sc.scenario_type == "sensor_fault":
        fault = {"sensor_id": sc.sensor_id, "mode": sc.mode, "magnitude": sc.magnitude, "start_idx": start_idx}
    truth, obs, readings = observe(res, START, f"EP{sc.seed}", sc.seed, fault=fault)
    clean, report = validate_readings(readings, reference=_twin_values())
    E, P = compute_residuals(clean, _twin_values())
    leak_q = None
    if sc.scenario_type == "leak":
        leak_q = float(res.node["leak_demand"][info["leak_node"]].iloc[start_idx + 1:].mean() * 1000)
    return E.astype(np.float32), P.astype(np.int8), {
        "onset_idx": start_idx if sc.scenario_type != "normal" else None,
        "leak_lps_actual": leak_q, "quality": report["counts"],
        "faulty_sensors_qc": report["faulty_sensors"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-scale", type=float, default=1.0)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args()
    scs, splits = make_scenarios(a.n_scale)
    print(f"{len(scs)} épisodes à simuler…")
    with ProcessPoolExecutor(a.workers) as ex:
        outs = list(ex.map(run_episode, scs, chunksize=8))
    E = np.stack([o[0] for o in outs])
    P = np.stack([o[1] for o in outs])
    meta = [{**s.to_dict(), "split": sp, **o[2]} for s, sp, o in zip(scs, splits, outs)]
    np.savez_compressed(OUT, E=E, P=P)
    META_OUT.write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    print(f"Écrit {OUT} {E.shape} et {META_OUT}")


if __name__ == "__main__":
    main()
