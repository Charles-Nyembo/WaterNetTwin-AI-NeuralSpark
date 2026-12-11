# Rapport final — WaterNetTwin-AI (Projet 02)

État au 11 décembre 2026. Ce bilan est fait pour être lu tel quel par l'équipe et le jury. Tout ce qui est marqué « terminé » a été **exécuté et vérifié**, par les tests automatiques ou par un parcours réel. Les chiffres viennent de `ai/evaluation/metrics.json`.

## 1. Terminé et vérifié

| Domaine | Contenu | Comment c'est vérifié |
|---|---|---|
| Réseau | 41 nœuds (38 jonctions, R1, T1, T2), 57 liens (53 conduites, PU1, PU2 programmée, PRV V-D1, TCV V-BC), 4 zones, fichier `.inp` | `test_network_loads_and_is_coherent`, bilan de masse < 2 % |
| Scénarios | Normal, fuite petite/moyenne/grande (L = C·max(P,0)^α, α = 0,5), panne de pompe, vanne bloquée ouverte ou fermée, capteur biaisé/figé/dérivant. 9 modèles reproductibles (graine fixe) | 5 tests de simulation, CLI `run_simulation.py` |
| Capteurs virtuels | 25 capteurs (pression, débit, niveau, états pompes et vannes) avec bruit, valeurs manquantes, pics et défauts. Contrôle qualité et imputation guidée par le jumeau | `test_observation_contract`, `test_validation_flags_bad_data` |
| Jumeau numérique | Service d'état persistant (PostgreSQL), séparation terrain/jumeau, journal d'événements avant/après, cycle proposé → validé → exécuté → vérifié | 3 tests du jumeau, test de la mauvaise réparation (*non confirmée*) |
| Module A — détection | Résidus mesure − jumeau, score de Mahalanobis fenêtré (Σ de Ledoit-Wolf), seuil calibré sur la validation, persistance. Comparaison seuil / Isolation Forest / RF / XGBoost. Type d'anomalie par XGBoost | Détection : 54 % / 94 % / 100 % (fuites petites / moyennes / grandes), 2,1 % de journées normales avec fausse alarme, F1 macro du type 0,92 |
| Module B — localisation | Signatures simulées pour les 53 conduites, ajustement de l'amplitude et du début, postérieur calibré, ensemble crédible à 90 %, conduites indiscernables | Top-1 46 %, top-3 67 %, top-5 80 %, couverture de l'ensemble crédible 86 % |
| Module C — vulnérabilité | Historique de casses **synthétique** (loi de Poisson documentée). Comparaison LR / RF / XGB, référence « âge seul », explication par ablation | AUC 0,855 (LR retenue), contre 0,819 pour l'âge seul |
| Module D — priorité | Risque × Criticité / Coût, avec poids et nombre d'équipes réglables. Comparaison de 5 interventions par simulation hydraulique PDD | `test_risk_scores_and_priorities`, `test_intervention_simulation_compares_options` |
| API | FastAPI, 33 routes, validation Pydantic, Swagger, journalisation, exécutions longues en tâche de fond avec verrou | 4 tests d'intégration sur une vraie base PostgreSQL |
| Base de données | 14 tables (les 13 demandées + `twin_meta`), `database/schema.sql`, `database/seed.sql` | Création depuis zéro dans les tests et dans Docker |
| Interface | React + TypeScript, 8 pages connectées au backend, sans données fictives | Parcours Playwright complet : `tests/e2e_ui_demo.py` |
| Démo de bout en bout | Normal → fuite → détection → localisation → comparaison → inspection → réparation → vérification → historique | Rejouée par l'API sur une base vierge le 11/12 : alarme à 07h30, inspection qui trouve PB13, réparation *Vérifiée*, anomalie *Résolue* |
| Déploiement | `docker-compose.yml` (db, backend, frontend/nginx) | Les 3 services démarrent « healthy » et un scénario de fuite passe par nginx (voir §2) |
| Documentation | README complet (dont la déclaration des assistants IA et les licences), architecture, base scientifique, guide utilisateur, scénario de démo, figures | — |

