# Scénario de démonstration (≈ 5 min)

Ce script suit le parcours opérateur de bout en bout. Les valeurs indiquées ont été **relevées en exécutant réellement** les scénarios modèles sur une base vierge (graines fixes 1001 et 1003). Elles sont donc reproductibles. Un détail peut varier si la base n'est pas vierge : l'horloge du jumeau avance d'un jour à chaque exécution.

## Préparation (avant le passage devant le jury)

```bash
docker compose up -d --build      # ou backend + frontend en local (README §4)
# Interface : http://localhost:8080  (Vite en dev : http://localhost:5173)
# Swagger   : http://localhost:8000/docs
```

Partez d'une base vierge, pour que l'historique ne contienne que la démo : `docker compose down -v && docker compose up -d`.

## Déroulé

| # | Page | Action | Ce que le jury voit (valeurs mesurées) | Message à faire passer |
|---|---|---|---|---|
| 1 | **Tableau de bord** | Ouvrir l'application | Réseau 41 nœuds / 57 liens, 4 zones, indicateurs vides ou à zéro | « Le réseau est simulé avec WNTR. Le jumeau est un service d'état, pas une simple visualisation. » |
| 2 | **Centre de simulation** | Lancer « Journée normale » | Exécution terminée en quelques secondes, **aucune alarme** : score max 53,9 pour un seuil de 69,1 | « Le seuil est calibré sur des journées normales de validation (quantile 99,8 %). » |
| 3 | **Centre de simulation** | Lancer « Fuite moyenne (4 L/s) zone B » | Alarme à **07h30** (fuite démarrée à 06h00), type **Fuite** (probabilité 0,99995), sévérité moyenne | « Le terrain contient une fuite que le jumeau ignore. On ne détecte que par l'écart mesure − jumeau. » |
| 4 | **Détection d'anomalies** | Sélectionner l'anomalie | Score fenêtré 127,5 > 69,1. Capteurs justificatifs : débit S-Q-PAB2 (26 % de la contribution), pression S-P-JB11, etc. Courbes mesure vs jumeau | « L'alarme est expliquée : on sait quels capteurs la portent. » |
| 5 | **Localisation** | Ouvrir les candidats | Fuite estimée **2,8 L/s** (vraie valeur : 4). 1ʳᵉ candidate PB01 (P = 29 %). **Ensemble crédible 90 % = 7 conduites**, qui contient la vraie conduite PB13. PB09 est signalée indiscernable de PB01 | « Nous ne prétendons pas trouver la conduite à coup sûr. Nous donnons une incertitude, et elle est honnête : elle couvre la vérité. » |
| 6 | **Maintenance prédictive** | Consulter vulnérabilités et priorités, puis comparer les interventions | Score de vulnérabilité (modèle synthétique), priorité = Risque × Criticité / Coût. Pour « ne rien faire » : ≈ 246 m³ perdus par 24 h, ≈ 7 240 m³ sur 30 jours, coût équivalent ≈ 5 790 $. À comparer avec la gestion de pression, l'isolement et la réparation | « Chaque option est simulée hydrauliquement (pression, clients privés d'eau, volume perdu), pas estimée à la main. » |
| 7 | **Interventions** | Accepter l'inspection acoustique ciblée (7 conduites) → Exécuter | L'inspection **trouve la fuite sur PB13**. Une réparation de PB13 est proposée automatiquement | « L'opérateur valide : le système propose, l'humain décide. » |
| 8 | **Interventions** | Accepter la réparation → Exécuter → Vérifier | Une nouvelle journée d'observations est simulée. Résultat : **Vérifiée**, et l'anomalie passe à *résolue* | « La boucle est fermée : on vérifie l'effet de l'intervention avec de nouvelles mesures. » |
| 9 | **Jumeau numérique / Historique** | Parcourir l'historique | Chaque changement d'état est tracé avec l'avant/après : alarme, validation, exécution, vérification. Chaque exécution peut être rejouée | « Traçabilité complète : proposé ≠ validé ≠ exécuté. » |

## Questions probables du jury

- **« Pourquoi la 1ʳᵉ candidate n'est pas la bonne ? »** Avec 25 capteurs, plusieurs conduites voisines de la zone B produisent presque la même signature. Sur le jeu de test, la bonne conduite est 1ʳᵉ dans 46 % des cas, dans le top 3 dans 67 % des cas et dans l'ensemble crédible dans 86 % des cas. C'est pour cela que le système propose une inspection ciblée et non une réparation directe.
- **« Les petites fuites ? »** Elles sont détectées environ une fois sur deux (54 %) : c'est une limite de l'instrumentation, et nous l'affichons.
- **« Le risque de casse est-il réel ? »** Non. L'historique de casses est synthétique, et c'est documenté. Les métriques mesurent la capacité à retrouver une loi connue.
- **« Que se passe-t-il pour une panne de pompe / un capteur défaillant ? »** Lancer « Panne de la pompe PU1 » ou « Capteur S-P-JB05 biaisé » : le type est reconnu (100 % sur le test) et le contrôle qualité signale le capteur.

## Plan B

Si l'interface pose problème, le même parcours est automatisé :

- par l'API : `python -m pytest tests/test_api_integration.py -q` ;
- par l'interface (Playwright) : `python tests/e2e_ui_demo.py` (imprime « Démonstration UI complète : OK »).
