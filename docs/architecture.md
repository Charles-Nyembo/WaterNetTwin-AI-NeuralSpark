# Architecture technique — WaterNetTwin-AI

## 1. Vue d'ensemble

| Bloc | Rôle | Code |
|---|---|---|
| Simulateur « terrain » | Représente le réseau physique : modèle nominal + incertitudes + défauts persistants | `simulation/services/simulator.py`, `field.py` |
| Capteurs virtuels | 25 capteurs : 12 pressions, 7 débits, 2 niveaux, 2 états de pompe, 2 états de vanne ; bruit, manques, pics, défauts | `simulation/services/observations.py` |
| Contrôle qualité | Unités, horodatages, manquants, hors bornes, pics, capteurs figés, imputation guidée par le jumeau | `validate_readings()` |
| Jumeau numérique | Modèle WNTR nominal + manœuvres connues ; état dynamique de chaque actif ; journal d'événements | `backend/app/services/twin_service.py` |
| Pipeline | Orchestration d'une journée : simulation → … → recommandations | `backend/app/services/pipeline_service.py` |
| IA | Détection (A), localisation (B), vulnérabilité (C), priorisation et simulation d'interventions (D) | `ai/` |
| Interventions | Cycle proposée → acceptée/rejetée → exécutée → vérifiée/non confirmée | `intervention_service.py` |
| API | FastAPI, Swagger `/docs`, validation Pydantic | `backend/app/api/` |
| Persistance | PostgreSQL 16, 14 tables | `backend/app/models/models.py`, `database/schema.sql` |
| Interface | React + TypeScript, 8 pages | `frontend/src/` |

### Séparation « terrain » / « jumeau »
Le **terrain** (table `twin_meta.field`) contient les défauts réellement présents dans le réseau simulé : fuites actives, pompes en panne, vannes bloquées, capteurs défaillants. Un défaut injecté par un scénario **persiste** d'une journée à l'autre jusqu'à ce qu'une intervention exécutée le supprime.

Le **jumeau** ne connaît pas le terrain. Il ne connaît que :
- les observations des capteurs ;
- les manœuvres exécutées (`twin_meta.config` : conduites sectionnées, consigne du PRV, arrêt de PU2).

C'est ce qui rend la vérification honnête. Une réparation déclarée sur la mauvaise conduite laisse la fuite sur le terrain, et l'intervention finit « non confirmée » (test `test_wrong_repair_is_not_confirmed`).

### Horloge du jumeau
Chaque exécution simule 24 h. Elle commence là où la précédente s'est arrêtée (départ le 10/12/2026 00:00 UTC simulé). L'historique est donc une suite continue de journées. Un verrou empêche deux journées de s'exécuter en même temps.

## 2. Flux d'une journée (pipeline)

```
POST /api/simulation/run ──► run (queued) ──► tâche de fond :
 1. field_model(scenario, field, config) ──WNTR──► vérité terrain
    twin_model(config)                   ──WNTR──► prédiction ŷ
 2. capteurs : vérité → bruit / manques / pics / défaut capteur → lectures (origin=perturbed)
 3. validation → statut qualité par lecture, imputation (origin=synthetic) ; vérité stockée (origin=simulator)
 4. résidus e = y − ŷ → score a_W, alarme, type (classifieur), contributions
 5. assimilation : état de chaque actif instrumenté + estimation virtuelle des nœuds → twin_events
 6. si alarme : anomalie ; fuite → localisation + comparaison d'interventions → intervention proposée
 7. risque + priorités (fuites suspectées / confirmées injectées) → maintenance_risks
 8. si journée de vérification : intervention vérifiée / non confirmée
 9. le défaut du scénario reste sur le terrain
```

## 3. Modèle de données (PostgreSQL)

| Table | Contenu | Contraintes notables |
|---|---|---|
| `network_nodes` | V : jonctions, bâche, réservoirs (zone, coordonnées, cote, demande) | CHECK sur le type |
| `network_pipes` | E : conduites, pompes, vannes (extrémités, Ø, matériau, année) | FK vers les nœuds, CHECK sur le type |
| `network_assets` | Registre du jumeau : `initial_state`, `state` (JSONB), statut, risque, `version` | un actif = un nœud **ou** une arête (CHECK XOR) |
| `sensors` | 25 capteurs, type, unité, bruit, santé | CHECK sur le type de mesure |
| `simulation_scenarios` | Paramètres et graine (reproductibilité), modèles | CHECK sur le type |
| `simulation_runs` | Journée simulée : période du jumeau, statut, qualité, détection, séries compactes | CHECK sur le statut |
| `sensor_readings` | Lectures horodatées avec unité, statut qualité et origine | UNIQUE (run, capteur, ts, origine), index (capteur, ts) |
| `anomalies` | Type, probabilités, score/seuil, gravité, actifs, justification | CHECK sur la gravité et le statut |
| `leak_candidates` | Classement, probabilité, score, débit estimé, ensemble crédible | UNIQUE (anomalie, rang) |
| `maintenance_risks` | Lot de calcul : vulnérabilité, criticité, coût, priorité, explication | — |
| `interventions` | Type, statut, simulation des options, vérification, dates | CHECK sur le statut et le type |
| `operator_feedback` | Décisions et commentaires horodatés | FK vers l'intervention |
| `twin_events` | Journal : type, actif, source, `state_before`, `state_after`, run | index (actif, temps) |
| `twin_meta` | `field` (terrain simulé) et `config` (manœuvres) | — |

