"""Capteurs virtuels, génération des observations et contrôle qualité.

Origine des données (champ `origin`) :
  - "simulator"  : valeur exacte calculée par WNTR (vérité terrain simulée, jamais vue par le jumeau)
  - "perturbed"  : valeur du simulateur + bruit capteur / défauts (ce que reçoit le jumeau)
  - "synthetic"  : valeur reconstruite par le système (imputation d'une mesure manquante)
Aucune de ces observations ne provient d'une véritable compagnie de distribution d'eau.

Contrôle qualité (`validate_readings`) : unité attendue, horodatage (monotone, dans la fenêtre),
valeur manquante, valeur hors bornes physiques, pic (écart robuste au voisinage), capteur figé.
`quality_status` ∈ {ok, missing, out_of_range, outlier, stuck, invalid_unit, invalid_timestamp, imputed}.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from .simulator import STEP_S


@dataclass(frozen=True)
class Sensor:
    sensor_id: str
    asset_id: str
    measurement_type: str   # pressure | flow | level | pump_status | valve_status
    unit: str
    noise_sd: float
    rel_noise: float = 0.0
    lo: float = -np.inf
    hi: float = np.inf


# Plan de capteurs (décision de conception, documentée dans docs/) :
#  - 12 capteurs de pression répartis sur les 4 zones (points hauts/extrémités de maille)
#  - 6 débitmètres : refoulement des 2 pompes, artère principale, entrées de zones B, C, D
#  - 2 capteurs de niveau (T1, T2), 2 états de pompe, 2 états/débits de vanne
PRESSURE_NODES = ["JA03", "JA05", "JB02", "JB05", "JB08", "JB11", "JB13",
                  "JC02", "JC05", "JC08", "JD03", "JD07"]
FLOW_LINKS = ["PU1", "PU2", "PA02", "PAB2", "PAC3", "V-D1", "V-BC"]
SENSORS: list[Sensor] = (
    [Sensor(f"S-P-{n}", n, "pressure", "m", 0.10, lo=-5, hi=150) for n in PRESSURE_NODES]
    + [Sensor(f"S-Q-{l}", l, "flow", "L/s", 0.20, rel_noise=0.01, lo=-200, hi=200) for l in FLOW_LINKS]
    + [Sensor(f"S-L-{t}", t, "level", "m", 0.01, lo=0, hi=12) for t in ("T1", "T2")]
    + [Sensor(f"S-S-{p}", p, "pump_status", "on/off", 0.0, lo=0, hi=1) for p in ("PU1", "PU2")]
    + [Sensor(f"S-V-{v}", v, "valve_status", "open/active/closed", 0.0, lo=0, hi=2) for v in ("V-D1", "V-BC")]
)
SENSOR_BY_ID = {s.sensor_id: s for s in SENSORS}
EXPECTED_UNITS = {"pressure": "m", "flow": "L/s", "level": "m", "pump_status": "on/off",
                  "valve_status": "open/active/closed"}
CONTINUOUS_TYPES = ("pressure", "flow", "level")


def true_values(res) -> pd.DataFrame:
    """Valeurs exactes (simulateur) de chaque capteur : DataFrame (temps x capteurs)."""
    p = res.node["pressure"]
    q = res.link["flowrate"] * 1000.0
    st = res.link["status"]
    out = {}
    for s in SENSORS:
        if s.measurement_type == "pressure":
            out[s.sensor_id] = p[s.asset_id]
        elif s.measurement_type == "level":
            out[s.sensor_id] = p[s.asset_id]  # pression d'un réservoir = niveau d'eau
        elif s.measurement_type == "flow":
            out[s.sensor_id] = q[s.asset_id]
        elif s.measurement_type == "pump_status":
            out[s.sensor_id] = (st[s.asset_id] > 0).astype(float)
        elif s.measurement_type == "valve_status":
            # WNTR : 0 fermé, 1 ouvert, 2 actif (régulation)
            out[s.sensor_id] = st[s.asset_id].astype(float).clip(0, 2)
    return pd.DataFrame(out)


def perturb(df_true: pd.DataFrame, seed: int, missing_rate=0.004, spike_rate=0.002,
            fault: dict | None = None) -> pd.DataFrame:
    """Ajoute bruit de mesure, valeurs manquantes, pics et éventuel défaut capteur."""
    rng = np.random.default_rng(seed + 7919)
    df = df_true.copy()
    for s in SENSORS:
        if s.measurement_type not in CONTINUOUS_TYPES:
            continue
        x = np.array(df[s.sensor_id], dtype=float)
        sd = s.noise_sd + s.rel_noise * np.abs(x)
        x = x + rng.normal(0, 1, len(x)) * sd
        spikes = rng.random(len(x)) < spike_rate
        x[spikes] += rng.choice([-1, 1], spikes.sum()) * (20 * s.noise_sd + 5)
        df[s.sensor_id] = x
    for s in SENSORS:
        miss = rng.random(len(df)) < missing_rate
        df.loc[miss, s.sensor_id] = np.nan
    if fault:
        sid, mode, mag, t0 = fault["sensor_id"], fault["mode"], fault.get("magnitude") or 3.0, fault["start_idx"]
        x = np.array(df[sid], dtype=float)
        if mode == "bias":
            x[t0:] += mag
        elif mode == "stuck":
            x[t0:] = x[t0 - 1] if t0 > 0 else x[0]
        elif mode == "drift":
            x[t0:] += mag * np.arange(1, len(x) - t0 + 1) / max(1, len(x) - t0)
        df[sid] = x
    return df


def to_readings(df: pd.DataFrame, start: datetime, scenario_id: str | None, origin="perturbed") -> list[dict]:
    """Format d'observation normalisé (contrat d'interface simulation -> jumeau)."""
    rows = []
    for t_s, row in df.iterrows():
        ts = start + timedelta(seconds=int(t_s))
        for sid, val in row.items():
            s = SENSOR_BY_ID[sid]
            rows.append({"sensor_id": sid, "asset_id": s.asset_id, "timestamp": ts.isoformat(),
                         "measurement_type": s.measurement_type,
                         "value": None if pd.isna(val) else float(val), "unit": s.unit,
                         "quality_status": "unchecked", "scenario_id": scenario_id, "origin": origin})
    return rows


def validate_readings(readings: list[dict], window_start: datetime | None = None,
                      window_end: datetime | None = None,
                      reference: pd.DataFrame | None = None) -> tuple[pd.DataFrame, dict]:
    """Contrôle qualité. Retourne (table validée large temps x capteurs, rapport).

    La table renvoyée contient les valeurs utilisables ; les valeurs rejetées sont imputées
    (origin='synthetic') : si `reference` (prédiction du jumeau, mêmes pas de temps) est fournie,
    on interpole l'ÉCART au jumeau puis on rajoute la prédiction (robuste aux démarrages de
    pompes) ; sinon interpolation linéaire bornée.
    Chaque lecture d'entrée reçoit son `quality_status`.
    """
    report = {"n": len(readings), "counts": {}, "faulty_sensors": []}
    df = pd.DataFrame(readings)
    df["ts"] = pd.to_datetime(df["timestamp"], utc=True, errors="coerce")
    status = pd.Series("ok", index=df.index)
    status[df["ts"].isna()] = "invalid_timestamp"
    if window_start is not None:
        # SQLite may return timezone-naive datetimes even for DateTime(timezone=True).
        # Sensor timestamps are UTC, so interpret those persisted bounds as UTC too.
        start = pd.Timestamp(window_start)
        end = pd.Timestamp(window_end)
        if start.tzinfo is None:
            start = start.tz_localize("UTC")
        if end.tzinfo is None:
            end = end.tz_localize("UTC")
        status[(df["ts"] < start) | (df["ts"] > end)] = "invalid_timestamp"
    exp = df["measurement_type"].map(EXPECTED_UNITS)
    status[(df["unit"] != exp) & (status == "ok")] = "invalid_unit"
    status[df["value"].isna() & (status == "ok")] = "missing"
    lo = df["sensor_id"].map(lambda s: SENSOR_BY_ID[s].lo if s in SENSOR_BY_ID else -np.inf)
    hi = df["sensor_id"].map(lambda s: SENSOR_BY_ID[s].hi if s in SENSOR_BY_ID else np.inf)
    oor = (df["value"] < lo) | (df["value"] > hi)
    status[oor & (status == "ok")] = "out_of_range"
    df["quality_status"] = status

    ok = df[df["quality_status"] == "ok"]
    wide = ok.pivot_table(index="ts", columns="sensor_id", values="value", aggfunc="first")
    all_ts = pd.DatetimeIndex(sorted(df.loc[df["quality_status"] != "invalid_timestamp", "ts"].dropna().unique()))
    wide = wide.reindex(index=all_ts, columns=[s.sensor_id for s in SENSORS])

    # pics : écart à la médiane glissante (fenêtre 5) > 6 x MAD robuste du capteur
    outlier_mask = pd.DataFrame(False, index=wide.index, columns=wide.columns)
    for sid in wide.columns:
        s = SENSOR_BY_ID[sid]
        if s.measurement_type not in CONTINUOUS_TYPES:
            continue
        x = wide[sid]
        med = x.rolling(5, center=True, min_periods=3).median()
        dev = (x - med).abs()
        scale = max(1.4826 * float(np.nanmedian(dev)), 3 * s.noise_sd + 1e-6)
        outlier_mask[sid] = dev > 6 * scale
    # capteur figé : 6 pas consécutifs strictement identiques sur une grandeur continue bruitée
    stuck = []
    for sid in wide.columns:
        s = SENSOR_BY_ID[sid]
        if s.measurement_type not in CONTINUOUS_TYPES:
            continue
        x = wide[sid]
        same = (x.diff() == 0).astype(int)
        run = same.groupby((same != same.shift()).cumsum()).cumsum()
        if (run >= 6).any():
            stuck.append(sid)
    report["faulty_sensors"] = stuck

    key = list(zip(df["ts"], df["sensor_id"]))
    flag_out = {(t, sid) for sid in outlier_mask.columns for t in outlier_mask.index[outlier_mask[sid]]}
    df.loc[[k in flag_out for k in key], "quality_status"] = "outlier"
    df.loc[df["sensor_id"].isin(stuck) & (df["quality_status"] == "ok"), "quality_status"] = "stuck"

    clean = wide.mask(outlier_mask)
    imputed = clean.isna()
    if reference is not None:
        ref = reference.reset_index(drop=True)[clean.columns]
        ref.index = clean.index
        clean = (clean - ref).interpolate(limit=4, limit_direction="both") + ref
    else:
        clean = clean.interpolate(limit=4, limit_direction="both")
    report["imputed_values"] = int((imputed & clean.notna()).sum().sum())
    report["counts"] = df["quality_status"].value_counts().to_dict()
    report["quality_ratio"] = float((df["quality_status"] == "ok").mean())
    for i, r in df.iterrows():
        readings[i]["quality_status"] = r["quality_status"]
    return clean, report


def observe(res, start: datetime, scenario_id: str, seed: int, fault: dict | None = None):
    """Chaîne complète capteurs : vérité simulateur -> perturbation -> lectures normalisées."""
    truth = true_values(res)
    obs = perturb(truth, seed, fault=fault)
    return truth, obs, to_readings(obs, start, scenario_id)


def wide_from_sim(df: pd.DataFrame, start: datetime) -> pd.DataFrame:
    out = df.copy()
    out.index = [pd.Timestamp(start + timedelta(seconds=int(t))) for t in df.index]
    return out


def steps_per_hour():
    return 3600 // STEP_S
