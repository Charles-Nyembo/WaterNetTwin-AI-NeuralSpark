# Documentation scientifique — WaterNetTwin-AI

Chaque section distingue ce qui relève des **exigences officielles (A)**, des **décisions de l'équipe (B)** et de nos **choix techniques (C)**.

## 1. Réseau et graphe G = (V, E)

- **(A)** Le réseau est représenté par un graphe dont les nœuds sont les jonctions et réservoirs, et les arêtes les conduites, pompes et vannes. Chaque actif a un identifiant, une localisation, un état et un historique.
- **(B)** Réseau « Medium » d'environ 40 nœuds (plage 30–50) en 4 zones, simulé avec WNTR.
- **(C)** Topologie concrète (`simulation/generators/build_network.py`) :
  - **V (41 nœuds)** : 38 jonctions, la bâche R1 (charge 35 m), le château d'eau T1 (radier 78 m, Ø 18 m) et le réservoir T2 (radier 74 m, Ø 14 m).
  - **E (57 arêtes)** : 53 conduites (100 à 400 mm, 350 à 900 m), 2 pompes en parallèle et 2 vannes. PU1 tourne 24 h/24 ; PU2 est programmée en pointe de 6 h à 10 h et de 16 h à 21 h. La vanne V-D1 est un réducteur de pression (consigne 32 m) vers la zone D, qui est basse. La vanne V-BC est une vanne de sectionnement entre B et C.
  - **Zones** : A alimentation, B résidentiel (maillé, pointes le matin et le soir), C commercial (maillé, consommation de journée), D périphérie (ramifiée, en aval du PRV).
  - Demande moyenne de 44 L/s. Les matériaux et années de pose sont synthétiques. La rugosité Hazen-Williams se dégrade avec l'âge.
- **Vérifications** (tests `test_simulation.py`) :
  - le réseau est connexe et chaque jonction a un chemin vers la source ;
  - aucune pression négative, pressions entre 32 et 54 m, vitesses inférieures à 0,6 m/s ;
  - les réservoirs restent dans leurs bornes ;
  - le **bilan de masse** (production − demande = variation de stockage) est vérifié à moins de 2 % ;
  - les scénarios sont reproductibles (même graine, mêmes résultats).

## 2. Simulation et scénarios

Le pas de temps est de 30 min sur 24 h, avec des motifs de consommation horaires.

Le « terrain » se distingue du modèle du jumeau par des incertitudes :
- un facteur de demande par nœud, N(1 ; 0,05) ;
- un facteur horaire par type de consommateur, N(1 ; 0,03) ;
- un facteur de rugosité, N(1 ; 0,03).

Types de scénarios :
- normal ;
- fuite (petite 1–2,5 L/s, moyenne 2,5–6 L/s, importante 6–14 L/s) ;
- panne de pompe (PU1 ou PU2) ;
- vanne bloquée (V-D1 ouverte ou fermée, V-BC fermée) ;
- défaillance de capteur (biais, dérive ou capteur figé).

Chaque scénario est entièrement défini par ses paramètres et sa graine, enregistrés dans `simulation_scenarios`.

### Modèle de fuite (A)
L'énoncé demande ℓ = C·max(p, 0)^α. Nous utilisons le modèle d'orifice de WNTR :

  L = C_d · A · √(2g) · max(P, 0)^α,  avec α = 0,5 et C_d = 0,75, soit C = C_d·A·√(2g).

La fuite est placée **au milieu de la conduite** (la conduite est coupée en deux par `split_pipe`) et active à partir de l'heure de début.

L'utilisateur donne le débit à la pression nominale du point de fuite (ce qui est plus intuitif), et on en déduit l'aire A. Le débit effectif dépend ensuite de la pression simulée. Le test `test_leak_is_pressure_dependent_and_observable` vérifie trois choses :
- le débit est nul avant le début ;
- il vaut environ 6 L/s à la pression nominale ;
- il varie avec la pression et provoque une chute de pression mesurable à proximité.

L'exposant α est fixé à 0,5 par le simulateur WNTR. Une valeur plus élevée (de 0,5 à 1,5 pour les conduites plastiques) n'a pas été explorée.

## 3. Capteurs et qualité des données

- **Plan de mesure** : 12 pressions, 7 débits (refoulement des pompes, artère principale, entrées des zones B, C et D, V-BC), 2 niveaux, 2 états de pompe et 2 états de vanne.
- **Bruit** : σ = 0,10 m en pression, σ = 0,2 L/s + 1 % en débit, σ = 1 cm en niveau.
- **Défauts de transmission** : 0,4 % de valeurs manquantes et 0,2 % de pics.
- **Origines distinguées** :
  - `simulator` : la vérité, jamais lue par le jumeau ;
  - `perturbed` : ce que reçoit le jumeau ;
  - `synthetic` : les valeurs imputées.
