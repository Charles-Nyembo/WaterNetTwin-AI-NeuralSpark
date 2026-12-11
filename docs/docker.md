# Lancer WaterNetTwin-AI avec Docker

La pile contient 3 conteneurs, décrits dans `docker-compose.yml` (projet Compose `waternettwin`) :

| Service | Image | Rôle | Port sur la machine |
|---|---|---|---|
| `db` | `postgres:16-alpine` | Base PostgreSQL. Le schéma est créé au premier démarrage par `database/schema.sql`. Les données sont dans le volume `pgdata` | 5433 |
| `backend` | `waternettwin-ai-backend` (construite depuis `backend/Dockerfile`) | API FastAPI, simulateur WNTR, modèles IA (versionnés dans `ai/models/`, donc pas d'entraînement au démarrage) | 8000 |
| `frontend` | `waternettwin-ai-frontend` (construite depuis `frontend/Dockerfile`) | Interface React compilée, servie par nginx. nginx relaie aussi `/api` et `/docs` vers le backend | 8080 |

L'ordre de démarrage est garanti par les healthchecks : `db` sain → `backend` sain → `frontend`. Les conteneurs redémarrent seuls (`restart: unless-stopped`).

Ressources mesurées : environ 230 Mo de RAM pour l'ensemble au repos, environ 2,3 Go d'images sur le disque. Un PC avec 8 Go de RAM suffit.

## 1. Installer Docker

- **Windows 10/11** : installer [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/) avec le moteur WSL 2 (proposé par l'installateur), redémarrer, puis lancer Docker Desktop. Attendre que l'icône indique « Engine running ».
- **macOS** : Docker Desktop.
- **Linux** : Docker Engine et le plugin Compose (`sudo apt install docker.io docker-compose-v2` sous Ubuntu, ou la [doc officielle](https://docs.docker.com/engine/install/)). Ajoutez votre utilisateur au groupe docker : `sudo usermod -aG docker $USER`, puis reconnectez-vous.

Pour vérifier l'installation :

```bash
docker --version
docker compose version     # Compose v2 requis (commande « docker compose », sans tiret)
```

## 2. Premier lancement

Depuis la racine du projet (le dossier qui contient `docker-compose.yml`) :

```bash
cp .env.example .env          # facultatif : pour changer les ports ou les mots de passe
docker compose up -d --build
```

Le premier lancement télécharge les images de base et les dépendances, puis construit les images, ce qui prend environ 3 à 10 min selon la connexion. Les lancements suivants prennent quelques secondes.

Pour suivre le démarrage :

```bash
docker compose ps             # les 3 services doivent finir en « healthy »
docker compose logs -f backend
```

Ensuite, ouvrez :
- l'interface : http://localhost:8080
- l'API (Swagger) : http://localhost:8000/docs (aussi accessible par http://localhost:8080/docs)
- le contrôle de santé : http://localhost:8000/api/health, qui doit renvoyer `{"status":"ok","database":"ok","models":"xgboost"}`

## 3. Commandes utiles

| Besoin | Commande |
|---|---|
| Arrêter (les données sont conservées) | `docker compose down` |
| Redémarrer | `docker compose up -d` |
| **Repartir d'une base vierge** (avant la démo) | `docker compose down -v && docker compose up -d` |
| Reconstruire après une modification du code | `docker compose up -d --build` |
| Lancer les tests dans le conteneur | `docker compose exec backend python -m pytest -q tests/test_simulation.py tests/test_ai.py tests/test_observations.py tests/test_twin.py` |
| Régénérer les données et réentraîner les modèles | `docker compose run --rm backend sh -c "python -m ai.datasets.build_datasets --n-scale 1.5 && python -m ai.training.train_all"` |
| Ouvrir la base en SQL | `docker compose exec db psql -U wnt -d waternettwin` |
| Simuler un scénario en ligne de commande | `docker compose exec backend python simulation/run_simulation.py --type leak --pipe PB13 --lps 4 --start 6` |

## 4. Configuration (`.env`)

| Variable | Défaut | Effet |
|---|---|---|
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | wnt / wnt / waternettwin | Identifiants de la base (environnement local de démonstration, pas de secret réel) |
| `DB_PORT` | 5433 | Port PostgreSQL sur la machine (5433 pour ne pas gêner un PostgreSQL déjà installé) |
| `BACKEND_PORT` | 8000 | Port de l'API sur la machine |
| `FRONTEND_PORT` | 8080 | Port de l'interface sur la machine |
| `MAINTENANCE_CREWS` | 3 | Nombre d'équipes de maintenance utilisé par défaut pour la planification |
| `LOG_LEVEL` | INFO | Niveau de journalisation du backend |

Si vous changez les identifiants de la base après un premier lancement, il faut supprimer le volume (`docker compose down -v`), car PostgreSQL n'initialise la base qu'une seule fois.

## 5. Dépannage

| Symptôme | Cause probable et solution |
|---|---|
| `port is already allocated` | Un autre programme utilise 8000, 8080 ou 5433. Changez `BACKEND_PORT`, `FRONTEND_PORT` ou `DB_PORT` dans `.env`, puis relancez `docker compose up -d` |
| `Cannot connect to the Docker daemon` | Docker Desktop n'est pas lancé (Windows/macOS) ou le service est arrêté (Linux : `sudo systemctl start docker`) |
| `toomanyrequests` / 429 pendant le téléchargement | Limite de Docker Hub pour les utilisateurs anonymes. Faites `docker login` avec un compte gratuit, ou attendez quelques minutes |
| Le backend reste `starting` ou `unhealthy` | Regardez `docker compose logs backend`. Le plus souvent la base n'est pas joignable : vérifiez `docker compose ps db`. Le premier démarrage peuple la base, ce qui prend environ 10 s |
| L'interface s'affiche mais les données ne chargent pas | Le backend n'est pas sain : vérifiez http://localhost:8000/api/health |
| Erreur `exec format error` ou `\r` dans un script sous Windows | Fins de ligne modifiées par Git. Le fichier `.gitattributes` force LF : re-clonez le dépôt, ou faites `git add --renormalize .` |
| Construction très lente ou en échec réseau | Les dépendances Python (`pip`) et Node (`npm ci`) sont téléchargées pendant la construction. Une connexion stable est nécessaire pour le premier lancement uniquement : préparez les images à l'avance, pas le jour de la démo |

## 6. Préparer la démo (conseil)

La veille, sur la machine de présentation :

```bash
docker compose up -d --build
docker compose down -v && docker compose up -d   # base vierge
```

Les images restent ensuite en cache : le jour J, `docker compose up -d` suffit, même sans Internet.

## Ce qui a été vérifié

Le 11/12/2026, la pile a été construite et lancée avec ce `docker-compose.yml` (ports modifiés par `.env`) :
- les 3 services passent à `healthy` ;
- un scénario de fuite lancé via nginx déclenche une alarme de type fuite à 07h30 et propose une inspection ;
- 11 tests passent dans le conteneur ;
- les données sont conservées après `down` puis `up`.

L'environnement de développement passait par un proxy d'entreprise. Pour la construction, des copies temporaires des Dockerfiles y ajoutaient un certificat. Ces copies ne sont pas dans le dépôt, et les Dockerfiles livrés sont standards.
