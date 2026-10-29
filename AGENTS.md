# Mon outil d'accueil — Guide du dépôt

Outil de gestion pour assistante maternelle (FastAPI + SQLAlchemy + HTML, offline-first, SQLite).
Le nom affiché de l'outil est configurable dans Paramètres (`workspace.tool_name`).

## IMPORTANT — À lire en premier

Lire `ETAT_DES_LIEUX.md` avant toute modification : il décrit ce qui est fait, ce qui reste,
les décisions prises et les pièges connus. Se positionner par rapport à ce document avant d'écrire du code.

## RÃËœGLE OBLIGATOIRE — Consigner chaque tâche

**Mettre à jour `ETAT_DES_LIEUX.md` APRÃËœS CHAQUE TÂCHE TERMINÉE** (pas en fin de session : les
sessions ont une limite de tokens, un contexte perdu avant consignation = travail perdu). Contenu :

1. **Ce qui a été fait** : fichiers modifiés/créés, décisions, tests lancés et résultat.
2. **Ce qui reste à faire** : prochaine étape précise (fichier, comportement attendu).
3. **̉ۡtat des tests** : `python -m pytest app/tests -q` doit passer ; sinon le dire explicitement.

## Structure du projet

| Emplacement | Rôle |
|---|---|
| `app/backend/main.py` | Application FastAPI (auth JWT, endpoints `/api/*`, middleware sécurité) |
| `app/backend/database.py` | Modèles SQLAlchemy + migrations auto de colonnes (`_apply_column_migrations`) |
| `app/backend/auth.py` | Authentification (bcrypt, JWT, verrouillage, TOTP) |
| `app/backend/config.py` | Chemins base SQLite (OneDrive/Tool, repli `data/`) ; `TOOL_DB_URL` pour les tests |
| `app/frontend/` | Pages HTML statiques : `connexion.html`, `admin.html`, `parent.html`, `tutoriel.html` (mode d'emploi rendu depuis `mode_emploi.md`) |
| `app/tests/` | Tests pytest (base isolée, TestClient) ; **`INDEX.md` recense chaque test et ce qu'il vérifie** |
| `app/run_local_https.py` | Lanceur unique (HTTPS local port 8443, ordinateur + téléphone, certs dans `certs/`) |
| `Demarrer_outil.bat` | Lanceur unique (lance directement le HTTPS port 8443) |
| `docs/` | Cahier des charges, architecture, inventaire legacy |
| `_archive_gertrude_legacy/` | Ancien logiciel tiers homonyme (Python 2 + wxPython) — archivé, NE PAS UTILISER |

## Règles et contraintes (décisions utilisateur)

- **Segmentation des réponses IA** : les modèles ont des limites de output tokens. Pour éviter de perdre des données en cours de réponse, segmenter les implémentations en petites étapes indépendantes (un endpoint, une fonction, une section HTML). Valider chaque étape par des tests avant de passer à la suivante. Ne jamais réécrire un fichier entier en une seule fois si possible — faire des modifications incrémentales.
- **Jamais de `force_reset`** sur la base réelle (`%USERPROFILE%\OneDrive\Tool\tool.db`) : données réelles.
- **Tout en français** : UI, messages, commentaires. Pas de mots anglais visibles (acronymes CMG, OCR, PDF, EAN tolérés).
- **Hors périmètre** : bulletins de paie et création de contrats (outils externes type Pajemploi). L'outil couvre : plannings/présences, familles/règlements, devis+CMG, stock/menus, carnet, congés, rentabilité, réglementaire.
- **Montants en centimes** (`*_cents`) dans la base.
- **Ne pas recréer** les modèles `Invoice`/`Payment` : le suivi des règlements passe par `FamilyPayment` (sans facturation).
- **Séparation admin/parent** : l'API est la source de vérité, les pages sont servies statiquement.
- **Rentabilité et congés payés** : se baser sur le RÉALISÉ (contrats réels, prorata, compteur temps réel), jamais sur des projections année pleine.
- **Pas d'emojis dans les `print`** (encodage cp1252 Windows).
- **Ne pas réécrire les fichiers UTF-8 via PowerShell** (corruption d'accents) : utiliser les outils d'édition.
- **Valider le JS** des pages HTML avec esprima après modification (1 erreur pré-existante connue dans admin.html, bloc calendrier).
- **Compat API** : ne jamais changer les champs renvoyés par `/api/*` sans mettre à jour les pages ET les tests.
- **Stabilisation avant évolution** : quand un module est fonctionnel et couvert par des tests de non-régression, ne plus le modifier tant que l'ensemble des modules critiques n'est pas stabilisé. Toute évolution doit d'abord être couverte par un test reproduisant le comportement attendu.
- **Ne pas demander pour continuer** : l'utilisateur demande de poursuivre automatiquement sans question de confirmation. Ne jamais demander « veux-tu que je continue ? ». Si une tâche échoue, corriger et relancer. Si un choix est nécessaire, prendre la décision la plus simple et la plus cohérente avec `ETAT_DES_LIEUX.md` et `AGENTS.md`, puis continuer.
- **Réponse utile immédiate** : quand l'utilisateur dit qu'il revient plus tard ou ne répond pas, profiter du tour pour avancer sur la tâche suivante sans relancer le même sujet inutilement.
- **Ne jamais terminer par une question** : ne pas finir une réponse par une question ouverte. Donner directement le résultat, l'action ou la décision prise.

## Collaboration entre IA (travail multi-agents)

- **Source de vérité unique** : `ETAT_DES_LIEUX.md`. Avant de démarrer une tâche, le lire en entier ; en cas de doute sur une décision passée, **pointer vers ce fichier** plutôt que recopier le contexte. Ne pas ré-expliquer ce qui y est déjà consigné.
- **Compaction** : les sessions tiennent peu de tokens. Consigner tôt (après chaque tâche, pas en fin de session) et compacter les blocs redondants ; garder les faits durables, supprimer le bruit.
- **Pas de duplication** : UI, logique et variables ne doivent exister qu'en un seul endroit (ex. un seul helper `countPresentChildren`, un seul éditeur réutilisé pour Thèmes/Activités/Menus). Réutiliser plutôt que dupliquer.
- **Tests = filet de sécurité** : toute fonctionnalité livrée doit avoir un test couvrant la régression. Avant de clore, lancer `python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py` et esprima sur les pages modifiées.
- **Segmentation** : une tâche = un endpoint / une fonction / une section HTML, validée par les tests avant de passer à la suivante.
- **Docs synchronisées** : si une évolution change l'usage, mettre à jour `app/frontend/mode_emploi.md` (tutoriel) et `docs/spec/*.json` correspondants.
- **Nommage explicite** : privilégier des noms de variables auto-documentés (ex. `assmat_adult_pct_sum`, `assmat_child_pct_sum`) pour éviter la confusion entre données « foyer assmat » et « enfants accueillis ».
- **French only** : toute nouvelle string visible par l'utilisateur, toute erreur, tout log `print` doit être en français. Les acronymes techniques (CMG, OCR, PDF, EAN, TOTP, OFF, CMP) sont tolérés.
- **Pas de question en fin de réponse** : quand une tâche est terminée, donner directement le résultat. Si un choix est nécessaire, prendre la décision la plus simple et la plus cohérente avec `ETAT_DES_LIEUX.md` et `AGENTS.md`, puis continuer.

## Agent skills

### Issue tracker

This repo is local-only (no git remote). Issues live as markdown files under `.scratch/<feature>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

Five canonical labels matching the `triage` skill's roles. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context layout: one `CONTEXT.md` at the repo root and Architecture Decision Records under `docs/adr/`. See `docs/agents/domain.md`.

---

## Commandes

- Tests (obligatoire avant/après chaque modification) : `python -m pytest app/tests -q` depuis la racine du dépôt.
- Lancement : `Demarrer_outil.bat` (lance directement `run_local_https.py`, HTTPS port 8443).
- Connexion : `http://localhost:8000` — `POST /auth/login` (pas `/api/login`).
- Identifiants démo : admin `assistante@outil.local` / `admin123` ; parents `jean.martin@example.com` / `TempPass123!`, `sarah.dubois@example.com` / `TempPass456!`, `marc.lefebvre@example.com` / `TempPass789!`.
- Version de l'outil : `app/backend/__version__.py` (source unique). Affichée dans la page de connexion (footer) et exposée par `GET /api/public/version`. **Ne pas dupliquer la version** dans `main.py` (FastAPI), `connexion.html`, `Demarrer_outil.bat`, etc.

## Documentation vivante (à maintenir)

| Fichier | Quand le mettre à jour | Comment |
|---|---|---|
| `ETAT_DES_LIEUX.md` | **Après chaque tâche** (règle absolue) | Ajouter une section `## Dernière session (...) — ...` au début |
| `CHANGELOG.md` | À chaque **release** (gros lot de modifs) | `python tools/gen_changelog.py` regénère depuis l'ETAT |
| `app/tests/INDEX.md` | À chaque ajout/modif/suppression de test | `python tools/gen_test_index.py` (lit les docstrings) |
| `docs/PLAN_DE_TESTS.xlsx` | À chaque modif de test | `python tools/rebuild_plan_tests.py` (reconstruit matrice 331 tests) |
| `docs/spec/*.json` | À chaque nouvelle fonctionnalité ou changement d'API | Édition manuelle, voir format dans les fichiers existants |
| `app/frontend/mode_emploi.md` | À chaque changement d'usage | Édition manuelle, ajouter ligne à l'historique en bas |
| `app/backend/__version__.py` | À chaque release | Incrémenter VERSION (semver court) |
| `docs/PIPELINE_DEVIS.md` | À chaque modif du pipeline devis | Édition manuelle |

### Audit de couverture

`python tools/audit_coverage.py` compare les endpoints déclarés dans `app/backend/main.py` avec
ceux effectivement appelés dans les tests. Résultat actuel : **93.9%** (185/197 endpoints testés).
Les 12 non testés sont listés dans le rapport — souvent des sous-ressources (`/themes/*/menus/*`)
ou des opérations admin (`/admin/import`).

### Stack de test

- `pytest` + `httpx.TestClient` : tests backend (modèle + API)
- `esprima` : validation syntaxe JS des pages HTML
- `playwright` : tests navigateur réels (chromium headless)
- **Manques** : `coverage` (mesure lignes), `freezegun` (contrôle du temps), `hypothesis` (property-based)
  → à ajouter dans une session dédiée si nécessaire.

### Outils d'audit et de maintenance

Dans `tools/` (créés 02/09/2026) :
- `audit_coverage.py` : endpoints déclarés vs testés
- `gen_changelog.py` : régénère CHANGELOG.md depuis ETAT_DES_LIEUX
- `gen_test_index.py` : régénère app/tests/INDEX.md depuis docstrings
- `rebuild_plan_tests.py` : reconstruit PLAN_DE_TESTS.xlsx
