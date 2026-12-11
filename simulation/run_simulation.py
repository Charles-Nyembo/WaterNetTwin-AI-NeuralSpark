"""Exécution d'un scénario en ligne de commande (sans base de données).

Exemples :
  python simulation/run_simulation.py --type normal
  python simulation/run_simulation.py --type leak --pipe PB13 --lps 4 --start 6 --csv /tmp/obs.csv
  python simulation/run_simulation.py --type pump_failure --asset PU1 --start 8
  python simulation/run_simulation.py --type valve_malfunction --asset V-D1 --mode stuck_open
  python simulation/run_simulation.py --catalog          # exécute tous les scénarios de référence
"""
import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd  # noqa: E402

from simulation.services import simulator as simsvc  # noqa: E402
from simulation.services.compare import compare_results  # noqa: E402
from simulation.services.observations import observe, true_values, validate_readings  # noqa: E402

START = datetime(2026, 12, 10, tzinfo=timezone.utc)


def run(sc: simsvc.Scenario, csv: str | None = None, quiet=False):
    real, twin, info = simsvc.run_scenario(sc)
    fault = None
    if sc.scenario_type == "sensor_fault":
        fault = {"sensor_id": sc.sensor_id, "mode": sc.mode, "magnitude": sc.magnitude,
                 "start_idx": int((sc.start_h or 0) * 2)}
    truth, obs, readings = observe(real, START, f"CLI{sc.seed}", sc.seed, fault=fault)
    clean, rep = validate_readings(readings, reference=true_values(twin))
    cmp = compare_results(real, twin, start_idx=int((sc.start_h or 0) * 2))
    out = {"scenario": sc.label(), "seed": sc.seed, "terrain": simsvc.hydraulic_summary(real),
           "jumeau": simsvc.hydraulic_summary(twin), "qualite": rep["counts"],
           "capteurs_defaillants_qc": rep["faulty_sensors"],
           "noeuds_les_plus_affectes_dp_m": cmp["most_affected_nodes"],
           "rmse_pression_terrain_vs_jumeau_m": round(cmp["rmse_pressure_m"], 3)}
    if info.get("leak_flow_lps"):
        q = info["leak_flow_lps"]
        out["debit_fuite_moyen_lps"] = round(sum(q[int(sc.start_h * 2) + 1:]) / max(1, len(q) - int(sc.start_h * 2) - 1), 3)
    if csv:
        pd.DataFrame(readings).to_csv(csv, index=False)
        out["csv"] = csv
    if not quiet:
        print(json.dumps(out, indent=1, ensure_ascii=False))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--type", default="normal", choices=simsvc.SCENARIO_TYPES)
    ap.add_argument("--pipe")
    ap.add_argument("--lps", type=float)
    ap.add_argument("--start", type=float, default=6.0)
    ap.add_argument("--asset")
    ap.add_argument("--mode")
    ap.add_argument("--sensor")
    ap.add_argument("--magnitude", type=float, default=3.0)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--csv")
    ap.add_argument("--catalog", action="store_true")
    a = ap.parse_args()
    if a.catalog:
        cat = json.loads((Path(__file__).parent / "scenarios" / "catalog.json").read_text())["scenarios"]
        for t in cat:
            o = run(simsvc.Scenario.from_dict(t), quiet=True)
            print(f"{t['name']:<40} P min terrain {o['terrain']['pressure_min_m']:6.2f} m | "
                  f"RMSE terrain/jumeau {o['rmse_pression_terrain_vs_jumeau_m']:.3f} m")
        return
    sc = simsvc.Scenario(a.type, seed=a.seed, pipe_id=a.pipe, leak_lps=a.lps,
                         start_h=None if a.type == "normal" else a.start, asset_id=a.asset, mode=a.mode,
                         sensor_id=a.sensor, magnitude=a.magnitude)
    run(sc, a.csv)


if __name__ == "__main__":
    main()
