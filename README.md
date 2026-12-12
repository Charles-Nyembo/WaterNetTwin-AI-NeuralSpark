<<<<<<< HEAD
# WATERNetTwin AI — jumeau numérique intelligent d'un réseau municipal de distribution d'eau

**Hackathon J2I 2026 (Université Nouveaux Horizons) — Projet 02 : WaterNetTwin-AI.**

Ce prototype fonctionnel contient :
- un réseau d'eau **simulé** avec WNTR (41 nœuds, 4 zones) ;
- des capteurs virtuels et un contrôle qualité des données ;
- un **jumeau numérique** dont l'état est mis à jour par les observations et par les interventions ;
- quatre modules d'IA : détection d'anomalies, localisation de fuites, vulnérabilité des conduites et priorisation ;
- une API FastAPI et une base PostgreSQL ;
- une interface de supervision React/TypeScript ;
- la boucle complète de **décision de l'opérateur** : décision, exécution, puis vérification par de nouvelles observations.

> Toutes les données sont **synthétiques**. Elles viennent du simulateur WNTR et d'hypothèses documentées. Aucune ne provient d'une compagnie de distribution d'eau réelle.

---

## 1. Problématique et objectifs

**Problématique officielle.** Comment une entreprise de distribution d'eau peut-elle détecter et localiser les fuites de son réseau, anticiper les défaillances des conduites et prioriser ses interventions de maintenance ?

**Objectifs du prototype** (chaîne opérationnelle du sujet, étapes 1 à 6) :
1. Acquérir les mesures (pression, débit, niveaux, états des pompes et des vannes).
2. Valider les données (horodatages, unités, valeurs manquantes ou aberrantes, capteurs défaillants) et synchroniser le jumeau.
3. Comparer la prédiction hydraulique aux observations, puis détecter et caractériser les anomalies.
4. Classer les conduites candidates à la fuite et estimer le risque de défaillance.
5. Simuler les interventions possibles, puis recommander et prioriser.
6. Faire valider par l'opérateur, enregistrer sa décision et actualiser le jumeau.

## 2. Architecture

```
          ┌──────────────── simulation/ (WNTR) ────────────────┐
          │ réseau .inp · scénarios reproductibles · terrain    │
          │ persistant (défauts) · capteurs virtuels · QC        │
          └───────────────┬─────────────────────────────────────┘
                          │ observations normalisées (sensor_id, asset_id, timestamp,
                          ▼ measurement_type, value, unit, quality_status, scenario_id)
┌──────────── backend/ (FastAPI) ─────────────────────────────────────────────┐
│ pipeline : WNTR → observations → validation → jumeau → IA → alertes →      │
│            interventions → mise à jour du jumeau                            │
│ twin_service : s(i,t)=Fθ(s(i,t−1),x(i,t),u(i,t−1)) + journal twin_events   │
│ ai_service  ← ai/ (détection · localisation · risque · priorisation)        │
└───────┬──────────────────────────────────────────────┬──────────────────────┘
        │ SQLAlchemy                                   │ REST JSON (/api/…, Swagger /docs)
        ▼                                              ▼
  PostgreSQL 16 (14 tables)                 frontend/ React + TypeScript (8 pages)
```

Le détail est dans [docs/architecture.md](docs/architecture.md) : composants, contrats d'interface, schéma de données et répartition dans l'équipe.

## 3. Technologies (décisions de l'équipe respectées)

| Couche | Choix | Justification |
|---|---|---|
| Simulation hydraulique | **WNTR 1.5** (WNTRSimulator) | Fuites dépendantes de la pression avec heure de début, simulation en demande dépendante de la pression (PDD) pour les impacts |
| Langage | Python 3.13 | — |
| IA | scikit-learn 1.10, XGBoost 3.4 | Modèles classiques suffisants, sans PyTorch |
| Jumeau numérique | Service d'état personnalisé | Ni Ditto ni FIWARE : un service suffit et reste testable |
| API | FastAPI + Pydantic | Validation des entrées, Swagger |
| Base | PostgreSQL 16 (JSONB) | Ni TimescaleDB ni PostGIS : le volume est faible et la visualisation est topologique |
| Interface | React 18 + TypeScript + Vite, Recharts | Graphe du réseau dessiné en SVG maison, sans bibliothèque de graphes |
| Déploiement | Docker Compose (db, backend, frontend/nginx) | Fonctionne localement, sans cloud payant |