- **Contrôle qualité** :
  - unité attendue ;
  - horodatage valide et dans la fenêtre ;
  - valeur manquante ;
  - valeur hors bornes physiques ;
  - pic, c'est-à-dire un écart à la médiane glissante supérieur à 6 écarts robustes ;
  - capteur figé (6 pas identiques).

  Les valeurs rejetées sont **imputées en interpolant l'écart au jumeau**, puis en ajoutant la prédiction. Une simple interpolation linéaire créait de fausses alarmes aux démarrages de pompe ; la correction a fait passer les journées normales avec fausse alarme de 14,6 % à 2,1 %.

## 4. Module A — détection

**Résidus.** e(t) = y(t) − ŷ(t) sur 21 composantes : 12 pressions, 7 débits et 2 *variations* de niveau. Le niveau brut est non stationnaire, c'est pourquoi on utilise sa variation. L'écart d'état des pompes (mesuré − programmé) est traité à part.

**Score.** Les résidus sont recentrés par le biais moyen μ_k du pas k de la journée, appris sur des journées normales. On calcule ensuite :
- le score instantané a(t) = e(t)ᵀ Σ⁻¹ e(t) ;
- le score de fenêtre a_W(t) = W · ēᵀ Σ⁻¹ ē, avec W = 4 pas (2 h).

Σ est l'estimateur de **Ledoit-Wolf**, une covariance régularisée par rétrécissement, appris sur 144 journées normales d'entraînement.

**Seuil et alarme.**
- Seuil : quantile à 99,8 % de a_W sur 48 journées normales de validation (le seuil vaut 69,1).
- Alarme : 2 pas consécutifs au-dessus du seuil, ou un écart d'état de pompe.

**Type d'anomalie (C).** Un classifieur multi-classes (normal, fuite, pompe, vanne, capteur) est appliqué aux caractéristiques de la fenêtre :
- moyenne et maximum des résidus blanchis ;
- écart des pompes ;
- log du score ;
- part du capteur dominant, qui est la signature d'un défaut capteur.

Random Forest et XGBoost ont été comparés, et le choix s'est fait sur le F1 macro de validation.

Nous n'appelons pas « fuite » toute anomalie hydraulique : une panne de pompe ou une vanne bloquée sont des classes distinctes.

**Protocole d'évaluation.** 997 épisodes de 24 h (240 normaux, 540 fuites, 60 pannes de pompe, 67 vannes, 90 capteurs), répartis 60/20/20 **par épisode**, avec une stratification par type. Les fenêtres de la première heure qui suit le début d'un défaut sont exclues de l'étiquetage, car leur classe est ambiguë.

**Résultats (test).** Voir le README §6. Les petites fuites (2 à 6 % de la demande) produisent des chutes de pression de quelques centimètres, du même ordre que l'effet des incertitudes de demande : 54 % sont détectées.

## 5. Module B — localisation

La localisation est indépendante de la détection : elle prend en entrée une fenêtre d'observations et une heure de référence.

1. Les 53 conduites sont candidates. L'option « zone » permet de restreindre le classement à une zone, pour tester une hypothèse de l'opérateur.
2. Pour chaque candidate j, WNTR simule une fuite de référence Q_ref = 4 L/s au milieu de la conduite. On en tire la signature s_j(t) = ŷ_fuite,j(t) − ŷ(t). Ces 53 signatures sont précalculées et mises en cache.
3. Pour chaque candidate, on ajuste l'amplitude α_j ≥ 0 (moindres carrés) et l'heure de début (on teste les débuts possibles jusqu'à 6 h avant l'alarme). On calcule ensuite :

   **Score(j) = Σ_t ‖ L⁻¹ (e(t) − μ_t − α_j s_j(t)) ‖²**, avec Σ = L Lᵀ.

   C'est la forme Σ_k w_k (y_k − ŷ_k,j)² de l'énoncé, avec une pondération par l'inverse de la covariance des capteurs : les capteurs bruités ou corrélés pèsent moins.
4. Classement par score croissant, puis calcul de la probabilité P(j) ∝ exp(−(Score_j − Score_min) / 2τ). La température τ = 15,5 est calibrée sur les fuites de validation pour que l'**ensemble crédible à 90 %** contienne la vraie conduite environ 90 % du temps (86 % mesuré sur le test).
5. **Incertitude.** On rapporte l'ensemble crédible, l'entropie normalisée et les conduites **indiscernables** de la première (signatures dont le cosinus avec celle de la première dépasse 0,98). Une note explicite accompagne le résultat.
6. **Estimation du débit** : α_j × Q_ref.

**Décision.** Si P(1ʳᵉ) < 0,6, le système recommande une **inspection ciblée** de l'ensemble crédible, et non une réparation directe.