État des tests : `python -m pytest` donne **20 passed** (exécuté le 11/12, après les derniers changements).

## 2. Partiellement réalisé

- **Docker.** Le registre Docker Hub était bloqué dans notre environnement de développement. La pile a été construite et testée avec des copies temporaires des Dockerfiles, qui ajoutaient un certificat de proxy. Ces copies n'ont pas été versionnées. Les fichiers livrés sont standards, mais **l'équipe doit refaire `docker compose up --build` sur sa machine** avant la présentation.
- **Observations terrain.** La route `POST /api/digital-twin/events` fonctionne (vérifiée à la main, sans test automatique), mais l'interface ne propose pas de formulaire pour déclarer une observation.
- **Tâches longues.** Elles tournent dans un fil d'exécution de l'API, avec une seule exécution à la fois. C'est suffisant pour la démo, mais ce n'est pas une file de tâches (Celery, RQ).
- **Mises à jour en direct.** L'interface interroge l'API à intervalles réguliers. Il n'y a pas de WebSocket.
- **Migrations.** Le schéma est créé par l'ORM ou par `schema.sql`. Il n'y a pas de migrations versionnées (Alembic).
- **Tests.** Le backend, l'IA et la simulation sont couverts, ainsi que le parcours complet de l'interface (Playwright). Il n'y a ni tests unitaires des composants React, ni tests de charge.

## 3. Non réalisé

- **Dépôt GitHub et ajout de `hackathon@j2i-unhorizons.org` comme contributeur.** Le règlement l'exige. Ce sera fait par le responsable d'équipe : le code est sous Git en local et n'a pas été poussé.
- **Noms des membres** dans le README (§10) : à compléter.
- **Calibration sur données réelles**, transitoires hydrauliques, fuites multiples simultanées.
- **Authentification et rôles** dans l'API.

## 4. Problèmes connus

- Le débit de fuite estimé est sous-estimé pour une fuite moyenne (2,8 L/s estimés pour 4 L/s réels dans la démo), car l'approximation est linéaire.
- La première candidate est souvent une voisine de la vraie conduite (top-1 à 46 %). C'est pourquoi le système passe par une inspection ciblée quand la probabilité de la 1ʳᵉ candidate est sous 60 %.
- L'horloge du jumeau avance d'un jour à chaque exécution : les dates affichées dépendent du nombre d'exécutions déjà faites.
- Les exécutions sont sérialisées : une exécution lancée pendant une autre attend son tour (statut *queued*). Une action impossible sur une intervention (par exemple exécuter avant d'accepter) est refusée avec un code 409.

## 5. Limites scientifiques

- Le réseau est synthétique et le régime quasi permanent, au pas de 30 min.
- Les incertitudes (demandes, rugosités, bruit des capteurs) sont gaussiennes et choisies par nous.
- Les petites fuites (< 2,5 L/s, soit 2 à 6 % de la demande) ne sont détectées qu'environ une fois sur deux avec 25 capteurs.
- Le modèle de vulnérabilité retrouve une loi que nous avons inventée : sa métrique ne dit rien d'une performance réelle. Les coûts sont des hypothèses indicatives.
- Une inspection « trouve » la fuite si la conduite est dans le périmètre inspecté. C'est une simplification du travail d'écoute acoustique.

## 6. Améliorations possibles

1. Re-simuler les meilleures candidates de façon non linéaire pour mieux localiser les grosses fuites et mieux estimer le débit.
2. Optimiser le placement des capteurs pour réduire les groupes de conduites indiscernables.
3. Calibrer le jumeau (rugosités, demandes) par assimilation de données.
4. Ajouter un formulaire d'observation terrain dans l'interface, une authentification avec rôles, Alembic et des WebSockets.
5. Gérer les fuites multiples et le suivi temporel d'une fuite qui grossit.