Nous n'utilisons pas de MQTT : le flux de capteurs est simulé en lot (une journée par exécution) et transmis par appel de service.

## 4. Installation et lancement

### Option A — Docker (recommandée)

Le guide pas à pas (installation de Docker sous Windows/Linux/macOS, vérifications, dépannage) est dans [docs/docker.md](docs/docker.md).

```bash
cp .env.example .env          # facultatif
docker compose up --build     # premier lancement : environ 3-5 min de construction
```
- Interface : http://localhost:8080
- API et Swagger : http://localhost:8000/docs
- PostgreSQL : `localhost:5433` (wnt/wnt ; port 5433 sur la machine pour ne pas gêner un PostgreSQL local). Le schéma est créé à l'initialisation par `database/schema.sql`. Le backend peuple ensuite le réseau, les capteurs et les modèles de scénarios au premier démarrage.

Les modèles entraînés sont versionnés dans `ai/models/`, il n'y a donc pas d'entraînement au démarrage. Pour les régénérer dans le conteneur :
```bash
docker compose run --rm backend sh -c "python -m ai.datasets.build_datasets && python -m ai.training.train_all"
```

### Option B — en local (développement)
```bash
pip install -r backend/requirements.txt
# PostgreSQL local : base waternettwin, utilisateur wnt/wnt (ou DATABASE_URL=...)
uvicorn backend.app.main:app --port 8000          # depuis la racine du dépôt
cd frontend && npm install && npm run dev          # http://localhost:5173 (proxy /api -> :8000)
```

## 5. Simulation, génération des données, entraînement, évaluation

| Étape | Commande | Sortie |
|---|---|---|
| Générer le réseau | `python simulation/generators/build_network.py` | `simulation/network/municipal_network.inp`, `network_metadata.json` |
| Simuler un scénario (CLI) | `python simulation/run_simulation.py --type leak --pipe PB13 --lps 4 --start 6` | Résumé hydraulique et capteurs (CSV facultatif) |
| Générer le jeu de données | `python -m ai.datasets.build_datasets --n-scale 1.5` | 997 épisodes étiquetés, environ 1 min |
| Entraîner et évaluer | `python -m ai.training.train_all` | `ai/models/*`, `ai/evaluation/metrics.json`, environ 30 s |
| Figures | `python ai/evaluation/make_figures.py` | `ai/evaluation/figures/*.png` |
| Tests | `python -m pytest` | 20 tests unitaires et d'intégration (PostgreSQL requis pour l'intégration) |
| Démo pilotée par l'interface | `python tests/e2e_ui_demo.py` | Parcours opérateur complet (Playwright) |

## 6. Résultats réellement mesurés

Ces chiffres viennent de `ai/evaluation/metrics.json` (graines fixes). Le jeu de test contient 199 épisodes de 24 h qui n'ont **jamais servi** à l'apprentissage : la séparation est faite par épisode.

**Détection (alarme du système : seuil Mahalanobis + persistance)**

| Cas | n test | Détecté | Délai médian |
|---|---|---|---|
| Petites fuites (1–2,5 L/s, 2–6 % de la demande) | 35 | 54 % | 2,5 h |
| Fuites moyennes (2,5–6 L/s) | 35 | 94 % | 1,5 h |
| Grosses fuites (6–14 L/s) | 38 | 100 % | 1,0 h |
| Pannes de pompe / anomalies de vanne / capteurs défaillants | 12 / 13 / 18 | 100 % / 100 % / 100 % | 0 / 0,5 / 3 h |
| Journées normales avec au moins une fausse alarme | 48 | 2,1 % | — |

Comparaison des méthodes, par fenêtre de 2 h, sur le test :

| Méthode | Précision | Rappel | F1 | Taux de faux positifs |
|---|---|---|---|---|
| Seuil statistique (Mahalanobis) | 0,996 | 0,80 | 0,89 | 0,3 % |
| Isolation Forest | 0,99 | 0,77 | 0,87 | 0,7 % |
| Random Forest | 0,955 | 0,89 | 0,92 | 3,7 % |
| XGBoost | 0,95 | 0,89 | 0,92 | 4,0 % |

Le **type** d'anomalie est donné par XGBoost (F1 macro de test 0,92). Les F1 par classe sont : normal 0,93, fuite 0,90, pompe 0,97, vanne 0,91, capteur 0,90.

