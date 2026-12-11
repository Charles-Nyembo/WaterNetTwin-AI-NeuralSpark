# Guide utilisateur — WATERNetTwin AI

Ce guide s'adresse à un opérateur de réseau (ou à un membre du jury) qui utilise l'interface. Pour l'installation, voir le README §4.

## Principes à connaître

- **Terrain et jumeau sont séparés.** Le « terrain » est simulé avec des défauts que le jumeau ignore : fuites, pannes, capteurs défaillants. Le jumeau ne voit que les mesures des 25 capteurs virtuels et les actions que vous avez exécutées.
- **Horloge du jumeau.** Chaque exécution couvre 24 h au pas de 30 min et fait avancer l'horloge d'un jour. Les défauts persistants restent présents d'un jour à l'autre (une fuite non réparée continue de fuir).
- **Proposé ≠ validé ≠ exécuté.** Le système propose des interventions. Seul l'opérateur les accepte, les exécute, puis demande une vérification.
- **Origine des données.** Chaque valeur est marquée *simulator*, *perturbed* (bruit, valeurs manquantes, pics) ou *synthetic* (historique de casses, coûts).

## Les 8 pages

| Page | À quoi elle sert | Actions possibles |
|---|---|---|
| **Tableau de bord** | Vue d'ensemble : anomalies ouvertes, interventions en attente, qualité des données, dernière exécution, carte du réseau colorée par état | Accès direct aux éléments signalés |
| **Jumeau numérique du réseau** | État courant de chaque nœud et conduite (pression, débit, statut), journal des événements avec avant/après | Cliquer sur un actif pour voir son état, ses mesures récentes et son historique. Les observations terrain se déclarent par l'API (`POST /api/digital-twin/events`) |
| **Centre de simulation** | Scénarios modèles (normal, fuites petite/moyenne/grande, panne de pompe, vannes bloquées, capteur biaisé) et scénarios personnalisés | Lancer un scénario. Créer un scénario (type, conduite, débit, heure de début, graine). Suivre l'exécution en cours |
| **Détection d'anomalies** | Liste des anomalies : score fenêtré vs seuil, type et probabilités, sévérité, capteurs justificatifs, courbes mesure vs jumeau | Relancer la détection sur une exécution |
| **Localisation des fuites** | Classement des conduites candidates avec probabilité, ensemble crédible à 90 %, conduites indiscernables, débit de fuite estimé | Relancer la localisation |
| **Maintenance prédictive** | Score de vulnérabilité (modèle sur historique **synthétique**), facteurs explicatifs, priorité = Risque × Criticité / Coût | Ajuster les poids de la priorité et le nombre d'équipes. Comparer 5 interventions simulées (volume perdu, pression minimale, clients impactés, coût équivalent). Créer une intervention proposée à partir d'une conduite |
| **Gestion des interventions** | Cycle de vie : proposée → acceptée/rejetée → exécutée → vérifiée / non confirmée | Accepter, rejeter, exécuter, vérifier, commenter |
| **Historique des simulations** | Toutes les exécutions (scénario, vérification), avec leurs résultats | Rejouer une exécution, consulter son détail |

## Traiter une alarme de fuite (parcours type)

1. Une alarme apparaît (tableau de bord ou page Détection). Vérifiez son type et les capteurs qui la portent.
2. Sur la page **Localisation**, regardez la taille de l'ensemble crédible. Si la meilleure candidate a une probabilité inférieure à 60 %, le système propose une **inspection ciblée** de l'ensemble plutôt qu'une réparation.
3. Sur la page **Maintenance**, comparez les options simulées : ne rien faire, gestion de pression, isolement, réparation…
4. Sur la page **Interventions**, acceptez puis exécutez l'inspection. Si la fuite est sur une conduite inspectée, elle est trouvée et une réparation est proposée automatiquement.
5. Acceptez puis exécutez la réparation, puis cliquez sur **Vérifier**. Une nouvelle journée est simulée et analysée. Si plus aucune alarme n'apparaît, l'intervention passe à *Vérifiée* et l'anomalie à *Résolue*. Sinon elle passe à *Non confirmée* et l'anomalie reste ouverte.

## Bon à savoir

- Une seule exécution tourne à la fois. Les boutons de lancement sont désactivés pendant le calcul, qui prend environ 2 à 10 s, et une vérification se fait en arrière-plan.
- Réparer la mauvaise conduite ne fait pas disparaître la fuite : la vérification renvoie *Non confirmée*. Ce cas est couvert par un test.
- Pour repartir de zéro : `docker compose down -v && docker compose up -d`.
- L'API est documentée et testable sur `/docs` (Swagger).
