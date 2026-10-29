# Mon outil d'accueil

Outil de gestion pour assistante maternelle : plannings et présences, familles
et règlements, devis avec estimation CMG, stock alimentaire (scan code-barres
OpenFoodFacts), menus et liste de courses, carnet de correspondance (couches,
photos, médicaments), congés payés, rentabilité et suivi réglementaire.

## Démarrage

Double-cliquer sur **`Demarrer_outil.bat`** : le serveur démarre en HTTPS local
(port 8443) et le navigateur s'ouvre. Pour l'accès téléphone sur le Wi-Fi,
lancer une fois `Demarrer_outil.bat parefeu` (règle Windows, admin).

## Structure du projet

| Dossier / fichier | Rôle |
|---|---|
| `app/backend/` | API FastAPI + SQLAlchemy (main.py, database.py, auth.py, config.py) |
| `app/frontend/` | Pages HTML (connexion, admin, parent) + `tutoriel.html` (mode d'emploi intégré, source : `mode_emploi.md`) |
| `app/tests/` | Tests pytest (`python -m pytest app/tests -q`) ; **`INDEX.md` recense chaque test par fichier et ce qu'il vérifie** |
| `app/run_local_https.py` | Lanceur unique (HTTPS local port 8443, ordinateur + téléphone) |
| `docs/` | Cahier des charges, architecture, inventaire legacy |
| `AGENTS.md` | Règles de travail pour l'IA |
| `ETAT_DES_LIEUX.md` | Journal du projet (état, décisions, relèves de session) |
| `_archive_gertrude_legacy/` | Ancien logiciel tiers homonyme (Python 2) — archivé, non utilisé |

## Base de données

SQLite dans `%USERPROFILE%\OneDrive\Tool\` (fichier `tool.db`, repli : `app/data/`).
Les migrations de colonnes s'appliquent automatiquement au démarrage.