**Localisation** (90 fuites de test détectées, 53 conduites candidates) :
- La bonne conduite est **1ʳᵉ dans 46 %** des cas, dans le **top 3 dans 67 %** (le hasard donnerait 5,7 %) et dans le top 5 dans 80 %.
- Le rang réciproque moyen (MRR) est de 0,60.
- L'ensemble crédible à 90 % contient la vraie conduite dans 86 % des cas, avec une taille médiane de 4 conduites.

**Vulnérabilité des conduites** (historique de casses **synthétique**, test sur des historiques et des années jamais vus) :

| Modèle | ROC-AUC | Précision | Rappel | F1 |
|---|---|---|---|---|
| Régression logistique (retenue) | 0,855 | 0,31 | 0,60 | 0,41 |
| Random Forest | 0,838 | 0,44 | 0,41 | 0,43 |
| XGBoost | 0,788 | 0,16 | 0,52 | 0,24 |
| Âge seul (référence) | 0,819 | — | — | — |

Le taux de casse annuel est d'environ 5 %. Ce score est présenté comme un **score expérimental de vulnérabilité**, pas comme une durée de vie.

**Cohérence hydraulique** : aucune pression négative. Les pressions vont de 32 à 54 m et les vitesses restent sous 0,6 m/s. Le bilan de masse est vérifié par un test : production − demande = variation du stockage, à moins de 2 % près. Les réservoirs restent dans leurs bornes.

## 7. Démonstration (environ 5 min)

Le scénario détaillé, avec ce qu'il faut dire au jury, est dans [docs/demo_scenario.md](docs/demo_scenario.md).
1. **Centre de simulation** → « Journée normale » → aucune alarme.
2. « Fuite moyenne (4 L/s) zone B » → alarme vers 07h30, type *Fuite*.
3. **Détection** : mesures justificatives et score au-dessus du seuil.
4. **Localisation** : classement, ensemble crédible et conduites indiscernables signalées.
5. **Maintenance** : vulnérabilité, priorité, puis simulation de 5 interventions (volume perdu, clients impactés, coût).
6. **Interventions** : accepter l'inspection ciblée → l'exécuter (la fuite est trouvée) → accepter la réparation → l'exécuter → **vérification** par une nouvelle journée d'observations → *Vérifiée*, anomalie résolue.
7. **Jumeau / Historique** : chaque changement d'état est tracé (avant/après).

## 8. Limites (à présenter honnêtement)

- Le réseau est **synthétique** : 41 nœuds, pas de 30 min, régime quasi permanent. Il ne modélise ni transitoires ni coups de bélier. Une seule fuite est active à la fois dans les scénarios d'apprentissage.
- Le jumeau ne distingue les petites fuites (< 2,5 L/s) qu'environ une fois sur deux avec 25 capteurs. Plusieurs conduites voisines peuvent produire des signatures **indiscernables** : le système le signale et recommande une inspection ciblée plutôt qu'une réparation directe.
- La localisation s'appuie sur une approximation linéaire de la réponse à la fuite. Elle est moins bonne pour les grosses fuites (non-linéarité), ce qui se voit dans les métriques par taille.
- Le **risque** est appris sur des casses générées par une loi que nous avons inventée. Les métriques mesurent la capacité à retrouver cette loi, pas une performance réelle. Les coûts sont des hypothèses indicatives (USD).
- Les incertitudes du terrain sont modélisées par du bruit gaussien sur les demandes, les rugosités et les capteurs. La calibration du jumeau sur des données réelles n'est pas traitée.
- L'API n'a pas d'authentification. C'est acceptable pour une démonstration locale, mais à ajouter avant tout usage réel.
- Une inspection « trouve » la fuite si elle est sur une conduite inspectée : c'est une simplification du travail de terrain (écoute acoustique).

Le bilan détaillé est dans [docs/final_report.md](docs/final_report.md) : fonctionnalités terminées, partielles et non réalisées, problèmes connus et améliorations possibles.

## 9. Organisation du code