## 4. API (contrat)

| Domaine | Routes |
|---|---|
| Réseau | `GET /api/network`, `/nodes`, `/pipes`, `/assets`, `/assets/{id}` |
| Simulation | `POST /api/simulation/run` (asynchrone, 202), `GET /runs`, `GET /runs/{id}`, `POST/GET /scenarios` |
| Surveillance | `GET /api/monitoring/current`, `GET /api/monitoring/history?sensor_id=` |
| Anomalies | `GET /api/anomalies`, `GET /api/anomalies/{id}`, `POST /api/anomalies/detect` |
| Localisation | `POST /api/leaks/localize` (option : zone), `GET /api/leaks/candidates` |
| Maintenance | `GET /api/maintenance/risks`, `GET /api/maintenance/priorities?w_risk&w_criticality&w_cost&crews`, `POST /api/maintenance/simulate` |
| Interventions | `GET/POST /api/interventions`, `POST /{id}/validate`, `/{id}/execute`, `/{id}/verify`, `/{id}/comment` |
| Jumeau | `GET /api/digital-twin/state`, `GET /api/digital-twin/history`, `POST /api/digital-twin/events` |
| Divers | `GET /api/health`, `GET /api/evaluation/metrics`, `GET /api/dashboard/summary` |

Opérations longues : une simulation lance environ 4 simulations WNTR, plus 5 pour la comparaison d'interventions, soit 2 à 6 s. Elle est exécutée en tâche de fond ; l'interface interroge `GET /runs/{id}` jusqu'à `completed` ou `failed`. L'erreur est enregistrée sur le run. Les transitions d'intervention invalides renvoient **409**, les entrées invalides **422**.

## 5. Contrats entre modules {#contrats}

Ces contrats permettent aux 4 membres de travailler en parallèle.

**Simulation → jumeau (observation)**
```json
{"sensor_id":"S-P-JB08","asset_id":"JB08","timestamp":"2026-12-11T07:30:00+00:00",
 "measurement_type":"pressure","value":39.42,"unit":"m","quality_status":"ok",
 "scenario_id":"12","origin":"perturbed"}
```
Unités : pression et niveau en m, débit en L/s, état de pompe 0/1, état de vanne 0 = fermée, 1 = ouverte, 2 = active.

**Jumeau → IA** : tables (T × capteurs) observées et prédites → `compute_residuals()` → `E` (T × 21) et `P` (T × 2).

**IA → jumeau**
- `detect(E,P)` → `{alarm_idx, type, type_probabilities, contributions, score_window, threshold}` ;
- `localize(E, alarm_idx)` → `{ranking[{pipe_id, probability, score, estimated_leak_lps}], credible_set_90, indistinguishable_with_top1, uncertainty_note}` ;
- `priorities()` → tableau trié (priorité, facteurs, justification) ;
- `compare_interventions(pipe, lps)` → options et option recommandée.

**Backend → interface** : types TypeScript dans `frontend/src/types/index.ts`, client dans `frontend/src/services/api.ts`.

## 6. Répartition dans l'équipe

| Membre | Périmètre | Point d'intégration |
|---|---|---|
| 1 — Hydraulique et simulation | `simulation/` | Format d'observation, `field_model` / `twin_model` |
| 2 — IA | `ai/` | Signatures `detect` / `localize` / `priorities` / `compare_interventions`, `metrics.json` |
| 3 — Backend et jumeau | `backend/`, `database/` | Routes API, `twin_service.F`, schéma |
| 4 — Frontend et intégration | `frontend/`, Docker, démo | `api.ts`, types, `tests/e2e_ui_demo.py` |

## 7. Déploiement
`docker-compose.yml` lance trois services :
- `db` : PostgreSQL 16, volume `pgdata`, `schema.sql` exécuté à l'initialisation, healthcheck `pg_isready` ;
- `backend` : Python 3.13, modèles inclus, healthcheck `/api/health` ;
- `frontend` : build Vite puis nginx, qui sert aussi de proxy vers `/api` et `/docs`.

Ce montage a été testé : les 3 services sont sains et un scénario de fuite s'exécute de bout en bout dans les conteneurs.
