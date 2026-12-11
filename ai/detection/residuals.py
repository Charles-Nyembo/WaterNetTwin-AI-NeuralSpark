"""Résidus hydrauliques e(t) = y(t) - ŷ(t) (observation validée - prédiction du jumeau).

Vecteur de résidus continu (21 composantes) :
  - 12 pressions (m), 7 débits (L/s) : résidu direct ;
  - 2 niveaux de réservoir : résidu de la VARIATION de niveau entre deux pas (m / pas),
    stationnaire, alors que le résidu de niveau s'accumule dans le temps.
Résidus discrets : écart d'état des pompes (mesuré - programmé), dans {-1, 0, 1}.
Les états de vannes remontés par la supervision sont des états commandés : ils ne
révèlent pas un blocage mécanique et ne servent pas à la détection.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from simulation.services.observations import SENSORS

CONT_SENSORS = [s.sensor_id for s in SENSORS if s.measurement_type in ("pressure", "flow")]
LEVEL_SENSORS = [s.sensor_id for s in SENSORS if s.measurement_type == "level"]
PUMP_SENSORS = [s.sensor_id for s in SENSORS if s.measurement_type == "pump_status"]
FEATURES = CONT_SENSORS + [f"d{s}" for s in LEVEL_SENSORS]
SENSOR_OF_FEATURE = {f: (f[1:] if f.startswith("dS-L") else f) for f in FEATURES}


def compute_residuals(obs: pd.DataFrame, twin: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """obs, twin : tables (T x capteurs) alignées sur les mêmes pas de temps.

    Retourne (E continu (T x 21), P écarts pompes (T x 2)). NaN conservés si non imputables.
    """
    o = obs.reset_index(drop=True)
    t = twin.reset_index(drop=True)
    e_cont = (o[CONT_SENSORS] - t[CONT_SENSORS]).to_numpy(float)
    dl_o = o[LEVEL_SENSORS].diff().to_numpy(float)
    dl_t = t[LEVEL_SENSORS].diff().to_numpy(float)
    e_lvl = dl_o - dl_t
    e_lvl[0] = 0.0
    E = np.hstack([e_cont, e_lvl])
    P = (o[PUMP_SENSORS].round() - t[PUMP_SENSORS].round()).to_numpy(float)
    return E, np.nan_to_num(P)