```
simulation/   generators/build_network.py · network/municipal_network.inp · services/{simulator,observations,field}.py
              scenarios/catalog.json · run_simulation.py
ai/           detection/ · localization/ · maintenance/{risk,priority,interventions}.py
              datasets/build_datasets.py · training/train_all.py · evaluation/{metrics.json,make_figures.py} · models/
backend/app/  main.py · api/ · services/{pipeline,twin,intervention,network,ai}_service.py · models/ · schemas/ · core/ · database/
frontend/src/ pages/ (8) · components/ · services/api.ts · hooks/ · layouts/ · types/
database/     schema.sql (export des modèles ORM) · seed.sql · export_schema.py
tests/        test_simulation · test_observations · test_ai · test_twin · test_api_integration · e2e_ui_demo.py
docs/         architecture · scientific · user_guide · demo_scenario · final_report
```

## 10. Répartition des tâches (4 membres)

| Membre | Rôle | Responsabilités et fichiers |
|---|---|---|
| Membre 1 | Hydraulique et simulation | `simulation/` : topologie, `.inp`, scénarios, terrain persistant, capteurs virtuels, QC |
| Membre 2 | Intelligence artificielle | `ai/` : détection, localisation, risque, priorisation, évaluation |
| Membre 3 | Backend et jumeau numérique | `backend/`, `database/` : API, PostgreSQL, pipeline, `twin_service`, historique |
| Membre 4 | Frontend et intégration | `frontend/`, Docker, `tests/e2e_ui_demo.py`, scénario de démonstration |

Les contrats d'interface qui permettent de travailler en parallèle (format d'observation, sorties IA, routes API) sont décrits dans [docs/architecture.md](docs/architecture.md#contrats). *Chaque membre doit relire et savoir expliquer le code de son périmètre (règlement J2I).*

## 11. Utilisation d'assistants IA (déclaration exigée par le règlement)

| Assistant | Tâches confiées | Contribution |
|---|---|---|
| **Claude (Anthropic), via Claude Code** | Analyse du sujet et du règlement ; conception de l'architecture ; écriture du générateur de réseau WNTR, des services de simulation, des modules IA, du backend FastAPI, de l'interface React, des tests, du Docker Compose et de cette documentation ; exécution des entraînements et des tests | Code et documentation générés par l'assistant, sur instruction et sous la responsabilité de l'équipe |

Un premier module (détection, localisation et risque sur le réseau d'exemple Net3) avait été produit plus tôt **pendant le hackathon**. Il est conservé dans `waternettwin-ai-fuites/`, dans les fichiers du projet. Ses méthodes (Mahalanobis régularisée, classement des candidats par simulation, calibration de la température) ont été reprises et adaptées au réseau de l'équipe. Aucun travail antérieur au hackathon n'est présenté comme nouveau. L'historique Git retrace le développement.

## 12. Licences

Le code du projet est sous licence à choisir par l'équipe (MIT suggérée). Bibliothèques utilisées, sans modification :

| Composant | Licence |
|---|---|
| WNTR (inclut le toolkit EPANET) | Revised BSD (EPANET 2.2 : MIT, domaine public US EPA pour EPANET 2.0) |
| NumPy, SciPy, pandas, scikit-learn, NetworkX, joblib, Uvicorn | BSD-3-Clause |
| Matplotlib (dépendance de WNTR) | licence Matplotlib (type PSF) |
| XGBoost, TypeScript | Apache-2.0 |
| FastAPI, Pydantic, SQLAlchemy, six, React, React Router, Recharts, Vite | MIT |
| psycopg2-binary | LGPL-3.0 (avec exceptions) |
| PostgreSQL | PostgreSQL License |
| nginx | BSD-2-Clause |
| Icônes de navigation | tracés SVG inspirés de Material Icons (Apache-2.0) ; logo dessiné pour le projet |

Aucun jeu de données externe n'est utilisé. Le réseau, les scénarios et les historiques de casses sont générés par le code du dépôt. Les polices sont celles du système.

## 13. Conformité au règlement J2I 2026

- **Git et GitHub** : le dépôt Git local retrace le développement. Le responsable de l'équipe publie le dépôt sur GitHub et **doit ajouter `hackathon@j2i-unhorizons.org` comme contributeur** (étape à réaliser par l'équipe, l'assistant n'ayant pas accès au compte).
- **Assistants IA** : déclarés au §11.
- **Licences** : §12.
- **Confidentialité** : aucune donnée de partenaire n'est utilisée.
- **Docker** : fourni et testé.
=======
# WaterNetTwin-AI-NeuralSpark-
>>>>>>> 4654933eb5309892a926312f126c0122bd830855
