"""Générateur du réseau municipal simulé de WaterNetTwin-AI (réseau « Medium », 41 nœuds).

Décision d'équipe : réseau de ~40 nœuds (plage 30-50), 4 zones de distribution.
Le réseau est entièrement SYNTHÉTIQUE : il ne représente aucune ville réelle.

Topologie (coordonnées en mètres, cotes en m) :
  Zone A  alimentation principale : bâche R1 (station de traitement), 2 pompes en parallèle
          (PU1 en continu, PU2 programmée aux pointes 6-10 h et 16-21 h), château d'eau T1, conduites maîtresses.
  Zone B  distribution résidentielle : maillage 3 x 4 + 2 antennes, demande à pics matin/soir.
  Zone C  distribution commerciale : maillage 3 x 3 + réservoir T2, demande de journée.
  Zone D  périphérie basse : réseau ramifié alimenté par un réducteur de pression (PRV V-D1).
  Vanne de sectionnement V-BC (TCV, ouverte) entre B et C.

Le script écrit `simulation/network/municipal_network.inp` et `network_metadata.json`
(zones, attributs d'actifs). Les attributs de vieillissement (année, matériau) sont synthétiques.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import wntr

ROOT = Path(__file__).resolve().parents[2]
NET_DIR = ROOT / "simulation" / "network"
INP_PATH = NET_DIR / "municipal_network.inp"
META_PATH = NET_DIR / "network_metadata.json"

LPS = 1e-3  # L/s -> m3/s

# --- Nœuds : nom, x, y, cote (m), demande de base (L/s), zone, motif de consommation
JUNCTIONS = [
    # Zone A : alimentation principale
    ("JA01", 200, 1500, 38, 0.0, "A", "RES"),
    ("JA02", 600, 1500, 40, 0.8, "A", "RES"),
    ("JA03", 1000, 1500, 42, 1.0, "A", "RES"),
    ("JA04", 600, 1900, 44, 0.8, "A", "RES"),
    ("JA05", 600, 1100, 36, 0.8, "A", "COM"),
    ("JA06", 1000, 1900, 43, 0.9, "A", "RES"),
    # Zone B : résidentiel (maillage 3 colonnes x 4 lignes + 2 antennes)
    ("JB01", 1400, 1700, 40, 1.2, "B", "RES"),
    ("JB02", 1800, 1700, 38, 1.3, "B", "RES"),
    ("JB03", 2200, 1700, 36, 1.1, "B", "RES"),
    ("JB04", 1400, 2050, 42, 1.2, "B", "RES"),
    ("JB05", 1800, 2050, 40, 1.4, "B", "RES"),
    ("JB06", 2200, 2050, 37, 1.2, "B", "RES"),
    ("JB07", 1400, 2400, 44, 1.0, "B", "RES"),
    ("JB08", 1800, 2400, 42, 1.3, "B", "RES"),
    ("JB09", 2200, 2400, 39, 1.1, "B", "RES"),
    ("JB10", 1400, 2750, 46, 0.9, "B", "RES"),
    ("JB11", 1800, 2750, 44, 1.0, "B", "RES"),
    ("JB12", 2200, 2750, 41, 0.9, "B", "RES"),
    ("JB13", 2600, 2400, 38, 0.8, "B", "RES"),
    ("JB14", 1000, 2750, 47, 0.7, "B", "RES"),
    # Zone C : commercial (maillage 3 x 3)
    ("JC01", 1400, 1300, 34, 2.2, "C", "COM"),
    ("JC02", 1800, 1300, 32, 2.6, "C", "COM"),
    ("JC03", 2200, 1300, 30, 2.0, "C", "COM"),
    ("JC04", 1400, 950, 33, 2.4, "C", "COM"),
    ("JC05", 1800, 950, 31, 3.0, "C", "COM"),
    ("JC06", 2200, 950, 29, 2.2, "C", "COM"),
    ("JC07", 1400, 600, 32, 1.8, "C", "COM"),
    ("JC08", 1800, 600, 30, 2.1, "C", "COM"),
    ("JC09", 2200, 600, 28, 1.6, "C", "COM"),
    ("JC10", 1000, 600, 34, 1.2, "C", "COM"),
    # Zone D : périphérie basse, ramifiée (en aval du PRV)
    ("JD01", 2600, 950, 18, 0.0, "D", "RES"),
    ("JD02", 3000, 950, 14, 0.9, "D", "RES"),
    ("JD03", 3400, 950, 10, 0.8, "D", "RES"),
    ("JD04", 3000, 600, 12, 0.7, "D", "RES"),
    ("JD05", 3000, 1300, 15, 0.8, "D", "RES"),
    ("JD06", 3400, 600, 8, 0.6, "D", "RES"),
    ("JD07", 3400, 1300, 11, 0.7, "D", "RES"),
    ("JD08", 3800, 950, 6, 0.6, "D", "RES"),
]

RESERVOIRS = [("R1", 0, 1500, 35.0, "A")]  # bâche de la station, charge fixe 35 m
# nom, x, y, cote radier, niveau init, min, max, diamètre, zone
TANKS = [
    ("T1", 600, 2250, 78.0, 4.0, 0.5, 8.0, 18.0, "A"),
    ("T2", 1000, 950, 74.0, 6.5, 0.5, 9.0, 14.0, "C"),
]

# --- Conduites : nom, amont, aval, longueur (m), diamètre (mm)
PIPES = [
    # Zone A
    ("PA01", "JA01", "JA02", 400, 400), ("PA02", "JA02", "JA03", 400, 350),
    ("PA03", "JA02", "JA04", 400, 250), ("PA04", "JA02", "JA05", 400, 250),
    ("PA05", "JA04", "JA06", 400, 200), ("PA06", "JA03", "JA06", 400, 250),
    ("PA07", "JA04", "T1", 350, 300),
    # A -> B / A -> C
    ("PAB1", "JA06", "JB04", 450, 250), ("PAB2", "JA03", "JB01", 450, 300),
    ("PAC1", "JA05", "T2", 450, 250), ("PAC2", "T2", "JC04", 400, 250),
    ("PAC3", "JA03", "JC01", 450, 250),
    # Zone B (horizontales puis verticales)
    ("PB01", "JB01", "JB02", 400, 200), ("PB02", "JB02", "JB03", 400, 150),
    ("PB03", "JB04", "JB05", 400, 200), ("PB04", "JB05", "JB06", 400, 150),
    ("PB05", "JB07", "JB08", 400, 150), ("PB06", "JB08", "JB09", 400, 150),
    ("PB07", "JB10", "JB11", 400, 150), ("PB08", "JB11", "JB12", 400, 100),
    ("PB09", "JB01", "JB04", 350, 200), ("PB10", "JB04", "JB07", 350, 200),
    ("PB11", "JB07", "JB10", 350, 150), ("PB12", "JB02", "JB05", 350, 150),
    ("PB13", "JB05", "JB08", 350, 150), ("PB14", "JB08", "JB11", 350, 150),
    ("PB15", "JB03", "JB06", 350, 150), ("PB16", "JB06", "JB09", 350, 150),
    ("PB17", "JB09", "JB12", 350, 100), ("PB18", "JB09", "JB13", 400, 100),
    ("PB19", "JB10", "JB14", 400, 100), ("PB20", "JA06", "JB14", 900, 150),
    # Zone C
    ("PC01", "JC01", "JC02", 400, 250), ("PC02", "JC02", "JC03", 400, 200),
    ("PC03", "JC04", "JC05", 400, 250), ("PC04", "JC05", "JC06", 400, 200),
    ("PC05", "JC07", "JC08", 400, 150), ("PC06", "JC08", "JC09", 400, 150),
    ("PC07", "JC01", "JC04", 350, 200), ("PC08", "JC04", "JC07", 350, 200),
    ("PC09", "JC02", "JC05", 350, 200), ("PC10", "JC05", "JC08", 350, 150),
    ("PC11", "JC03", "JC06", 350, 200), ("PC12", "JC06", "JC09", 350, 150),
    ("PC13", "JC10", "JC07", 400, 150), ("PC14", "JA05", "JC10", 650, 150),
    # Zone D (ramifiée, aval du PRV)
    ("PD01", "JD01", "JD02", 400, 200), ("PD02", "JD02", "JD03", 400, 150),
    ("PD03", "JD02", "JD04", 350, 100), ("PD04", "JD02", "JD05", 350, 150),
    ("PD05", "JD03", "JD06", 350, 100), ("PD06", "JD05", "JD07", 400, 100),
    ("PD07", "JD03", "JD08", 400, 100),
]
# Liaison B-C par la vanne de sectionnement V-BC (TCV) : JB03 -> nœud JBC -> JC03
# On évite un nœud supplémentaire : la TCV relie directement JB03 et JC03.
VALVES = [
    # nom, amont, aval, diamètre mm, type, consigne
    ("V-D1", "JC06", "JD01", 200, "PRV", 32.0),   # réducteur de pression vers la périphérie (consigne 32 m)
    ("V-BC", "JB03", "JC03", 150, "TCV", 0.5),    # vanne de sectionnement ouverte (coeff. perte 0,5)
]
PUMPS = [("PU1", "R1", "JA01"), ("PU2", "R1", "JA01")]
PUMP_CURVE = [(0.0, 65.0), (25.0, 55.0), (45.0, 38.0)]  # (L/s, m) par pompe

# Motifs horaires (24 valeurs, moyenne ~1)
PU2_SCHEDULE = [(6, 10), (16, 21)]  # heures de marche de PU2 (pointes)

PATTERN_RES = [0.55, 0.45, 0.40, 0.40, 0.50, 0.80, 1.35, 1.65, 1.45, 1.10, 0.95, 0.95,
               1.05, 1.00, 0.90, 0.90, 1.00, 1.25, 1.55, 1.60, 1.35, 1.05, 0.80, 0.65]
PATTERN_COM = [0.35, 0.30, 0.30, 0.30, 0.35, 0.55, 0.90, 1.30, 1.55, 1.60, 1.60, 1.55,
               1.45, 1.50, 1.55, 1.50, 1.40, 1.25, 1.05, 0.85, 0.70, 0.55, 0.45, 0.40]

# Matériaux / âges synthétiques (pour le module de maintenance) — documentés comme tels
MATERIALS = {
    "Fonte grise": {"hw": 95, "years": (1955, 1980)},
    "Amiante-ciment": {"hw": 110, "years": (1965, 1990)},
    "Acier": {"hw": 105, "years": (1970, 2000)},
    "Fonte ductile": {"hw": 120, "years": (1985, 2020)},
    "PVC": {"hw": 135, "years": (1995, 2022)},
}
ZONE_LABELS = {"A": "Alimentation principale", "B": "Résidentiel", "C": "Commercial", "D": "Périphérie"}
ZONE_CRITICALITY = {"A": 1.0, "B": 0.6, "C": 0.8, "D": 0.4}  # pondération de service (décision équipe, modifiable)


def _assign_material(rng, zone, d_mm):
    if d_mm >= 300:
        choices, p = ["Acier", "Fonte ductile"], [0.5, 0.5]
    elif zone == "D":
        choices, p = ["PVC", "Amiante-ciment", "Fonte ductile"], [0.5, 0.3, 0.2]
    elif zone == "B":
        choices, p = ["Fonte grise", "Amiante-ciment", "PVC", "Fonte ductile"], [0.35, 0.25, 0.25, 0.15]
    else:
        choices, p = ["Fonte grise", "Fonte ductile", "Acier", "PVC"], [0.3, 0.3, 0.2, 0.2]
    return str(rng.choice(choices, p=p))


def build(seed: int = 2026) -> tuple[wntr.network.WaterNetworkModel, dict]:
    rng = np.random.default_rng(seed)
    wn = wntr.network.WaterNetworkModel()
    wn.options.time.duration = 48 * 3600
    wn.options.time.hydraulic_timestep = 1800
    wn.options.time.report_timestep = 1800
    wn.options.time.pattern_timestep = 3600
    wn.options.hydraulic.headloss = "H-W"
    wn.options.hydraulic.inpfile_units = "LPS"
    wn.add_pattern("RES", PATTERN_RES)
    wn.add_pattern("COM", PATTERN_COM)

    zones = {}
    for name, x, y, elev, dem, zone, pat in JUNCTIONS:
        wn.add_junction(name, base_demand=dem * LPS, demand_pattern=pat, elevation=elev, coordinates=(x, y))
        zones[name] = zone
    for name, x, y, head, zone in RESERVOIRS:
        wn.add_reservoir(name, base_head=head, coordinates=(x, y))
        zones[name] = zone
    for name, x, y, elev, init, lo, hi, diam, zone in TANKS:
        wn.add_tank(name, elevation=elev, init_level=init, min_level=lo, max_level=hi,
                    diameter=diam, coordinates=(x, y))
        zones[name] = zone

    pipe_meta = {}
    for name, a, b, length, d_mm in PIPES:
        za, zb = zones[a], zones[b]
        zone = zb if za == "A" and zb != "A" else za
        mat = _assign_material(rng, zone, d_mm)
        y0, y1 = MATERIALS[mat]["years"]
        year = int(rng.integers(y0, y1 + 1))
        age = 2026 - year
        # rugosité HW dégradée avec l'âge (≈ -0,3 / an après 20 ans), bornée
        hw = MATERIALS[mat]["hw"] - max(0, age - 20) * 0.3
        wn.add_pipe(name, a, b, length=length, diameter=d_mm / 1000, roughness=round(hw, 1))
        pipe_meta[name] = {"zone": zone, "material": mat, "install_year": year, "diameter_mm": d_mm,
                           "length_m": length}

    wn.add_curve("PCURVE", "HEAD", [(q * LPS, h) for q, h in PUMP_CURVE])
    for name, a, b in PUMPS:
        wn.add_pump(name, a, b, pump_type="HEAD", pump_parameter="PCURVE")
    for name, a, b, d_mm, vtype, setting in VALVES:
        wn.add_valve(name, a, b, diameter=d_mm / 1000, valve_type=vtype, initial_setting=setting)

    # Commandes horaires de PU2 (24 h répétées sur la durée)
    add_pump_schedule(wn, "PU2", PU2_SCHEDULE)

    meta = {
        "name": "WaterNetTwin-AI municipal network (synthetic, Medium)",
        "seed": seed,
        "synthetic": True,
        "zones": {z: {"label": ZONE_LABELS[z], "criticality": ZONE_CRITICALITY[z]} for z in ZONE_LABELS},
        "node_zone": zones,
        "pipes": pipe_meta,
        "pumps": {"PU1": {"zone": "A", "schedule": "24/24"}, "PU2": {"zone": "A", "schedule": "06-10h, 16-21h"}},
        "valves": {v[0]: {"zone": zones[v[1]], "type": v[4], "setting": v[5]} for v in VALVES},
        "pump_curve_lps_m": PUMP_CURVE,
    }
    return wn, meta


def add_pump_schedule(wn, pump, intervals, days=None):
    """Ajoute des commandes temporelles marche/arrêt pour une pompe (programme journalier)."""
    from wntr.network.controls import Control, SimTimeCondition, ControlAction
    days = days or int(np.ceil(wn.options.time.duration / 86400)) + 1
    p = wn.get_link(pump)
    p.initial_status = wntr.network.LinkStatus.Closed
    for d in range(days):
        for on, off in intervals:
            for h, status in ((on, wntr.network.LinkStatus.Open), (off, wntr.network.LinkStatus.Closed)):
                cond = SimTimeCondition(wn, "=", d * 86400 + h * 3600)
                wn.add_control(f"{pump}_d{d}_h{h}", Control(cond, ControlAction(p, "status", status)))


def main():
    NET_DIR.mkdir(parents=True, exist_ok=True)
    wn, meta = build()
    wntr.network.write_inpfile(wn, str(INP_PATH), units="LPS")
    META_PATH.write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print(f"Réseau écrit : {INP_PATH} ({wn.num_nodes} nœuds, {wn.num_links} arcs)")


if __name__ == "__main__":
    main()