**Limites.**
- L'approximation linéaire se dégrade pour les grosses fuites (top-1 : 53 % pour les petites détectées, 42 % pour les grosses), parce que la réponse du réseau n'est plus proportionnelle. Une piste d'amélioration est de re-simuler les meilleures candidates avec l'amplitude ajustée.
- Plusieurs conduites voisines de la zone B sont structurellement indiscernables avec 12 capteurs de pression.

## 6. Module C — vulnérabilité des conduites (EXPÉRIMENTAL)

- **(A)** Le sujet demande r_i,t = P(T_i ≤ t+H | T_i > t, s_i,t), à partir d'historiques étiquetés **ou explicitement synthétiques**.
- **(C)** Il n'existe pas d'historique réel. Nous générons des casses avec une loi documentée (`ai/maintenance/risk.py`) :

  λ = L_km · l0[matériau] · (âge/40)^k[matériau] · exp(0,04(P̄−40) + 0,25σ_P + 0,6·sol_fort + 0,3·sol_moyen + 0,3·trafic − 0,004(Ø−150)) · (1 + 0,3·min(casses_5ans, 5))

  Les casses annuelles suivent une loi de Poisson(λ), sur 2006–2025 et pour 16 historiques indépendants. La pression moyenne et l'écart-type de pression viennent de WNTR.
- **Modèles comparés** : régression logistique, Random Forest et XGBoost, sans repondération des classes pour garder des probabilités calibrées (taux de base d'environ 5 %/an). Le seuil d'alerte est choisi sur la validation.
- **Découpage** :
  - entraînement : historiques 0–9, années 2006–2019 ;
  - validation : historiques 0–9, années 2020–2022 ;
  - test : historiques 10–15, années 2023–2025.
- **Résultats.** ROC-AUC de 0,855 pour la logistique retenue, contre 0,819 pour l'âge seul.
- **Interprétation.** Ce chiffre mesure la capacité à retrouver la loi génératrice. Il ne permet pas de prétendre prédire une durée de vie réelle. L'interface parle de « score expérimental de vulnérabilité à 1 an ».
- **Explication** par ablation : variation de la probabilité quand une variable est remplacée par sa valeur moyenne sur le réseau.
- **Mise à jour par le jumeau** : une fuite vérifiée sur une conduite s'ajoute à son historique.

## 7. Module D — priorisation et simulation des interventions

**Priorité** = Risk_n^w_r × Criticality_n^w_c / Cost_n^w_k, avec chaque variable normalisée par min-max sur [0,05 ; 1]. Les poids sont configurables dans l'API et dans l'interface.
- **Risk** = max(vulnérabilité, probabilité de fuite issue de la localisation).
- **Criticality** = poids de la zone (A 1,0 ; C 0,8 ; B 0,6 ; D 0,4, choix de l'équipe) × (0,2 + 0,8 × impact). L'impact est obtenu en fermant la conduite dans WNTR en PDD : part de demande non desservie et nœuds sous 20 m. Dans ce réseau maillé, seules 9 conduites ont un impact non nul.
- **Cost** : hypothèse indicative de renouvellement L × (60 + 0,9·Ø) USD. Un coût inconnu est remplacé par la médiane, et c'est signalé.
- **Ressources** : les N premières (N = nombre d'équipes) sont « planifiables », les suivantes « en attente ».
- **Explication** : la priorité est décomposée en facteurs log par rapport à la conduite médiane, avec un texte de justification.

**Comparaison d'interventions.** WNTR en PDD sur 24 h, extrapolé à un horizon de 30 jours. Cinq options sont comparées : ne rien faire, gestion de pression, sectionnement, réparation, renouvellement. Pour chacune, on calcule :
- le volume perdu ;
- la demande non desservie ;
- la pression minimale et le nombre de nœuds sous 20 m ;
- le coût direct ;
- un coût équivalent = coût direct + 0,8 USD/m³ perdu + 4 USD/m³ non desservi (hypothèses).

L'option recommandée minimise le coût équivalent ; l'opérateur décide.

## 8. Jumeau numérique : s(i,t) = Fθ(s(i,t−1), x(i,t), u(i,t−1))

- **x** : dernières observations, résidus, qualité, estimation virtuelle des nœuds non instrumentés, probabilité de fuite, anomalie, risque.
- **u** : interventions. On distingue les statuts suivants :
  - *accepted* : planifiée (statut `under_repair`) ;
  - *executed* : déclarée réalisée, statut `awaiting_verification` ;
  - *verified* : confirmée par une nouvelle journée d'observations sans anomalie ;
  - *not_confirmed* : anomalie persistante.
- **Fθ** : fusion des champs, puis règles de statut opérationnel (`failed` > `isolated` > `under_repair` > `awaiting_verification` > `suspect` > `affected` > `normal`).
- Chaque changement crée un `twin_event` (état avant/après), ce qui permet de reconstruire l'historique.
- Fθ est une fonction pure, testée unitairement (`tests/test_twin.py`).
