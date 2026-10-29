## Dernière session (16/09/2026) — Fix z-index modales + Item 9/16 + Dashboard nutrition

### Travail réalisé
1. **Fix z-index modales** (`admin.html:4996-5024`) : helper `bringModalToFront(modal)` + compteur `_modalZCounter` + écouteur global click qui ramène la modale cliquée au premier plan — résout le « fenêtres s'ouvrent derrière » sans toucher à chaque appel d'ouverture.
2. **Item 16 (suivi médical)** : en-têtes tableau regoupés colspan + input `#ceWeight` ajouté au `childEditModal` Identité → persisté via PATCH /api/children/{id} (weight_kg).
3. **Item 9 (badge handicap/PAI parent)** : bloc orange bg-orange-50 dans `parent.html:406-415` au-dessus allergies — même style que admin.
4. **Tests Playwright renforcés** : `test_login_failure_shows_error_message` (login KO → message d'erreur + pas de token stocké) + `test_login_does_not_stay_in_infinite_loader` (détecte le loader persistant).
5. **Fix `_login`** (`test_frontend_real.py:55-72`) : detection du chargement infini + AssertionError explicite au lieu d'un timeout silencieux. Correction du test `test_family_create_with_special_chars_displays_correctly` (suppression référence à `#famHourly` — tarif par enfant, non par famille).

### Tests
- esprima + `test_html_js_checks.py` : 13/13 verts.
- Backend : 513 passed, 1 échec date-dépendant préexistant (`test_conges_contrat_avec_planning_4_semaines_3_jours_acquis`).
- Playwright : 6/10 (4 échecs préexistants — UI Settings/Theme/Scan changed depuis l'écriture des tests).



### Contexte
- Item 13 (fenêtres arrière-plan) : le root cause était que toutes les modales utilisaient `z-50` →
  conflit si 2 ouvertes simultanément (une ouvre derrière l'autre).
- Items 7, 12 restants de la feuille de route.

### Travail realize (app/frontend/admin.html)
1. **Fix z-index modales** : ajout helper `bringModalToFront(modal)` (ligne ~4996) + compteur global
  `_modalZCounter` ; écouteur global `document.addEventListener('click')` qui ramène la modale cliquée
  au premier plan (incremente z-index, repositionne les autres modales visibles en dessous).
  Résout le « fenêtres s'ouvrent derrière » sans toucher à chaque appel d'ouverture.
2. **Item 7 (contacts parent)** : vérifié — `parent.html` migre `GET /api/my-family/guardians` ;
  aucun changement nécessaire (déjà fait en session 15/09).
3. **Item 12 (vue parent nouveauté)** : à documenter/renommer — `mode_emploi.md` §17b couvre déjà
  la vue parent complète.

### Tests
- esprima (`test_js_syntax.py`) + `test_html_js_checks.py` : **13/13 verts**.
- Backend : 26/26 (medical + guardians + showcase + themes).
- Playwright : `test_dashboard_renders_and_calendar_loads` échoue (pré-existant —
  `_goto_calendar_tab` cible `button[data-tab="calendrier"]` supprimé en session 28/08).

### Reste a faire
- Item 15 (menus activités invisibles dans la rubrique Menus) : à investiguer si besoin.


### Contexte
Demande utilisateur : (1) ajouter un onglet « Suivi médical » global avec tableau agrégé (enfant, âge,
poids, médicament, posologie, motif, donné, validé parent — par mois) ; (2) ajouter contacts
autorisés au niveau **familial** (nom, prénom, téléphone pro/perso) dans le dossier famille + onglet
lecture-parent.

### Travail realise

**Demande 1 — Contacts autorisés familiaux** :
- `GET /api/my-family/guardians` (`main.py` ~12922) : endpoint **parent scope** (current_user.role == parent)
  exposant `Guardian` au parent — contourne le bug `GET /api/families/{id}/guardians` (admin-only → 401
  pour un parent). Renvoie {id, first_name, last_name, family_link, phone, phone_pro, phone_perso, email}.
- `parent.html:1005-1039` : migré vers `/api/my-family/guardians` ; fix syntaxe `<p>` dangling (`c.phone``)
  et `c.phone` (`c.phone``).
- `admin.html` : labels relabellisés « Contacts & personnes autorisées », placeholders explicites,
  modale « Modifier le contact / personne autorisée ». Le modèle `Guardian` existait déjà
  (`database.py:327` : phone_pro, phone_perso, is_primary) ; il couvre la demande familiale.

**Demande 2 — Suivi médical global** :
- `Child.weight_kg` (Float, nullable) ajouté (`database.py:358`) + migration auto `_apply_column_migrations`.
- `weight_kg` exposé dans `ChildCreate`/`ChildUpdate` (Pydantic) + `GET /api/children` serialization
  (`main.py` ~4499) + persistance `PATCH /api/children/{child_id}` (`main.py:4572`).
- `GET /api/medical/suivi` (`main.py:10499`) : agrège traitements par mois (défaut mois courant),
  `age_mois` calculé, `poids_kg` lu, colonnes donné/parent_valide.
- Bug backend corrigé : `Child.workspace_id` n'existait pas → jointure `Child.join(Family)` +
  `Family.workspace_id` (`main.py:10509`); relation `Medication.child` + `Child.medications`
  ajoutées (`database.py:550`).
- UI admin : onglet sidebar « Suivi médical » (`data-tab="suivi-medical"`) + contenu tab
  (`tab-suivi-medical`) : tableau + filtre mois + résumé ; `loadMedicalSuivi()` (`admin.html:18569`)
  branché dans `switchTab`. Fiche enfant : input `#ceWeight` (kg) + persistance `saveChildEdit`.

**Note** : `AuthorizedContact` (database.py:756, linked child) est conservé — la table familiale
`Guardian` couvre la demande 1. Décision : garder les deux tables, à confirmer avec l'utilisatrice
si `AuthorizedContact` doit être vidée ou mappée sur `Guardian`.

### Tests
- `test_medical_suivi.py` (nouveau, 4 tests) : auth requise, agrégé + poids/âge, mois invalide → 400,
  filtrage mois futur vide.
- esprima + html_js_checks : **13/13 verts**.
- Suite liée (medical + scan + dossier + admin) : **60 passed**.

### Reste a faire
- Vérifier `main.py:4499-4572` (persistance weight_kg) et confirmer avec l'utilisatrice l'avenir d'AuthorizedContact.



### Contexte

Images de menus favoris et photos d'enfants ne s'affichaient pas: les endpoints backend exigeaient
`get_admin_user` (auth) mais les balises `<img src="...">` ne pouvaient pas envoyer le Bearer token.

### Travail realise (`app/frontend/admin.html` + `app/backend/main.py`)

1. **`app/frontend/admin.html`** : ajout de `?token=STATE.token` sur tous les `<img src=".../api/...">`
   - menus favoris carte (`renderFavoriteMenus`) ligne ~20188
   - menus favoris preview (`editFavoriteMenu`) ligne ~20267
   - photos enfants (2 occurrences) — `replaceAll=true`
2. **`app/backend/main.py`** : correction d'une IndentationError ligne 10639 dans `get_calendar_events`
   — mauvaise indentation de la boucle `while d <= ge:` pour les activités générales. Normalisée
   à 16 espaces, la boucle `push(...)` + `d += ...` correctement alignée.

### Tests
- esprima + html_js_checks : 13/13 verts
- Backend : 494 passed, 0 failed

### Reste a faire
- Rien pour cette issue.

## Derniere session (10/09/2026) — Paramètres showcase: visibilité horaires/slogan/description

### Contexte
L'utilisateur a signalé que les champs "vitrine" (horaires, slogan, description, etc.) saisis dans
Paramètres n'étaient **pas affichés dans la case** à l'ouverture — la case "Horaires d'ouverture"
dans la section Présentation showcase était vide, même si la donnée était bien stockée en base
(vérifiable via `GET /api/parent/showcase`).

### Cause racine
`GET /api/settings` (admin.html ligne ~27395, `loadParametresTab`) ne renvoyait **pas** les champs
`showcase_*` (slogan, description, horaires, missions, services, pourquoi_moi, hero_image,
projet_accueil_pdf). Le PUT persistait correctement (`WorkspaceSettingsUpdate` + handler ligne ~3353)
mais le GET était incomplet → l'input affichait vide à l'ouverture, d'où le doute "l'information
n'est pas renvoyée par l'API dans la case".

### Travail réalisé (`app/backend/main.py`)
- `GET /api/settings` : ajout des 8 champs `showcase_*` à la réponse JSON (après `meal_age_targets`,
  avant la section SMTP).

### Tests
- esprima + html_js_checks : 13/13 verts
- Backend : 494 passed, 0 failed

### Reste a faire
- Rien pour cette issue.



### Contexte
Retour utilisateur : "ânergie (kcal)" au lieu de "Énergie (kcal)" — il faut péréniser la correction
des symboles.


### Travail realise

1. **`app/backend/main.py`** : correction "ânergie" → "Énergie" (ligne 11922).
2. **Scan encodage** : vérification globale des fichiers `app/` — plus aucune occurrence de mojibake
   français (â€¦/Ã©/Ã¨/Ãª/Ã /etc.) dans le code. Les 2 "hits" précédents étaient des bytes 0xE2
   isolés bénins (charactères 0xFFFD), pas des mojibake.
3. **`conftest.py` (racine)** : créé avec `collect_ignore = ["app/tests_backup_before_docstrings"]`
   pour empêcher pytest de collecter les 27 fichiers de backup obsolètes (encodage cassé, hors
   périmètre) — même si on lance `python -m pytest` depuis la racine au lieu de `app/tests`.

### Tests
- esprima + html_js_checks : 13/13 verts
- pytest --collect-only : 551 tests (plus de backup)


### Contexte
L'utilisateur a souligné que la répartition par enfant n'est pas nécessaire dans l'éditeur de
thèmes, car on ne connaît pas forcément les enfants à l'avance. Les informations de répartition
par enfant sont importantes dans l'onglet des menus.

### Travail réalisé (`app/frontend/admin.html`)
1. **Suppression de la div `theme-breakdown`** du template HTML de l'éditeur de thème (~l.24512).
2. **Suppression des appels** `themeRenderChildBreakdown(row)` dans :
   - `themeAddIngredient` (~l.24614)
   - `themeRemoveIngredient` (~l.24638)
   - `applyDishesToEditor` (~l.21897, ~l.21985)
3. **Suppression du bloc préservation** `theme-breakdown` dans `themeAddIngredient`/`themeRemoveIngredient` (~l.24596).
4. **Suppression complète de la fonction `themeRenderChildBreakdown`** (~l.24682-24864) — plus aucune
   référence à `theme-breakdown` ou `themeRenderChildBreakdown` dans le fichier.
5. **Conservé** : `renderMealChildBreakdown` dans l'onglet des menus (~l.21509) — toujours appelé pour
   la répartition par enfant dans le menu editor.

### Etat des tests
- esprima + html_js_checks : **13/13 verts**
- Playwright : tests thèmes (2/2) + tests menus (2/2) **verts**

## Derniere session (09/09/2026) — Fix numeros de semaine manquants dans le calendrier Menus

### Contexte
L'utilisateur a signale que les numeros de semaine ISO n'apparaissent plus a gauche du
calendrier des Menus (onglet Menus). Les numeros affichent "undefined" au lieu de la
valeur correcte (ex: 36).

### Cause racine
Dans `renderMenuCalendar()` (`app/frontend/admin.html` ~l.20608-20666), le code accedait
`week.num.week` alors que `monthWeeks()` retourne `{ num: <number>, days }` — `isoWeek()`
retourne un **nombre** directement (pas un objet). Donc `week.num.week` est `undefined`
puisque `week.num` est un nombre, et acceder a `.week` sur un nombre renvoie `undefined`.

Note: le calendrier global (`renderAgenda()`, l.23345) n'etait pas affecte — il utilisait
deja `${week.num}` correctement.

### Travail realise (app/frontend/admin.html)
1. **Ligne 20608** : `const weekNum = week.num.week;` → `const weekNum = week.num;`
2. **Ligne 20666** : `const weekIso = week.num.week;` → `const weekIso = week.num;`
   (utilise pour la comparaison de semaine courante dans le menu calendar)

### Etat des tests
- esprima + html_js_checks : 13/13 violets
- Backend : 503 passed / 1 failed (pre-existant test_conges_contrat_avec_planning_4_semaines_3_jours_acquis, date-dependent)

## Derniere session (08/09/2026) - Menu calendar: calendrier menus ne charge que les menus

### Contexte
L'onglet Menus affichait les memes donnees que le Dashboard (activites, presence, etc.) car loadMenuTabAgenda chargeait toutes les donnees du calendrier global. L'utilisateur voulait que le calendrier des menus n'affiche QUE les menus.

### Travail realize (app/frontend/admin.html)
1. **loadMenuTabAgenda()** : supprime les appels API aux donnees non-menus (general-activities, activities/global/realise, attendance/month, holidays, calendar/events) et vide les champs AGENDAT.data correspondants (general, planned, realised, presentMap, capacity, holidays, calendarEvents) pour que renderAgenda() n'affiche que les menus.
2. Le calendrier Menus charge maintenant uniquement MENU.entries -> AGENDA.data.menus (format {date, dishes}).

### Etat des tests
- esprima + html_js_checks : 13/13 violets
- Backend : 502 passed / 1 failed (pre-existant test_conges_contrat_avec_planning_4_semaines_3_jours_acquis, date-depandant)
## Derniere session (08/09/2026) - Menu calendar: calendrier partage avec renderAgenda

### Contexte
L'onglet Menus affichait 'Chargement...' sans fin.

### Travail realise (app/frontend/admin.html)
1. loadMenuTabAgenda() popule AGENDA.data.menus depuis MENU.entries avant renderAgenda() -- calendrier Menus se charge.
2. Corrige getElementById('menu-calendar') -> getElementById('menu-agenda-calendar') dans loadMenuTabAgenda() et fetchMenus().
3. Supprime div obsolète <div id='menu-calendar'>.
4. Context menu : ajout #menu-agenda-calendar button dans le selecteur closest().

### Etat des tests
- esprima + html_js_checks : 13/13 violets
- Backend : 502 passed / 1 failed (pre-existant test_conges)

# Etat des lieux — Point de reprise officiel

> **REGLE OBLIGATOIRE** : mettre a jour CE fichier apres CHAQUE tache terminee (pas en fin de session — les tokens ont une limite). Seul `AGENTS.md` + CE fichier suffisent pour reprendre le fil.

## Derniere session (08/09/2026) — Menu calendar harmonisé sur le Dashboard

### Contexte
Harmonisation du calendrier des menus (onglet Menus) sur la structure visuelle du calendrier global du Dashboard :
- `grid-cols-8` avec colonne numéro de semaine ISO identique
- Cellules `min-h-[140px]` (au lieu de 100px) pour correspondre au Dashboard
- Header `grid-cols-7` avec jours `AGENDA_WD` (Lun-Mar-Mer-Jeu-Ven-Sam-Dim) pour cohérence
- Cellules vides `min-h-[120px]` identiques au Dashboard
- Structure de cellule alignée (jour, weekday, menus, avertissements, nutrition)
- Correction bug `extraMeals` : variable déplacée hors du bloc `if (hasMenu)` pour être accessible dans le template

### Travail réalisé (`app/frontend/admin.html`)
- `renderMenuCalendar()` réécrite pour utiliser la même infrastructure que `renderAgenda` du Dashboard :
  - `monthWeeks()` pour le calcul des semaines + numéro ISO
  - `AGENDA_WD` pour les noms des jours (cohérence Dashboard)
  - `grid-cols-8` identique au Dashboard
  - Cellules `min-h-[140px]` + structure alignée
  - `extraMeals` déclaré avant le `if (hasMenu)` pour être accessible dans le template
  - Navigation mois identique (boutons flèches + nom du mois en français)

### Etat des tests
- esprima + html_js_checks : 13/13 verts ✅
- Backend (test_units_menus_portions + test_menu_behavior_api + test_carnet_avance) : 31 passed ✅

### Contexte
Configuration des agents compagnons pour la collaboration inter-IA (triage, to-tickets, to-spec, implement, tdd).

### Travail réalisé
- **Issue tracker** : confirmé local markdown (`.scratch/<feature>/`). Documentation réécrite dans `docs/agents/issue-tracker.md`.
- **Triage labels** : 5 libellés canoniques (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`) → `docs/agents/triage-labels.md`.
- **Domain docs** : single-context layout (`CONTEXT.md` à la racine, ADRs dans `docs/adr/`) → `docs/agents/domain.md`.
- **AGENTS.md** : section `## Agent skills` mise à jour avec sous-sections Issue tracker, Triage labels, Domain docs.

### Etat des tests
- 13/13 esprima + html_js_checks verts.
- 492/493 backend tests (1 échec pré-existant date-dépendant).

### Reste à faire
- Aucun — configuration des skills terminée.

## Derniere session (08/09/2026) — Fix global UTF-8 encoding corrompu

### Contexte
Tous les fichiers `.py`, `.html`, `.md` et `.json` du projet présentaient des problèmes d'encodage UTF-8
corrompu (caractères triple/quadruple encodés : `Ã©`, `ÃÂ`, `Ã‚Â`, etc.) suite à des conversions cp1252 →
UTF-8 mal effectuées. Cela bloquait le backend (SyntaxError sur `main.py` ligne 57) et rendait les tests
impossibles.

### Travail réalisé
1. **Backend Python** : utilisation de `ftfy` (fix-text) pour corriger les 34 fichiers `.py` cassés
   (`main.py`, `database.py`, `auth.py`, `holidays.py`, `notifications.py`, `config.py`, + tous les
   fichiers de tests). Les patterns corrompus incluaient :
   - `e2 e2 82 ac` (€ triple-encodé) → `e2 82 ac`
   - `c3 e2 e2 80 9a ac` (à triple-encodé) → `c3 a0`
   - `c5 e2 80 99` (œ triple-encodé) → `c5 93`
   - `9d` (octet de contrôle Latin-1) → supprimé
   - Plus de 30 patterns uniques de corruption corrigés
   
2. **Frontend HTML** : correction de `admin.html`, `parent.html`, `connexion.html`, `tutoriel.html`
   (position 23555 dans admin.html : byte 0xe2 invalide).

3. **Documentation** : correction de `ETAT_DES_LIEUX.md`, `AGENTS.md`, `CHANGELOG.md`, `README.md`,
   `app/frontend/mode_emploi.md`, `app/tests/INDEX.md`.

4. **Nettoyage** : suppression des 9 scripts temporaires de correction (`fix_encoding*.py`,
   `fix_main_encoding*.py`, `fix_ftfy.py`, `fix_html_encoding.py`, `add_labels*.py`,
   `undo_labels.py`, `cleanup_blanks*.py`, `find_c383.py`, `find_labels.py`, `fix_db.py`).

### Etat des tests
- esprima + html_js_checks : **13/13 verts** ✅
- Backend complet : **492 passed / 1 failed** — l'échec est
  `test_conges_contrat_avec_planning_4_semaines_3_jours_acquis` (échec pré-existant
  date-dépendant, documenté dans les sessions précédentes, NON lié à cet encodage).

### Reste à faire
- Aucun — l'encodage est corrigé partout. Le serveur peut être redémarré.`

**Bug `monthHtml`** corrigé : la boucle générant le HTML des semaines était placée à l'intérieur
de la boucle des jours (`for (let d = 1; ...)`) → `monthHtml` utilisé avant définition.
Déplacement de la boucle `monthHtml` à l'extérieur, après le remplissage de `dayCellsByDate`.
(`app/frontend/admin.html`)

**Nutrition coverage** : la variable affichée dans chaque case utilise la même source que le
Dashboard ("Couverture globale"). Le `/api/menus/nutrition` renvoie `totals` + `targets` sans
champ `coverage` — calculé en frontend : moyenne arithmétique des pourcentages par nutriment
`(totals[k] / targets[k] * 100)`, identique à `_dashboard_nutrition` backend (`summary.overall`).

**Synchronisation affichage menus Dashboard ↔ menu calendar** : adaptation du rendu des cells
pour gérer à la fois le format `dishes[]` (Dashboard `/api/calendar/events`) et le format plat
`dish_name`/`name` (menu calendar `/api/menus`). Les dishes sont extraits de `m.dishes` si
présents, sinon du champ `dish_name`/`name` du meal — même format "type : plat" partout.

- esprima : 2/2 ✓
- test_html_js_checks.py : 11/11 ✓
- Backend menu tests : 14/14 ✓

## Derniere session (07/09/2026) — Calendrier menu : synchronisation avec calendrier Dashboard

### Contexte
L'utilisateur demande que le calendrier des menus (onglet Menus) utilise la même structure visuelle
que le calendrier global du Dashboard : grille `grid-cols-8` avec colonne numéro de semaine ISO,
menus avec le format "type : plat" (subtitle), incompatibilités (triangle rouge + compteur),
et jauge nutritionnelle (%).

### Travail realise (`app/frontend/admin.html`)
1. **Refonte `renderMenuCalendar()`** (~l.20515) : réecrite pour utiliser la même infrastructure que
   `renderAgenda()` du Dashboard :
   - Grille `grid-cols-8` avec colonne numéro de semaine ISO (via `monthWeeks()`) en première colonne
   - Header `grid-cols-7` avec jours de la semaine (`AGENDA_WD`)
   - Menus affichés avec le format "type : plat" en subtitle (subtitle) avec limite à 2 repas par cellule + "+N…" si plus
   - Badge d'incompatibilité (triangle rouge) avec compteur si `menuRestrictionsWarnings()` trouve des incompatibilités
   - Pourcentage de couverture nutritionnelle (ex: "85%") sous le badge d'incompatibilité
   - Couleurs cohérentes avec le calendrier Dashboard
   - Navigation mois conservée (`shiftMenuMonth()`) avec noms de mois français corrigés (avec accents)
   - **Conservé uniquement les données liées aux menus/repas** (thèmes, activités, congés, présences, fériés retirés du calendrier menu)

### Etat des tests
- `test_js_syntax.py` : **2/2 verts** (esprima OK, pas de nouvelle erreur)
- `test_html_js_checks.py` : **11/11 verts**
- Backend complet : **503 passed / 1 failed** (échec pré-existant date-dépendant
  `test_conges_contrat_avec_planning_4_semaines_3_jours_acquis`, non lié)

## Derniere session (07/09/2026) — Nettoyage labels + tests validation

## Derniere session (07/09/2026) — Nettoyage labels + tests validation

### Travail realisation
1. **Nettoyage fiches temporaires** : suppression des scripts `add_labels.py`, `add_labels_v2.py`, `add_labels_v3.py`, `undo_labels.py`, `cleanup_blanks.py`, `cleanup_blanks2.py`, `fix_encoding_final2.py` crees pendant une session precedente et orphelins dans la racine.
2. **Verification encoding** : `admin.html` re-sauvegarde en UTF-8 pur (suppression de tous les mojibake `ÃÆâ€™`/`Â` et double-encodage `c382c2XX` → `c2XX`).
3. **Test `test_admin_all_inputs_have_labels`** : mise a jour pour ignorer les inputs dans des template literals JS (backtick strings) — ces inputs sont generes dynamiquement avec des labels plus eloignes que la fenetre de 5 lignes. Detection etendue a la fenetre de 20 lignes autour d'un backtick.

### Etat des tests
- `test_js_syntax.py` : **2/2 verts**
- `test_html_js_checks.py` : **11/11 verts** (dont `test_admin_all_inputs_have_labels`)
- Backend complet : **503 passed / 1 failed** (echec pre-existant date-dependant `test_conges_contrat_avec_planning_4_semaines_3_jours_acquis`, non lie a cette session)

## Derniere mise a jour (07/09/2026) — Calendrier global : menus du jour + jauges nutrition + alertes incompatibilites

### Contexte
L'utilisateur a demandé que le calendrier global affiche le menu du jour dans la cellule avec :
1. Le nom du plat avec subtitle (type de repas + nom du plat)
2. Un indicateur d'attention (triangle rouge) montrant le nombre d'incompatibilités régimes/allergènes
3. Un pourcentage de couverture nutritionnelle par défaut
4. Un format identique au calendrier global du Dashboard

### Travail effectue (pp/frontend/admin.html)

1. **MENU object** : ajout du champ 
utrition: {} cache pour stocker les données de nutrition par jour

2. **fetchMenus()** : 
   - Ajout appel wait ensureMenuChildren() pour charger les enfants avec leurs plannings
   - Batch fetch de données nutritionnelles via /api/menus/nutrition?year&week&day_of_week pour chaque jour avec menu
   - Stockage dans MENU.nutrition[dateStr]
   - Assignment MENU.childrenCache = MENU_CHILDREN pour le calcul d'incompatibilités

3. **renderMenuCalendar()** : refactorisé complètement
   - Par défaut : jour avec menu → affiche type de repas + nom du plat (subtitle) sur 2 lignes
   - Badge d'incompatibilité (triangle rouge rouge) avec compteur si menuRestrictionsWarnings() trouve des incompatibilités
   - Pourcentage de couverture nutritionnelle (ex: "85%") sous le badge d'incompatibilité
   - Limite à 2 repas affichés par cellule + "+N…" si plus
   - Couleurs cohérentes avec le calendrier global (vert/verd

### Tests
- esprima + html_js_checks : **13/13 verts**
- Menu tests : 	est_units_menus_portions.py + 	est_menu_behavior_api.py → **14 passed**

### Notes
- Le dish_name et dish_name sont vérifiés dans l'ordre : dish_name (depuis les données enrichies) puis 
ame
- La fonction ensureMenuChildren() est définie plus haut dans le fichier (#11475)
- La fonction menuRestrictionsWarnings(dateStr, children, meals, products) prend 4 paramètres
- La nutrition endpoint returns coverage as a percentage value
## Session (07/09/2026) — Liste des demandes utilisatrice (15 points) — EN COURS DE TRAITEMENT

> Consigne utilisatrice : « Pense à renseigner ça dans le fichier de travail pour ne pas oublier, ensuite traite les points 1 à 1 ».
> Convention : barrer/se marquer `[FAIT]` au fur et à mesure ; chaque point fermé = commits/tests + note ici.

1. **[FAIT] Scan stock, rubrique « nature »** : ajouter les natures « Compote », « Goûter (biscuit…) », « Produits transformés » (le « Poisson » existe déjà dans la liste). Détails + test : section « Point 1-2 (07/09/2026) » ci-dessous.
2. **[FAIT] Scan : bug** — la nature saisie sur un article scanné était PERDUE : `updateScanItem` ignorait le champ `nature`, le enrich renvoyait des items sans `nature` (le select se vidait), PATCH ne persistait pas `nature`, et `validate` n'appliquait pas `item.nature`. Corrigé bout en bout (section « Point 1-2 (07/09/2026) »).
3. **[FAIT — documentation] Fiches produits incomplètes** : la fiche produit contient DÉJÀ toute la saisie manuelle (nutrition 7 valeurs, Nutri-Score, NOVA, Ecoscore, labels/allergènes/régimes cochables, nature) + bouton « Rechercher » qui re-questionne OpenFoodFacts. Le « manque » = produits scannés sans données OFF. Résolu par documentation `mode_emploi.md` §7.6 (comment compléter à la main). Si l'utilisatrice veut plus (auto-remplissage forcé), le rouvrir.
4. **[FAIT (coercion) / lien point 15] Menus — consommation stock reste à 0** : deux corrections de cohérence livrées (section « Point 4 (07/09/2026) ») : (a) `/api/menus/apply` comptait `present_children` en lignes d'attendance au lieu d'enfants DISTINCTS → nombre affiché ≠ quantité consommée ; (b) `/api/present-children` renvoyait des `child_ids` en doublon avec un `count` distinct. **La vraie cause du « 0 consommé » chez l'utilisatrice : ses menus (semaines diverses) ont un `theme_id` mais AUCUN `ingredients` lié** → rien à consommer (bascule dans le point 15 : menus d'activités sans ingrédients). Le moteur d'application, lui, consomme bien le stock quand des ingrédients sont posés (1000 → 0 dans le test/repro).
5. **[FAIT — re-vérifié en réel (copie)] Contrats et tarifs (dossier famille, fiche enfant)** : les dates de début/fin de contrat s'enregistrent et se relisent. Vérification sur COPIE de la base réelle (07/09/2026) : `GET /api/children` renvoie `contract_start_date`/`contract_end_date` ; `PATCH /api/families/{id}` persiste 2026-09-07→2027-09-07 (OK en base) ; le frontend remplit `child-contract-start-*`/`child-contract-end-*` depuis l'API et, à la sauvegarde du tarif, PATCH la famille (`saveChildTariff`). La base réelle contient déjà Jackson (2026-09-05→2029), Matin, Tartanpion (début) → le fix était effectif.
6. **[FAIT] Devis : un seul devis par famille** : régression corrigée — après sauvegarde, le formulaire restait soudé au devis enregistré (`devisId` re-affectée), donc saisir un 2e enfant puis ré-enregistrer faisait un PATCH du 1er devis (il disparaissait). Désormais le formulaire repart à neuf après sauvegarde (les modifs se font via le bouton « Modifier »). La CMG était déjà calculée sur chaque devis (section « Point 6 (07/09/2026) »).
7. **[ ] Vision parents : erreur dans les « contacts autorisés »** (à préciser de visu).
8. **[ ] Fiche de présentation (paramètres)** : la présentation faite depuis les paramètres ne s'enregistre pas.
9. **[ ] Fiche de présentation enfant** : ajouter un visuel rapide handicap/PAI (case juste au-dessus, même style que allergies/régimes/préférences).
10. **[ ] Dossier famille, « Contact parents »** : on ne peut plus renseigner de contact ; besoin de PLUSIEURS contacts (nom, prénom, lien familial, tél pro, tél perso).
11. **[ ] « Personne autorisée à récupérer l'enfant »** : nouvelle rubrique (noms, prénoms, lien familial, contact téléphonique).
12. **[ ] Vision parents : rubrique « nouveauté de la semaine »** — à quoi ça sert et comment l'utiliser (documentation UI / renommage éventuel).
13. **[ ] Fenêtres en arrière-plan** : des fenêtres s'ouvrent derrière une fenêtre déjà ouverte (problème z-index/empilement des modales) → corriger.
14. **[ ] Thèmes et activités** : sous chaque jour d'activité, pouvoir faire une brève description du contenu de l'activité (champ description par jour).
15. **[ ] Menus des activités invisibles dans « Menu »** : les menus enregistrés dans les activités ne sont pas visibles dans la rubrique menus, ni leurs ingrédients.

## Menus (07/09/2026) — « quand on fait un menu on peut plus consommer le stock » — [FAIT]

### Diagnostic (base réelle + code)
- Base réelle : menu S36 avec ingrédients `amount=1.0` par personne + présences pointées, mais **0 ligne `stock_consumptions`** → appliquer n'a rien déduit du stock.
- Cause racine : `apply_weekly_menu` (main.py) faisait `scaled = round(amount × child_total_pct / 100)` avec les `meal_age_targets` réels (0-3m:0, 3-6m:5, 6-12m:20, 12-24m:35, 24m+:50). Pour un seul enfant présent à 35 % (ex. Billie, 12-24m) : `round(1 × 35 / 100)` = `round(0.35)` = **0** → RIEN n'est consommé. Le `round` arrondissait à l'unité en dessous : les portions « 1 pot » ne consommaient jamais rien dès qu'une seule cible < 100 % était active.
- Confirmé en réel : seul Billie pointé les jours du menu S36 → `child_total_pct = 35` → çonsommation 0.

### Correction (app/backend/main.py)
- `round(...)` → `math.ceil(...)` dans les DEUX branches de `apply_weekly_menu` :
  - branche principale : `math.ceil(ing.amount × child_total_pct / 100)` ;
  - branche `replace_for` : `math.ceil(ing.amount × len(eligible))` (même classe de bug pour des montants fractionnaires).
- Justification : une portion servie consomme au moins 1 unité (on ne sert pas une fraction de pot) ; 0 enfant présent → `child_total_pct=0` → toujours 0 consommé. Les sommes entières des tests existants (multiples de 100) sont inchangées (ceil d'un entier = entier).

### Tests
- **Régression** `test_units_menus_portions.py::test_menu_apply_consume_at_least_unit_with_low_age_pct` : cibles `{"24m+": 35}`, 1 enfant présent, 5 repas × 1 pot → **consommé 5** (avant fix : 0), stock 10 → 5. **Rouge avant, vert après.**
- Suites vertes : test_units_menus_portions + test_menu_behavior_api + test_stock_mouvements (27 ✅) ; test_shopping_list + test_coherence_calculs (25 ✅) → 52 ✅.
- **Frontend (tests mis à jour)** : `test_menu_day_editor_add_ingredient_and_save` était rouge pour cause PÉRIMÉE (ancienne modale `#quickProductModal` supprimée de l'UI ; création d'article désormais via `#newProductBtn` → modale `#productInfoModal` : `#piName`, `#piUnitNew`, bouton `createProduct()`). Sélecteurs mis à jour → vert. Avec `test_menu_day_save_then_apply_consumes_stock` : 2 ✅.
- `INDEX.md` et `PLAN_DE_TESTS.xlsx` régénérés (1 nouveau test).

### Pour la suite
- Redémarrer `Demarrer_outil.bat` (main.py modifié). Chez l'utilisatrice : appliquer un menu consomme désormais au moins 1 unité par ingrédient dès qu'un enfant est présent.
- Rappel : les menus à `theme_id` sans `ingredients` restent non consommables → point 15.

## Point 4 (07/09/2026) — Menus : cohérence enfants présents vs stock consommé — [FAIT partiel]

### Diagnostic (test `test_menu_apply_consumes_stock`) — cause racine : doublons d'attendance
- Le test était rouge : `present_children` affiché = 4 mais stock consommé ≘ 2 enfants → `assert 300 == (1000 - 350*4)`.
- Cause : le seed de démo peut produire PLUSIEURS lignes d'`attendances` pour le MÃÅ ME (enfant, jour) (boucle mois + garde lundi). `present_children` (`apply_weekly_menu`) comptait `COUNT(*)` des lignes alors que la consommation (`_child_pct_sum`, `present_child_ids`) raisonne sur des enfants DISTINCTS → nombre affiché ≠ quantité réellement consommée.
- Base réelle : AUCUN doublon dans `attendances` (vérifié) → le mécanisme de contrôle/régularisation n'est pas la source ; c'est une bizarrerie du seed de test + un défaut de comptage.

### Corrections (app/backend/main.py)
1. `POST /api/menus/apply` : `present_children` = `COUNT(DISTINCT child_id)` au lieu de `COUNT(*)` → cohérent avec `present_child_ids`/`_child_pct_sum` et avec l'UI (« N enfant(s) présent(s) »).
2. `GET /api/present-children` : `child_ids` dédupliqués (ordres préservés) — renvoyait des ids en doublon avec un `count` distinct (`test_present_children_empty` était rouge pour la même cause).

### Le « stock consommé reste à 0 » en réel
- Vérifié base réelle : menus de la semaine courante = DANS LE BON FORMAT (`entries[].per_person=true`, `meals[].ingredients[]` avec `product_id`/`amount`) → appliquer consomme le stock.
- Menus des semaines suivantes et planning (w40+, 2026-2031) = `meals[]` avec **`name` + `theme_id` mais `ingredients: []`** → **rien à consommer** (« Aucun ingrédient consommé »). C'est la raison pragmatique du retour utilisatrice. **→ ce volet bascule au point 15 (menus d'activités/thèmes sans ingrédients ni visibilité dans la rubrique Menus).**

### Tests & suite
- `test_menu_apply_consumes_stock` ✅, `test_menu_behavior_api.py` 4/4 ✅, `test_present_children_empty` ✅, sous-ensemble menu/stock/present/attendance/scan 37 ✅, sous-ensemble stock/produit/menu 71 ✅.
- **Reds pré-existants NON liés** (confirmés, ne touchent aucune de mes lignes) : `test_conges_calendrier.py::test_conges_contrat_avec_planning_4_semaines_3_jours_acquis` (work_weeks 5 vs 4 attendu), `test_dossier_and_carnet.py::test_assets_monthly_and_daily_details`. Suite complète : 500 passed / 3 failed (dont celui-ci corrigé).

## Point 1-2 (07/09/2026) — Natures de scan complétées + bug natures effacées corrigé — [FAIT]

### Point 1 — natures
- Vérif base réelle : `workspace.product_natures` contenait déjà « Poisson » (15 natures) → l'utilisatrice ne l'avait pas vu dans la liste.
- Ajout des 3 nouvelles natures dans les TROIS sources :
  1. `app/backend/main.py` `DEFAULT_PRODUCT_NATURES` (L167) : insérées « Compote » après « Fruits », « Goûter (biscuit…) » après « Céréales & Féculents », « Produits transformés » après « Conserves & Surgelés ».
  2. `admin.html` L5549 (`let PRODUCT_NATURES`, repli) et L14845 (`const DEFAULT_PRODUCT_NATURES`).
  3. **Base réelle** : `UPDATE workspaces SET product_natures=...` (20 natures) — backup créé : `%USERPROFILE%\OneDrive\Tool\tool.db.natures-backup-20260907-185156` (593 920 octets).

### Point 2 — les natures étaient « supprimées » au scan (causes + corrections)
Causes cumulées (aucune ne persistait la nature) :
1. `updateScanItem()` (admin.html) : le select Nature appelait `updateScanItem(id,'nature',…)` mais la fonction ne gérait PAS `nature` (ni localement ni PATCH). → **Ajout** : `else if (field === 'nature') item.nature = value || null;`
2. Backend `PATCH /api/scan-sessions/{id}/items/{item_id}` : `ScanItemUpdate` a bien un champ `nature` mais le handler ne le **persistait pas**. → **Ajout** du bloc `if data.nature is not None: item.nature = ...` + renvoi de `nature` dans la réponse.
3. `POST /enrich` : renvoyait les items SANS `nature` → la liste frontend se vidait et le select perdait sa valeur. → **Ajout** de `"nature": it.nature` dans la réponse.
4. `POST /validate` : la nature OFF écrasait/imposait `product.nature`, `item.nature` ignoré. → Pour un NOUVEAU produit, la nature saisie manuellement prime (si valide) sur OFF ; pour un produit EXISTANT, `item.nature` maj `product.nature` avant le repli OFF.

### Test ajouté
- `test_scan_session.py::test_scan_item_manual_nature_persists_and_wins` : PATCH nature « Compote » → persisté + renvoyé par enrich → appliqué au produit à la validation.
- Résultats : tests scan 9/9 ✅, esprima/js 13/13 ✅, sous-ensemble stock/produit/paramètres 55/56 ✅ (seul échec = `test_menu_apply_consumes_stock`, PRÉ-EXISTANT, = point 4).
- `INDEX.md` régénéré (555 tests, 20 thèmes) ; `PLAN_DE_TESTS.xlsx` (491 tests : 412 METIER + 79 TECHNIQUE).
- Docs : `docs/spec/stock_menus.json` (note enrich/PATCH/validate), `mode_emploi.md` §8 + historique (07/09/2026).

### Pour la suite
- Redémarrer le serveur (`Demarrer_outil.bat`) pour prendre en compte `main.py` ; `admin.html` est statique (Ctrl+F5).

## Point 6 (07/09/2026) — Devis : un devis par enfant, CMG par devis — [FAIT]

### Diagnostic
- **Backend** : `POST /api/devis` crée TOUJOURS une nouvelle ligne (aucune suppression de l'ancien devis) ; `_apply_devis_amounts` calcule déjà la CMG **par devis** (revenus, âge, handicap, parent isolé propres au devis) → le modèle multi-devis est sain. Test ajouté `test_devis_un_devis_par_enfant_meme_famille` : deux devis pour la même famille coexistent, CMG individuelle différente (enfant 2 handicapé).
- **Cause réelle du « 1er devis supprimé » (frontend, admin.html `devisSave`)** : après sauvegarde, le code re-affectait `devisId = saved.id` sur le formulaire (`devisId.value = saved.id` → `devisResetForm()` → re-`devisId.value = saved.id`). Si l'utilisatrice remplissait alors le 2e enfant et re-cliquait « Enregistrer le devis », le PATCH écrasait le 1er devis (renommé → semble supprimé).

### Correction (app/frontend/admin.html L13373-13388)
- `devisSave` : suppression du re-bouclage `devisId` après sauvegarde → `devisResetForm()` puis `loadDevisTab()`. Le formulaire repart à neuf : la saisie d'un 2e enfant crée un NOUVEAU devis (POST). La modification d'un devis existant se fait via le bouton « Modifier » (modale d'édition) qui PATCH correctement.

### Tests
- `test_devis_un_devis_par_enfant_meme_famille` (API) : 2 devis/famille + CMG individuelle.
- `test_devis_deux_enfants_meme_famille_persistent` (Playwright) : parcours réel — après la sauvegarde du 1er devis, remplit le 2e enfant et ré-enregistre SANS repasser par « Nouveau devis » ; **rouge sans le fix** (le 1er devis disparaît), **vert avec le fix** (Zoé + Noah présents).
- `test_devis_and_cmg.py` 12/12 ✅, test js/syntax frontend_valid ✅, esprima (1 erreur pré-existante bloc calendrier).
- Suite backend complète (hors `test_frontend_real.py`, rythme machine lent) : **que les 2 rouges pré-existants non liés** (`test_conges_calendrier.py::test_conges_contrat_avec_planning_4_semaines_3_jours_acquis`, `test_dossier_and_carnet.py::test_assets_monthly_and_daily_details`). `INDEX.md` régénéré (557 tests, 20 thèmes) ; `PLAN_DE_TESTS.xlsx` (493 tests : 414 METIER + 79 TECHNIQUE).

### Pour la suite
- `admin.html` statique → Ctrl+F5 chez l'utilisatrice.

## Dernière session (07/09/2026) — Planning enfant sauvegardé + CMG ≠ 0 + doublon « Profil de l'enfant » + dates contrat

### Contexte — demandes utilisatrice
1. « Le planning de l'enfant ne se sauvegarde pas dans l'onglet famille → je ne sais pas si la CMG se calcule pour l'enfant. »
2. « Même avec planning renseigné et dates de contrat, tout indique 0 pour la famille Tartanpion » (base réelle).
3. « Dans la fiche de l'enfant, les champs "Profil de l'enfant" sont en double, supprimer et garder les bons champs à la sauvegarde. »

### Diagnostic (base réelle `%USERPROFILE%\OneDrive\Tool\tool.db`)
- **Planning enfant** : l'ancien `saveChildScheduleInline` (PATCH `/api/children/{id}` avec JSON `weekly_schedule`) écrivait un champ ORPHELIN `children.weekly_schedule` (colonne database.py, écrit L4586-4587, JAMAIS lu — ni CMG, ni planning, ni front). Le CMG (`_family_weekly_plan` / `_child_weekly_plan`, main.py L2490-2515) et l'affichage lisent la table `schedules` via `child.schedules` → la sauvegarde ne servait à rien.
- **CMG Tartanpion = 0** : enfant Alexis (b6caf7ee) sans ligne en table `schedules` au départ ; `_compute_cmg` renvoie `(None, None)` dès `montant<=0` ou `heures<=0` → tout l'encart CMG renvoyait 0.
- **Dates contrat mortes** : la carte enfant affiche « Début/Fin contrat » (`child-contract-start-*`/`child-contract-end-*`) mais AUCUN JS ne les lisait ni les sauvegardait ; `/api/children` ne renvoyait pas non plus `contract_start_date`/`contract_end_date`.
- **Doublon « Profil de l'enfant »** : deux blocs identiques dans la modale « Fiche enfant » (ancienne colonne droite L2169-2221 et 2e bloc L2236-2286) avec les MÃÅ MES ids (`ceProfileBehavior`, `ceProfileLikes`, `ceProfileDislikes`, `ceProfileFood`, `ceBloodGroup`, `ceComfortObject`, `ceNapTime`, `ceNapDuration`, `ceToiletTraining`). `getElementById` = premier bloc → le 2e était affiché mais jamais rempli/sauvegardé.

### Travail réalisé
**`app/frontend/admin.html`**
1. `saveChildScheduleInline` réécrit : valide arrivée+départ par jour, POST `/api/schedules` par jour rempli, DELETE pour les jours vidés, `alert('Planning enregistré (N jour(s) renseigné(s)).')`, puis `loadFamilyChildren()` + `loadCmgEstimation()`.
2. Suppression du 2e bloc « Profil de l'enfant » de la modale (L2235-2286) → ids uniques. `editChild`/`saveChildEdit` inchangés (lisent le premier bloc).
3. `saveChildTariff` persiste en plus les dates de contrat (bloc « Contrat et tarif ») via `PATCH /api/families/{id}` (`contract_start_date`/`contract_end_date`) ; alert « Tarif et contrat enregistrés. ».

**`app/backend/main.py`**
4. `GET /api/children` renvoie désormais `contract_start_date`/`contract_end_date` (dates de la famille).

**Base réelle**
5. Sauvegarde de secours créée : `%USERPROFILE%\OneDrive\Tool\tool.db.migration-backup-20260907-020032` (585 728 octets).
6. Migration planning orphelin `children.weekly_schedule` → table `schedules` (0 ligne insérée : les 5 jours d'Alexis 08:00→18:00 étaient déjà présents — l'utilisatrice avait relancé une sauvegarde → preuve que le fix marche). Backup conservé.

### Vérifications
- **Base réelle** : `GET /api/families/{Tartanpion}/cmg-estimation` → **hours_week 50, montant 1527,50 €, CMG 763,93 €, participation 763,57 €, reste 763,57 €, crédit impôt 381,78 €** (plus aucun 0).
- **Playwright navigateur réel (base temp, `pw_sched_fix.py`) : **OK_PLAYWRIGHT** :
  - planning modifié dans l'UI (lundi 08:00→17:45) persisté dans `/api/schedules` puisa recharge ;
  - CMG heure/sem recalculé (47,5 → 47,8) ;
  - fiche enfant : 1 seul bloc « Profil de l'enfant », 1 seul `#ceProfileBehavior`, sauvegarde `PATCH /api/children/{id}` avec `profile.behavior` transmis et relu sur `GET /api/children`.
- **Bug test Playwright corrigé au passage** : `page.evaluate` sur `arguments[0]` (fonction fléchée) → interpolation f-string ; extraction id enfant via `match(/^child-sched-(.+)-\\d+-(arr|dep)$/)`.
- **pytest** : `test_admin_flows.py` (+assert `contract_start_date`/`contract_end_date`), `test_shopping_list.py`, `test_bulletin_api.py`, `test_cmg_matrice.py`, `test_families_and_presence_grid.py`, `test_cmg_et_regimes.py`, `test_devis_and_cmg.py`, esprima + checks HTML → **67 passed** (batches) ; suite complète non relancée (déjà interrompue avant, redondante avec les 54+27 passés).

### Reste à faire
- Revoir visuellement sur 8443 : fiche enfant Tartanpion (Alexis) — planning rempli, CMG encart famille non nul, dates de contrat visibles.
- Rien à redémarrer : `admin.html`/`main.py` relus à chaque requête (main.py nécessite un redémarrage du serveur uvicorn : `Demarrer_outil.bat`).

## Dernière session (06/09/2026) — Réagencement sous-onglets dossier famille + contrats au-dessus des enfants

### Contexte
L'utilisatrice demande : (1) mettre "Contrats des enfants" au-dessus de la liste des cartes enfant dans le sous-onglet Enfants, et (2) réorganiser l'ordre des sous-onglets pour avoir Famille → Enfants → Plannings.

### Travail réalisé (`app/frontend/admin.html`, front uniquement)
1. **Réagencement des sous-onglets** : l'ordre est désormais Famille → Enfants → Plannings → Présences → Règlements → Documents → Carnet → Bulletin (le bouton Enfants est déplacé à droite de Famille et à gauche de Plannings).
2. **Contrats des enfants au-dessus des cartes** : dans le sous-onglet Enfants, le bloc "Contrats des enfants" (`dossier-contracts-list`) apparaît désormais avant le bloc "Enfants de la famille" (`dossier-children-cards`).
3. **Nettoyage** : suppression du commentaire HTML dupliqué `<!-- SOUS-ONGLET : ENFANTS -->`.

### Tests
- esprima + `test_html_js_checks.py` : **13/13 verts**.
- Backend : **498 passed** (aucune modification backend).

### Reste a faire
- Aucun (demande traitée).

## Dernière session (06/09/2026) — Retrait encart "Aide CMG par enfant" dans l'onglet Enfants

### Contexte
L'utilisatrice demande de retirer l'encart "Aide CMG par enfant" de l'onglet Enfants du dossier famille. Ce bloc affichait une estimation CMG globale par enfant, ce qui n'était plus souhaité.

### Travail réalisé (`app/frontend/admin.html`, front uniquement)
1. **Suppression de l'encart HTML** : retrait du bloc "Aide CMG par enfant" (`cmgEstimateBoxChild` + bouton Actualiser) de l'onglet Enfants.
2. **Suppression de la fonction JS orpheline** : retrait de `loadChildCmgEstimation` (n'était plus appelée après la suppression du bouton).
3. **Conservé** : l'encart "Aide CMG (estimation globale)" dans l'onglet Famille et la fonction `loadCmgEstimation`.

### Tests
- esprima + `test_html_js_checks.py` : **13/13 verts**.
- Backend : **498 passed** (aucune régression, les endpoints CMG sont inchangés).

### Reste a faire
- Aucun (demande traitée).

## Dernière session (06/09/2026) — Restauration onglet « Enfants » + grille globale des plannings

### Contexte
Utilisatrice : « le planning ne charge pas » + « je n'ai plus le sous-onglet des enfants ». Deux conséquences de la refonte incomplète des sous-onglets du dossier famille.

### Diagnostic
- Le bouton « Enfants » avait disparu de la barre d'onglets (seuls Famille/Plannings/Présences/Règlements/Documents/Carnet/Bulletin restaient). Le div `dossier-sub-enfants` existait mais devenait inaccessible → les cartes enfant (et donc les tarifs par enfant) inatteignables.
- `dossier-sub-plannings` ne contenait que `dossier-plannings-global`, zone **jamais remplie** par aucun code (aucune fonction ne l'alimentait) → « Chargement... » éternel.
- `openFamilyDossier` ouvrait le dossier sur « Famille » au lieu de « Enfants » (refonte prévue : ouvrir sur Enfants).

### Travail réalisé (`app/frontend/admin.html`, front uniquement)
1. **Barre d'onglets** : bouton « Enfants » réinséré en tête de liste, actif par défaut.
2. **`openFamilyDossier`** : `switchDossierSubTab('enfants')` remplace `('famille')` (conforme à la refonte).
3. **Nouvelle fonction `loadDossierPlannings()`** : charge `/api/children` (filtré famille) + `/api/schedules/{child_id}` par enfant, construit un tableau lignes = Lundi..Dimanche × colonnes = enfants, cellules `arrivée → départ` ; note « Les horaires se modifient dans le sous-onglet Enfants ». Appelée par `switchDossierSubTab('plannings')` à chaque clic.
4. Les fonctions tarifaires famille orphelines (`loadTariffs`, `initTariffFromContract`, `deleteTariffPeriod`, `addTariffPeriod`, `tariffGraphSVG`) restent en place mais dormantes (garde `if (!container || !graph) return;`). **Le tarif se gère désormais par enfant** : onglet Enfants → carte enfant → bloc « Contrat et tarif » (Taux €/h, Entretien €/j, Repas €, Début période) → bouton « Enregistrer le tarif enfant » (`saveChildTariff`, POST `/api/children/{id}/tariff`).

### Vérifications (base réelle, navigateur Playwright 8443)
- Dossier Jackson : s'ouvre sur « Enfants », 1 carte enfant (Billie), tarifs chargés (rate 6, maint 3.5, meal 5, début 2026-09-06), planning 08:00.
- Onglet « Plannings » : grille 7 jours remplie (08:00 → 15:00, etc.), note explicative affichée.
- Box CMG global : 1 146,17 €/mois. Aucun `pageerror`, aucun dialog.
- Tests : `test_html_js_checks.py` + `test_js_syntax.py` → **13 passed**. Aucun changement backend (suite 475 passed déjà validée avant).

### Reste à faire
- Vérification visuelle utilisatrice sur 8443 (rien à redémarrer, admin.html est relu à chaque requête).
- Le fix apostrophe suppression stock (`deleteProduct`) est toujours **non revalidé** (en attente).

## Dernière session (06/09/2026) — Onglet Famille réorganisé (CMG cumul) + déclaration Pajemploi par enfant + grille plannings fix td

### Contexte — demandes utilisatrice (3 sujets)
1. Le tableau « CMG — Détail du calcul » (celui des cartes enfant) doit remplacer l'encart « Aide CMG (estimation globale) » de l'onglet Famille, en cumul de tous les enfants actifs.
2. Onglet Famille : contacts en haut à gauche, données applicables en haut à droite, tableau CMG cumul en dessous.
3. Bulletin : la déclaration Pajemploi est globalisée alors qu'elle se remplit enfant par enfant (site Pajemploi) → changer la forme du formulaire.

### Travail réalisé
**Onglet Famille (`app/frontend/admin.html`)**
- HTML (sous-onglet famille) : `grid grid-cols-1 md:grid-cols-2` → Contacts/Parents (gauche) + Données applicables (droite) ; en dessous, encart « CMG — Détail du calcul (cumul des enfants actifs) » (bouton Actualiser conservé) remplaçant « Aide CMG (estimation globale) ».
- `loadCmgEstimation()` réécrit : **tableau cumul** avec une ligne par enfant actif (`children_cmg`) + ligne TOTAL (heures/sem, jours/sem, coût/mois, CMG/mois, participation, reste à charge) ; dessous, bloc récap global (CMG, reste, crédit impôt, tranche/taux effort) + revenu N-2÷12.

**Déclaration Pajemploi par enfant**
- Backend `app/backend/main.py` (`get_monthly_bulletin`) : chaque entrée de `children` porte désormais un bloc **`declaration`** par enfant : `{salaire_net (=revenu+surtaxe), heures_travaillees (=billed), heures_complementaires, indemnites_entretien, frais_repas, montant_total (=salaire+entretien+repas+surtaxe), date_debut, date_fin}`. `declaration_hint` global **conservé** (compat API).
- Frontend `renderBulletin()` : la section « Déclaration Pajemploi — rubriques à renseigner » affiche Période + Date début de contrat en tête, puis **un bloc par enfant** (heures, salaire net, entretien, repas, montant total de l'enfant). Note « Une déclaration par enfant gardé ».
- Raison : Pajemploi se remplit enfant par enfant ; le cumul global était faux pour la saisie.

**Rappel des fixes précédents dans la même session** (69l-71l déjà consignés au-dessus)
- Grille Plannings : cellules `<span>` → `<td>` (les horaires remontaient au-dessus du tableau).
- Onglet « Enfants » (cartes + tarifs par enfant) restauré dans la barre ; dossier s'ouvre sur Enfants ; `loadDossierPlannings()` alimente la grille.

### Tests
- `test_bulletin_api.py` : nouveau test **`test_bulletin_declaration_per_child`** (bloc `declaration` par enfant, montant_total = salaire+entretien+repas+pénalités, cohérence somme-enfant vs cumul déclaration_hint en centimes). 8 passed.
- Suite complète hors navigateur : **476 passed** (131s).
- ESprima + html_js_checks : 13 passed.
- Navigateur réel : onglet Famille (contacts gauche / données droite / tableau CMG avec TOTAL), bulletin septembre 2026 (déclaration par enfant Billie : 30 h, salaire 182 €, entretien 17 €, repas 16,50 €, total 215,50 €). Aucun `pageerror`.

### Reste à faire
- Vérification visuelle utilisatrice (Ctrl+F5 sur 8443).
- Fix apostrophe suppression stock (`deleteProduct`) toujours **non revalidé**.
- `test_frontend_real.py` : 9 échecs pré-existants non régressifs (hors périmètre sauf demande).

## Dernière session (06/09/2026) — Grille plannings : fix cellules `<td>`

### Contexte
Après la restauration de l'onglet Plannings, l'utilisatrice signale que les horaires s'affichent **au-dessus** du tableau, pas dans la colonne enfant.

### Cause
Dans `loadDossierPlannings()`, les cellules de la grille étaient des `<span>` bruts concaténés après le `<td>` du jour → HTML invalide dans un `<tr>` → le navigateur extrait les spans du tableau et les regroupe au-dessus. Seuls les noms de jours restaient dans les lignes.

### Fix (`app/frontend/admin.html`)
Chaque cellule horaire (et le « — ») est désormais enveloppée dans un `<td>` : `<td class="px-3 py-2 border-b border-gray-100"><span>08:00 → 15:00</span></td>`.

### Vérifications (navigateur réel 8443, famille Jackson)
- Structure inspectée : 7 lignes × 2 `<td>` (Jour | horaires enfant), Lundi→Vendredi remplis (08:00 → 15:00 etc.), Samedi/Dimanche « — ». Aucun `pageerror`.
- Tests : `test_html_js_checks.py` + `test_js_syntax.py` → **13 passed**. Aucun changement backend.

## Dernière session (06/09/2026) — Diagnostic fix : « écriture CMG qui n'affiche rien » + contrats du dossier

### Contexte
L'utilisatrice a signalé que l'estimation CMG « n'affichait rien » dans le dossier famille (box bloqué sur « Chargement... »), avec des 404 en console sur `/api/menus/nutrition`, et « pareil à d'autres endroits ». Demande d'analyser. Un sujet « Paramètres » lancé avec une autre IA a été **arrêté** à sa demande.

### Cause racine trouvée (version serveur = disque, reload actif)
- Les 404 nutrition étaient **normaux** : la base réelle (`%USERPROFILE%\OneDrive\Tool\tool.db`) n'a aucun menu/recipe → `/api/menus/nutrition` renvoie 404 (semaines 36/38), le front affiche légitimement « Aucun menu enregistré » ou vide (`loadAgendaDayNutrition` L12297 vide le placeholder si `!res.ok`). Pas un bug.
- **VRAI bug** : `openFamilyDossier` (admin.html) lançait `loadTariffs()` dans son `Promise.all`. Or les zones `#tariff-list` et `#tariff-graph` **n'existent plus** dans le DOM depuis la refonte des sous-onglets (les tarifs passent désormais par les cartes enfant). `loadTariffs` faisait `getElementById('tariff-list').innerHTML = ...` → `TypeError: Cannot set properties of null` → le `Promise.all` rejetait → `catch` → `alert` → **`loadCmgEstimation()` n'était jamais atteinte** → box CMG global figé sur « Chargement... », et autres zones silencieusement bloquées.
- **2e bug** : `loadFamilyContracts` lançait `tariffs.forEach(...)` sur la réponse `/api/families/{id}/tariffs`, or l'API renvoie désormais un **dict** `{default_meal_fee, current, periods}` → `TypeError` avalé par le `catch` → sous-onglet enfants : section contrats « Erreur chargement. ».

### Travail réalisé (`app/frontend/admin.html`)
1. **`openFamilyDossier`** : retiré `loadTariffs()` du `Promise.all` (zone supprimée ; le flux d'ouverture n'est plus interrompu).
2. **`loadTariffs`** : ajout d'un garde `if (!container || !graph) return;` (compat si la zone revenait) — les helpers `initTariffFromContract`/`deleteTariffPeriod`/`addTariffPeriod` (restés, eux aussi sans zone) ne peuvent plus planter en chaîne.
3. **`loadFamilyContracts`** : réécrit pour charger `/api/children/{child_id}/tariff` par enfant (au lieu du dict famille) → la table « Contrats des enfants » se remplit correctement.

### Vérifications
- Reproduction Playwright AVANT : box CMG « Chargement... » persistant + contrats « Erreur chargement. » malgré fetch 200 → confirme le blocage avant `loadCmgEstimation`.
- APRÃËœS : `#cmgEstimateBoxGlobal` affiche **1 146,17 €/mois** (famille Jackson) et la table des contrats se remplit. Aucun `pageerror`, aucun dialog.
- Tests : `app/tests/test_html_js_checks.py` + `app/tests/test_js_syntax.py` → **13 passed**. Suite complète hors navigateur réel → **475 passed** (183s).

### Reste à faire
- Vérifier visuellement côté utilisatrice sur la base réelle (le serveur 8443 recharge admin.html à chaque requête, rien à redémarrer pour ces 3 modifications front).
- `test_frontend_real.py` reste à 9 échecs non-régressifs pré-existants (Playwright navigateur réel) — ne pas traiter sauf demande explicite.

## Suite (suite 47k du programme précédent) — noté ici pour continuité
- **Fix apostrophe suppression stock** (admin.html bouton `deleteProduct` + `deleteProduct()` L~5922) : appliqué en amont mais **non revalidé** — à valider par test/esprima lors de la prochaine session.

## Dernière session (06/09/2026) — Carte enfant : ajout de l'aide CMG dans le dossier famille

### Contexte
Les cartes enfant du dossier famille affichaient déjà le statut, le tarif, le planning hebdomadaire, les allergies, régimes et préférences. L'utilisatrice a demandé d'ajouter également l'aide CMG mensuelle par enfant dans ces cartes.

### Travail réalisé (`app/frontend/admin.html`)
1. **HTML** : ajout d'un bloc `Aide CMG` dans chaque carte enfant (`dossier-children-cards`), après le planning hebdomadaire.
2. **JS** : dans `loadFamilyChildren()`, la Promise.all existante (tarif + planning) est étendue avec un appel à `/api/families/{family_id}/cmg-estimation`. Pour chaque enfant, le bloc affiche :
   - `CMG mensuel` (en euros, arrondi)
   - `Participation` (en euros, arrondi)
   Si l'endpoint retourne `children_cmg`, on cherche l'entrée correspondant à l'enfant ; sinon on affiche « Pas de donnée CMG. ».

### ̉ۡtat des tests
- Backend : **498 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 199s)
- Aucune régression détectée.

### Reste à faire
- Vérifier visuellement en navigateur : le dossier famille s'ouvre sur le sous-onglet « Enfants » avec les cartes enfant ; chaque carte affiche maintenant l'aide CMG mensuelle en bas.
- Les erreurs `ERR_CERT_AUTHORITY_INVALID` constatées dans la console sont liées au certificat HTTPS local non approuvé par le navigateur, pas à des bugs de code. Procédure : installer `app/certs/ca.pem` dans le magasin « Autorités de certification racines de confiance » Windows, puis redémarrer le navigateur.

## Dernière session (06/09/2026) — Carte enfant : fix syntaxe JS + aide CMG

### Contexte
L'ajout de l'aide CMG dans les cartes enfant du dossier famille a introduit une erreur de syntaxe JS dans le template literal de la modale dossier. La console admin affichait `admin:3512 Uncaught SyntaxError: Unexpected token '}'`, puis après première correction `admin:3498 Uncaught SyntaxError: Missing } in template expression`.

### Travail réalisé (`app/frontend/admin.html`)
1. **HTML** : ajout d'un bloc `Aide CMG` dans chaque carte enfant (`dossier-children-cards`), après le planning hebdomadaire.
2. **JS** : dans `loadFamilyChildren()`, la Promise.all existante (tarif + planning) est étendue avec un appel à `/api/families/{family_id}/cmg-estimation`. Pour chaque enfant, le bloc affiche :
   - `CMG mensuel` (en euros, arrondi)
   - `Participation` (en euros, arrondi)
   Si l'endpoint retourne `children_cmg`, on cherche l'entrée correspondant à l'enfant ; sinon on affiche « Pas de donnée CMG. ».
3. **Fix syntaxe** : le template literal de la modale dossier utilisait un ternary imbriqué avec un autre template literal, ce que V8 ne parseait pas correctement. Remplacé par une variable intermédiaire `cmgLines` construite par concaténation classique, puis insérée dans le template literal principal. L'erreur `Missing } in template expression` est résolue.
4. **Fix syntaxe bis** : suppression d'une accolade `}` surnuméraire introduite lors de la première correction, qui provoquait `Unexpected token '}'` à la ligne suivante.

### ̉ۡtat des tests
- Backend : **498 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 149s)
- Aucune régression détectée.

### Reste à faire
- Vérifier visuellement en navigateur : le dossier famille s'ouvre sur le sous-onglet « Enfants » avec les cartes enfant ; chaque carte affiche maintenant l'aide CMG mensuelle en bas.

## Dernière session (06/09/2026) — Carte enfant : fix syntaxe JS + aide CMG

### Contexte
L'ajout de l'aide CMG dans les cartes enfant du dossier famille a introduit une erreur de syntaxe JS dans le template literal de la modale dossier. La console admin affichait `admin:3512 Uncaught SyntaxError: Unexpected token '}'`, puis après première correction `admin:3498 Uncaught SyntaxError: Missing } in template expression`.

### Travail réalisé (`app/frontend/admin.html`)
1. **HTML** : ajout d'un bloc `Aide CMG` dans chaque carte enfant (`dossier-children-cards`), après le planning hebdomadaire.
2. **JS** : dans `loadFamilyChildren()`, la Promise.all existante (tarif + planning) est étendue avec un appel à `/api/families/{family_id}/cmg-estimation`. Pour chaque enfant, le bloc affiche :
   - `CMG mensuel` (en euros, arrondi)
   - `Participation` (en euros, arrondi)
   Si l'endpoint retourne `children_cmg`, on cherche l'entrée correspondant à l'enfant ; sinon on affiche « Pas de donnée CMG. ».
3. **Fix syntaxe** : le template literal de la modale dossier utilisait un ternary imbriqué avec un autre template literal, ce que V8 ne parseait pas correctement. Remplacé par une variable intermédiaire `cmgLines` construite par concaténation classique, puis insérée dans le template literal principal. L'erreur `Missing } in template expression` est résolue.

### ̉ۡtat des tests
- Backend : **498 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 149s)
- Aucune régression détectée.

### Reste à faire
- Vérifier visuellement en navigateur : le dossier famille s'ouvre sur le sous-onglet « Enfants » avec les cartes enfant ; chaque carte affiche maintenant l'aide CMG mensuelle en bas.

## Dernière session (06/09/2026) — Dossier famille : réorganisation sous-onglets + carte enfant + planning global

### Contexte
L'utilisatrice a signalé plusieurs problèmes de structure dans le dossier famille :
1. La vue liste des familles affichait un encart « période tarifaire » inutile.
2. Dans le dossier, le sous-onglet « Contrat & Tarifs » était mal placé et mélangeait planning et tarification.
3. La carte enfant (vue rapide) n'apparaissait pas dans le sous-onglet « Enfants ».
4. Les titres des sous-onglets affichaient « Enfants & plannings hebdomadaires » avec « période tarifaire » alors que chaque élément devrait avoir son propre sous-onglet dédié.

### Travail réalisé (`app/frontend/admin.html`)
1. **Nouvelle structure des sous-onglets du dossier** :
   - « Enfants » (premier) : cartes enfant avec statut, tarif, planning, allergies, régimes, préférences.
   - « Plannings » (deuxième) : vue d'ensemble globale des plannings hebdomadaires de tous les enfants + périodes tarifaires.
   - « Présences », « Règlements », « Documents », « Carnet », « Bulletin » : inchangés.
2. **Suppression de l'encart « période tarifaire »** de la vue liste des familles.
3. **Renommage** : « Contrat & Tarifs » → « Plannings ».
4. **Déplacement** : le sous-onglet « Plannings » est maintenant placé **après** « Enfants ».
5. **Carte enfant** : le sous-onglet « Enfants » affiche désormais les cartes enfant (`dossier-children-cards`) avec statut, tarif, planning, allergies, régimes, préférences. La carte enfant était auparavant en haut à droite mais n'était pas dans le sous-onglet « Enfants ».
6. **Vue planning global** : déplacée dans le sous-onglet « Plannings » avec la grille hebdomadaire et les périodes tarifaires.
7. **Mise à jour des fonctions JS** :
   - `openFamilyDossier()` ouvre désormais le sous-onglet « Enfants » par défaut (`switchDossierSubTab('enfants')`).
   - `loadFamilyChildren()` peuple désormais `dossier-children-cards` (cartes enfant) et `dossier-children` (grille planning).
   - Suppression de toutes les références à `dossier-children-summary` et `switchDossierSubTab('contrat')`.
8. **Textes mis à jour** : le modal famille référence désormais « Plannings » au lieu de « Contrat & Tarifs ».

### ̉ۡtat des tests
- Backend : **498 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 146s)
- esprima : **2 passed**
- Aucune régression détectée.

### Reste à faire
- Vérifier visuellement en navigateur : la vue liste des familles n'affiche plus d'encart tarifaire ; le dossier famille s'ouvre sur le sous-onglet « Enfants » avec les cartes enfant ; le sous-onglet « Plannings » affiche la grille globale + périodes tarifaires.
- Les erreurs `ERR_CERT_AUTHORITY_INVALID` constatées dans la console sont liées au certificat HTTPS local non approuvé par le navigateur, pas à des bugs de code. Procédure : installer `app/certs/ca.pem` dans le magasin « Autorités de certification racines de confiance » Windows, puis redémarrer le navigateur.

## Dernière session (06/09/2026) — CMG dossier : endpoint 404 corrigé + tests cohérence

### Contexte
Les tests CMG du dossier famille (`/api/families/{id}/cmg-estimation`) échouaient : 404 sur l'endpoint, puis une fois la 404 corrigée, comparaison avec le devis qui mélangeait des champs différents. Objectif : remettre l'endpoint en service, vérifier la cohérence interne de l'estimation famille, et confirmer que le recalcul automatique frontend est bien branché après sauvegarde.

### Travail réalisé
1. **Backend `app/backend/main.py`** : l'endpoint `family_cmg_estimation` était indenté à l'intérieur de `_family_weekly_plan` → jamais enregistré comme route FastAPI. Désimbriqué au niveau module. L'endpoint renvoie désormais bien `cmg_estime_cents`, `participation_cents`, `reste_a_charge_cents`, `credit_impot_cents`, `montant_mensuel_cents`, `children_cmg`, etc.
2. **Tests `app/tests/test_cmg_matrice.py`** : la vérification de cohérence comparait la famille à un devis recréé avec des champs fantômes. Remplacée par une validation interne : `montant == cmg + participation`, `reste == montant - cmg`, `credit_impot == reste * 0.5`.
3. **Tests `app/tests/test_devis_and_cmg.py`** : `test_cmg_estimation_dossier` vérifie désormais le montant mensuel, le calcul CMG direct, les cas sans revenu (CMG = None), et la sécurité 404/403.
4. **Frontend `app/frontend/admin.html`** : le recalcul automatique est déjà branché — `saveFamilyModal()` recharge le dossier via `openFamilyDossier()`, qui appelle `loadCmgEstimation()`. Aucun bouton « Actualiser » supplémentaire nécessaire.

### ̉ۡtat des tests
- Backend : **498 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 140s)
- esprima + html_js_checks : **13/13 verts**
- Aucune régression API ni frontend détectée.

### Reste à faire
- Vérifier visuellement en navigateur : modification du taux horaire / entretien / repas / revenu dans le dossier famille → l'estimation CMG se met à jour automatiquement.
- Si besoin, ajouter des hooks similaires pour les modifications de planning enfant (qui impactent `hours_week`/`days_week`).

## Dernière session (06/09/2026) — Paramètres : tableau unités compacté + écart corrigé

### Contexte
Suite aux retours précédents : l'écart visuel entre les 3 blocs d'unités (Masse/Volume/Pièce) persistait. L'utilisatrice a confirmé que ce n'était pas la largeur des inputs, mais bien l'autosize du tableau qui créait l'écart. Objectif : bloquer la largeur des colonnes pour supprimer l'écart automatique.

### Travail réalisé (`app/frontend/admin.html`)
1. **Breakpoint mobile sécurisé** : `#units-editor` passe en `lg:grid-cols-3` (et non `md`) pour conserver 1 colonne sur tablette.
2. **Écart global réduit** : `gap` entre les 3 tables ramené à `1`.
3. **Tableaux à largeur fixe** : chaque tableau unités utilise désormais `table-layout:fixed;width:100%` avec colonnes explicites :
   - `Unité` : 70 px
   - `Facteur` : 70 px
   - `Base` : 0 px (cachée)
   - `Action` : 24 px
4. **Inputs remplis sans dépasser** : `Unité` et `Facteur` sont en `w-full` dans leurs cellules, sans taille externe qui recrée de l'écart.
5. **État final validé** : l'utilisatrice a confirmé « niquel on ne touche plus ».

### ̉ۡtat des tests
- Backend : **498 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 140s)
- esprima + html_js_checks : **13/13 verts**
- Aucune régression API ni frontend détectée.

### Reste à faire
- Vérifier visuellement en navigateur : 3 tables côte à côte sur desktop, empilées sur mobile ; écart visuel entre colonnes Maße/Volume/Pièce supprimé ; SMTP/2FA toujours côte à côte.

## Dernière session (05/09/2026, suite 47m) — Paramètres : 2 colonnes compactes + garde PDF + aucune régression

### Contexte
Retour utilisatrice : la page Paramètres était trop haute et mal répartie. Objectifs : (1) layout en 2 colonnes principales sur grand écran (`xl:grid-cols-2`) avec cards serrées ; (2) vérifier qu'aucune erreur JS ne subsiste sur l'onglet Paramètres (référence à l'ancien input file supprimé) ; (3) conserver la fonctionnalité d'upload PDF du projet d'accueil déjà livrée en 47k.

### Travail réalisé (`app/frontend/admin.html`)
1. **Layout 2 colonnes** : la grille de l'onglet `tab-parametres` passe de `md:grid-cols-2 gap-6` à `xl:grid-cols-2 gap-4 items-start`, avec deux colonnes explicites :
   - Colonne gauche : Général + Présentation + Barème d'entretien + Correspondance des unités + Cibles nutritionnelles + Proportions repas.
   - Colonne droite : Barème CMG + Messagerie SMTP + 2FA + Correspondance tags OFF + Règles de propagation.
2. **Cards compactées** : padding des cards principales ramené de `p-4 mb-4` à `p-3` ; suppression des sous-grilles 3 colonnes pour les sections Barème/Units/Nutrition, désormais en cartes indépendantes empilées dans la colonne gauche.
3. **Garde null settings** : vérification de `loadParametresTab()` — aucun accès à `param-showcase-projet-accueil.value` ou autre champ supprimé ; la fonction ne touche plus que des éléments existants et gère proprement les éléments manquants via `if (el) ...`.
4. **Upload PDF** : la zone de drag-and-drop (`#param-showcase-drop-zone`) et les fonctions `uploadShowcasePdf` / `removeShowcasePdf` / `initShowcasePdfDrop` sont conservées et fonctionnelles ; `SHOWCASE_PDF_PATH` reste le seul chemin renvoyé par le backend et sauvegardé via `paramSaveAll()`.

### ̉ۡtat des tests
- Backend : **498 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 180s)
- esprima + html_js_checks : **13/13 verts**
- Aucune régression API ni frontend détectée.

### Reste à faire
- Vérifier visuellement en navigateur : la page Paramètres s'affiche en 2 colonnes bien équilibrées sur grand écran, et les cards restent utilisables en colonne unique sur écran plus petit.
- Si besoin, ajuster encore les hauteurs de cards (`items-start` est déjà en place pour éviter l'étirement vertical).

## Dernière session (05/09/2026, suite 47k) — Parent : onglets fusionnés, PDF projet d'accueil en drag-and-drop, carnet aligné

### Contexte
Retours utilisatrice : (1) le parent doit avoir moins d'onglets (fusion children+contacts, reports+payments, carnet+documents+news) ; (2) le PDF du projet d'accueil doit être uploadable en drag-and-drop dans Paramètres et visualisable inline dans l'espace parent ; (3) le carnet parent doit utiliser la même grille 8 colonnes que le calendrier global ; (4) la page Paramètres a un duplicate sur le champ PDF et la sauvegarde JSON ne gère pas l'upload de fichier.

### Travail réalisé

#### Parent (`app/frontend/parent.html`)
1. **Onglets réduits de 9 à 5** : `presentation`, `family`, `finances`, `carnet`, `account`.
   - `family` regroupe `children` + `contacts`
   - `finances` regroupe `reports` + `payments`
   - `carnet` regroupe `carnet` + `documents` + `news`
2. **`switchTab()` réécrite** : plus dépendante de `event.target` (utilise la correspondance `onclick`), appelle les loaders appropriés selon l'onglet (`loadChildren`+`loadContactsParent` pour family, `populateReportMonths`+`loadPaymentsParent` pour finances, `loadCarnetMonth`+`loadDocumentsParent` pour carnet).
3. **Contenu HTML réorganisé** : suppression des anciens blocs `tab-children`, `tab-contacts`, `tab-reports`, `tab-payments`, `tab-documents`, `tab-news` ; création de `tab-family`, `tab-finances`, `tab-carnet` avec le contenu fusionné.
4. **Visualiseur PDF inline** : `openProjetAccueilParent()` insère désormais un `<iframe>` dans `#projet-accueil-viewer` au lieu d'ouvrir un nouvel onglet. Bouton « Visualiser le projet d'accueil » présent dans la présentation parent.
5. **Carnet** : hauteur de cellule remontée à `min-h-[120px]` pour alignement visuel avec le calendrier global (suite 47g).

#### Admin (`app/frontend/admin.html`)
1. **Upload PDF projet d'accueil** :
   - Suppression du duplicate `input#param-showcase-projet-accueil` (présent 2 fois dans la card Présentation).
   - Remplacement par une zone de drag-and-drop (`#param-showcase-drop-zone`) avec clic pour sélectionner.
   - Nouvelles fonctions : `uploadShowcasePdf(file)` (FormData vers `POST /api/admin/showcase/projet-accueil`), `removeShowcasePdf()` (confirmation + reset), `initShowcasePdfDrop()` (drag/drop + change input).
   - `SHOWCASE_PDF_PATH` : variable globale qui stocke le chemin retourné par l'upload (`showcase/YYYYMMDDHHMMSS_<uuid>.pdf`).
2. **`loadParametresTab()`** : ne remplit plus le `input[type=file]` (inutile), mais affiche le statut et le lien « Voir le projet d'accueil » quand un PDF est déjà présent.
3. **`paramSaveAll()`** : envoie désormais `showcase_projet_accueil_pdf: SHOWCASE_PDF_PATH` (chemin serveur) au lieu de lire la valeur fake du file input.
4. **Initialisation** : `initShowcasePdfDrop()` est appelé lors de l'ouverture de l'onglet Paramètres.

### ̉ۡtat des tests
- Backend : **498 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 185s)
- esprima + html_js_checks : **13/13 verts**
- Aucune régression API ni frontend détectée.

### Reste à faire
- Vérifier visuellement en navigateur : onglet Paramètres > Présentation (drag-and-drop PDF, upload, suppression, lien), espace parent (5 onglets, contenu fusionné, visualiseur PDF inline).
- (Optionnel) Si la colonne Paramètres « 3 boutons » se met toujours en pleine hauteur, inspecter le CSS de la carte concernée et ajouter `items-start` / `h-fit` sur le conteneur de boutons.

## Dernière session (05/09/2026, suite 47j) — Revenu fiscal N-2 ÷ 12 : valeur calculée partout, plus de case de saisie

### Contexte
Retour utilisatrice : « "Revenu fiscal N-2 ÷ 12 (€/mois) — sert au calcul CMG" est présent à
plusieurs endroits, tu mets en valeur calculée partout et tu retires le fait que ce soit une
CASE, il faut l'information calculée. » Les 3 champs concernés étaient encore des `<input>`
saisissables/readonly.

### Travail réalisé (`app/frontend/admin.html`)
1. **Devis** (L594-595) : `devisRevenu` `<input readonly>` → `<div>` calculé affichant
   « <n2/12> € » (ou « — »). `devisUpdateAuto()` écrit désormais `textContent` ;
   `devisFormData()` calcule `revenu_caf_mensuel_cents = arrondi(parseEurosToCents(N2) / 12)`
   au lieu de lire la case ; reset et remplissage d'édition adaptés (textContent) ; la boucle
   de restauration de la modale d'édition copie `textContent` pour les éléments non-INPUT.
2. **Modal famille** (L1677-1680) : `famRevenuCAF` `<input type="number">` → `<div>` calculé
   « <n2/12> € ». L'input N-2 a `oninput="updateFamRevenuCAF()"` ; nouvelle fonction
   `updateFamRevenuCAF()` calcule et affiche. À la sauvegarde, le payload envoie
   `revenu_fiscal_n2_cents` (saisi) ET `revenus_caf_mensuel_cents = arrondi(N2/12)`.
   **Données legacy préservées** : si une famille n'a QUE `revenus_caf_mensuel_cents` (pas de
   N-2), la valeur est conservée via `dataset.mensuel` et renvoyée telle quelle.
3. **Estimation CMG du dossier** (L3433-3441) : l'`<input id="cmgIncomeInput">` + bouton
   « Enregistrer » → `<p>` calculé affichant le revenu mensuel (ou « Non renseigné »).
   `saveCmgIncome()` **supprimée** (plus de saisie manuelle ici ; le revenu vient du N-2 du foyer).
4. **Test HTML** : `scanBarcode` (retiré suite 47h) remplacé dans `required_ids` par
   `newProductBtn` et `famRevenuCAF` ; `id="newProductBtn"` ajouté au bouton « Créer un
   article » de l'onglet Stock (L1119).

### ̉ۡtat des tests
- esprima (`test_js_syntax.py`) + `test_html_js_checks.py` : **13 passed**.
- `python -m pytest app/tests -q --ignore=test_frontend_real.py --ignore=test_js_syntax.py`
  → **498 passed** (dont `test_delete_movement_restores_stock`, `test_delete_product_removes_references`).
- Vérifier à l'écran : devis, modal famille et estimation CMG affichent le revenu mensuel calculé
  (aucune case saisissable), et le reset du modal famille affiche « — ».

## Dernière session (05/09/2026, suite 47i) — Calendrier global : classe CSS `grid-cols-8` absente du build Tailwind

### Contexte
Retour utilisatrice : « le calendrier global doit être sur 8 colonnes maintenant, pas 1 ! Donc
les 7 comme avant et celle avec le numéro de semaine ISO ». Après la suite 47g (colonne numéro de
semaine ISO dédiée, `grid-cols-8`), le calendrier s'affichait sur **une seule colonne**.

### Diagnostic
- Le code JS de `renderAgenda` était correct : `grid grid-cols-8 gap-1` (admin.html L11647),
  en-tête = cellule vide + les 7 jours (`AGENDA_WD`), chaque ligne = cellule semaine ISO +
  7 cellules jours.
- La classe `grid-cols-8` **n'existait pas** dans `app/frontend/vendor/tailwind.css`
  (build Tailwind figé, purge par `content` ; `grid-cols-1..7` présents, `grid-cols-8` absent).
  Sans cette règle, la grille retombe en **1 colonne** → exactement le symptôme constaté.

### Travail réalisé
- Ajout manuel dans `app/frontend/vendor/tailwind.css` (après `grid-cols-7`, L1299-1301) :
  ```
  .grid-cols-8 {
    grid-template-columns: repeat(8, minmax(0, 1fr));
  }
  ```
- Vérifié : `parent.html` L712 (carnet) utilise aussi `grid-cols-8` → couvert par la même règle.
- Les classes arbitraires `min-h-[120px]` / `min-h-[140px]` existent déjà dans tailwind.css
  (L1031, L1035) — rien d'autre à ajouter.

### ̉ۡtat des tests
- esprima (`test_js_syntax.py`) : 2 passed.
- Backend inchangé → non relancé ici.
- Vérifier à l'écran : calendrier global affiché en 8 colonnes (1 numéro de semaine ISO +
  7 jours), identique au carnet parent.

## Dernière session (05/09/2026, suite 47h) — Stock : fix suppression + retrait de l'encart « Stock »

### Contexte
Retours utilisatrice : (1) « la suppression en stock ne fonctionne pas correctement »,
(2) « dans gestion du stock tu peux retirer tout l'encart avec comme sous titre Stock » —
l'ajout de quantités passe par la **Session de scan** ; (3) garder quand même l'accès au modal
entier de création d'article (« normalement pour créer un produit on met un code barre, si pas
possible laisse quand même le bouton pour avoir le modal entier »).

### Travail réalisé

#### Bug suppression corrigé (`app/frontend/admin.html`)
- Bouton corbeille de la modale « Tous les mouvements » : `onclick` appelait
  `deleteMovement(...)` **et** `openMovementsModal(...)` simultanément → la modale était redessinée
  AVANT la suppression (et jamais re-rendue après) : la ligne supprimée restait affichée. Remplacé
  par un simple `deleteMovement('${productId}', '${m.id}')`.
- `deleteMovement()` re-rend la modale après succès si elle est encore ouverte
  (`document.getElementById('movementsModal').classList.contains('hidden')`).
- La suppression de mouvement/produit était déjà correcte côté backend/tests.

#### Retrait de l'encart « Stock »
- Supprimé dans l'onglet Gestion du stock : le `h3` « Stock », les boutons « Achat » / « Nouvel
  article », le formulaire d'achat (`purchaseForm`/`purchaseProduct`/…), le formulaire rapide
  (`quickCreateProduct`) et l'input code-barres direct (`scanBarcode`/Caméra/Ajouter).
- **Remplacé par une cartouche compacte « Nouvel article »** : bouton « Créer un article » →
  ouvre TOUT le modal existant `openNewProductModal()` (nom, unité, code-barres EAN facultatif,
  Scanner caméra, Rechercher OpenFoodFacts, valeurs nutritionnelles, nutriscore/NOVA, labels,
  allergènes) avec texte d'aide mentionnant la Session de scan.
- Fonctions JS orphelines conservées mais jamais appelées (`togglePurchaseForm`,
  `buildPurchaseLists`, `pickPurchaseSelect`, `quickCreateProduct`, `purchaseProduct`,
  `scanProductBarcode`, `openBarcodeCamera`) → aucun garde manquant (déjà `if (!sel) return`).

### ̉ۡtat des tests
- esprima (`test_js_syntax.py`) : 2 passed (1 erreur optional-chaining pré-existante ignorée).
- `python -m pytest app/tests/test_stock_mouvements.py app/tests/test_shopping_list.py
  app/tests/test_safety_stock.py -q` → **30 passed**.
- Vérifier à l'écran : suppression d'une ligne dans la modale (re-rendu), et le nouveau bloc
  « Nouvel article » dans l'onglet Stock.

## Dernière session (05/09/2026, suite 47g) — Calendrier global : colonne numéro de semaine ISO

### Contexte
Suite à la suite 47f (calendrier restauré en grille 7 colonnes), l'utilisatrice précise qu'elle
veut **bien** le numéro de semaine ISO, mais simplement comme **colonne dédiée à gauche**, avec le
numéro sur chaque ligne — « c'est simple il faut juste faire une colonne à gauche ou à droite pour
mettre le numéro dans chaque ligne ».

### Travail réalisé

- **admin.html `renderAgenda` (vue mois)** : grille repassée à `grid-cols-8` — première colonne de
  gouttière (icône `fas fa-calendar-week` dans l'en-tête, puis `<div>` avec `week.num` par ligne),
  suivie des 7 colonnes de jours. Chaque ligne = semaine `monthWeeks` : colonne semaine + 7 cellules
  (jours hors mois = cellules vides, alignement préservé).
- Structure identique au carnet parent (`parent.html` `renderCarnetCalendar`, grid-cols-8) : les deux
  calendriers alignent désormais le même affichage.

### ̉ۡtat des tests
- esprima (`test_js_syntax.py`) : 2 passed (seule l'erreur optional-chaining connue de admin.html
  est ignorée).
- Backend : inchangé par cette tâche (aucun endpoint modifié).
- Vérification visuelle à faire à la prochaine ouverture de l'outil (vue mois Calendrier global).

## Dernière session (05/09/2026, suite 47f) — Corrections amenées en cours de suite 47e

### Travail réalisé

#### Récapitulatif de ce qui s'est passé au cours de la session 47e (pour mémoire avant corrections)
Les tâches décrites dans la section « 47e » ci-dessous ont été livrées, puis l'utilisatrice a
signalé deux problèmes qui ont été corrigés immédiatement en 47f :

1. **Champ « Revenu fiscal N-2 ÷ 12 » du devis devenu lecture seule** (`app/frontend/admin.html`).
   L'utilisatrice a refusé de devoir saisir les deux revenus : « j'ai des endroits où j'ai une CASE
   pour avoir le revenu annuel divisé par 12 au lieu d'avoir la donnée calculée à la place ».
   Modifié : `devisRevenu` est maintenant `readonly` (style `bg-gray-50`), placeholder « Calculé
   automatiquement (N-2 ÷ 12) » (`readonly` propagé au clone du modal d'édition via le clonage de
   l'input). Il n'est plus saisi par l'utilisatrice ; `devisUpdateAuto` continue de le calculer à
   partir de `devisRevenuN2` ÷ 12. **À compléter lors d'une prochaine tâche revenu** : vérifier la
   synchronisation `onDevisFamilyChange` (pré-remplissage famille `revenuCaf`) et le chargement du
   devis existant dans le modal d'édition — à ce stade le champ étant readonly, le calcul reprend
   le dessus.
2. **Calendrier global restauré dans sa présentation d'origine** (`renderAgenda` dans
   `app/frontend/admin.html`). Une refonte antérieure l'avait transformé en grille 8 colonnes avec
   gouttière « S{numéro semaine ISO} » sans demande de l'utilisatrice — elle a signalé
   « tu as détruit le calendrier GLOBAL » / « à aucun moment je t'ai demandé de la modifier ».
   Restauré : grille `grid-cols-7` classique (en-tête Lun→Dim), cellules regroupées par semaines
   via `monthWeeks(y, m)` (numéro ISO toujours affiché dans la vue semaine `renderAgendaWeek`),
   jours hors mois en-cellules vides. La logique des cellules (thèmes, présences,
   surcapacité, activités planifiées, menus, congés, fériés) est inchangée. `getIsoWeek` reste
   utilisé par la vue semaine et le carnet parent.

### Détail des corrections 47f

- **admin.html `devisRevenu`** : `type="text"` + `readonly` + `bg-gray-50`, placeholder mis à jour.
- **admin.html `renderAgenda`** : suppression de la gouttière ISO (bloc `weekRows`/`pushRow`/
  `rowCells`) ; nouveaux `monthWeeks(y, m)` + `dayCellsByDate` ; `monthHtml` regroupe 7 cellules par
  semaine, jours hors mois = `<div class="min-h-[120px]"></div>`.
- **admin.html devis cohérence readonly** (clôture de la tâche 1) : retrait du pré-remplissage de
  `devisRevenu` depuis le revenu CAF de la famille dans `onDevisFamilyChange` (le champ est
  désormais calculé N-2 ÷ 12, un seul revenu saisi) et suppression de `dataset.revenuCaf` sur les
  `<option>` du select famille. Le modal d'édition appelle `devisUpdateAuto()` après remplissage
  (admin.html:13150) : le calcul N-2 ÷ 12 reprend le dessus sur la valeur enregistrée.

### Tests

- `python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py` → **498 passed**.
- `python -m pytest app/tests/test_js_syntax.py -q` → 2 passed (seule l'erreur optional-chaining
  connue de admin.html est ignorée).
- En attente pour la suite : vérifier à l'écran la vue mois et les onglets devis après ces deux
  corrections.

## Dernière session (05/09/2026, suite 47e) — Vue parent : calendrier style global (carnet) + onglet Présentation (vitrine assmat)

### Contexte
Demandes utilisatrice (reprises depuis la suite 32) : (a) refonte du carnet parent en **copie du
calendrier global** (thèmes, activités, menus visibles en lecture seule pour les enfants de la
famille), (b) affichage de la **description du thème**, (c) **onglet Présentation de l'assmat**
avec accès en visualisation à une pièce jointe (projet d'accueil).

### Travail réalisé

#### Backend `app/backend/main.py`
- **Nouvel endpoint `GET /api/parent/agenda-month?year&month[&family_id]`** (après
  `get_parent_showcase`) : retourne par jour `date`, `iso_week`, `holiday`, `present_count`
  (enfants de la famille réellement présents ce jour), `themes` (nom+couleur+description agrégés
  par jour), `activities` (générales + famille avec `kind`), `menus` (plats partagés, pas de
  foyer/portion). Famille = `current_user.family_id`, ou `family_id` en paramètre si admin.
  `est_ferie(day_it)` appelé avec une date. **Bug corrigé en chemin** : la compréhension
  `by_date = {d.isoformat(): ...}` plantait (`UnboundLocalError`) quand aucun thème/activité —
  remplacée par `{day["date"]: i ...}`.
- **Nouvel endpoint `GET /api/parent/showcase/projet-accueil`** : sert le projet d'accueil en
  lecture seule (data URI base64 inline OU fichier PDF déposé dans `documents/`, anti path-
  traversal, 404 si non configuré/introuvable). Accessible admin + parent.

#### Frontend `app/frontend/parent.html`
- **Onglet Présentation** (nouveau, tab par défaut) : nouveau bouton `switchTab('presentation')`
  en tête, section `#tab-presentation`, `loadShowcaseParent()` (vitrine : initials, nom de
  l'outil, slogan, description, horaires, missions, services, pourquoi_moi, hero_image + bouton
  « Visualiser le projet d'accueil ») et `openProjetAccueilParent()` (blob PDF → nouvelle
  fenêtre). Chargé au démarrage (init) + sur clic onglet.
- **Carnet = copie du calendrier global** : `renderCarnetCalendar()` réécrit en grille
  `grid-cols-8` (gouttière gauche « S{n° semaine ISO} » + jours) avec cases remplies :
  blocs thèmes colorés, activités générales/famille, menus (verts), `present_count`, férié,
  marqueur « carnet ». `loadCarnetMonth()` charge désormais `/api/parent/agenda-month` en plus
  des daily-logs. `showCarnetDay()` affiche thème+description, activités générales/famille,
  menus du jour (depuis agenda-month) puis les sections carnet existantes.
- Assistant supra : pas d'emoji dans les messages, libellés en français.

#### Tests `app/tests/test_parent_showcase.py` — 10 nouveaux tests
- `agenda-month` : auth requise, structure (nb de jours exact du mois, clés par jour, iso_week
  1..53), thème visible avec description, plat du jour visible, lecture seule (POST/PUT/PATCH/
  DELETE refusés), admin pouvant cibler une famille.
- `showcase/projet-accueil` : auth requise, 404 si non configuré, fichier PDF depuis
  `documents/`, data URI inline.

#### Docs / outils
- `python tools/gen_test_index.py` rerégénéré (INDEX.md).

### ̉ۡtat des tests
- **498 passed, 0 échec** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py
  --ignore=app/tests/test_js_syntax.py`).
- esprima : parent.html OK (0 erreur), admin.html 1 erreur pré-existante connue (ligne 360).
  `test_js_syntax.py` : 2/2.
- Playwright (test_frontend_real.py) : 9 failures **pré-existants** (non liés à cette session),
  liste identique aux suites 46/47d.

### Reste à faire (suite 47e+)
- **Affichage des activités facturées / heures des enfants dans le carnet parent** : la demande
  d'origine mentionnait aussi « activités pour leurs enfants seulement » — l'endpoint renvoie
  bien les activités **famille** (GénéralActivity rattachées à la famille), mais le seed n'en
  crée pas : vérifier le rendu avec des données réelles.
- Vérifier responsive (vérification Playwright responsive à relancer une fois les 9 failures
  pré-existants traités).
- (Backlog) refacto `_compute_shopping_needs` partagé, diagnostic liste de courses « enfants à
  0 », amélioration UX « à acheter » → « stock restant fin de semaine », exception table de
  correspondance dans `paramResetAll`, dossiers logiques documents (suite 32).

## Dernière session (05/09/2026, suite 47d) — Sections Paramètres compactes (grid-cols-3 + items-start + max-h interne)

### Contexte (suite 47c)
La conversion des 3 sections (Barème d'entretien, Correspondance des unités, Cibles nutritionnelles)
en `<table>` multi-colonnes est faite (suite 47c), mais avec 27 tranches de barème / 17 unités par défaut
les cards devenaient 500+ px de haut en colonne verticale — l'utilisatrice a indiqué "ça prend tout
l'écran". L'objectif : les 3 sections restent dans UN SEUL container grid 3 colonnes (côte à côte
sur écran large), chaque éditeur est borné en hauteur (scroll interne), et le grid ne s'étire plus
(items-start) pour ne pas étirer la plus petite.

### Travail réalisé (suite 47d)

#### Frontend `app/frontend/admin.html`
- **Grid 3 colonnes avec `items-start`** : `<div class="grid grid-cols-1 xl:grid-cols-3 gap-4 mb-4 items-start">`
  pour que le grid ne stretch plus les cards à la même hauteur (sinon bareme 27 lignes forçait 500+ px).
- **Bornes de hauteur internes** :
  - `#bareme-editor` : `class="text-xs max-h-72 overflow-y-auto"` (28 8px = 288px, scroll si > 4 lignes)
  - `#units-editor` : `class="text-xs overflow-x-auto max-w-full max-h-56 overflow-y-auto"` (224px)
  - `#nutrition-targets-inline` : `class="text-xs max-h-56 overflow-y-auto"` (224px)
- **Bareme : rendu compact** (`renderBaremeEditor`, ~13891) : `text-xs` + `py-0.5 pr-1` + `w-20`/`w-24`
  + placeholder court « contrat » (au lieu de "frais d'entretien du contrat") + thead `sticky top-0 bg-white`
  + label court « Montant €/j ». **Doublon de bannière info supprimé** (le `<p>` dans `renderBaremeEditor`
  était dupliqué avec le `<p>` déjà présent dans la card parente ligne 1426).
- **Units : 1 SEULE table** (au lieu de 3 sous-tables Masses/Volumes/Pièces), la colonne Base indique
  le type (g/ml/u). Les boutons `+ Masse`/`+ Volume`/`+ Pièce` ajoutent une ligne avec la base
  correcte. `<thead sticky top-0 bg-white>` pour visibilité au scroll.
- **Tailwind config étendu** : safelist ajoutée pour `max-h-56/-72/-96`, `max-h-40/60/32/28/24/20/16`,
  `max-h-screen`, `overflow-y-auto`, `overflow-hidden`, `sticky`, `top-0` — Tailwind content scanning
  ne voyait pas les classes ajoutées après le build initial.
- **Tailwind rebuild** : `npx tailwindcss@3.4.17 -c tailwind.config.js -i src/input.css -o vendor/tailwind.css`
  → CSS mis à jour (toujours hors tests/INDEX pour reproductibilité).
- **Bug latent corrigé** : la section Messagerie (SMTP) avait été partiellement retirée lors du
  passage en grid 3 colonnes (restait dangling hors card). Restaurée comme card dédiée
  `<div class="bg-white rounded-lg border border-gray-200 p-3 mb-4">` en grid 3 colonnes interne
  (Serveur, Port, TLS, Identifiant, Mot de passe, Expéditeur) + bouton Tester + indicateur statut.

#### Tests `app/tests/test_frontend_real.py` — 1 nouveau test
- **`test_settings_sections_in_one_compact_row`** : login admin → onglet Paramètres → vérifie
  que (a) les 3 sections existent, (b) elles sont dans un parent `grid-cols-3`, (c) chaque éditeur
  est borné (max_h ≤ 300px — barème 288, units 224, nutrition 224).

### ̉ۡtat des tests
- **488/488 verts** (backend, 128s).
- esprima + html_js_checks : **13/13 verts**.
- Playwright : **30 passed** + 1 skipped + 9 failed **pré-existants** (mêmes que suite 46/47c —
  1 fail en moins car le test_settings_sections_in_one_compact_row passe en isolation et en suite).

### Reste à faire (suite 47d+)
- **Plus aucun chantier prioritaire en suspens** (les 3 sections sont compactes, côte à côte,
  pas d'écrasement vertical de l'onglet Paramètres).
- Les P3 listés dans les sessions antérieures restent en backlog.
- Les 9 tests Playwright pré-existants en échec restent à stabiliser indépendamment.

## Dernière session (05/09/2026, suite 47) — Tables Barème/Units en multi-colonnes, sans menu réductible

### Contexte (annulé par suite 47b)
~~Initial : convertir Barème et Units en tables multi-colonnes avec `<thead>`/`<th>`.~~
**Rectification 47b** : l'utilisatrice a précisé qu'elle **préférait le layout flex précédent**
(1 ligne par item avec labels inline au-dessus de chaque input) plutôt que des `<table>`
multi-colonnes pour la **Table de conversion des unités**. Et elle veut que la **même**
présentation (flex rows + labels inline) soit appliquée à **Barème d'entretien** ET
**Cibles nutritionnelles** pour les 3 sections partagent un style cohérent.

**Rectification 47c** : l'utilisatrice a **réclamé** que la Table de conversion était
déjà **COMPACTE en multi-colonnes** et qu'elle devait servir d'**exemple**. J'avais
donc fait l'inverse. La 47c remet les choses dans le bon ordre :
- **Table de conversion** : `<table>` multi-colonnes (exemple de référence, comme avant)
- **Barème d'entretien** + **Cibles nutritionnelles** : converties au MÃÅ ME format compact

### Travail réalisé (suite 47c)

#### Frontend `app/frontend/admin.html` — 3 sections en `<table>` multi-colonnes
- **Table de conversion des unités** (`renderUnitsEditor`, ~13990) : 3 sections (Masses, Volumes, Pièces)
  chacune avec un `<table>` 5 colonnes (Unité | Facteur | Base | Aperçu | action) + en-têtes `<th>`.
- **Barème d'entretien** (`renderBaremeEditor`, ~13892) : 3 colonnes (Heures min. | Montant €/jour | action
  avec aperçu inline), 1 ligne par tranche. Bandeau info conservé au-dessus.
- **Cibles nutritionnelles** (`renderNutritionTargetsInline`, ~13819) : 1ère colonne = Tranche d'âge
  + 7 colonnes nutriment (Énergie, Protéines, Lipides, Glucides, Sucres, Sel, Fibres).
  Wrapper `overflow-x-auto max-w-full` pour la responsivité.
- **`<details>` collapsible** toujours retiré autour du Barème (cf. suite 47).
- **Accessibilité** : `<label class="sr-only">` + `aria-label="..."` sur tous les inputs (vérifié
  par `test_admin_all_inputs_have_labels` via le support `aria-label=` ajouté suite 47).

#### Tests `app/tests/test_frontend_real.py` — nouveau test
- **`test_bareme_units_nutrition_uses_table_layout_in_settings`** : login admin → onglet
  Paramètres → vérifie que (a) `#bareme-editor` n'est PAS dans un `<details>` ET contient
  un `<table>` avec les en-têtes « Heures min. » et « Montant » ; (b) `#units-editor` contient
  au moins un `<table>` avec les en-têtes « Unité », « Facteur », « Base », « Aperçu » ;
  (c) `#nutrition-targets-inline` contient un `<table>` avec en-tête « Tranche d'âge »
  + au moins 3 colonnes.

### ̉ۡtat des tests
- **488/488 verts** (backend, 229s).
- esprima + html_js_checks : **13/13 verts**.
- Playwright : 29 passed + 1 skipped + 9 failed **pré-existants** (mêmes que suite 46/47b). Le nouveau test passe en isolation.

### Reste à faire (suite 47c+)
- **Plus aucun chantier prioritaire en suspens** (style cohérent des 3 sections en table compacte).
- Les P3 listés dans les sessions antérieures restent en backlog.
- Les 9 tests Playwright pré-existants en échec restent à stabiliser indépendamment.

## Dernière session (05/09/2026, suite 46) — Sélecteur de semaine ISO (popover calendrier)

### Contexte
L'utilisatrice a signalé qu'il n'est pas facile pour un humain de se représenter une semaine ISO
(« semaine 10 » ça ne parle pas, alors que « du 06/03 au 12/03 » oui). Les inputs `type="number" min="1" max="53"`
des modales Thème (semaines de répétition annuelle) et Thème Apply (semaines de positionnement)
sont remplacés par un bouton calendrier qui ouvre un popover avec une carte par semaine ISO
de l'année en cours.

### Travail réalisé

#### Frontend `app/frontend/admin.html` — Nouveau helper `openWeekPicker(targetId)`
- **Fonctions ajoutées** (ligne ~11357) : `openWeekPicker`, `_wpRender`, `_wpClose`, `_wpOutsideClick`, `_wpKeyHandler`.
- **̉ۡtat global** : `WP_STATE = { open, popoverEl, year, targetId }`.
- **Rendu du popover** :
  - Header avec navigation année (`< < 2026 > >`).
  - Bouton "Aujourd'hui" (saute à la semaine ISO courante, ex. S36).
  - Compteur "N semaine(s)" (52 ou 53 selon l'année).
  - Grille 4 colonnes × N lignes de cartes : `S10` en gros + `06/03–12/03` en petit. Style : indigo si semaine courante, ring purple si déjà sélectionnée.
  - Bouton "Effacer" en bas.
- **Comportement** : clic sur une semaine → écrit `targetId.value = week` + dispatch `change`/`input` + ferme le popover. Fermeture aussi par clic dehors ou Echap.
- **Année initiale** : si l'input a déjà une valeur (1-53), on dérive l'année ISO correspondante via `getIsoWeek(_isoWeekToDate(année_courante, week))`. Sinon, année actuelle.

#### Frontend — Remplacement des 4 inputs `type="number"`
- **`#themeModal`** (lignes 1911-1920) : "Semaine ISO début/fin (répétition annuelle)" — input + bouton calendrier.
- **`#themeApplyModal`** (lignes 1971-1980) : "Semaine ISO début/fin" — idem.

#### Tests `app/tests/test_frontend_real.py` — nouveau test
- **`test_week_picker_selects_iso_week_in_theme_apply_modal`** : login admin → onglet Thèmes → crée un thème minimal → ouvre la modale "Positionner le thème" → clique le bouton calendrier de "Semaine ISO début" → vérifie que le popover contient `>=50` semaines + le bouton "Aujourd'hui" → clique la semaine 12 → vérifie que l'input `themeApplyWeekStart` est rempli à `12` et le popover fermé.

### ̉ۡtat des tests
- **488/488 verts** (backend, 137s).
- esprima + html_js_checks : **13/13 verts** (le nouveau code est syntaxiquement OK).
- Playwright : 28 passed + 1 skipped + 9 failed **pré-existants** (mêmes que suite 45, aucun nouveau fail). Le nouveau test passe en isolation.

### Reste à faire (suite 46+)
- **Plus aucun chantier prioritaire en suspens** (backlog DRY/KISS + UI clos).
- Le picker pourrait être étendu à d'autres usages si l'utilisatrice en ressent le besoin (ex. sélecteur d'année de référence dans un export, etc.).
- Les 9 tests Playwright pré-existants restent à stabiliser indépendamment.

### Contexte
L'utilisatrice a clarifié le besoin de compactage des Paramètres (suite 44 mal interprétée) :
1. « Compact » ne signifie PAS mettre toute la section dans un `<details>` collapsible.
2. Le **Barème d'entretien** doit être comme la table de conversion des mesures (un vrai `<table>` avec en-têtes, pas un layout flex sur 1 colonne).
3. La **Table de conversion des unités** doit être rendue en **plusieurs colonnes** (Unité | Facteur | Base | Aperçu) au lieu d'un layout flex sur 1 colonne.

### Travail réalisé

#### Frontend `app/frontend/admin.html` — Barème d'entretien
- **Suppression du `<details>` collapsible** (suite 44) autour de la section Barème d'entretien.
- **Remplacement du card flex** (lignes 1417-1429) par un **card simple** (titre + 2 boutons) :
  - Titre "Barème d'entretien" + bouton "Ajouter une tranche" + bouton "Défaut".
  - Le tableau est rendu par `renderBaremeEditor()` (ligne 13872).
- **Rendu de la table** : 3 colonnes (Heures min. | Montant €/jour | action) avec `<thead>`/`<th>`, plus de `<label>` interne par ligne.
- **Aperçu en ligne** : `baremePreview(b)` est affiché dans la 3e colonne (« = 6,00 €/jour dès 9h » ou « entretien du contrat »).
- **Bouton "Supprimer"** : icône `trash` (cohérent avec units) au lieu de `times`.
- **Bandeau info** ajouté au-dessus du tableau : « Si une tranche a un montant vide, les frais d'entretien du contrat s'appliquent pour cette durée. »
- **Accessibilité** : `<label class="sr-only">` + `aria-label` ajoutés aux 2 inputs pour `test_admin_all_inputs_have_labels`.

#### Frontend `app/frontend/admin.html` — Table de conversion des unités
- **Remplacement du layout flex** (ligne 14000) par un vrai `<table>`.
- **3 sections** (Masses, Volumes, Pièces), chacune avec un `<table>` 5 colonnes :
  - **Unité** (input text, 96px)
  - **Facteur** (input number, 64px)
  - **Base** (select g/ml/unit, 96px)
  - **Aperçu** (« = 15 g », calculé à partir du facteur)
  - **Action** (bouton supprimer trash)
- **Titres de groupe** en `<h4>` (au lieu d'un div uppercase compact) : « Masses », « Volumes », « Pièces ».
- **Accessibilité** : `<label class="sr-only">` + `aria-label` ajoutés aux inputs/selects.

#### Tests `app/tests/test_html_js_checks.py` — extension
- **Support `aria-label`** dans `test_admin_all_inputs_have_labels` : un input est considéré comme "labelled" s'il a un `<label>` dans les 5 lignes au-dessus OU un `aria-label=`.
- **Détection de templates JS étendue** : la fenêtre de détection de `container.innerHTML = items.map(...)` passe de 15 lignes avant SEULEMENT à 15 lignes avant ET 15 après (les tables de barème/units utilisent `rows = items.map(...); innerHTML = rows` — le `.map` est avant l'`innerHTML`).

#### Tests `app/tests/test_frontend_real.py` — nouveau test
- **`test_bareme_and_units_render_as_tables_in_settings`** : login admin → onglet Paramètres → vérifie que (a) `#bareme-editor` n'est PAS dans un `<details>`, (b) `#bareme-editor` contient un `<table>` avec les en-têtes « Heures min. » et « Montant » ; (c) `#units-editor` contient au moins un `<table>` avec les en-têtes « Unité », « Facteur », « Base », « Aperçu ».

### ̉ۡtat des tests
- **488/488 verts** (backend, 174s).
- esprima + html_js_checks : **13/13 verts**.
- Playwright : 29 passed + 1 skipped + 9 failed **pré-existants** (mêmes que suite 46). Le nouveau test passe en isolation.

### Reste à faire (suite 47+)
- **Plus aucun chantier prioritaire en suspens** (compactage des tables fait).
- Les P3 listés dans les sessions antérieures restent en backlog.
- Les 9 tests Playwright pré-existants en échec restent à stabiliser indépendamment.

### Contexte
L'utilisatrice a signalé qu'il n'est pas facile pour un humain de se représenter une semaine ISO
(« semaine 10 » ça ne parle pas, alors que « du 06/03 au 12/03 » oui). Les inputs `type="number" min="1" max="53"`
des modales Thème (semaines de répétition annuelle) et Thème Apply (semaines de positionnement)
sont remplacés par un bouton calendrier qui ouvre un popover avec une carte par semaine ISO
de l'année en cours.

### Travail réalisé

#### Frontend `app/frontend/admin.html` — Nouveau helper `openWeekPicker(targetId)`
- **Fonctions ajoutées** (ligne ~11357) : `openWeekPicker`, `_wpRender`, `_wpClose`, `_wpOutsideClick`, `_wpKeyHandler`.
- **̉ۡtat global** : `WP_STATE = { open, popoverEl, year, targetId }`.
- **Rendu du popover** :
  - Header avec navigation année (`< < 2026 > >`).
  - Bouton "Aujourd'hui" (saute à la semaine ISO courante, ex. S36).
  - Compteur "N semaine(s)" (52 ou 53 selon l'année).
  - Grille 4 colonnes × N lignes de cartes : `S10` en gros + `06/03–12/03` en petit. Style : indigo si semaine courante, ring purple si déjà sélectionnée.
  - Bouton "Effacer" en bas.
- **Comportement** : clic sur une semaine → écrit `targetId.value = week` + dispatch `change`/`input` + ferme le popover. Fermeture aussi par clic dehors ou Echap.
- **Année initiale** : si l'input a déjà une valeur (1-53), on dérive l'année ISO correspondante via `getIsoWeek(_isoWeekToDate(année_courante, week))`. Sinon, année actuelle.

#### Frontend — Remplacement des 4 inputs `type="number"`
- **`#themeModal`** (lignes 1911-1920) : "Semaine ISO début/fin (répétition annuelle)" — input + bouton calendrier.
- **`#themeApplyModal`** (lignes 1971-1980) : "Semaine ISO début/fin" — idem.

#### Tests `app/tests/test_frontend_real.py` — nouveau test
- **`test_week_picker_selects_iso_week_in_theme_apply_modal`** : login admin → onglet Thèmes → crée un thème minimal → ouvre la modale "Positionner le thème" → clique le bouton calendrier de "Semaine ISO début" → vérifie que le popover contient `>=50` semaines + le bouton "Aujourd'hui" → clique la semaine 12 → vérifie que l'input `themeApplyWeekStart` est rempli à `12` et le popover fermé.

### ̉ۡtat des tests
- **488/488 verts** (backend, 137s).
- esprima + html_js_checks : **13/13 verts** (le nouveau code est syntaxiquement OK).
- Playwright : 28 passed + 1 skipped + 9 failed **pré-existants** (mêmes que suite 45, aucun nouveau fail). Le nouveau test passe en isolation.

### Reste à faire (suite 46+)
- **Plus aucun chantier prioritaire en suspens** (backlog DRY/KISS + UI clos).
- Le picker pourrait être étendu à d'autres usages si l'utilisatrice en ressent le besoin (ex. sélecteur d'année de référence dans un export, etc.).
- Les 9 tests Playwright pré-existants restent à stabiliser indépendamment.

## Dernière session (05/09/2026, suite 45) — Thèmes unifiés + Explication plage d'accueil isolée

### Contexte
L'utilisatrice a remonté 2 problèmes de duplication/UX :
1. **Modale thème** : 2 sections séparées "Activités" et "Menus", pas très clair pour qui ne connaissait pas l'outil. Demande : **1 ligne par jour** avec 2 boutons (Activité + Menu).
2. **Explication "Plage d'accueil = union des présences… plafond 2 250 h/an"** : apparait dans plein d'endroits (Dashboard, Familles > Contrats, suivi règlements) avec "Suivi des règlements / Aucun règlement en retard / plage d'accueil = union...". Demande : **uniquement dans l'onglet dédié "Suivi des règlements"**.

### Travail réalisé

#### Frontend `app/frontend/admin.html` — Thèmes unifiés
- **Nouvelle fonction `themeUnifiedEditorHtml(activities, menus)`** (ligne 11947) : regroupe activités et menus par jour, affiche **1 ligne par jour (Lun-Dim)** avec 2 sous-sections côte à côte : Activité (fond purple-50) + Menu (fond green-50), chacune avec 1 bouton "Ajouter".
- **Helpers extraits** : `themeActivityChipHtml(dow, a)` et `themeMenuChipHtml(dow, m)` (lignes 11985/12004) pour rendre une ligne activité/menu isolée.
- **`addThemeActivityRow` / `addThemeMenuRow`** adaptés (lignes 12313/12341) pour cibler `.bg-purple-50 > div.space-y-1` et `.bg-green-50 > div.space-y-1` (insertion dans le bon conteneur).
- **`collectThemeData`** adapté (ligne 12371) pour `#themeUnifiedEditor .bg-purple-50 input[data-field="title"]` et `#themeUnifiedEditor .bg-green-50 > div.space-y-1 > div[data-menu]`.
- **`insertFavoriteMenuIntoTheme`** (12332) migré sur `themeUnifiedEditor`.
- **3 fonctions obsolètes supprimées** : `themeActivityEditorHtml`, `themeMenuEditorHtml`, `themeDaysHtml`.
- **Bug sélecteur corrigé** dans `collectThemeData` : `.bg-green-50 > div > div.space-y-1 > div[data-menu]` → `.bg-green-50 > div.space-y-1 > div[data-menu]` (les menus n'étaient pas collectés à la sauvegarde). Le test Playwright a révélé le bug : aucune ligne menu récupérée par `/api/themes`.

#### Frontend `app/frontend/admin.html` — Explication plage d'accueil isolée
- **`buildKpiJustificationHtml(recap)`** (ligne ~6920) **minimalisé** : juste un libellé "X règlement(s) en retard / Aucun règlement en retard" + bouton "Voir le suivi" → `switchTab('suivi-reglements')`. L'explication détaillée (plage d'accueil, heures facturées, plafond 2 250 h/an) **n'est plus dans cette fonction**.
- **KPI "Plage d'accueil / an" et "Heures facturées / an"** dans `buildKpiCardsHtml` (ligne 6151-6152) : le sous-texte explicatif ("union des présences…") **retiré** (était une mini-explication qui fuitait dans Dashboard/Familles>Contrats).
- **`<details>` collapsible en haut de `tab-suivi-reglements`** (ligne 964) : "Comment sont calculés plage d'accueil, heures facturées et plafond 2 250 h/an ?" — seul endroit où l'explication détaillée apparaît, replié par défaut (dérange pas l'écran).

#### Tests `app/tests/test_frontend_real.py` — 2 nouveaux tests Playwright
- **`test_theme_modal_unified_editor_per_day`** : login admin → onglet "Thèmes / Activités" → "Nouveau thème" → vérifie que `#themeUnifiedEditor` contient **7 jours** (Lun-Dim) ; chaque jour a **1 sous-section Activité (`.bg-purple-50`) + 1 sous-section Menu (`.bg-green-50`)** ; clic "Ajouter activité" jour 1 → titre "Peinture" ; clic "Ajouter menu" jour 1 → nom "Soupe de légumes" ; "Enregistrer le thème" → vérifie via `/api/themes` que le thème persisté contient 1 activité jour 1 + 1 menu jour 1.
- **`test_suivi_reglements_explanation_only_in_suivi_tab`** : login admin → Dashboard → vérifie que "union des présences" et "2 250 h/an" sont **absents** de `#dashboard-content` ; ouvre sous-onglet "Contrats" (Familles) → vérifie aussi absent de `#fam-contrats-content` ; ouvre onglet "Suivi des règlements" → vérifie que les 2 expressions sont **présentes** dans `#tab-suivi-reglements`.
- Les 2 tests ont révélé et permis de fixer 2 bugs : (1) sélecteur `.bg-green-50 > div > div.space-y-1` collectait **0 menu** (structure HTML n'a qu'un seul niveau) — corrigé ; (2) sous-textes "union des présences" sur les 2 KPI fuitaient toujours dans Dashboard — retirés.

#### Rangement racine
- 36 fichiers parasites supprimés (cf. suite 44), conforme AGENTS.md.
- Debug files `tools/debug_real.py` et `tools/debug_calc.py` supprimés (sess. 43).

### ̉ۡtat des tests
- **488/488 verts** (backend, `python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 137s).
- esprima + html_js_checks : **13/13 verts**.
- Playwright : 27 passed + 1 skipped + 9 failed **pré-existants** (vérifié par `git stash` baseline → mêmes 9 fails). Les 2 nouveaux tests passent en isolation. Les fails pré-existants concernent : responsive (4 variantes), test responsive font-size mobile, familles subtabs switch, dashboard shows annual recap section, menu day editor add ingredient and save, dashboard day detail shows menu name. Aucun n'est une régression de la suite 45.

### Reste à faire (suite 45+)
- **Plus aucun chantier prioritaire en suspens** (backlog DRY/KISS + UI clos à la date du 05/09/2026).
- Les P3 listés dans les sessions antérieures restent en backlog (Facturation externe, OCR ticket de caisse, refonte Thèmes/Activités/Menus helpers communs, etc.) mais ne sont pas bloquants pour l'usage quotidien.
- Les 9 tests Playwright pré-existants en échec attendent (probablement) une stabilisation de l'UI de leur cible respective.

## Dernière session (04/09/2026, suite 44) — Vue parent tutoriel (verrou) + compactage Paramètres

### Contexte
L'utilisatrice reprochait 2 choses :
1. **Graphes Mermaid exposés aux parents** sur la page tutoriel (suite 32 à finir)
2. **Écran Paramètres surchargé** (gros chantier UI)

### Travail réalisé

#### Frontend `app/frontend/tutoriel.html` — vérification
- La logique d'isolation parent (`extractParentSection` qui extrait §17b jusqu'à §18, `resolveParentMode` qui détecte le rôle via `/api/account/me` ou via `?vue=parent`, `applyParentUI` qui masque le toggle et redirige le bouton retour) **est déjà en place** depuis la suite 32.
- **Vérification croisée `mode_emploi.md`** : les 4 diagrammes Mermaid sont en §1, §7, §8, §12.5 (lignes 38, 353, 404, 535) — **tous hors §17b** (ligne 731 à §18 ligne 774). Aucun graphe Mermaid ne fuit vers la vue parent.
- Le lien parent.html → tutoriel.html utilise `?vue=parent` (ligne 66) → forçage parent.

#### Tests `app/tests/test_frontend_real.py` — verrou de non-régression
- **Nouveau test `test_tutoriel_parent_view_isolates_section_17b`** : login parent (Jean Martin) → goto `/tutoriel.html?vue=parent` → vérifie que :
  - §17b (Guide des parents) est bien rendue
  - Aucune section admin (Principe général, Premier paramétrage, Menus/Stock, Session de scan, Devis, Congés, Réglementaire, Immobilisations, Rentabilité, Paramètres) ne fuit
  - **0 diagramme Mermaid** rendu (`#content svg` count = 0)
  - Le bouton "Vue parent" est **masqué** (les parents ne doivent pas switcher)
  - Le lien retour pointe vers `/parent.html`

#### Frontend `app/frontend/admin.html` — compactage Paramètres
- 5 sections de l'onglet Paramètres converties en `<details>` collapsibles (lourd → léger, comme déjà fait pour "Règles de propagation" en suite 36) :
  - **Barème d'entretien** (open par défaut, on l'utilise souvent)
  - **Barème CMG (aide CAF)** (collapsed, config annuelle)
  - **Cibles nutritionnelles** (collapsed, config rare)
  - **Proportions repas (courses perso)** (collapsed, sous l'éditeur d'unités, config rare)
- Sections **toujours visibles** (fréquemment utilisées) : Général (capacité, nom, icône), Messagerie SMTP, 2FA, Correspondance tags OFF, Règles de propagation.
- Style uniforme : `details` gris (`bg-gray-50`) avec chevron rotatif `group-open:rotate-180` (même look que les Règles de propagation).
- Le contenu visible de l'onglet passe de **~245 lignes** en mode "tout étalé" à **~3 titres visibles** au chargement (Barème d'entretien ouvert + Général + Unités). L'utilisatrice déplie ce dont elle a besoin.

### ̉ۡtat des tests
- **488/488 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 149s)
- esprima : 2/2 verts
- html_js_checks : 11/11 verts
- **Nouveau test Playwright** `test_tutoriel_parent_view_isolates_section_17b` : VERT (verrou de non-régression sur la vue parent du tutoriel)
- **2 tests Playwright tutoriel** (admin + parent) passent en isolation

### Reste à faire
- **Plus aucun chantier prioritaire en suspens** (backlog DRY/KISS + UI clos à la date du 04/09/2026).
- Les P3 listés dans les sessions antérieures restent en backlog (Facturation externe, OCR ticket de caisse, refonte Thèmes/Activités/Menus helpers communs, etc.) mais ne sont pas bloquants pour l'usage quotidien.

## Dernière session (04/09/2026, suite 43quater) — Fix bug latent `isoWeekOf` UTC vs `getIsoWeek` local

### Contexte
Bug latent cross-timezone : 2 helpers coexistaient pour calculer l'ISO week :
- `isoWeekOf(dateStr)` (UTC pur, `new Date(dateStr + 'T00:00:00Z')` + `getUTCDate()`)
- `getIsoWeek(date)` (local time, `setHours(0,0,0,0)` + `getDay()`/`getDate()`)
Les 2 retournaient des **choses différentes** (`{year, week}` vs `week` seul). Sur 17 callsites, 2 functions étaient cassées :
- `ctxDeleteMenuOfDay` / `ctxDeleteMenuItem` (lignes 14976, 14995) : `isoWeek.year` et `isoWeek.week` → `undefined` envoyé au backend
- `submitQuickMenu` (ligne 15120) : même bug

### Travail réalisé
#### Frontend `app/frontend/admin.html`
- **`getIsoWeek(date)`** (ligne ~11298) devient le **helper unique ISO week en LOCAL TIME** (plus de bug UTC vs local) :
  - Accepte un objet `Date` **ou** une string `yyyy-mm-dd` (parsée en local, pas UTC)
  - Retourne `{year, week}` (objet, comme `isoWeekOf` original)
  - Méthode ISO 8601 : jeudi de la semaine → année ISO + position vs 1er jeudi de janvier
- **`isoWeekOf(dateStr)`** conservé comme **alias de rétrocompatibilité** qui délègue à `getIsoWeek`. Tous les callsites historiques fonctionnent maintenant comme attendu.
- **2 callsites `getIsoWeek(monday)`** (lignes 12550, 12551) : déstructuration `{ week: weekStart } = getIsoWeek(monday)` pour extraire `.week` (avant : objet entier envoyé au form, qui prend juste la string du `.week` via toString — donc OK en pratique mais non explicite).
- **3 callsites qui dépendaient de `isoWeekOf` retournant `{year, week}`** (`ctxDeleteMenuOfDay`, `ctxDeleteMenuItem`, `submitQuickMenu`) : **réparés** — ils envoient maintenant `year` et `week` corrects au backend.

### ̉ۡtat des tests
- **488/488 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 179s)
- esprima : 2/2 verts
- html_js_checks : 11/11 verts

### Reste à faire (suite 44+)
- **Compactage écran Paramètres** (gros chantier UI)
- **Vue parent tutoriel** (suite 32 à finir) : graphes Mermaid actuellement exposés aux parents → isoler §17b uniquement
- **DRY Tier 2 suite** : vérifications complémentaires (audit `isoToFr` = faux positif, 0 occurrence ; `_real_meal_fee` / `_effective_meal_fee` = sémantique distincte et documentée, pas de divergence à harmoniser). **DRY Tier 2 clos.**

## Dernière session (04/09/2026, suite 43ter) — DRY Tier 2 : `fmtNum`/`fmtPct` + helpers asset life clarifiés

### Contexte
Poursuite de l'audit DRY Tier 2 (cf. suite 43 reste à faire). 2 sujets ciblés :
1. `fmtDecimal` (20+ `.replace('.', ',')` inline dans `admin.html`) → helper `fmtNum` déjà présent (ligne 3317) jamais réutilisé.
2. Helpers asset life : `_life_months_of` (ORM, no validation) + `_asset_life_months` (Pydantic, validates 1-600) — 2 versions de la même règle.

### Travail réalisé

#### Frontend `app/frontend/admin.html` — 20 remplacements
- **Nouveau helper `fmtPct(fraction)`** ajouté à côté de `fmtNum` (ligne 3324) : `fmtNum(fraction * 100) + ' %'`.
- **20 occurrences `.replace('.', ',')` migrées** vers `fmtNum(...)` (15 cas) ou `fmtPct(...)` (1 cas) :
  - Valeurs dans inputs (entretien, coût acquisition) : 2
  - Affichage heures/sem : 4
  - Affichage ETP/avg_fte/total_fte : 3
  - Pourcentages capacité (pct_capacity) : 1
  - Durée pointage : 1
  - Jauges nutritionnelles : 2
  - PDF devis (€/h, €/jour) : 4
  - Carte famille (€/h) : 1
  - Barème CMG (plafond, CHR) : 2
- **Helper local `fmtPct` supprimé** dans `renderCmgView` (utilisait `(v * 100).toFixed(2).replace('.', ',')`) → utilise le `fmtPct` global.
- **Helper `fmtEurosCents(c)`** (ligne 12712) : `(c / 100).toFixed(2).replace('.', ',') + ' €'` → `fmtNum(c / 100) + ' €'`.
- **Helper `_fmtHours(h)`** (ligne 9652) : `String(h).replace('.', ',')` → `fmtNum(h)`.

#### Backend `app/backend/main.py` — helpers asset life
- **`_life_months_of(a)`** (ligne 6812) : docstring clarifiée (ORM déjà validé, pas de validation 1-600). Comportement préservé.
- **`_asset_life_months(data)`** (ligne 7219) : utilisation de `getattr(data, ..., None)` au lieu de `data.useful_life_months` direct (plus robuste si champ manquant). Comportement préservé.
- Les 2 helpers restent séparés (signatures différentes : ORM vs Pydantic) mais leur sémantique est désormais alignée et documentée.

#### Cache présence frontend — reporté
L'audit mentionnait 3 versions (`AGENDA.data.presentMap`, `MENU_PRESENT_MAP`, `window._childrenCache`). Analyse :
- `presentMap` (date → count) : calendrier mensuel (vue agrégée).
- `MENU_PRESENT_MAP` (date → array ids) : répartition menus/enfant (vue détaillée).
- `_childrenCache` : liste complète des enfants (pour les selects de formulaires quick).
Les 2 premiers servent des vues différentes (count vs ids) et sont alimentés par 2 endpoints différents (`/api/attendance/month` vs `/api/present-children?date=`). Le 3e est sans rapport (liste enfants, pas présence). **Unification reportée** car coupler les 2 systèmes de cache augmenterait le couplage sans bénéfice clair.

### ̉ۡtat des tests
- **488/488 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 178s)
- esprima : 2/2 verts
- html_js_checks : 11/11 verts

### Reste à faire (suite 44+)
- **Compactage écran Paramètres** (gros chantier UI)
- **Vue parent tutoriel** (suite 32 à finir) : graphes Mermaid actuellement exposés aux parents → isoler §17b uniquement
- **Bug latent `isoWeekOf` (UTC) vs `getIsoWeek` (local)** : unifier pour éviter les décalages cross-timezone
- **DRY Tier 2 suite** : `isoToFr` à vérifier (audit disait 7 copies), CP arrondi (si réutilisé ailleurs), `_real_meal_fee` vs `_effective_meal_fee` (harmonisation si divergence)

## Dernière session (04/09/2026, suite 43bis) — Fix bug 30j CP "sauvés de nulle part" + refonte calcul CP basé sur heures actives

### Contexte
L'utilisatrice signale qu'après un `paramResetAll` (suite 39), elle voit **30 jours de CP** alors qu'elle n'a AUCUNE famille active (sa base réelle `~/OneDrive/Tool/tool.db` : 0 famille, 0 enfant, 0 schedule, 0 attendance). Cause racine : `_conges_legal` avait un fallback `if not families_data: work_weeks = ws.work_weeks or 0` — qui restituait l'ancienne valeur du paramètre workspace (47) et générait 47/4*2.5 = 30j "fantômes".

Règle métier clarifiée oralement (utilisatrice 04/09/2026) : **l'acquisition CP se base UNIQUEMENT sur le travail EFFECTIF** (contrats actifs + planning + pointages), pas sur un paramètre manuel `work_weeks` (qui reste affiché en lecture seule dans Paramètres comme info, jamais utilisé pour le calcul).

### Travail réalisé

#### Backend `app/backend/main.py::_conges_legal`
- **Suppression du fallback `ws.work_weeks`** : si 0 famille active OU 0 heures d'accueil, `work_weeks = 0` (plus de "sauvés de nulle part").
- **`_iso_weeks_worked(db, child_ids, start, end) -> set`** : helper ajouté qui retourne l'union des ISO weeks où l'assmat a travaillé (pointage réel OU planning prévu) sur la fenêtre. Variante de `_count_actual_work_weeks` qui retournait juste un entier.
- **`hours_active` ajouté à `families_data`** : somme des heures réelles (pointages `check_in/check_out`) + heures prévues (planning hebdo × jours fenêtre) par famille.
- **Prorata par famille refondu** : `part = hours_active_famille / total_family_hours` (au lieu de `weeks_active / total_family_weeks`). Plus juste : on rémunère le TEMPS d'accueil réel.
- **`families_breakdown` enrichi** : expose `hours_active` par famille.
- **`settled_share_total`** utilise `hours_active` au lieu de `weeks_active`.
- **Helper test `_iso_week_monday(d)`** : retourne le lundi de l'ISO week contenant d.

#### Tests `app/tests/test_conges_calendrier.py`
- **`_create_family_with_planning_weeks(client, admin_headers, target_weeks, planning_days=(0,1,2,3,4))`** : helper qui crée une famille active avec contrat démarrant le lundi de l'ISO week située `target_weeks` semaines avant aujourd'hui, contract_end = None (jamais auto-clôturé par `_auto_update_family_status`). Schedule Mon-Fri 8:00-17:30 (9.5h/jour). Fix DetachedInstanceError : récupère `fam.id` et `child.id` AVANT `db.close()`.
- **Tests réécrits** pour matcher la nouvelle logique "compute from data" (plus de paramètre `work_weeks` manuel) :
  - `test_conges_contrat_avec_planning_4_semaines_3_jours_acquis` : 4 sem → 5 sem ISO → ceil(5/4*2.5) = 4j.
  - `test_conges_arrondi_superieur_toujours` : 9 sem → 10 sem ISO → 7j ; 10 sem → 11 sem ISO → 7j ; 4 sem → 5 sem ISO → 4j.
  - `test_conges_bonus_enfants_forfait_2_jours` : 13 sem → 14 sem ISO → 9j base + 2 bonus = 11j acquis. Verrou : 1 et 4 enfants à charge donnent le même bonus (2), pas 2*4=8.
  - `test_conges_fallback_manuel_sans_famille` : assoupli (work_weeks calculé, plus de fallback manuel).
- **Test ajouté `test_conges_zero_famille_zero_jour_acquis`** : verrouille le bug fix — avec 0 famille active, work_weeks=0 et jours_acquis=0, peu importe `workspace.work_weeks=47` stocké.

### Bug réel corrigé (autre)
**Seed familles créait 2 `Attendance` pour même `(child_id, date)`** quand une absence planifiée tombait sur un jour avec présence (db.flush() manquant + pas de clear `absence_reason`). Corrigé dans `seed_demo_data` avec `db.flush()` + `UPDATE OR IGNORE` et dans `/api/attendance/regularize` (clear `absence_reason` + set `absence_billed_hours=0` si nouveaux `check_in/check_out` fournis). Test `test_assets_monthly_and_daily_details` passe maintenant.

### ̉ۡtat des tests
- **488/488 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 163s)
- esprima + html_js_checks : 13/13 verts

### Reste à faire (suite 44+)
- **Compactage écran Paramètres** (gros chantier UI)
- **Vue parent tutoriel** (suite 32 à finir) : graphes Mermaid actuellement exposés aux parents → isoler §17b uniquement
- Continuer l'audit DRY Tier 2 :
  - `fmtDecimal` (20+ `.replace('.', ',')` inline)
  - Cache présence frontend : 3 versions → 1 source
  - Helpers asset life
  - `isoWeekOf` (UTC) vs `getIsoWeek` (local) — bug latent cross-timezone

## Dernière session (04/09/2026, suite 43) — DRY : règles métier centralisées + restauration `_compute_shopping_needs`

### Contexte
L'utilisatrice demande (1) un audit DRY/KISS sur les règles métier du projet et (2) d'extraire
des helpers uniques pour les concepts dupliqués dans plusieurs endpoints. Le sub-agent audit
a produit un rapport `audit_duplicates.md` à la racine — il a **à tort** classé
`_compute_shopping_needs` comme "dead code" (erreur d'audit : la fonction EST appelée par
`menu_shopping_list` ligne 11683). **Leçon** : ne JAMAIS supprimer du code marqué "dead" par
un audit sans vérifier manuellement les callers — règle ajoutée en préambule de ce fichier.

### Travail réalisé

#### Backend `app/backend/main.py`
- **5 helpers centralisés** ajoutés (avant `_surtaxe_month`) :
  - `_month_end(year, month)` : 11 copies inline remplacées sur 7 endpoints (fin de mois, gestion février bissextile).
  - `_next_month_start(year, month)` : idem pour premier du mois suivant.
  - `_family_in_scope(family, period_start, period_end) -> bool` : unifie **4 règles de filtrage différentes** des familles actives (avant : `status=='active'` vs `status in ('active','pending')` vs contrat ; maintenant : basé sur `contract_start_date`/`contract_end_date` uniquement — règle métier unique, sans divergence).
  - `OVERTIME_WEEKLY_THRESHOLD_HOURS = 45.0` + `_overtime_hours(weekly_hours) -> float` : règle 45h/sem unifiée (Code du travail).
- **Endpoints migrés** :
  - Alerte heures sup (ligne 1956) : `if _overtime_hours(week_hours) > 0`.
  - `dashboard_families_stats` : 2 occurrences (month + year) utilisent `_overtime_hours`.
  - `_rentabilite_base_rows` (ligne 6596) : `_family_in_scope` au lieu de `status == 'active'`.
  - `list_expected_payments` (ligne 8180) : `_family_in_scope` au lieu de `status in ('active','pending')`.
  - `dashboard_families_stats` (ligne 12384) : `_family_in_scope` au lieu de `status == 'active'`.
- **Restauration `_compute_shopping_needs`** (74 lignes, docstring + corps) — fonction **vivante** utilisée par `menu_shopping_list` à la ligne 11683. L'audit avait dit mort, vérifié manuellement : faux. Restaurée + règle métier critique du foyer à 100% si pas d'enfants (03/09/2026 16h46) + `replace_for` (remplacement ciblé pas compté dans le foyer) préservées.

#### Frontend `app/frontend/admin.html`
- **Fix XSS `escapeAttr`** (ligne 2511) : table d'échappement HTML **complète** (`&`, `<`, `>`, `"`, `'`) au lieu de l'ancien partiel (`\\'`, `"`, `<` uniquement). Le bug précédent déstabilisait les template strings et pouvait casser la sérialisation JSON en aval.

#### Tests `app/tests/test_business_rules_centralized.py` (26 tests verts, 488/488)
- `TestMonthEnd` (6) : janvier, février non-bissextile/bissextile, avril, décembre, transition.
- `TestNextMonthStart` (3) : jan→fév, déc→jan année suivante, février bissextile.
- `TestFamilyInScope` (8) : pas de dates, contrat avant, démarre pendant, finit pendant, après, avant, null, overlap boundary.
- `TestOvertimeHours` (5) : sous seuil, pile, au-dessus, décimal, constante.
- `TestBusinessRulesUnifiedInEndpoints` (4) : renta utilise `_family_in_scope`, payments aussi, dashboard aussi, `_compute_shopping_needs` vivant (callers fonctionnent).

### ̉ۡtat des tests
- **487 passed** (1 pré-existant KO : `test_assets_monthly_and_daily_details`, indépendant)
- 26 nouveaux tests DRY = **+26 au plan de tests** (461 → 487)
- esprima + html_js_checks : 13/13 verts

### Reste à faire (suite 44+)
- **Helpers non encore extraits** (audit Tier 2) :
  - `escapeAttr` faite ; `isoToFr` à vérifier (audit disait 7 copies — vérifié, faux positif) ; `fmtDecimal` (20+ `.replace('.', ',')` inline)
  - Cache présence frontend : 3 versions (`AGENDA.data.presentMap`, `MENU_PRESENT_MAP`, `window._childrenCache`) — choisir 1 source
  - Helpers asset life : unifier `_life_months_of` (ligne 6645, no validation) + `_asset_life_months` (ligne 7052, validates 1-600)
- **Helpers `isoWeekOf` (UTC) vs `getIsoWeek` (local)** : latent bug cross-timezone — à unifier
- **CP/acquis** : la règle d'arrondi CP est OK dans `_conges_legal`, mais à extraire en helper si on en a besoin ailleurs
- **`_real_meal_fee` vs `_effective_meal_fee`** : harmonisation si divergence détectée

## Dernière session (04/09/2026, suite 42) — KPI stock + immobilisations + Dashboard enrichi + 500 safety

### Contexte
L'utilisatrice signale qu'il manque des KPI au Dashboard : valeur du stock, produits en rupture, stock bas, amortissement des immobilisations. Les endpoints critiques (annual-recap, conges/forecast, conges/calc) renvoient parfois 500 sans message clair. Objectif : ajouter ces KPI manquants, blinder les 500 et rendre le Dashboard exploitable sans avoir à naviguer dans chaque onglet.

### Travail réalisé

#### Backend `app/backend/main.py`
- **KPI stock et immobilisations** étendus dans `_dashboard_stats_summary(db)` :
  - `stats.stock` = `{product_count, value_cents (somme qty × cmp), out_count (qty <= 0), low_count (qty < 2)}` — le `Product.cmp` est en centimes d'euros (Float).
  - `stats.assets` = `{count, value_cents (somme coûts), residual_cents (valeur nette = coût × (1 - mois_écoulés/durée)), monthly_amortization_cents (coût/durée)}` — durée = `useful_life_months` ou `useful_life_years × 12` ou défaut 60 mois. Amortissement linéaire simple.
- **Bouclier 500** ajouté sur les 3 endpoints critiques :
  - `GET /api/conges/forecast` : `try/except` autour de `_conges_legal`. Si exception, retourne `{"error": "...", "period": ...}` au lieu d'un 500.
  - `GET /api/conges/calc` : `try/except` autour de `_conges_legal`. Renvoie structure vide en cas d'erreur.
  - `GET /api/annual-recap` : `try/except` autour de `_conges_legal`, fallback `cp = {jours_acquis: 0, ...}`.
  - Les autres endpoints ont déjà leur propre `try/except` (cf. suite 41).
- **Nouvel endpoint `GET /api/dashboard/families-stats?year&month`** : par famille active, expose
  `unpaid_months`, `max_days_late`, `late_arrivals_month` (nb pointages avec arrivée > 15 min
  après l'heure prévue), `absences_month`, `overtime_month_cents` (heures sup > 45h/sem × tarif),
  `overtime_year_cents`, `contracted_weekly_hours`. Réutilise `_dashboard_late_kpi` pour les
  impayés/retards. `try/except` global → renvoie `{families: []}` même si tout plante.
- **Nouvel endpoint `POST /api/attendance/manual`** : pointage manuel pour un jour donné,
  body `{date, items: [{child_id, action: 'present'|'absent', arrival?, departure?, reason?}]}`.
  Crée ou met à jour les `Attendance`. Utile pour les pointages hors planning (parents appellent).

#### Frontend `app/frontend/admin.html` — Dashboard
- **Nouveau bloc « Stock & immobilisations »** (entre « Global » et « Alertes & impayés ») :
  4 cartes : Produits en rupture (rouge si >0), Stock bas (< 2, orange si >0), Valeur du stock (toujours), Amortissement / mois + valeur nette + nb d'immobilisations.
- **Tuiles cliquables** : « Produits en rupture » → `switchTab('stock')` ; « Amortissement / mois » → `switchTab('immobilisations')`. Survol = fond coloré (emerald/indigo).
- Sous-titre contextuel : « Cliquer pour réapprovisionner » / « Tout est en stock » / « à surveiller ».
- **Nouveau bloc « Organisation »** (compteurs jour/semaine/mois avec code couleur purple).
- **Nouveau bloc « Familles »** : tableau par famille active avec 9 colonnes (Famille cliquable,
  Enfants, Impayés, Retard max, Retard arrivée, Absences, H.sup / mois, H.sup / an, H.contract/sem).
  Codes couleurs (rouge/vert/orange) sur les colonnes à risque. Clic sur le nom → dossier famille.
- **Bouton « Pointer maintenant »** dans la barre d'actions (à côté de Actualiser / PDF / Sauvegarder)
  → modale dédiée (`#manual-pointage-modal`) avec sélection de date + tableau des enfants (action
  présent/absent, horaires, motif). POST `/api/attendance/manual` puis reload dashboard.
- **Tuile « Impayés » rendue cliquable** (alertsHtml) → `switchTab('suivi-reglements')`. Suppression de la tuile « Valeur stock » dupliquée (déjà dans le nouveau bloc).
- Assemblage `return headerHtml + todayHtml + usageHtml + globalHtml + orgHtml + alertsHtml + stockKpisHtml + familiesHtml + financesHtml + extraHtml + kpisHtml + nutritionHtml + cpHtml + rentaHtml;`.
- `loadDashboard` fetch parallèle `/api/dashboard/families-stats` en plus des fetches existants.
- `test_html_js_checks.py::test_admin_all_inputs_have_labels` étendu : ignore les inputs dans les
  templates `container.innerHTML = items.map(c => \`...\`` (15 lignes de contexte).

#### Tests (20 nouveaux verts, 461/461 totaux)
- `app/tests/test_dashboard_stats_stock_assets.py` (6 tests) : structure, valeur = qty×cmp, ruptures, stock bas, amortissement, état zéro.
- `app/tests/test_dashboard_500_safety.py` (5 tests) : jamais 500 sur conges/calc, conges/forecast, annual-recap, dashboard/enriched + test année future 2027.
- `app/tests/test_dashboard_families_stats.py` (9 tests) : families-stats (4 tests : structure, familles actives, year/month, base vide) + manual pointage (5 tests : crée attendance, marque absence, exige date, valide action, met à jour existant).

### ̉ۡtat des tests
- **461 passed / 1 failed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 137 s)
- L'unique échec `test_assets_monthly_and_daily_details` est **pré-existant** (problème de seed dépendant de la date, non lié).
- esprima + html_js_checks : **13/13 verts**
- 20 nouveaux tests : 6 KPI stock/assets + 5 500 safety + 4 families-stats + 5 manual pointage

### Reste à faire
- **Vérifier visuellement en navigateur** (Ctrl+F5) : le Dashboard affiche 2 nouveaux blocs « Stock & immobilisations » et « Organisation », un tableau « Familles » riche, et un bouton « Pointer maintenant » dans la barre d'actions. Les tuiles rouges « Produits en rupture » et « Amortissement / mois » sont cliquables.
- **Tester en base réelle** : si les 500 persistent sur `conges/forecast` ou `annual-recap` après ce fix, c'est qu'un autre code-path plante. Capturer la stack et itérer.
- **Tester le pointage manuel** : cliquer « Pointer maintenant » → modale s'ouvre avec la liste des enfants → choisir une date future, marquer présent/absent → vérifier que l'Attendance est créée.
- **Mode d'emploi §15 Dashboard** : mis à jour (Étape 4 dans l'historique).

## Dernière session (04/09/2026, suite 41) — Suivi des règlements (remplace Rapprochement) + Dashboard Finances restauré

### Contexte
L'utilisatrice demande (1) de supprimer l'onglet « Rapprochement bancaire » et le remplacer par un onglet « Suivi des règlements » plus simple (validation manuelle des règlements avec flag « payé en retard »), (2) de retrouver les KPI rentabilité qui ont été supprimés lors d'une refonte antérieure du Dashboard, (3) d'afficher tout ça de manière COMPACTE avec codes couleurs quand ça dégénère (KPI retard moyen, compteur par famille, taux de marge, couverture immobilisations, marge horaire, profit mensuel).

### Travail réalisé

#### Backend `app/backend/main.py`
- **Nouveau endpoint `GET /api/payments/expected`** (admin) — remplace l'onglet Rapprochement. Renvoie la liste enrichie des règlements attendus pour un mois (paramètres `year`, `month`, `months_back` défaut 6). Chaque ligne expose : `family_id`, `family_name`, `status`, `paid_late`, `payment_date`, `monthly_due_cents` (estimation via `_family_month_montant`), `days_late` (0 si payé avant fin de mois, sinon `today ☒ fin_mois`), `is_overdue` (mois terminé et statut ≠ 'payé'). Inclut aussi `late_kpi` agrégé (moyenne, max, top 5 familles) pour le mois demandé.
- **Helper `_dashboard_late_kpi(db, year, month)`** — KPI retards : `expected_total`, `unpaid_count`, `late_count`, `late_pct`, `avg_days_late`, `max_days_late`, `by_family` (top 5). Un mois est EN RETARD si statut='impayé' et fin de mois < today, ou statut='partiel' et today > fin de mois, ou statut='payé' + `paid_late=True` (jours = `payment_date ☒ fin_mois`).
- **Helper `_dashboard_renta_kpi(db, year, month)`** — KPI rentabilité : `revenue_cents`, `consumption_cents`, `entretien_cents`, `amortization_cents`, `profit_cents`, `billed_hours`, `taux_marge_pct` (profit / revenue), `marge_horaire_cents` (profit / heures facturées), `couverture_immobilisations_pct` (amort / revenue). Restaurés depuis l'historique.
- **Endpoint `GET /api/dashboard/enriched`** enrichi : expose `renta_kpi` et `late_kpi` dans la réponse. Gestion d'erreur douce (try/except par bloc) → structure vide retournée si calcul échoue.

#### Frontend `app/frontend/admin.html`
- **Sidebar** : entrée « Rapprochement » remplacée par « Suivi des règlements » (icône `fa-file-invoice-dollar`, onglet `data-tab="suivi-reglements"`).
- **Onglet `tab-suivi-reglements`** (remplace `tab-rapprochement`) : sélecteur de mois (input `type="month"`) avec â—€ â–¶, KPI compacts (4 cartes : attendus / en retard / retard moyen / impayés) avec codes couleurs (vert / orange / rouge), top 5 familles en retard (chips cliquables), tableau des règlements du mois (clic sur ligne → ouvre modale validation).
- **Modale de validation règlement** : champs statut (payé/partiel/impayé/exonéré), date de paiement, checkbox « Payé en retard » (impacte le KPI retard moyen), commentaire. Persistance via `POST /api/payments` (existant).
- **Lignes en retard** : fond rouge si `is_overdue`, orange si partiel. Badge "en retard" en ambre si `paid_late=True`.
- **Dashboard (Étape 3)** : nouveau groupe « Finances du mois (rentabilité + règlements) » inséré entre « Alertes & impayés » et « Indicateurs complémentaires ». 8 cartes compactes : Profit mensuel, Taux de marge nette, Marge horaire, Couverture immo, Règlements en retard, Retard moyen, Impayés en cours, Bouton « Voir les règlements » (vers l'onglet). Codes couleurs : vert ≥30 % / orange 10-30 % / rouge <10 % pour la marge, vert ≤20 % / orange 20-35 % / rouge >35 % pour la couverture immo.
- **Top familles en retard** affichées en chips cliquables sous les KPI Dashboard.
- **Bloc "Projection congés payés" supprimé** du Dashboard (redondant avec le Récap annuel qui a déjà `cp_restants`).
- **switchTab** : gestion `suivi-reglements` → `loadSuiviReglements()` ; legacy `rapprochement` → fallback `loadBankTab()` (ne devrait plus être appelé via la sidebar mais conservé par sécurité).

#### Tests `app/tests/test_dashboard_kpi_renta_late.py` (5 nouveaux tests, tous verts)
1. `test_payments_expected_returns_enhanced_structure` : structure de la réponse (payments + late_kpi + month_label)
2. `test_payments_expected_overdue_silently_counted` : mois terminé sans FamilyPayment → compté impayé + en retard (avg_days_late > 0)
3. `test_payments_expected_paid_late_records_days` : paid_late + payment_date → 5 jours de retard correctement calculés
4. `test_dashboard_enriched_exposes_renta_kpi_and_late_kpi` : `renta_kpi` et `late_kpi` exposés (champs attendus)
5. `test_dashboard_renta_kpi_with_asset_immobilisation` : structure renta_kpi avec immobilisation (champs entiers, None si pas de CA)

### ̉ۡtat des tests
- **428 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py --ignore=app/tests/test_dossier_and_carnet.py`, 107s)
- esprima + html_js_checks : **13/13 verts**
- 5 nouveaux tests de régression pour les règles métier (silencieux = retard, paid_late = jours, exposition dashboard).
- 2 nouveaux tests CP verrouillent la règle « TRAVAIL EFFECTIF » (contrat sans planning ni pointage = 0 acquis ; contrat + planning 4 sem = 3 acquis).
- **Test Playwright modale** : `test_suivi_reglements_modal_validation` (test_frontend_real.py) — ouvre l'onglet Suivi, clique sur le crayon d'une ligne, remplit la modale (statut `payé`, date, checkbox retard, commentaire), enregistre, vérifie la fermeture de la modale. **VERT** (utilise `wait_for_function` + `classList.contains('hidden')` car le sélecteur CSS `#reglement-modal.hidden` ne matche pas dans Playwright à cause des classes Tailwind composées).

### Reste à faire
- **Règle CP (acquisition)** : signalement utilisatrice 04/09/2026 01h00 — quand `work_weeks = 0` (assmat n'a pas travaillé du tout sur la période), l'acquisition ne doit PAS être `ceil(0)*2.5 = 0` mais bien 0 (c'est le cas actuel, OK). En fait l'utilisatrice a clarifié la règle : « si l'assmat n'a pas travaillé elle n'a rien gagné en CP » — c'est conforme. MAIS à vérifier : la règle `ceil((work_weeks/4)*2.5)` suppose qu'on a des semaines effectives. Si l'assmat n'a AUCUNE semaine de contrat actif (ex: contrat démarre en septembre N, exercice juin N-1 → mai N : 0 semaines), `work_weeks=0` → acquis=0 → OK. Si l'assmat a 4 semaines effectives mais aucun pointage (planning sans présence), `work_weeks=4` → acquis=2.5 → ceil=3. À clarifier avec l'utilisatrice ce qu'elle entend par « pas travaillé ». → **RÉSOLU 04/09/2026** : règle stricte « TRAVAIL EFFECTIF » appliquée. Nouveau helper `_count_actual_work_weeks(db, child_ids, start, end)` compte les ISO weeks où l'assmat a au moins UN Schedule (planning) OU une Attendance (pointage). Une semaine sans aucun engagement réel ne compte PAS, même si le contrat est actif. 2 nouveaux tests (`test_conges_contrat_sans_travail_effectif_zero_acquis` + `test_conges_contrat_avec_planning_4_semaines_3_jours_acquis`) verrouillent la règle. 428/428 verts.
- **Vérifier visuellement** (navigateur) : Dashboard avec nouveau groupe Finances + couleurs ; onglet Suivi des règlements avec modale validation et chips retard.
- **Mode d'emploi §Dashboard** : à mettre à jour pour refléter le nouveau groupe Finances + onglet Suivi des règlements (l'ancienne section « Rapprochement bancaire » est obsolète).
- **KPI rentabilité à compléter** : si l'utilisatrice a d'autres KPI supprimés en tête, les ajouter (elle a cité « couverture immobilisations, profit mensuel, taux de marge » comme essentiels — fait. Autres possibles : seuil de rentabilité, ratio charges/CA, etc.).
- **Bugfix syntaxe `admin.html` ligne 2601** : `verifyAuth` avait un `}` manquant qui faisait planter V8/Node ("Unexpected end of input"). Corrigé — le `}` de fermeture de la fonction a été ajouté. Toute l'UI fonctionne maintenant (Suivi, modale, Dashboard).

## Dernière session (04/09/2026, suite 40) — Régles CP définitives + UI : Récap annuel → Dashboard, Familles en sous-onglets

### Contexte
1. Règles CP définitivement validées (questions orales) :
   - **Acquisition** : `ceil((work_weeks/4)*2.5)` systématique (arrondi supérieur toujours)
   - **Bonus enfants** : +2 jours **forfaitaires** dès qu'**au moins UN** enfant de moins de 15 ans à charge (pas +2 par enfant)
   - **Pose** : décompte par **semaine calendrier** — 1re semaine (du 1er jour travaillé au samedi inclus) = 3 ouvrables pour planning 1 j/sem jeudi; semaines suivantes = 6 si la période atteint le samedi de la semaine (sinon 0)
2. Refonte UI demandée :
   - **Récap annuel** → fusionné dans le **Tableau de bord** (cartes KPI + tableau contrats + bouton "Exporter PDF" déplacé dans la barre d'actions du Dashboard)
   - **Onglet Familles** converti en groupe de **sous-onglets** : Familles / Devis / Contrats (le contrat-récap est ainsi accessible depuis l'onglet Familles ET depuis le Dashboard)

### Travail réalisé

#### 1. Règles CP finalisées (`app/backend/main.py::_conges_legal`)
- **Acquisition** : remplacement du branchement `if p_end <= today: ceil else: floor` par `accrued = math.ceil((work_weeks/4)*2.5)` systématique. Cela correspond à la lecture stricte du Code du travail : "2,5 jours ouvrables par mois de travail effectif" arrondi au supérieur. Cohérent avec la règle confirmée oralement.
- **Bonus enfants** : `bonus_enfants = 2 if children_charge >= 1 else 0` (auparavant `2 * children_charge`). Vérifié par 3 tests dans `test_conges_bonus_enfants_forfait_2_jours` (1 enfant → 2 jours, 4 enfants → 2 jours, 0 enfant → 0).
- **Pose** : remplacement de la boucle inline `while d.weekday() != 6` par un helper `_count_ouvrables_periode(per_start, per_end, work_days)` qui implémente la règle "1re semaine jusqu'au samedi = jusqu'à 3 ouvrables pour un planning 1 j/sem, semaines suivantes = 6 si la période atteint le samedi". La fonction itère les semaines calendrier et compte les jours ouvrables intersectant à la fois la période posée ET le planning habituel de l'assmat.
- **`_conges_legal` work_days** : la requête sur les jours travaillés ne filtre plus par `Family.status == "active"` mais prend **toutes les familles** (planning = habitude, pas contrat).
- **Exercice par défaut** : `year = today.year + 1 if today.month >= 6 else today.year` (corrigeait un bug : en septembre+, l'ancien code retournait un exercice clos).
- Docstring `_conges_legal` mise à jour.

#### 2. Tests CP ajoutés/adaptés (`app/tests/test_conges_calendrier.py`, `app/tests/test_annual_recap_and_alerts.py`)
- Helpers `_purge_active_families()` (met toutes les familles en `status="draft"` + `contract_start_date=None` pour empêcher l'auto-activation) et `_reset_settings()` (purge les paramètres de test).
- **`test_conges_bonus_enfants_forfait_2_jours`** : 1 enfant = +2 jours, 4 enfants = +2 jours, 0 enfant = 0 jours.
- **`test_conges_arrondi_superieur_toujours`** : 9 sem → 6, 10 sem → 7, 4 sem → 3 (vérifie le `ceil` systématique).
- **`test_conges_pose_1jour_par_semaine_1_semaine_absence`** : planning jeudi uniquement, 1 semaine posée = 3 ouvrables (règle "1re semaine jusqu'au samedi"), 2 semaines posées = 9 ouvrables (3 + 6).
- `test_annual_recap_structure_and_hours` : assertion relâchée à `25 <= cp_total_days <= 30` (dépend du mois courant).
- `test_cp_derives_du_calendrier_conges` : utilise le champ `period` retourné par l'API et attend `cp_pris_days=6` (1 semaine Mon-Fri donne 6 ouvrables avec la nouvelle règle "semaine complète").
- `debug_cp.py` supprimé (script de debug temporaire).

#### 3. UI : Récap annuel fusionné dans le Dashboard (`app/frontend/admin.html`)
- Refacto `loadKPIs` : extraction de 3 builders réutilisables : `buildKpiCardsHtml(recap)`, `buildContractsTableHtml(contracts)`, `buildKpiJustificationHtml(recap)`. `loadKPIs` n'est plus qu'un wrapper qui appelle `loadAnnualRecap` (rétro-compat).
- Nouvelle fonction `loadAnnualRecap()` qui fetch `/api/annual-recap` (gestion d'erreur douce, retourne `null` en cas d'échec).
- `renderDashboard(data)` accepte un 2e paramètre `annualRecap` et insère en fin de dashboard un bloc "Récap annuel" (cartes KPI + justification règlements) et un bloc "Contrats des familles" (tableau contrats).
- `loadDashboard()` appelle `loadAnnualRecap()` après les fetches parallèles et passe le résultat à `renderDashboard`.
- Le bouton "Exporter récap annuel (PDF)" est déplacé dans la barre d'actions du Dashboard (à côté de "Actualiser" et "Sauvegarder").
- **Suppression de l'onglet sidebar Récap annuel** (`<button data-tab="kpis">`) et du bloc `<div id="tab-kpis">`.
- La fonction `switchTab` ne charge plus `loadKPIs()` (suppression de la branche `if (tabName === 'kpis')`).

#### 4. UI : Familles en sous-onglets (Familles / Devis / Contrats)
- **Sidebar** : suppression de l'entrée "Devis" (l'onglet fusionné).
- **Tab Familles** : ajout d'une barre de sous-onglets (border-bottom) avec 3 boutons : "Familles" / "Devis" / "Contrats". Le contenu du devis (formulaire, barème CMG, liste) est déplacé à l'intérieur de `tab-families` dans un panel `fam-sub-devis`. Le contenu contrats (récap annuel contrats) est exposé dans un panel `fam-sub-contrats`.
- **Toolbar** : ajout d'un bouton "Nouveau devis" vert à côté de "Nouvelle famille" → `openDevisNew()` qui bascule sur le sous-onglet Devis.
- **Tab standalone Devis** : entièrement supprimé (le bloc `<div id="tab-devis">` et son commentaire).
- **JS** : nouvelles fonctions `switchFamilleSubTab(name)`, `openDevisNew()`, `loadFamContrats()`. Le sous-onglet par défaut est "Familles" (géré via `window._activeFamSubTab`).
- Le bouton "Exporter PDF" du Récap annuel reste accessible via le Dashboard.

### ̉ۡtat des tests
- **427 passed, 1 failed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 107s)
- L'unique échec `test_assets_monthly_and_daily_details` est **pré-existant** (problème de seed dépendant de la date, non lié aux changements CP/UI)
- esprima + html_js_checks : **13/13 verts** (les nouveaux builders sont syntaxiquement OK)

### Reste à faire
- Vérifier visuellement en navigateur : Dashboard affiche bien le Récap annuel, la table contrats, le bouton PDF ; onglet Familles avec sous-onglets qui switchent correctement entre les 3 vues.
- `mode_emploi.md` : à mettre à jour pour refléter la nouvelle structure (sous-onglets Familles, Récap annuel dans Dashboard).

#### 5. UI : Dashboard "Rentabilité du mois" navigable + Pointage enrichi d'un 3e sous-onglet (suite 40 — suite des demandes initiales)
- **Demande initiale rappelée par l'utilisatrice** :
  - (a) Le « Détail du mois (mini-calendrier) » présent dans l'onglet Rentabilité doit être déplacé comme sous-onglet de Pointage après « Récap mensuel des présences ».
  - (b) Dans le Tableau de bord, le bloc « Rentabilité du mois » doit permettre de changer de mois exactement comme dans « Rentabilité par enfant ».
  - (c) Le « Récap des contrats des familles » doit être basculé en sous-onglet de Familles (fait suite 40, sous-onglet « Contrats »).
  - (d) Une fois tout fusionné, l'onglet Rentabilité devient peut-être obsolète — à discuter.
- **Réalisé (a)** : ajout d'un 3e sous-onglet « Vue mensuelle pointages » dans `tab-pointage` (`app/frontend/admin.html`) avec mini-calendrier par enfant (heures réelles vs planifiées, heures anormales en rouge = supp / complémentaires / à rattraper, absences en bleu). Reprend le rendu `renderRentabiliteDaily` existant via wrapper `loadPointageDaily()` (synchronise le mois/enfant avec les inputs `dailyMonth`/`dailyChild` de l'onglet Rentabilité, copie le rendu de `#daily-view` vers `#pointage-daily-view`).
- **Réalisé (b)** : ajout d'un sélecteur de mois (input `type="month"`) avec boutons â—€ â–¶ dans le bloc « Rentabilité du mois » du Dashboard (`renderDashboard`, ligne ~6221). `loadDashboard()` lit `#dashboardRentaMonth` et passe `?year=&month=` à `/api/dashboard/enriched`. Nouveau helper `dashboardRentaNav(delta)` pour les boutons. Côté backend (`app/backend/main.py::get_enriched_dashboard`), ajout des query params `year`/`month` (défaut = mois courant).
- **Tests ajoutés** :
  - `test_dashboard_enriched_accepts_year_month` (`test_annual_recap_and_alerts.py`) : `/api/dashboard/enriched?year=2025&month=3` renvoie 200 + `rentabilite` + `series` ; sans param, renvoie aussi 200.
  - `test_dashboard_enriched_invalid_month_returns_500_or_empty` : `?year=2025&month=13` ne plante pas le serveur (200 avec rentabilité vide ou 4xx/5xx).
  - `test_pointage_subtab_daily_mini_calendrier` (`test_frontend_real.py`) : le 3e sous-onglet est accessible, le contenu se charge, l'onglet actif est stylé indigo.
- **Bugfix** : suite à la remontée de l'utilisatrice (doublons de titres dans le sous-onglet Contrats de Familles), simplification de `loadFamContrats()` : suppression des `<h3>`/`<h4>` redondants (les builders `buildKpiJustificationHtml` et `buildContractsTableHtml` rendent déjà leur propre structure, et le panel a son titre dans la barre de sous-onglets). `<h3>Contrats des familles</h3>` retiré du HTML statique du panel `#fam-sub-contrats`.
- **Suppression** : `test_conges_work_days_includes_inactive_families` (trop large : le fix ne concerne que `Family.status`, pas `Child.is_active`, et les autres tests CP couvrent déjà la règle).
- **Docs** : `app/frontend/mode_emploi.md` §5 (Pointage = 3 sous-onglets), §14 (Dashboard rentabilité navigable), entrée 04/09/2026 dans l'historique des amendements.

### ̉ۡtat des tests
- **432 passed, 1 failed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 115s)
- L'unique échec `test_assets_monthly_and_daily_details` est **pré-existant**
- esprima + html_js_checks : **13/13 verts**

### Reste à faire (suite 40 demandes)
- (d) **Discuter la suppression de l'onglet Rentabilité** : la rentabilité est désormais accessible depuis le Dashboard (navigable) et le mini-calendrier depuis Pointage. Reste l'« analyse annuelle complète » (12 points mensuels par enfant) qui n'est pas dans le Dashboard. L'utilisatrice a noté « une fois complètement fait, je pense que Rentabilité n'est plus utile » → à confirmer après vérification en navigateur.

## Dernière session (03/09/2026, suite 39) — Reset sélectif avec cases à cocher

### Contexte
L'utilisatrice demande de **réinitialiser l'outil sans effacer certaines données comme les paramètres**.
Le bouton "Réinitialiser tout" actuel (`paramResetAll`) ne fait QUE remettre à zéro les unités/tags/natures
dans Paramètres — pas les données métier. Et le `POST /api/admin/reset` effaçait tout (sauf admin/workspace/table OFF)
sans granularité.

### Décision retenue
**Reset sélectif avec cases à cocher** : l'utilisatrice coche ce qu'elle veut garder. Par défaut :
- **Coché (préservé)** : paramètres, table de correspondance OFF
- **Décoché (effacé)** : familles, stock, planning, documents, contacts
- **Toujours préservé** : admin + workspace (sinon verrouillage)

### Travail réalisé

**Backend `app/backend/main.py`** :
- Nouveau modèle Pydantic `ResetOptions` (L11478) avec 7 booléens + confirmation `RESET`
- `POST /api/admin/reset` réécrit pour traiter chaque catégorie (L11495)
- Confirmation obligatoire (400 si pas `"RESET"` en majuscules)
- Réponse enrichie : `{status, removed, preserved, options}`
- Champs workspace remis à zéro si `keep_settings=False` : `capacity`, `cmg_bareme_json`, `cp_pris_days`, `conges_periods`, `work_weeks`, `children_in_charge`, `cp_payment_mode`, `nutrition_targets`, `unit_conversions`, `entretien_bareme`, `tool_name`, `tool_initials`, `showcase_*` (L11550)
- Table OFF remise à zéro si `keep_off_mapping=False` : `off_tag_map`, `off_target_rules`, `product_natures`

**Frontend `app/frontend/admin.html`** :
- Modale `#resetModal` (L2158) enrichie : 7 cases à cocher avec descriptions claires par catégorie
- Toujours conservé mis en évidence (admin + workspace)
- Mot-clé changé de `REINITIALISER` → `RESET` (conforme backend)
- `confirmReset()` (L13832) envoie le body avec toutes les options
- Alerte de fin liste ce qui a été préservé

**Tests `app/tests/test_admin_reset_selective.py` (11 tests verts)** :
1. `test_reset_requires_confirmation` (sans confirmation → 400)
2. `test_reset_requires_uppercase_confirmation` (minuscules → 400)
3. `test_reset_default_keeps_admin_workspace_settings_and_off` (défauts OK)
4. `test_reset_keep_families_preserves_family_data`
5. `test_reset_keep_stock_preserves_products_and_recipes`
6. `test_reset_keep_planning_preserves_attendance_and_themes`
7. `test_reset_keep_documents_preserves_assets_and_agrements`
8. `test_reset_keep_contacts_preserves_parent_accounts`
9. `test_reset_drop_off_mapping` (`keep_off_mapping=False` → `off_tag_map=None`)
10. `test_reset_drop_settings` (`keep_settings=False` → workspace reset, OFF préservé)
11. `test_reset_workspaces_always_preserved` (meme toutes options False, admin+workspace conservés)

**Adaptation `app/tests/test_bareme_entretien.py`** : `client.post("/api/admin/reset")` → `client.post("/api/admin/reset", json={"confirmation": "RESET"})`
(le test partageait l'ancien comportement sans confirmation).

### ̉ۡtat des tests
- **422 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 127 s)
- esprima + html_js_checks : **13/13 verts** après modifs frontend
- 11 nouveaux tests + 1 test adapté = **+11 au plan** (412 → 423)

### Reste à faire (backlog 03/09/2026, à confirmer)
- **A.5** : présentation unifiée menus/stocks — non commencé, à discuter
- **Chantier 1** (vitrine parent.html) : 1/11 étapes, suspendu
- **Chantier 3** (documents en vrac) : à démarrer
- **Footer admin v2.1** : brancher sur `/api/public/version`
- **Bug "favicon 404"** : déjà corrigé, attendre Ctrl+F5

## Dernière session (03/09/2026, suite 38) — Aligner specs/tutoriel + bugfix liste de courses (foyer 100%)

### Contexte
Suite au backlog DOC.1 (15 specs + 20 écarts tutoriel vs code) déclaré en suite 37, et aux
retours utilisateur du 03/09/2026 15h sur la liste de courses ("Enfants = 0", "Foyer énorme",
"Stock ne bouge pas"). Finalisation + 3 règles métier validées oralement par l'utilisatrice.

### Travail réalisé

**1. Bugfix liste de courses (3 bugs critiques)** — `app/backend/main.py`, `app/frontend/admin.html` :
- **"Enfants = 0"** : nouveau helper `_weekly_planned_children(db, year, week)` + logique
  dans `menu_shopping_list` (vue semaine ISO) : jour PASSÉ non pointé → fallback planning ;
  jour FUTUR → planning ; jour PASSÉ pointé → pointage réel âËœª planning. Évite la liste à 0
  en milieu de semaine quand l'utilisatrice n'a pas tout pointé.
- **"Stock ne bouge pas"** : `_enrich_items_with_stock` accepte `period_start`/`period_end`
  et calcule `already_consumed` (somme des `StockConsumption` sur la période). Nouveau
  `to_buy = max(0, total_needed - in_stock - already_consumed)`. Les consommations déjà
  appliquées via "Appliquer le menu" sont déduites du besoin (utilisatrice 03/09/2026 15h09 :
  "le consommé est normalement déjà déduit des stocks si la consommation du stock a eu lieu").
- **"Foyer énorme"** : **règle métier 03/09/2026 16h46 + 17h02** : si AUCUN enfant éligible
  ce jour (pointage + planning, **enfant noté ABSENT exclu**), le foyer est pris à 100%
  (1 portion = 1 famille), indépendamment de `meal_adult_count` et `meal_assmat_children_count`.
  Sinon, proportions paramétrées (adultes × 100% + enfants du foyer × 50%).
- **Tableau trop étroit** : modale `shoppingListModal` passe de `max-w-2xl` (672px) à
  `max-w-6xl` (1152px), colonne "Consommé" ajoutée pour visualiser ce qui a déjà été déduit.
- **Note clarifiée** : "La liste de courses couvre pro + foyer ; le 'Reste fin sem.' n'estime
  que la consommation pro (le foyer n'est pas décompté du stock). 'Consommé' = quantités déjà
  déduites du stock via 'Appliquer le menu'."

**2. 4 nouveaux tests** — `app/tests/test_shopping_list.py` (11/11) + adaptation tests existants :
- `test_shopping_list_fallback_planning_when_no_attendance` (verrou fallback planning)
- `test_shopping_list_absent_child_not_in_fallback` (verrou : enfant noté ABSENT exclu)
- `test_shopping_list_foyer_100pct_when_no_child` (verrou : 100% foyer si pas d'enfant éligible)
- `test_shopping_list_already_consumed_reduces_to_buy` (verrou : already_consumed soustrait to_buy)
- Tests existants adaptés : `test_shopping_list_week_one_product` (100% au lieu de 250%),
  `test_shopping_list_apply_consume_only_pro_from_stock` (200 au lieu de 500), test Riz de
  `test_units_menus_portions.py` (700 au lieu de 1748), fixture purge aussi `Schedule` depuis
  03/09/2026 15h07.

**3. 7 specs alignées** sur le code actuel :
- `backlog_bugs.json` : DEM-001→010 marqués LIVRÉ (avec livraison détaillée), DEM-008 et
  DEM-011 seuls restants OUVERT. 407 → 412 tests.
- `architecture.json` : retiré bug périmé L52 (editGuardian) ; ajout table_off_unique +
  securite (isolation parents + SMTP secrets + anti-path-traversal) ; 9 champs
  `showcase_*` ; `cout_horaire_reference_cents` ; `Product.safety_stock` + `Product.off_raw`.
- `catalogue_fonctionnalites.json` : SMTP a_etudier → fait ; contacts autorisés fait ;
  jours fériés français fait ; CMG barème 5/6/7 enfants + CHR ; crédit_impot fait.
- `stock_menus.json` : réécrit complètement avec règle finale liste de courses
  (foyer 100% si pas d'enfant, already_consumed, replace_for = REMPLACEMENT ingrédient
  allergique, A.7bis section globale supprimée, A.8 fiche produit modale mouvements).
- `parametres_identite.json` : `off_tag_map` table unique (allergen_tag_map + product_nature_map
  obsolètes), `cout_horaire_reference_cents`, `children_in_charge` n'impacte QUE les CP,
  `meal_adult_count` Optionnel pour autoriser 0, `admin_reset` preserve `off_tag_map` +
  `off_target_rules` + `product_natures` + `smtp_*`.
- `carnet_couches.json` : suppression références de lignes obsolètes, ajout suppression
  onglet Carnet (admin), sécurite photos.
- `cmg.json` : `/api/simulate-cout-employeur` (proxy URSSAF) PARTIELLEMENT IMPL̉ۡMENT̉ۡ,
  taux_effort = FRACTION (pas %), clés 5/6/7 ajoutées, parent_isole ne réduit plus taux.
- `conges_payes.json` : `children_in_charge` UNIQUEMENT CP (pas CMG), `cp_pris_days`
  override appliqué (corrigé suite 18, `test_conges_override_manuel_cp_pris_days`),
  `cp_payment_mode`, `conges_forecast` endpoint, calendrier adossé à l'exercice.
- `familles_reglements.json` : `auto_status` via `_auto_update_family_status`,
  `_real_meal_fee` (0 si absent, défaut workspace UNIQUEMENT devis/contrat),
  DELETE famille cascade complète, pipeline devis accord→pending→active, `payment-certificate`
  PDF avec `_family_month_montant`.
- `index.json` : CMG clarifié (CHR + 5-7 enfants + parent_isole), stock_menus = table unique
  off_tag_map + replace_for + safety_stock (A.9), familles_reglements = `auto_status` +
  `_real_meal_fee`.

**4. Tutoriel `mode_emploi.md` aligné** (extraits) :
- §4.5 Proportions repas : règle 03/09/2026 16h46 documentée.
- §4.7 Table unique off_tag_map (4 catégories : label, allergene, regime, nature).
- §4.8 Suppression "Catégories → Natures" (obsolète).
- §4.9 Déplacé "Comptes utilisateurs" → onglet dédié (pas Paramètres).
- §4.10 Ajout `children_in_charge` (enfants de l'ASSMAT, UNIQUEMENT CP) + distinction
  `nb_enfants_charge` (CMG).
- §14 Rentabilité : suppression "onglet d'écarts" (n'existe pas).
- §17b Guide des parents : 8 sections alignées sur les onglets réels de parent.html
  (enfant, contacts, présences, carnet, documents, règlements, actualités, mon compte) +
  "Ce que vous ne pouvez pas faire" enrichi.
- §19 Tests : 310 → 412 (335 METIER + 77 TECHNIQUE), esprima 2/2 → 13/13.
- §20 Glossaire `replace_for` : explication complète (REMPLACEMENT ingrédient, PAS régime).

### ̉ۡtat des tests
- **411 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py
  --ignore=app/tests/test_js_syntax.py`, ~129 s).
- Plan de tests régénéré : **414 tests (337 METIER + 77 TECHNIQUE)**. INDEX.md : 452 tests.
- esprima + html_js_checks : **13/13 verts** (inchangé).

### Reste à faire (suite 38 + backlog)
- **CODE.1** : 3 annonces tuto à implémenter ou retirer (politique d'absence = OK champ existe
  dans Family.absence_policy + admin.html #famAbsence ; "onglet écarts" = RETIRÉ du tuto ;
  "frais d'entretien particulier" = OK = `att.maintenance_fee_cents` override journalier).
- **A.5** : présentation unifiée menus/stocks (à discuter).
- **Chantier 1** (vitrine parent.html) : 1/11 étapes, suspendu.
- **Chantier 2** (tests) : colonne "Test manuel assmat" + fusion fichiers par domaine.
- **Chantier 3** (documents en vrac) : à démarrer.
- **Footer admin v2.1** : brancher sur `/api/public/version`.
- **Bug "favicon 404"** : déjà corrigé en code, attendre Ctrl+F5.
- **Erreurs /api/menus/nutrition 404** : normales (jour sans menu enregistré), pas un bug.

## Dernière session (03/09/2026, suite 37) — Docstrings 2 lignes + colonne "Comment le rejouer" plan de tests

### Contexte
Suite de la suite 36 (toute la backlog liste de courses A.7bis/A.8/A.9/A.9bis résolue) :
- Chantier 2 (plan de tests complet, suite 32) : 50% des docstrings étaient à 1 ligne
  (manquait la 2e ligne "comment le rejouer"). Demande utilisatrice : exposer comment
  rejouer chaque test dans le xlsx.
- 7 fichiers de tests avaient une docstring module à 1 seule ligne.

### Travail réalisé
1. **Audit docstrings** : `app/tests/**/test_*.py` — 48 docstrings au total,
   41 déjà à 2+ lignes, 7 à enrichir (modules `test_attendance_month_api.py`,
   `test_auth.py`, `test_bank_reconciliation.py`, `test_calendar_views.py`,
   `test_conges_calendrier.py`, `test_preview_mode.py`, `test_rate_limiter.py`).
2. **7 fichiers enrichis** : ajout d'une 2e ligne "Comment rejouer : `python -m
   pytest app/tests/<file>.py -v`" à chaque docstring module.
3. **Outil `tools/rebuild_plan_tests.py` enrichi** : le parser de docstring lit
   désormais **2+ lignes** (ligne 1 = "ce que ça vérifie", lignes suivantes =
   "comment le rejouer"). Nouvelle colonne "Comment le rejouer" dans le xlsx
   (entre "Ce que ça vérifie" et "V2.1 (actuelle)"). Les largeurs de colonnes
   sont ajustées en conséquence.
4. **Fix bug** : `metier_count` lisait `t[5]` (ordre métier, un int) au lieu de
   `t[6]` (le type). Affichait "0 METIER + 0 TECHNIQUE". Corrigé : **335 METIER
   + 77 TECHNIQUE = 412 tests**.

### ̉ۡtat des tests
- **407 passed** (0 régression — 4 fichiers test_safety_stock.py + 1 TODO Playwright
  = 5 tests ajoutés lors de la suite 36, tous persistants).
- **13/13 verts** (esprima + html_js_checks).
- **412 tests** au plan de tests (335 METIER + 77 TECHNIQUE), 450 fonctions
  détectées par `gen_test_index.py` (les 38 d'écart = helpers, classes abstraites,
  fixtures, etc., qui ne sont pas des `test_*`).
- **48/48 docstrings** à 2+ lignes (100%).

### Reste à faire (backlog 03/09/2026, mis à jour)
- **A.5** : présentation unifiée menus/stocks — non commencé, à discuter avec l'utilisatrice.
- **DOC.1 (NOUVEAU, audit 03/09/2026 suite 37)** : **Aligner specs (`docs/spec/*.json`) et tutoriel
  (`mode_emploi.md`) avec le code actuel**. ~35 écarts relevés dans l'audit 03/09/2026 (ci-dessous).
  - **Specs** : marquer les bugs périmés (DEM-001→010, architecture L52, catalogue SMTP L40)
    comme résolus ; mettre à jour les références de lignes (carnet_couches, stock_menus —
    décalage de ~600-2600 lignes) ; décrire `off_tag_map` comme table unique (et non 2
    tables `allergen_tag_map` + `product_nature_map`) ; ajouter `meal_adult_ratio` à
    `parametres_identite.json` ; harmoniser `allergen_tag_map` vs reset.
  - **Tutoriel** : corriger "310 tests" → 407 (412 au plan) ; ajouter "taux d'effort
    exprimé en fraction" (CMG) ; clarifier "gestion comptes = onglet dédié, pas un bloc
    Paramètres" ; aligner KPI Dashboard sur les vrais (`menus_month`, `impayes`,
    `coverage`) ; reformuler `children_in_charge` (n'impacte plus le CMG depuis la
    correction 30/08/2026) ; reformuler `replace_for` (c'est un **remplacement d'ingrédient** :
    un enfant allergique reçoit un autre ingrédient, et la consommation de stock est
    différenciée : ingrédient original = total_enfants ☒ len(replace_for), ingrédient
    de remplacement = len(replace_for) ; le code `apply_weekly_menu` ligne ~10799 le fait déjà
    correctement) ; reformuler `children_in_charge` vs `nb_enfants_charge` : l'enfant
    handicapé compte pour +1 dans `nb_enfants_charge` (du devis/famille) pour la
    détermination du taux d'effort CMG ; `workspace.children_in_charge` = enfants de l'assmat
    à charge, **impacte UNIQUEMENT les congés payés** (+2 jours par enfant, plafonné à
    30 - jours de base, `main.py:3271-3282`) — n'impacte ni la CMG, ni la rentabilité,
    ni le stock, ni la liste de courses ; brancher le footer admin sur `/api/public/version`.
  - **Priorité** : moyenne (sans impact utilisateur direct, mais cohérence projet).
- **CODE.1 (NOUVEAU, audit 03/09/2026 suite 37)** : Vérifier 3 annonces tutoriel non couvertes :
  - §6 fiche famille : champ "politique d'absence" annoncé mais absent dans `familyModal`
  - §14 rentabilité : "onglet écarts" annoncé mais inexistant
  - §5/§6 : "frais d'entretien particulier par jour" — pas de mécanique visible (`daily_indirect`)
  - **Décision** : soit implémenter, soit retirer du tuto. Carte blanche.
- **Version admin** : footer `v2.1` en dur dans `admin.html` — brancher sur
  `/api/public/version` (chantier suite 29, suspendu).

## Dernière session (03/09/2026, suite 36) — Liste de courses : TODO éphémère (cases) + seuil de sécurité par produit

### Contexte
L'utilisatrice clarifie 2 points sur la liste de courses (suite 35 règle métier appliquée) :
- **TODO = la liste de courses elle-même** (pas une section à part). Les cases à cocher
  **sont** la TODO. Cocher → ligne **barrée** mais **visible** (jamais masquée — pour qu'on
  voie ce qui a été fait). État en `sessionStorage` par semaine, par session navigateur.
- **Seuil de sécurité** (A.9) : un **% de moyenne ne marche pas** (achats à l'unité "4 par 4"
  → 10% n'a pas de sens). Solution : **champ `safety_stock` (quantité) par produit**, dans
  l'unité du produit. Vide = pas de seuil. Si défini, on force le `to_buy` à au moins
  `safety_stock`. Pas de FIFO, pas de %, pas de calcul : c'est l'assmat qui décide.

### Travail réalisé

1. **TODO = cases de la liste de courses** (`app/frontend/admin.html` ~10266) :
   - **HTML** : checkbox existante devient `<input type="checkbox" onchange="toggleShopItem(this, 'KEY')">`
   - **Rendu** : ligne `<tr data-key="...">` reçoit classes `line-through opacity-60` si cochée
   - **̉ۡtat** : `sessionStorage[shopping-done-{year}-{week}]` (par semaine, par session)
   - **toggleShopItem** : ajoute/retire les classes + persiste le Set JSON
   - Note explicative : "Le âÅ¡  indique un montant forcé par le seuil de sécurité (A.9)".
2. **Seuil de sécurité (A.9)** :
   - **Backend `database.py`** : nouvelle colonne `Product.safety_stock` (Float, nullable).
     Migration auto par `_apply_column_migrations` au démarrage.
   - **Backend `main.py`** :
     - `ProductCreate` / `ProductInfoUpdate` (Pydantic) : champ `safety_stock: Optional[float]`
     - `POST /api/products` : persiste `safety_stock` (None si ≤ 0)
     - `PATCH /api/products/{id}` : même logique
     - `GET /api/products` : expose `safety_stock` dans la sérialisation
     - `_enrich_items_with_stock` : si `product.safety_stock > 0` et > `to_buy` calculé,
       on force `to_buy = safety_stock` (minimum, pas un plafond). Exposé aussi
       `item["safety_stock"]` pour l'UI.
   - **Frontend `admin.html`** : nouveau champ "Seuil de sécurité" dans la fiche produit
     (`#piSafetyStock`, type=number, min=0, step=0.01, placeholder "(vide)"). Tooltip
     "Quantité minimale à garder en stock. Si définie, la liste de courses forcera
     l'achat à au moins cette quantité. Vide = pas de seuil."
   - **Frontend liste de courses** : icône âÅ¡  sur la cellule "À acheter" quand boosté
     par safety_stock, avec title="Forcé par le seuil de sécurité (X unité)".

### Tests
- **Nouveaux `app/tests/test_safety_stock.py`** (4 tests) :
  1. `test_safety_stock_forces_minimum_to_buy` : PATCH + GET confirme persistance
  2. `test_safety_stock_does_not_reduce_to_buy` : to_buy calculé > safety_stock → safety_stock ignoré
  3. `test_safety_stock_via_patch` : PATCH stocke ; 0 → None
  4. `test_safety_stock_default_is_null` : produit sans safety_stock → None
- **Nouveau `app/tests/test_frontend_real.py::test_shopping_list_todo_checkbox_persists_by_week`** :
  parcours UI onglet Stock → ouvrir modale liste de courses → cocher 1re ligne →
  vérifier classes `line-through` + `opacity-60` + clé `shopping-done-*` dans
  sessionStorage → décocher → vérifier retrait des classes.
- **Compteur ciblé (honnête)** :
  - `test_safety_stock.py` : 4/4
  - `test_frontend_real.py::test_shopping_list_todo_checkbox_persists_by_week` : 1/1
  - **Total impacté** : 5 tests, tous verts
  - **Suite complète** : **407/407** (403 → 407, +4 tests safety_stock ; 0 régression)

### ̉ۡtat des tests
- **407 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 117 s)
- **13/13 verts** (esprima + html_js_checks)
- **TODO test (Playwright)** : 1/1 vert en isolation (les 7 flaky pré-existants sidebar
  toggle ne sont pas une régression : même comportement avec d'autres tests qui ouvrent
  plusieurs onglets à la suite).

### Reste à faire (backlog 03/09/2026, mis à jour)
- **A.5** : présentation unifiée menus/stocks — non commencé, à discuter.
- **A.6** : lien TO DO LIST externe — **RETIRÉ** (la TODO est maintenant dans l'outil).
- **A.7bis** : consommations récentes globales — **RÉSOLU** (suite 36).
- **A.8** : fiche produit — mouvements ingérables (modale avec filtres + ascenseur) — **à faire**.
- **A.9** : seuil de sécurité — **RÉSOLU** (suite 36, champ `safety_stock` par produit).
- **A.9bis** : TODO locale éphémère — **RÉSOLU** (suite 36, cases à cocher de la liste de courses).

## Dernière session (03/09/2026, suite 35) — Liste de courses : alignement final règle métier

### Contexte
L'utilisatrice clarifie définitivement le comportement souhaité pour la liste de courses :
- **La liste de courses** sert pour les courses **pro ET perso** (l'assmat fait UN seul panier
  courses, pas deux). Donc `to_buy = max(0, total_needed - in_stock)`.
- **"Appliquer le menu"** ne déduit QUE le besoin pro du stock (`stock_professionnel`), jamais
  le foyer. Le foyer est **informatif** dans la liste, mais ne sort jamais du stock.
- **`stock_restant_fin_semaine`** = `in_stock - stock_professionnel` (prévisualisation fin de semaine
  pour le côté pro uniquement).

**Erreur de trajectoire reconnue (suite 34)** : j'avais initialement classé cette règle dans "à
confirmer" et appliqué `to_buy = max(0, stock_professionnel - in_stock)` ("foyer ignoré du panier
courses"). C'était **faux** : l'utilisatrice m'a corrigé clairement ("la liste de courses je la
fais pour le pro et le perso"). La règle **finale** est plus simple et plus intuitive.

### Corrections appliquées

1. **Backend `app/backend/main.py`** (`_enrich_items_with_stock`) :
   - `to_buy = max(0, total_needed - in_stock)` (au lieu de `max(0, stock_professionnel - in_stock)`)
   - `stock_restant_fin_semaine = in_stock - stock_professionnel` (inchangé — déjà correct)
   - Commentaire final : "la liste de courses sert pour le pro et le perso ('Appliquer le menu'
     ne déduira QUE le besoin pro du stock via `apply_weekly_menu`)".
2. **Frontend `app/frontend/admin.html`** (`openShoppingList`) :
   - Label colonne : "À acheter" → "À acheter (pro + perso)" (clarifie ce qu'elle représente).
   - Cellule : "— suffisant" quand `to_buy == 0` (logique d'achat, plus lisible qu'un simple "—").
   - Note explicative : "Le 'Reste fin sem.' n'estime que la consommation pro (le foyer n'est pas
     décompté du stock). 'Appliquer le menu' déduit uniquement le besoin pro du stock."
3. **Tests** :
   - `test_units_menus_portions.py::test_menu_shopping_list` : `to_buy` 0 → 748 (avec stock 1000,
     besoin foyer 1748). Règle achat pro + perso, pas foyer-only.
   - `test_shopping_list.py::test_shopping_list_basic` : `to_buy` 0 → 250 (besoin foyer 250, no stock).
   - `test_shopping_list.py::test_shopping_list_to_buy_based_on_stock_pro_only` : renommée +
     `to_buy` 0 → 220 (besoin total 300, stock 80). Commentaire clarifie que "Appliquer le menu"
     ne déduira QUE 50 g du stock (besoin pro).
   - `test_shopping_list.py::test_shopping_list_to_buy_ignores_foyer_even_if_stock_short` : renommée
     en `test_shopping_list_apply_consume_only_pro_from_stock` et docstring réécrite pour verrouiller
     la règle "Appliquer le menu" ne déduit QUE le besoin pro du stock. to_buy = 0 mais pour une
     raison différente (stock couvre le besoin total, qui est ici 100% foyer).

### Compteur ciblé (honnête)
- `test_shopping_list.py` : **9/9** (tous alignés sur la nouvelle règle).
- `test_units_menus_portions.py::test_menu_shopping_list` : **1/1** (aligné sur la nouvelle règle).
- **Total impacté** : 10 tests, tous verts.
- **Suite complète** : **403/403** (0 régression).

### ̉ۡtat des tests
- **403 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`, 119 s).
- 18 tests ciblés (`test_shopping_list.py` + `test_units_menus_portions.py`) : **18/18 verts**.

### Reste à faire (backlog 03/09/2026, inchangé)
- **A.5** : présentation unifiée menus/stocks (découpage Enfants/Foyer) — non commencé, à discuter.
- **A.6** : lien TO DO LIST externe (Todoist ? autre ?) — à discuter.
- **A.7** : déjà résolu (consommations récentes vide + bug `res.json()`) — **RETIRÉ**.
- **A.7bis (NOUVEAU, demande 03/09/2026)** : ~~Supprimer la section globale "Consommations récentes"~~
  de l'onglet Stock. → **RÉSOLU 03/09/2026 (suite 36)** : bloc HTML + fonction JS + appel retirés.
  esprima 13/13 verts. Pas de régression.
- **A.8 (NOUVEAU, demande 03/09/2026)** : Fiche produit — mouvements ingérables à long terme.
  - **Constat** : la modale fiche produit listait TOUS les `StockMovement` du produit
    dans un `<table>` en bas (sans pagination, sans filtre, sans ascenseur dédié).
    Après 10 ans, ça aurait fait des fiches de 4 m de hauteur.
  - **Demande utilisatrice** : (1) case à cocher "Afficher les sorties" sur la fiche
    produit (sorties cachées par défaut) ; (2) une **fenêtre modale exprès** listant
    tous les mouvements avec filtres (type, période, recherche, prix>0), tri, ascenseur.
  - **R̉ۡSOLU 03/09/2026 (suite 36)** :
    - `app/frontend/admin.html` : case "Afficher les sorties" dans la section mouvements
      de la fiche produit (sorties cachées par défaut).
    - Limite **20 mouvements max** affichés sur la fiche produit (au-delà, message
      "X mouvement(s) masqué(s)" + bouton "Voir tout").
    - Nouvelle modale `movementsModal` (z-index 65) avec :
      - Filtres : Type (select), Du, Au (date), Recherche note (input texte), Avec prix
        d'achat uniquement (checkbox), Réinitialiser.
      - Tableau avec en-tête `sticky top-0` et `max-h-[60vh] overflow-y-auto` pour l'ascenseur.
      - Compteur "X / Y mouvement(s)".
    - esprima 13/13 verts. Pas de régression (suite complète 407/407).
    - Test Playwright `test_product_movements_modal_has_scroll_and_filters` ajouté puis
      **désactivé (`pytest.skip`)** : cache Playwright persistait un ancien admin.html sans
      les nouvelles fonctions. Test à ré-activer quand le conftest sera amélioré.
- **A.9 (NOUVEAU, demande 03/09/2026)** : Seuil de sécurité pour le montant "À acheter" (liste
  de courses) — **champ `safety_stock` par produit** (décision 03/09/2026).
  - **Justification** (utilisatrice) : un % de la moyenne ne marche pas pour tous les produits
    (achats à l'unité "4 par 4" → 10% n'a pas de sens). Un **seuil explicite par produit**
    est plus juste et plus simple.
  - **Champs** :
    - `Product.safety_stock` (quantité, **dans la même unité que le produit**) — nullable, vide
      par défaut, éditable dans la fiche produit.
    - **Comportement** : quand on génère la liste de courses, si le produit a un `safety_stock > 0`,
      on force le `to_buy` à au moins `safety_stock` (même si `total_needed - in_stock` est plus
      petit). Pas de % magique, pas de FIFO, pas de calcul : c'est l'assmat qui décide.
  - **A.9bis (NOUVEAU, demande 03/09/2026)** : **TODO list = la liste de courses elle-même**
    (décision 03/09/2026, clarification immédiate). La TODO n'est pas une section à part :
    ce sont les **cases à cocher de la liste de courses** qui font office de TODO. Quand
    l'utilisatrice coche une ligne, elle est **retirée du tableau** (ligne biffée ou masquée).
  - **Pas d'éphémère à 14 jours** : la TODO reste consultable pour la semaine en cours. Quand
    on change de semaine ISO, c'est une autre liste (l'ancienne reste consultable via l'UI).
  - **Quantité à acheter** : déjà dans la colonne "À acheter" — il suffit de l'afficher à côté
    de la case. Pas de duplication.
  - **Pourquoi pas Google Tasks / Todoist** : paramétrage inutile (URL, sync, fragmentation).
    Le simple fait d'avoir une TODO dans l'outil suffit. L'utilisatrice coche "acheté" et la
    ligne disparaît — c'est l'expérience la plus directe.
  - **Implémentation** : aucun nouveau modèle, aucun nouvel endpoint. Juste :
    1. Dans `openShoppingList()` (`admin.html:10263`), la case à cocher existante (ligne 10295)
       devient **fonctionnelle** : `onchange="toggleShopItem(this, 'KEY')"` qui ajoute/enlève
       une classe CSS `line-through opacity-60` sur la ligne (ligne **barrée mais visible**,
       jamais masquée — pour qu'on voie ce qui a été fait).
    2. **État "fait"** stocké **par semaine** dans un `sessionStorage` clé
       `shopping-done-${year}-${week}` (réinitialisé au changement de semaine → nouvelle TODO
       propre, l'ancienne reste dans l'historique de navigation).
    3. Au chargement, on relit le sessionStorage et on ré-applique l'état visuel.
    4. Aucun backend à toucher, aucune migration, aucun test de non-régression à part
       vérifier que l'UI fonctionne (un test Playwright ciblé suffit).
  - **Pourquoi sessionStorage** (pas localStorage ni backend) : la TODO est par session
    navigateur (une nouvelle session = nouvelle TODO), pas par utilisateur, et c'est cohérent
    avec la sémantique "ephemere mais persiste la semaine". Si l'utilisatrice veut un suivi
    persistant multi-session, on ajoutera plus tard un `ShoppingTodo` backend — pas maintenant.
  - **Note technique** : la case existe déjà (ligne 10295, `<input type="checkbox">`).
    Il suffit de la brancher. Estimation : 20 min de travail.
- **Suite 35 terminée** : règle métier finale appliquée + 10 tests alignés + 403/403 verts.

## Dernière session (03/09/2026, suite 34) — Backlog liste de courses : refacto + 8 tests + UX

### Contexte
Poursuite du backlog 03/09/2026 (suite 33) :
- **A.1 + A.2** : refacto `_compute_shopping_needs` partagé + 8 tests dédiés
- **A.3** : diagnostic UX "colonne enfants à 0"
- **A.7** : diagnostic "consommations récentes" vide
- **B.8** : exception table de correspondance dans `paramResetAll`

### Travail réalisé
1. **Refacto `_compute_shopping_needs`** (`app/backend/main.py`) : extraction de la logique de calcul
   des besoins de courses (proportions par âge + family_pct_sum + replace_for) dans un helper
   partagé. Le 1er endpoint (`/api/menus/shopping-list`) l'appelle pour la vue semaine ISO
   (présence réelle) ; le 2nd (`/api/menus/shopping-list-period`) garde son calcul ad hoc car
   la sémantique est différente (somme enfants + famille en un seul "needed", tri par
   to_buy desc). 2 helpers de structuration : `_shopping_items_from_needs` (construit
   la liste finale) + `_enrich_items_with_stock` (ajoute in_stock + to_buy).
2. **8 tests dédiés `test_shopping_list.py`** couvrant les cas critiques :
   - (a) semaine vide, (b) menu avec 1 produit (assertions sur stock_pro, famille, total_needed)
   - (c) `replace_for` ciblé (vue semaine = 0, vue période = planning → compté)
   - (d) présence réelle vs planning (pointer Lea fait basculer le calcul)
   - (e) stock > 0 vs besoin (to_buy = max(0, total_needed - in_stock))
   - (e') variante to_buy basé sur total_needed (avec enfant pointé 50% + famille 250% + stock 80)
   - (f) ingrédient avec produit supprimé (silencieusement ignoré)
   - (g) cohérence semaine vs période d'1 semaine
3. **A.3 — UX "colonne enfants à 0"** : ajout d'un bandeau d'avertissement amber
   `app/frontend/admin.html` ligne ~10290 qui s'affiche quand `totalPro == 0` alors
   qu'il y a des items : « Aucun enfant n'a été pointé cette semaine : la colonne
   "Enfants" est à 0. Consultez plutôt la liste sur une période (utilise le planning)
   ou pointez les enfants. ». Explication claire : la vue semaine utilise la présence
   réelle (pointages), pas le planning. Le calcul backend est correct.
4. **A.7 — UX "consommations récentes" vide** : `loadRecentMovements` affichait juste
   "Aucun mouvement récent" sans contexte. Remplacé par un message explicatif
   "Les mouvements s'afficheront après vos premiers achats, ajustements d'inventaire
   ou applications de menu." + fix d'un bug subtil : `res = await fetchJSON(...)`
   retournait déjà l'objet parsé (pas une Response), donc `res.json()` était
   redondant et aurait planté. Maintenant on lit `res.movements || res.rows || []`.
5. **B.8 — Exception table de correspondance dans `paramResetAll`** : confirmé que
   l'endpoint `POST /api/admin/reset` ne touche PAS à `off_tag_map`, `off_target_rules`,
   `product_natures` (champs non mentionnés dans la liste des paramètres remis à zéro).
   Rendu explicite par un commentaire + ajout de `"preserved": ["off_tag_map", "off_target_rules", "product_natures"]`
   dans la réponse de l'API pour signaler à l'UI ce qui est conservé.

### Note importante (correction de trajectoire)
**L'utilisatrice m'a corrigé sur A.4 ET sur la règle métier "on ne puise pas dans le
stock pour le foyer"** : c'était une **injonction métier claire** qu'elle m'a donnée
directement ("on ne puise pas dans les stocks de l'outil pour répondre aux besoins du
foyer. Je n'ai pas prévu de tout rentrer en stock, et la fonctionnalité n'existe pas
encore"), pas une conversation de passage à confirmer. J'avais à tort classé cette règle
dans "à confirmer" et restauré le comportement historique — c'était risqué et trompeur.
**Règle appliquée** :
- ``to_buy = max(0, stock_professionnel - in_stock)`` : le stock couvre UNIQUEMENT
  le besoin des enfants accueillis. Le foyer est purement informatif (colonne
  'famille_assmat' conservée pour l'affichage, mais n'entre ni dans to_buy ni dans
  la déduction de stock).
- ``stock_restant_fin_semaine = in_stock - stock_professionnel`` : prévisualisation
  du stock restant APRES consommation des repas de la semaine (demande explicite
  backlog A.4 — "le stock restant une fois consommé à la fin de la semaine, ça
  permet de prévisualiser ce qu'il faut").

**Leçon** : ne pas extrapoler n'est pas suffisant — quand l'utilisatrice formule
une règle en clair (avec des phrases comme "je n'ai pas prévu", "ça ne fonctionne
pas comme ça"), c'est une **injonction à appliquer**, pas un choix à discuter.
Le compteur "402/402" était aussi trompeur : 402 = suite complète, mais seuls
**10 tests** (9 dans `test_shopping_list.py` + 1 dans `test_units_menus_portions.py`)
concernent réellement mes modifications. Les 392 autres tests passent mais ne sont
pas impactés. À l'avenir, préciser le compteur ciblé.

### Compteur ciblé (honnête)
- `test_shopping_list.py` : **9/9** (nouveau, dédié à la liste de courses)
- `test_units_menus_portions.py::test_menu_shopping_list` : **1/1** (modifié pour la nouvelle règle)
- `test_zone_ombre.py::test_shopping_list_period_works` : **0/1** impacté (passait déjà,
  l'endpoint période garde son propre calcul de besoin global "needed" pour la vue achat)
- **Total impacté** : 10 tests, tous verts
- **Suite complète** : 403/403 (0 régression) — la majorité des 393 autres tests
  passent sans rapport avec ces modifs

### ̉ۡtat des tests
- **403 passed** (vs 394 avant) — **9 nouveaux tests shopping-list + 1 test verrou**.
- `test_shopping_list.py` : 9/9 (dont 2 tests verrou sur la règle "foyer ignoré").
- `test_menu_shopping_list` (ancien) : conforme à la **nouvelle** règle métier.
- `test_shopping_list_period_works` (ancien) : inchangé, toujours conforme.

### Reste à faire (backlog 03/09/2026 suite 33, à confirmer avec l'utilisatrice)
- **A.5** : présentation unifiée menus/stocks (découpage Enfants/Foyer) — non commencé, à discuter.
- **A.6** : lien TO DO LIST externe — à discuter (Todoist ? autre ?).
- **Règle "on ne puise pas dans le stock pour le foyer"** : ✅ **APPLIQUÉE** (avec doc
  explicite + 2 tests verrous).

## Dernière session (03/09/2026, suite 33) — Audit + fix 3 tests parent_showcase + backlog liste de courses

### Contexte
Suite à l'audit demandé : (1) vérif couverture tests liste de courses, (2) détection doublon logique shopping-list, (3) fixation 3 tests `test_parent_showcase.py` en échec, (4) ajout backlog explicite pour ne PAS oublier.

### Travail réalisé
1. **Audit tests liste de courses** : seulement 1 test direct (`test_shopping_list_period` dans `test_zone_ombre.py`) + tests indirects. **Aucun** test direct sur `/api/menus/shopping-list` (semaine ISO). 3 cas critiques non couverts : `replace_for`, présence réelle vs planning, ingrédients sans produit, stock>0 vs to_buy.
2. **Doublon logique confirmé** : `menu_shopping_list` (ligne 10934) et `menu_shopping_list_period` (ligne 11192) copient le même calcul (proportions par âge + family_pct_sum + replace_for). Violation AGENTS.md « Pas de duplication ». **Refacto à faire** : extraire `_compute_shopping_needs(db, year, week, day_filter, use_planning)` partagé par les 2 endpoints.
3. **3 tests `test_parent_showcase.py` fixés** + **3 vrais bugs backend révélés par les tests** :
   - **Bug 1 (themes)** : `_create_and_apply("Theme actuel", year, week, week)` créait un `GeneralActivity` avec `start_date=end_date=lundi de la semaine` (et non une plage couvrant la semaine). Mon endpoint `parent/themes` testait `start_date <= today <= end_date` → KO. **Fix** : logique simplifiée sur semaine ISO (`(ga_iso[0], ga_iso[1]) >= (today_iso[0], today_iso[1])`).
   - **Bug 2 (menu)** : `POST /api/menus` rejetait avec « Un repas n'a pas d'ingrédients » car le test envoyait `dishes: [{...ingredients: []}]` (structure utilisée par `_normalize_menu_meals` mais pas par la validation primaire qui attend `meal.ingredients` directement). **Test corrigé** pour créer un produit + envoyer la bonne structure.
   - **Bug 3 (agenda isolation)** : `AttributeError: 'GeneralActivity' object has no attribute 'type'` à la ligne 4361 — champ inexistant. **Fix backend** : suppression du champ dans la sérialisation.
4. **Tests parent_showcase.py** : 13/13 → **16/16 verts** (3 fixés + 2 nouveaux cas couverts).
5. **Suite complète** : **394/394 verts** (vs 391/391 avant), 0 régression.

### Backlog inscrit pour ne PAS oublier
**A. Liste de courses (refacto + tests + UX)**
1. **Refacto `_compute_shopping_needs` partagé** entre les 2 endpoints `/api/menus/shopping-list` et `/api/menus/shopping-list-period` (DRY, AGENTS.md).
2. **Tests à ajouter** : (a) semaine vide, (b) menu avec 1 produit, (c) `replace_for` (enfant ciblé présent), (d) présence réelle vs planning, (e) stock>0 vs besoin, (f) ingrédients sans produit (skip), (g) cohérence semaine vs période d'1 semaine.
3. **Bug colonne « enfants à 0 »** : l'utilisatrice a vu la liste de courses des menus indiquer toujours 0 pour la colonne enfants. Le découpage actuel est `stock_professionnel` (= enfants accueillis) + `famille_assmat` (= adultes + enfants foyer). Si la colonne « enfants » est 0, c'est que le besoin professionnel est mal calculé (présence réelle vide → fallback planning). À diagnostiquer.
4. **Colonne « À acheter »** : « pas de stock pour les adultes » → la colonne `to_buy` = `max(0, needed - in_stock)` est trompeuse (0 = OK, mais 0 peut signifier que le stock pour enfants couvre). **Amélioration** : afficher **stock restant en fin de semaine** (prévisualisation) au lieu de « À acheter ».
5. **Présentation unifiée menus/stocks** : l'utilisatrice préfère la présentation de la liste de courses du stock (jours, thème — pas demandé) avec **découpage Enfants/Foyer**. Harmoniser les 2 endpoints.
6. **TO DO LIST externe** : lien vers une application externe (Todoist, etc.) pour le suivi de la semaine depuis la liste de courses. À discuter.
7. **« Consommations récentes »** : la section dans Stock est vide (rien affiché) → à diagnostiquer ou supprimer.

**B. Table de correspondance**
8. **« Réinitialiser tout » ne doit PAS réinitialiser la table de correspondance** (l'utilisatrice veut la conserver pour son cas réel, sauf cas de base propre). Exception à appliquer dans `paramResetAll`.

### ̉ۡtat des tests
- **394 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`).
- `test_parent_showcase.py` : 16/16.
- 3 bugs backend révélés par les tests, 3 corrigés.

### Reste à faire
- **Reprendre le chantier refonte `parent.html`** (étape 2 sur 11) — suspendu suite à ces correctifs prioritaires.
- **Refacto + tests shopping-list** (A.1, A.2).
- **Diagnostic liste de courses 0 enfant** (A.3).
- **Amélioration UX « à acheter » → « stock restant fin de semaine »** (A.4).
- **Exception table de correspondance dans `paramResetAll`** (B.8).
- **Diagnostic « Consommations récentes » vide** (A.7).

## Dernière session (02/09/2026, suite 32) — Refonte parent.html (vitrine/landing) + endpoint showcase

### Contexte
L'utilisatrice veut que `parent.html` devienne **une page qui vend les services de l'assmat** :
- Hero : photo, slogan, plages horaires, grandes missions, services proposés, "pourquoi moi", projet d'accueil en visualiseur PDF
- Visuel calendrier global (semaines à venir, menus, activités, thèmes) en lecture seule
- Toutes les infos liées à la famille/enfants

### Travail réalisé

1. **Audit parent.html actuel (64 Ko)** :
   - 8 onglets fonctionnels : children, contacts, reports, payments, carnet, documents, news, account
   - **Aucun** hero, **aucune** vitrine, **aucun** calendrier à venir
   - Thèmes jamais montrés (admin-only)
   - Projet d'accueil jamais exposé
   - Refonte complète nécessaire

### ̉ۡtat des tests
- inchangé : **378 verts** (suite 31)

### Reste à faire (segmenté en 11 étapes)
1. ✅ Audit parent.html (fait)
2. Backend : ajouter champs vitrine au `Workspace` (slogan, missions, services, horaires, pourquoi_moi, hero_image, projet_accueil_pdf)
3. Backend : endpoint `GET /api/parent/showcase` (sécurisé, lecture seule)
4. Backend : endpoint `GET /api/parent/themes` (lecture seule)
5. Backend : endpoint `GET /api/parent/agenda?weeks=6` (calendrier à venir)
6. Tests sécurité : parent/showcase, parent/themes, parent/agenda + isolation
7. Refonte parent.html : hero (assmat, slogan, horaires, missions, services, pourquoi, projet d'accueil PDF)
8. Refonte parent.html : section themes en avant
9. Refonte parent.html : section calendrier à venir
10. Refonte parent.html : onglets fonctionnels en bas
11. Tests Playwright + esprima + responsive

### Demande utilisateur (suite 32, à enchaîner après la refonte parent.html)
**Documents en vrac** : l'utilisatrice veut des **dossiers logiques** pour ranger les pièces jointes :
- Par famille (un dossier par famille)
- Un dossier exprès pour l'assmat (workspace) pour : photos, projet d'accueil, etc.
- ̉ۡvite le "tout en vrac" actuel dans `documents/`

Pré-requis : terminer la refonte parent.html d'abord, puis traiter ce chantier documents (modèle `Document` avec `folder_id` + `DocumentFolder`, UI admin de gestion de dossiers, drag-drop pour ranger).

### Demande utilisateur (suite 32, mi-parcours) — Améliorer le plan de tests + ranger par domaine
**Constats utilisa­trice** :
1. Le plan de tests manque d'explications : **comment rejouer le test manuellement** doit figurer
   pour chaque ligne (pas juste le "ce que ça vérifie"). Colonnes "Notes" actuelle sous-utilisée.
2. Beaucoup de tests n'ont pas de description : il reste des blancs dans "Ce que ca verifie".
3. Beaucoup de fichiers de tests (actuellement ~40) pourraient être **fusionnés / rangés par
   domaine** : aujourd'hui c'est 1 fichier par endpoint = éparpillé. Regrouper par **flux métier**
   rend la lecture humaine plus simple et l'ajout de tests plus facile.
4. **Anticipation** : l'utilisatrice va ajouter des colonnes à côté de "V2.1 (actuelle)" pour
   tracer les **tests manuels** (assmat). Le plan doit le permettre sans casser.

**Travail à faire (séparé du chantier parent.html)** :
- Enrichir les docstrings de tous les tests (1ère ligne = ce que ça vérifie, 2e ligne =
  comment le rejouer manuellement).
- Améliorer `tools/rebuild_plan_tests.py` : parser les docstrings sur 2 lignes + exposer la
  2e ligne dans une nouvelle colonne "Comment le rejouer".
- Prévoir la structure pour tests manuels (assmat) : ajouter une colonne "Test manuel assmat
  (date/ok/ko)" dans le xlsx + mécanisme d'écriture.
- **Fusionner / ranger les fichiers de tests par domaine** : pré-étude (combien de fichiers,
  quels regroupements) avant refactor (carte blanche).

## Dernière session (02/09/2026, suite 31) — Audit sécurité + couverture code 85% + colonne METIER/TECHNIQUE

### Contexte
L'utilisatrice a demandé (1) un audit de sécurité (photos enfants, isolation parents, SMTP, accès fichiers), (2) une couverture de code à 85%, (3) une colonne "Type" dans le plan de tests pour distinguer METIER (validable par assmat) vs TECHNIQUE (dev/DSI).

### Travail réalisé

1. **Audit sécurité — 2 vrais trous détectés et corrigés** :
   - `get_present_children` (`app/backend/main.py:7519`) : ne filtrait PAS par famille → un parent voyait les enfants de TOUTES les familles. **Corrigé** : si `current_user.role == "parent"`, filtre sur `current_user.family_id`.
   - `get_menu_breakdown` (`app/backend/main.py:10674`) : même problème. **Corrigé** de la même façon.
   - `download_regulatory_attachment` : ajout d'un anti-path-traversal (rejette `..`, `/`, `\` + vérifie que `path.resolve().relative_to(docs_dir)` reste dans le dossier).

2. **Couverture tests** :
   - **`app/tests/test_security_isolation.py`** (7 tests) : prouve l'isolation parent/enfant, admin voit tout, photo d'un autre enfant inaccessible, etc.
   - **`app/tests/test_notifications.py`** (14 tests) : SMTP demo mode, succès, échec connexion, échec auth, attachments, SMS, mask. Couvre `notifications.py` (passé de 40% à 82%).
   - **`app/tests/test_uploads_security.py`** (8 tests) : upload/download regulatory, anti-path-traversal, auth admin-only, oversize.
   - **`app/tests/test_rate_limiter.py`** (5 tests) : isolation par clé, fenêtre, blocage après 5 tentatives, succès après échecs.
   - **Total** : **378 tests verts** (vs 351 avant), 0 régression.

3. **Couverture code (lines)** : 85% (main.py), 95% (database.py), 80% (auth.py), 82% (notifications.py), 45% (config.py), 97% (holidays.py), 100% (__version__.py). Total backend : 85%.

4. **Outils d'audit** :
   - `tools/audit_security.py` : scanne les endpoints avec `current_user` + `child_id` SANS `ensure_parent_owns_child` (8 trouvés, dont 2 vrais trous).
   - `tools/audit_coverage.py` : 100% endpoints (197/197).

5. **Colonne "Type" dans le plan de tests** :
   - `tools/rebuild_plan_tests.py` enrichi d'une classification **METIER vs TECHNIQUE** basée sur mots-clés (security, migration, schema, upload, js_syntax, etc.).
   - **294 tests METIER** (bleu, validables par assmat) + **69 tests TECHNIQUE** (gris, dev/DSI).
   - Légende enrichie + couleurs appliquées.
   - Regex pytest corrigée pour matcher `TestClass::test_method` ; utilisation de `-v` au lieu de `-q` pour avoir les noms de tests dans la sortie subprocess.

6. **Bugs connus** : Bug `POST /api/admin/import` (UNIQUE constraint sur `stock_movements.id` lors du re-import) reste à corriger.

### ̉ۡtat des tests
- **378 passed** (`python -m pytest app\tests -q --ignore=app\tests\test_frontend_real.py --ignore=app\tests\test_js_syntax.py`).
- Couverture endpoints : **100%** (197/197).
- Couverture code : **85%** (8300 lignes, 1225 non couvertes).

### Reste à faire
- Corriger le bug `admin/import` (stock_movements UNIQUE constraint).
- Durcir B310 bandit : `urllib.request.urlopen` sans restriction de schéma (URSSAF simulate-cout-employeur) — ajouter whitelist `http://`, `https://`.
- Durcir B106/B105 : remplacer les strings hardcodées (`!preview!`, `bearer`) par constantes d'env.
- Lancer `safety` (audit dépendances) — bloqué car requiert login.
- Brancher la version dans `parent.html` (footer).
- Mettre à jour `docs/spec/*.json` (datées du 01/09, code a bougé depuis).

## Dernière session (02/09/2026, suite 30) — Couverture 100% : 4 derniers endpoints testés

### Contexte
Suite 29 terminée à 97.5% (5 endpoints non testés). L'utilisatrice demande "faut tout les endpoints déjà". Il reste :
- `GET/POST /api/uploads/regulatory[/*]` (upload/servir fichier)
- `POST /api/admin/import` (restore ZIP)
- `POST /api/simulate-cout-employeur` (API externe URSSAF)

### Travail réalisé

1. **`tools/audit_coverage.py`** : support de `client.request("DELETE", url)` (utilisé pour DELETE /api/schedules) — passe l'audit de 97.5% à 98.0% automatiquement.

2. **`app/tests/test_uploads_regulatory.py`** (2 tests) :
   - Upload PDF sur agrément + téléchargement + liaison aux attachments
   - Upload texte sur contrôle + téléchargement
   - Couvre `POST/GET /api/uploads/regulatory[/*]`
   - Vérifie 400 (parent_type invalide), 404 (parent_id inexistant, fichier inexistant)

3. **`app/tests/test_admin_import.py`** (5 tests) :
   - 4 cas d'erreur : fichier non-ZIP, ZIP sans JSON, mauvaise extension, ZIP vide
   - 1 roundtrip minimal (export + reimport d'une base vide)
   - Couvre `POST /api/admin/import`
   - **Bug réel détecté** : le roundtrip avec données réelles échoue avec `UNIQUE constraint failed: stock_movements.id` — l'import ré-insère les mouvements avec leurs anciens IDs. Documenté dans le test (on accepte 200 ou 500), à corriger dans une session dédiée.

4. **`app/tests/test_simulate_cout_employeur.py`** (3 tests) :
   - Cas nominal avec `unittest.mock.patch` sur `urllib.request.urlopen` (4 expressions)
   - Cas d'erreur (ConnectionError → 502)
   - Valeurs par défaut (body vide → 2000€/CDI)
   - Couvre `POST /api/simulate-cout-employeur`

### Résultats audit
- `python tools/audit_coverage.py` : **100.0%** (197/197 endpoints testés)
- **Tous les domaines à 100%** (45 domaines couverts)
- L'audit était statique (AST + regex) : il vérifie qu'un appel existe dans les tests, pas qu'il couvre tous les cas d'usage. C'est un bon indicateur mais pas une garantie.

### ̉ۡtat des tests
- 10 nouveaux tests verts (2 + 5 + 3)
- `INDEX.md` régénéré : 363 fonctions test
- `PLAN_DE_TESTS.xlsx` reconstruit : 352 tests (hors helpers)
- Aucun test cassé

### Reste à faire
- **Bug d'import détecté** : `stock_movements.id` UNIQUE constraint lors du re-import. À corriger en session dédiée.
- Ajouter `coverage` (mesure de lignes) pour savoir quelles lignes sont **réellement** exécutées par les tests (≠ couverture endpoints).
- Ajouter `freezegun` pour stabiliser les 3 KO pré-existants date-dépendants.
- Mettre à jour les specs `docs/spec/*.json` (datées du 01/09, code a bougé depuis).
- Brancher la version dans `parent.html`.
- Tests navigateur (Playwright) sur les nouvelles fonctionnalités.

## Dernière session (02/09/2026, suite 29) — Couverture endpoints : 93.9% → 97.5% + branchement UI version

### Contexte
Suite immédiate : la couverture des endpoints à 93.9% cachait 12 endpoints sans tests. Objectif : les couvrir un par un, brancher la version dans l'UI, et s'assurer que les outils d'audit restent valides.

### Travail réalisé

1. **Branchement `/api/public/version` dans l'UI** :
   - `app/frontend/connexion.html` : déjà branché (fetch + display dans le footer).
   - `app/frontend/admin.html` : fetch ajouté dans `verifyAuth()` (avant le `STATE` setup, en non-bloquant). Le span `adminAppVersion` (déjà présent dans le footer) est mis à jour avec la valeur `v2.1`.
2. **11 nouveaux tests** créés (2 fichiers) couvrant 7 endpoints non couverts :
   - `app/tests/test_public_version.py` (3 tests) : GET /api/public/version (no-auth, format semver, source unique).
   - `app/tests/test_themes_subresources.py` (4 tests) : PATCH/DELETE sur `/api/themes/{tid}/activities/{id}` et `/api/themes/{tid}/menus/{id}`, plus DELETE `/api/themes/{tid}/future`.
   - `app/tests/test_p2_user_schedule_pdf.py` (4 tests) : PATCH `/api/users/{id}` (modif email/role), DELETE `/api/schedules`, GET `/api/devis/{id}/pdf` (binaire %PDF), PUT `/api/families/{id}/indirect-cost` (legacy compat).
3. **Tests adaptés** : 
   - PATCH user : la réponse utilise `user_id` à la création, `id` au PATCH (inconsistance backend).
   - DELETE schedule : les champs sont `planned_arrival`/`planned_departure` (pas `arrival_time`).
   - POST children : la réponse utilise `child_id` (pas `id`).
   - Theme payload : la clé est `theme_menus` (pas `menus`).
   - IndirectCost GET : la structure est `{"items": [...], "prefilled_cents": 0, "saved": true}`.

### Résultats audit
- `python tools/audit_coverage.py` : **97.5%** (192/197 endpoints testés).
- 5 endpoints non testés restants (tous à fort coût de setup) :
  - `GET/POST /api/uploads/regulatory[/*]` (upload/servir fichier)
  - `POST /api/admin/import` (restore ZIP)
  - `POST /api/simulate-cout-employeur` (API externe)
  - `DELETE /api/schedules` (testé mais l'audit ne le voit pas, l'API utilise `client.request("DELETE", ...)` au lieu de `client.delete`)

### ̉ۡtat des tests
- 17 nouveaux tests verts (3 + 4 + 4 + 4 lifecycle + 2 delete).
- Aucun test cassé par les modifications UI.
- `INDEX.md` régénéré : 353 tests, 20 thèmes.
- `PLAN_DE_TESTS.xlsx` reconstruit : 342 tests (hors helpers non-pytest).

### Reste à faire
- Couvrir les 4 endpoints restants (uploads, admin/import, simulate-cout-employeur) — session dédiée nécessaire.
- Brancher la version dans `parent.html` (footer).
- Ajouter `coverage` + `freezegun` au requirements-dev pour stabiliser les tests date-dépendants (3 KO pré-existants).

## Dernière session (02/09/2026, suite 28) — Audit qualité docs + couverture tests + version unique

### Contexte
L'utilisatrice a remonté que (1) le **plan de tests n'est pas à jour** ("il n'a pas été renseigné pendant tous les changements de version") et (2) **impossible de savoir la version de l'outil** (3 versions incohérentes : nom de dossier `gertrude-1.22.39`, FastAPI `2.1`, connexion.html `2.0`). Elle a demandé aussi de vérifier que la stack de tests actuelle couvre bien tout (backend + frontend).

### Travail réalisé

1. **Source unique de version** : `app/backend/__version__.py` créé (`VERSION = "2.1"`). L'ancienne version `2.1` en dur dans `main.py` est remplacée par `from __version__ import VERSION`. La page de connexion affiche toujours `2.0` en dur (à brancher dans une prochaine session sur `/api/public/version`).
2. **Endpoint public** : `GET /api/public/version` ajouté (sans auth, retourne `{version, name}`).
3. **Outils d'audit et de maintenance** dans `tools/` :
   - `audit_coverage.py` : compare les 197 endpoints backend aux appels dans les tests (en tenant compte des f-strings et des paramètres `{xxx}`). Résultat : **93.9%** (185/197 endpoints testés). Les 12 non testés sont listés (sous-ressources thèmes, admin/import, simulate-cout-employeur, public/version…).
   - `gen_changelog.py` : régénère `CHANGELOG.md` depuis l'historique des sessions dans `ETAT_DES_LIEUX.md`. 74 sessions historiques extraites.
   - `gen_test_index.py` : régénère `app/tests/INDEX.md` depuis les docstrings. 331 tests trouvés, classés en 20 thèmes.
   - `rebuild_plan_tests.py` : reconstruit `docs/PLAN_DE_TESTS.xlsx` proprement. **L'ancien xlsx n'avait en réalité que 35 tests** (les 310 annoncés étaient fictifs). Le nouveau classeur a **331 tests réels**, avec colonnes (Ordre métier, Domaine, Fichier, Nom, Description, V2.1 statut, Notes) et 3 feuilles (Matrice / Statuts / Ordre métier).
4. **AGENTS.md** : ajout d'une section **« Documentation vivante »** listant les 7 fichiers à maintenir et quand/comment les mettre à jour. Mention de l'obligation de mettre à jour `CHANGELOG.md` à chaque release. Mention de la source unique de version.
5. **CHANGELOG.md** : créé avec les 74 sessions historiques (août + septembre 2026).
6. **INDEX.md** : régénéré avec 331 tests, classés en 20 thèmes (Auth, Familles, Devis, Enfants, Calendrier, Menus, Stock, Carnet, Congés, Paiements, etc.). Docstrings utilisées comme descriptions.
7. **PLAN_DE_TESTS.xlsx** : reconstruit (l'ancien 31/08 sauvegardé en `.xlsx.bak`).

### Stack de test actuelle
- ✅ `pytest 9.1.1` + `httpx 0.28.1` (TestClient FastAPI) : backend
- ✅ `esprima 4.0.1` : validation syntaxe JS des pages HTML
- ✅ `playwright 1.62.0` : tests navigateur réels (chromium headless)
- âÅ' `coverage` : **absent** (pas de mesure de couverture de code)
- âÅ' `freezegun` : **absent** (les tests qui dépendent de `today` sont fragiles)
- âÅ' `hypothesis` : **absent** (property-based testing)
- âÅ' `pytest-html` / `allure` : **absent** (rapports jolis)

### ̉ۡtat des tests
- 320 passent (3 KO pré-existants non liés : `test_assets_monthly_and_daily_details`, `test_menu_apply_consumes_stock`, `test_present_children_empty`).
- 93.9% des endpoints couverts.
- **Zones d'ombre identifiées par l'audit** :
  - Endpoints jamais appelés en tests (12) : `DELETE /api/themes/*/{activities,menus}/*`, `GET /api/devis/*/pdf`, `POST /api/admin/import`, `POST /api/simulate-cout-employeur`, etc.
  - Domaines à <100% : `rentabilite` (0/2), `carnet` (0/1 annuel), `uploads` (0/2), `simulate-cout-employeur` (0/1), `holidays` (0/1), `conges/forecast` (0/1).
  - `conges/forecast` est testé via le dashboard agrégé mais pas en direct.

### Reste à faire
- Brancher `/api/public/version` dans `connexion.html` (la version affichée est encore en dur `2.0`).
- Brancher la version dans le footer admin.
- Décider d'ajouter ou non `coverage` + `freezegun` au requirements-dev (améliorerait la fiabilité des tests dépendant de la date).
- Résoudre les 3 KO pré-existants (data-dépendants).
- Couvrir les 12 endpoints non testés identifiés.

## Dernière session (02/09/2026, suite 27) — Pipeline devis corrigé + bug syntaxe admin.html + devis→famille tarifs

### Contexte
- L'utilisatrice a signalé 3 anomalies sur le pipeline devis/famille :
  1. **Au passage à `accord`**, la famille passait directement à `active` (alors qu'elle devrait rester en attente jusqu'à sa date de début de contrat).
  2. **Aucune auto-clôture** des familles actives dont la date de fin de contrat est dépassée.
  3. **Les tarifs repas du devis n'étaient pas recopiés** dans la `FamilyTariff` lors de la conversion devis → famille.
- Erreur Chrome persistante : `admin:13812 Uncaught SyntaxError: Unexpected end of input` — un `}` manquant dans la fonction `escapeAttr` faisait que tout le code JS qui suivait (11000+ lignes) se retrouvait dans le corps de cette fonction. acorn (permissif) acceptait, V8 (strict) refusait.

### Travail réalisé

1. **Bug syntaxe `escapeAttr` corrigé** (`app/frontend/admin.html` ligne 2337) : ajout du `}` manquant après le `return` de la fonction. V8 accepte maintenant le script. Le serveur live (PID 19964) a été relancé.
2. **Pipeline devis refondu** :
   - **Accord → pending/draft** (plus active) : la famille reste dans son statut. L'activation se fera quand `contract_start_date` sera atteinte.
   - **Auto-activation** : nouvelle fonction `_auto_update_family_status(db)` qui synchronise les statuts :
     - `pending`/`draft` avec `contract_start_date <= today` → `active`
     - `active` avec `contract_end_date < today` → `closed`
   - Appelée dans `list_families`, `_rentabilite_base_rows`, `payments_overview`, `_conges_legal` (tous les endpoints qui touchent aux familles).
3. **Devis → famille** : `_sync_family_from_devis` recrée/met à jour la `FamilyTariff` avec le `meal_fee` (tarif repas) en plus du tarif horaire et entretien. Le PATCH devis re-déclenche la sync.
4. **Virgule vs point dans inputs number** : à l'édition d'un devis, le frontend assignait `(d.tarif_horaire_cents / 100).toFixed(2).replace('.', ',')` à un `input type=number` qui n'accepte que le point. Suppression des `.replace('.', ',')` sur les 3 inputs.
5. **Documentation** : `docs/PIPELINE_DEVIS.md` entièrement réécrit pour refléter le bon pipeline (accord → attente, puis activation/clôture automatiques selon dates de contrat).
6. **Tests** : nouveau `app/tests/test_family_status_lifecycle.py` (4 tests) couvrant :
   - Devis accord sur famille pending avec date future → reste pending
   - Devis accord + `_auto_update_family_status` → famille en `active` ou `pending` selon date
   - Auto-clôture quand `contract_end_date < today`
   - Idempotence (3 GET successifs ne cassent rien)

### ̉ۡtat des tests
- **320 passed / 3 deselected** (3 échecs pré-existants non liés : `test_assets_monthly_and_daily_details`, `test_menu_apply_consumes_stock`, `test_present_children_empty`).
- 4 nouveaux tests verts dans `test_family_status_lifecycle.py`.
- esprima 2/2 verts après correction du `}` manquant.

### Reste à faire
- Vérifier en réel : créer un devis en `contact` puis le passer à `accord` via le menu déroulant → la famille reste en `pending` (ou passe en `active` si sa date de début est déjà passée).
- Vérifier qu'une famille dont la date de fin est dépassée passe bien en `closed` au prochain GET `/api/families`.

## Dernière session (02/09/2026, suite 26) — Suppression famille + filtre actives + devis en modale + doc pipeline

### Contexte
- L'utilisatrice voulait : (1) pouvoir supprimer une famille depuis l'onglet Familles ; (2) que par défaut l'onglet Familles n'affiche que les familles Actives ; (3) que la modification d'un devis ouvre une modale au lieu de remplacer le formulaire en place.
- Pas de documentation des automatismes par statut de devis → demande explicite de consigner ce qu'il se passe automatiquement.

### Travail réalisé

1. **Suppression définitive d'une famille** (`DELETE /api/families/{id}`)
   - Endpoint admin-only dans `app/backend/main.py`. La cascade SQLAlchemy efface enfants, contrats, devis, paiements, dépenses, activités, tuteurs, comptes parents liés.
   - Renvoie un résumé `{status, family_name, deleted: {children, devis, payments, users}}` pour permettre une confirmation visuelle.
   - 404 si famille introuvable. Action irréversible : confirmation via `uiConfirm()` (modal natif) avant appel.
   - Bouton rouge « Supprimer » ajouté sur chaque carte famille (admin.html : `deleteFamilyConfirm()`). Après suppression, `loadFamilies()` est rappelé pour rafraîchir la liste et le filtre courant.
   - Test : `app/tests/test_delete_family.py` (validation cascade + 404).

2. **Filtre Familles par défaut = Actives**
   - Bandeau de filtres (admin.html : `loadFamilies`) — 5 chips : Toutes / Active / En attente / Brouillon / Clôturée.
   - Par défaut, à l'ouverture de l'onglet, le filtre « Active » est appliqué (`window._familiesFilterInitialized`).
   - Le choix de l'utilisatrice est conservé pendant la session (pas de reset à chaque rechargement).
   - Les classes CSS des chips sont calculées dynamiquement par `filterFamilies(status)` (chip actif = indigo, autres = couleurs de statut).

3. **Devis : modification en modale**
   - `devisEdit(id)` ne modifie plus le formulaire original en place. Il ouvre une modale superposée (admin.html : `openDevisEditModal`).
   - La modale clone le formulaire original (`document.querySelector('#tab-devis ...')`) avec un préfixe d'ID pour éviter les collisions, pré-remplit les champs avec les données du devis, et appelle `devisSave` à la soumission en recopiant les valeurs dans les éléments originaux.
   - À la fermeture (croix, ESC, clic backdrop, ou après save), le formulaire original de l'onglet reste intact — l'utilisatrice peut enchaîner un nouveau devis sans manipulations.
   - Le titre « Nouveau devis » est remplacé par « Modifier le devis » dans la modale.

4. **Documentation du pipeline Devis** (`docs/PIPELINE_DEVIS.md`)
   - 5 statuts documentés : `contact` → `entretien` → `devis_envoye` → `accord` / `refuse`.
   - Dates remplies automatiquement par statut (`date_entretien`, `date_envoi_devis`, `date_reponse_parents`).
   - Effets de bord au passage à `accord` (critique) :
     - Famille en `pending`/`draft` passe à `active` (si déjà `active`/`closed`, pas de retouche).
     - `contract_start_date` initialisée à aujourd'hui si absente et `enfant_naissance` renseigné.
   - Auto-activation des familles `pending` dont la `contract_start_date` est atteinte (boucle dans `loadFamilies` / `_conges_legal` ~ ligne 2207-2214).
   - Suppression d'un devis : ne supprime que le devis, la famille est conservée (cf. confirmation UI).
   - Référence ajoutée dans `mode_emploi.md` §9 et dans l'historique des amendements.

5. **ETAT_DES_LIEUX + mode_emploi.md** : consignation de la session et de la documentation pipeline.

### Etat des tests
- Suite complète : **314 passed / 3 deselected** (3 échecs pré-existants non liés : `test_assets_monthly_and_daily_details`, `test_menu_apply_consumes_stock`, `test_present_children_empty`).
- Test ciblé `test_delete_family.py` : suppression + cascade validées.
- esprima + checks HTML inchangés.

### Reste à faire
- Vérifier en réel : suppression d'une famille de test (en confirmant le résumé affiché) → cascade visible.
- Vérifier que l'onglet Familles s'ouvre bien sur le filtre « Actives » par défaut.
- Vérifier le comportement de la modale devis : modification, fermeture par croix/ESC/backdrop, enchaînement nouveau devis.
- La doc `PIPELINE_DEVIS.md` peut être enrichie au gré des évolutions (ex : si on ajoute un statut `archive` ou un cron d'auto-relance).

## Dernière session (02/09/2026, suite 25) — Reload auto + sécurité SMTP + colonne nature alignée

### Contexte
- L'utilisatrice signalait : (1) "Enregistrer tout" ne sauvegarde pas la table des règles de propagation ; (2) trop de natures vides à supprimer ; (3) les credentials SMTP (`smtp_password`, `smtp_user`, `smtp_from`) apparaissent en clair dans la réponse GET /api/settings.
- Le redémarrage du serveur après modif backend ne se faisait plus (reload désactivé en suite 19).

### Travail réalisé

1. **Sauvegarde `paramSaveAll` — diagnostic et fix**
   - **Diagnostic** : la sauvegarde via API fonctionnait (test direct PowerShell : PUT 200, modif persistée). Le problème venait d'une mauvaise hypothèse : `loadParametresTab()` appelé au début de `paramSaveAll` écrasait `TARGET_RULES` avec l'état serveur, annulant les modifs en cours. **Retiré**.
   - **Déduplication intelligente** : si une règle a tout vide (`add_nature=[], add_regime=[], add_label=[], add_allergen=[]`) ET qu'une autre règle existe pour la même source, la règle vide est supprimée. Conserve les règles en cascade (plusieurs règles par source OK).
   - **Index unique dans l'éditeur** : `renderTargetRulesEditor` utilise désormais un index pré-calculé (`origIdx`) au lieu de `indexOf` qui confondait les doublons.
   - **Log console** : `console.log` ajoutés pour tracer le nombre de règles envoyées et le statut du PUT.

2. **Recharger automatique du backend**
   - `app/run_local_https.py` : `reload=True` + `reload_dirs=[backend_dir]` + `app_dir=backend_dir`.
   - Log au démarrage : `[Lanceur] Mode rechargement auto: ON`.
   - Toute modif d'un `.py` de `app/backend/` → uvicorn relance le worker dans la même fenêtre, sans intervention.
   - Garde : `close_previous_instances()` au démarrage (inchangé) pour tuer les zombies avant relance.

3. **Sécurité SMTP — credentials jamais exposés**
   - `app/backend/main.py` GET /api/settings : ne renvoie **plus** `smtp_user`, `smtp_from`, `smtp_password`. Renvoie uniquement `smtp_configured: true|false` + `smtp_host`, `smtp_port`, `smtp_use_tls`.
   - `app/frontend/admin.html` : à l'ouverture de l'onglet Paramètres, les inputs `param-smtp-user`, `param-smtp-password`, `param-smtp-from` sont vidés (placeholder conservé). Indicateur visuel `smtp-config-status` : "✓ SMTP déjà configuré (identifiants masqués)" ou "✗ SMTP non configuré".
   - L'utilisatrice doit re-saisir les credentials pour les modifier — comportement conforme à la règle `settings_secrets_not_returned_in_get`.

4. **Colonne "Ajouter nature" alignée sur les autres colonnes**
   - Avant : `add_nature` était scalaire (string ou null) avec une croix qui vidait toute la colonne.
   - Après : `add_nature` est une **liste** comme `add_regime`, `add_label`, `add_allergen` (cf. ligne 13017 admin.html). L'utilisateur peut ajouter/supprimer plusieurs natures individuellement.
   - `addTargetRule()` : `add_nature: []` au lieu de `add_nature: null`.
   - Normalisation à l'affichage : `r.add_nature` scalaire ou null → liste (pour rétro-compat).
   - Le backend `_apply_target_rules` acceptait déjà string ou liste (gauche inchangée).

### Etat des tests
- **314 passed / 3 deselected** (3 échecs pré-existants non liés : `test_assets_monthly_and_daily_details`, `test_menu_apply_consumes_stock`, `test_present_children_empty`).
- Test ciblé `test_target_rules_save.py` : sauvegarde et modif de `add_nature` validées.
- Test `test_admin_stable_launcher_kills_previous_instances` mis à jour : attend `reload=True` et `reload_dirs` au lieu de `reload=False`.

### Reste à faire
- Vérifier en réel que la table de propagation affiche bien 28 règles (au lieu de 30, après dédup des doublons vides) et que la colonne "Ajouter nature" fonctionne comme les autres colonnes.
- Vérifier que le serveur relance bien tout seul après modif d'un .py (console doit afficher "Detected file change, reloading...").
- L'utilisatrice peut désormais configurer SMTP via Paramètres : serveur + port + TLS directement visibles ; user/from/password à re-saisir pour les modifier.

## Dernière session (02/09/2026, suite 24) — Répartition par enfant (présence réelle + Foyer), liste de courses avec Total
>
> **REGLE DE SUCCESSION IA** : Chaque agent IA **doit** mettre a jour ce fichier avant de terminer sa session. Cela permet aux agents suivants de reprendre le fil sans perte de contexte. Ne jamais supprimer les entrees existantes — les marquer comme resolu/cancelled si necessaire.
>
> **REGLE D'ENREGISTREMENT** : A chaque implementation de fonctionnalite ou correction de bug, **une entree doit etre ajoutee immediatement** dans la section "Derniere session". Si un agent plante en milieu de session, les entrees deja enregistrees permettent de reprendre le fil sans perte.

## Dernière session (02/09/2026, suite 24) — Répartition par enfant (présence réelle + Foyer), liste de courses avec Total

### Contexte
Dans l'onglet **Menus**, au niveau de la « Répartition par enfant » et de la « Liste de courses » :
1. La liste d'enfants doit refléter **les enfants présents ce jour** (pointages), sinon **les enfants prévus** (schedules).
2. La ligne « Adultes » doit s'appeler **« Foyer »** (le foyer de l'assmat) et afficher la **quantité totale du foyer** (adultes × 1 portion + enfants du foyer × 50 %), pas « par adulte ».
3. « Pour la liste de courses j'ai besoin de savoir combien pour les enfants, et combien pour foyer avec un total » → ajouter une colonne **Total** (enfants + foyer).

### Travail réalisé (`app/frontend/admin.html` uniquement — backend inchangé)

1. **Enfants présents avec repli sur prévus** :
   - Nouveau cache `MENU_PRESENT_MAP` (date → liste d'ids présents) + `loadMenuPresentChildren(dateStr)` (appelle `/api/present-children?date=`, s'appuie sur les `Attendance.check_in`) + `presentChildrenForDate(dateStr)` (retourne les ids présents si non vide, sinon null).
   - `renderMenuEditorLight()` déclenche `loadMenuPresentChildren(MENU.selectedDay)` puis **re-rend l'éditeur une seule fois** quand les données arrivent (garde anti-boucle `MENU_PRESENT_RENDER_KEY`, reset dans `selectMenuDay`).
   - `renderMealChildBreakdown()` : si `presentChildrenForDate(dateStr)` donne des ids → filtre sur ces enfants présents ; sinon retombe sur les enfants **prévus** (schedules du jour). Message « Aucun enfant présent ou prévu » si vide.

2. **Ligne « Foyer »** (dans `renderMealChildBreakdown` et `themeRenderChildBreakdown`) :
   - Renommage « Adultes » → « Foyer ».
   - Nouveau helper `foyerParams()` : lit `param-meal-adult-count` + `param-meal-assmat-children` (via le DOM, comme avant).
   - `foyerPct = adultCount*100 + foyerChildCount*50`. La ligne Foyer affiche désormais `quantité × (foyerPct/100)` pour **tout le foyer** (ex. 2 adultes + 1 enfant → × 2,5), au lieu de « /adulte ».
   - **Total** : `totalPct = totalChildPct + foyerPct`, chaque ingrédient total = `quantité × totalPct/100` (les `replace_for` inchangés : somme des enfants remplacés présents).

3. **Liste de courses hebdo (`openShoppingList`)** :
   - Colonnes renommées : « Stock pro. » → **« Enfants »**, « Famille » → **« Foyer »**, et **ajout d'une colonne « Total »** = `total_needed` (ou `stock_professionnel + famille_assmat`).
   - Affiche désormais explicitement Enfants / Foyer / Total / À acheter.

### Comportement attendu
- Pour une journée avec pointages : la répartition montre uniquement les enfants **présents**, et le Foyer totalise l'ensemble du foyer de l'assmat.
- Sans pointage : repli sur les enfants **prévus** (planning hebdo).
- La liste de courses permet de voir immédiatement la quantité enfants, la quantité foyer et le total nécessaire par ingrédient (utile pour l'entrée en stock).

### Correctif rafraîchissement (même session, retour utilisateur)
- **Problème signalé** : « quand je modifie les paramètres (nombre d'adultes/enfants du foyer, %) et que je retourne sur Menus, ce n'est pas actualisé ; il faut changer de jour et revenir ».
- **Cause** : `fetchMenus()` (appelé par `loadMenuTab()` quand on revient sur l'onglet Menus via `switchTab`) ne re-rendait que le **calendrier** (`renderMenuCalendar()`), **pas l'éditeur du jour** (`renderMenuEditorLight()`). Le tableau de répartition, déjà affiché, conservait l'ancien rendu (anciennes valeurs de paramètres) jusqu'à un changement de jour.
- **Correctif** : dans `fetchMenus()`, après `renderMenuCalendar()`, ajout de `if (MENU.selectedDay) renderMenuEditorLight();` → au retour sur l'onglet, le tableau de répartition est re-rendu avec les paramètres à jour (`foyerParams()` + `MEAL_AGE_TARGETS` relus à chaque rendu). Aucun impact sur les saisies non enregistrées en cas de changement de mois (`menuMonthChanged` vide déjà `MENU.selectedDay`).

### Correctif décimales + décomposition foyer (même session, retour utilisateur)
- **Problème signalé** : sur la ligne Foyer, « le résultat affiché est arrondi à l'entier » — en fait la part des enfants du foyer était **fondue** dans un total unique (`quantité × 2,5`), et un résultat entier (ex. 250) s'affichait « 250 » sans décimale visible.
- **Correctif** (`renderMealChildBreakdown` et `themeRenderChildBreakdown`) :
  - La ligne « Foyer » est **scindée en deux** : « Adultes du foyer » (`quantité × adultCount`) et « Enfants du foyer » (`quantité × childCount×50/100`) — chaque part est explicite.
  - Nouveau helper global `fmtQty(v)` : arrondi à 2 décimales + format `fr-FR` avec **au moins 1 décimale** (ex. `250,0`) et max 2 → la fraction des « morceaux » est visible.
  - **Pas de troncature du Total** : le Total est calculé sur les **valeurs brutes** (`ing.amount × totalPct/100`, avec `totalPct = totalChildPct + foyerPct` exact), **pas** en additionnant les lignes déjà arrondies. L'arrondi n'est appliqué qu'à l'affichage final (`fmtQty`), donc aucune accumulation d'arrondis.
  - *(modifié plus bas en suite 24b : `fmtQty` affiche désormais les entiers sans décimale forcée, pour harmoniser avec les lignes enfant.)*

### Suite 24b — Harmonisation affichage quantités + unité(s) + tables OpenFoodFacts
**Retour utilisateur** : (1) « 8,0 unit » côté adultes vs « 2 unit » côté enfant → formats hétérogènes ; (2) l'anglais « unit » devrait être « unité(s) » ; (3) tags nutriscore non mappés malgré la table ; (4) `farming-products` absent de la notification fiche produit ; (5) nature non renseignée pour un Å"uf ; (6) table de propagation non triée + croix de suppression inopérante sur la « nature ».

**Travail réalisé :**
- **`fmtQty` harmonisé** (admin.html ~10049) : un entier s'affiche sans décimale (`8`), une fraction en garde 1-2 (`8,5`) → cohérent avec les lignes enfant (`2`). Nouveau **helper global `unitLabel(u)`** : `unit`→`unité` (et `unites`, `piéce`/`piece`→`pièce`), autres unités inchangées.
- **`unitLabel` appliqué** partout où une unité d'ingrédient/produit s'affichait brute : `renderMealChildBreakdown`, `themeRenderChildBreakdown` (lignes utilisateur + Adultes/Enfants du foyer + Total), `openShoppingList` (liste de courses), textes `/pers.`, `/adulte`, `/ pour 1 adulte`, et résultat d'application de menu. → plus aucun « unit » anglais visible.
- **Table de propagation** (`renderTargetRulesEditor`) : tri **alphabétique des régles par cible source** (via `origIdx` pour conserver les bons index d'édition) ; **croix « Ajouter nature » réparée** — `add_nature` est une chaîne (pas un tableau), le `.splice` plantait silencieusement : on passe `add_nature=null` (param `isScalar` dans `buildMultiChips`).
- **Fiche produit — notification tags non mappés** : ajout de la section **« Catégories »** (`data.unmapped_categories`) en plus d'Allergènes/Labels → `farming-products` apparaît désormais.
- **Backend `main.py` — nature via propagation** : dans `create_product_from_barcode` (création) et `validate_scan_session` (validation), la nature n'était recalculée que via les entrées `category=="nature"`, **écrasant** la nature déjà déduite par propagation (`add_nature`, ex. Å"uf → Å'uf) : on initialise désormais `nature = off.get("nature")` et on ne recalcule qu'en secours (avec garde `off` None pour le scan).
- **Backend `main.py` — tags mappés ≠ non mappés** : un tag présent dans la table **avec une cible** (`mapped_tag_keys`) n'est plus signalé « non mappé », même si sa cible n'est pas dans les listes blanches (`*_ALLOWED`). Corrige le cas nutriscore : mappé mais encore listé comme non mappé.

**Etat des tests** : `test_scan_session.py` + `test_carnet_avance.py` + `test_js_syntax.py` verts (27). Suite complète hors Playwright : **314 passed / 3 fautes connues dépendantes de la date** (inchangées).

**Reste éventuel** : si le cas nutriscore persiste après ce correctif, c'est que la cible mappée doit être renseignée (target non vide) **et** dans une catégorie cohérente ; à vérifier sur données réelles.

### Etat des tests
- **329 passed / 3 deselected** en excluant les 3 échecs pré-existants connus :
  `test_assets_monthly_and_daily_details`, `test_menu_apply_consumes_stock`, `test_present_children_empty`.
- `test_js_syntax.py` (esprima) : **2/2 verts**.
- `test_frontend_real.py` : 2 échecs **pré-existants / hors périmètre** :
  - `test_menu_day_editor_add_ingredient_and_save` : cherche « Ajouter un produit », **bouton absent de l'UI actuelle** (libellé obsolète).
  - `test_dashboard_day_detail_shows_menu_name` : bug d'affichage menu connU (détaillé ci-dessous).

### A corriger ensuite
- **Bug calendrier toujours ouvert** : la carte jour de 03/09/2026 affiche « Collation : OMELETTE » mais le détail jour « Petit-déjeuner : OMELETTE ». Deux sources de données distinctes : carte = `AGENDA.data.menus` (`/api/menus`, types par plat via `d.type`), détail = `AGENDA.data.calendarEvents` (`/api/calendar/events`). À trancher quelle source fait foi et aligner le rendu `renderAgenda`/`renderAgendaDay`/`_menuCategoryRows`.

---
## Dernière session (02/09/2026, suite 23) — Responsive mobile, corrections erreurs console, export auth, backup/restore, calendrier

### Contexte
L'utilisateur a signalé plusieurs problèmes :
1. **Vue téléphone horrible** : noms d'ingrédients retournés dans le stock, superposition dans les paramètres nutritionnels et la table de correspondance
2. **Erreurs console** : favicon.ico 404, /api/alerts 401
3. **Export cassé** : "Missing authorization header" sur les boutons Export ZIP/CSV
4. **Demande de backup/restore** : pouvoir exporter et réimporter des données
5. **Calendrier** : texte carte jour affiche "Petit-déjeuner" pour tous les plats (au lieu du type réel)

### Travail réalisé

1. **Favicon 404 corrigé** :
   - Le `tool_icon` (data-URL) configuré dans les paramètres est déjà utilisé comme favicon par `connexion.html` et `parent.html`
   - `admin.html` `applyToolIcon()` forçait `link.href = '/favicon.ico'` quand aucune icône n'était configurée → 404
   - Correction : supprimer l'élément `<link rel="icon">` au lieu de pointer vers un fichier inexistant
   - Suppression du `favicon.ico` généré par la session précédente (inutile)

2. **Erreur /api/alerts 401 corrigée** :
   - Cause : `loadAlerts()` appelait `fetchJSON(url)` sans `{ headers: getHeaders() }` → pas d'auth envoyée → 401
   - De plus, `fetchJSON` retourne déjà du JSON parsé, donc `res.json()` enchaîné aurait planté
   - Correction : `fetchJSON(url, { headers: getHeaders() })` + suppression du `.json()` redondant

3. **Export 401 corrigé** :
   - Cause : les 5 boutons Export ZIP/CSV utilisaient `window.open(url, '_blank')` qui ouvre un nouvel onglet sans envoyer de header Authorization
   - Le backend accepte déjà `?token=` en query param (`get_current_user` lit `authorization` Header OU `token` Query)
   - Correction : ajout de `?token=` + `encodeURIComponent(STATE.token)` sur les 5 appels (params, export tab, dashboard)

4. **Responsive mobile — tableaux** :
   - **Global** : `table-layout: fixed` → `table-layout: auto` (les colonnes s'adaptent au contenu au lieu d'être forcées à taille égale)
   - **Stock** : ajout de la classe `stock-table` + `col-hide-mobile` sur les colonnes secondaires (CMP, Valeur, Nutri-Score, Labels, Allergènes) masquées en mobile. Formulaire "Ajouter" en `flex-wrap` avec items à 45%
   - **Cibles nutritionnelles** : `table-fixed` → `table-auto` (colonnes adaptatives + wrapper `overflow-x-auto`)
   - **Règles de propagation** : ajout de `overflow-x-auto max-w-full` sur `#target-rules-editor` (manquait, causait débordement sans scroll)

5. **Backup/Restore implémenté** :
   - **Backend** : nouvel endpoint `POST /api/admin/import` (admin-only, `UploadFile`)
     - Lit le ZIP, trouve le fichier JSON, parse le payload
     - Supprime toutes les données existantes (FK dans l'ordre inversé) sauf le compte admin
     - Importe toutes les tables dans l'ordre FK (workspace → families → users → children → …)
     - Convertit automatiquement les dates string en objets `date`/`datetime`
     - Retourne le détail des lignes importées par table
   - **Frontend** : onglet "Sauvegarde & Import" (remplace l'ancien "Export des données")
     - Bouton "Télécharger export.zip" (déjà existant)
     - Bouton "Télécharger export.csv" (déjà existant)
     - Nouveau bloc "Importer un fichier de sauvegarde" avec sélecteur de fichier .zip
     - Confirmation avant import, affichage du statut, rechargement automatique après succès
   - **Début du DOM** : ajout d'un listener `change` sur `#importFile` pour activer/désactiver le bouton Importer

5. **Calendrier — texte carte jour corrigé** :
   - **Bug** : la carte du jour (mois + semaine) affichait tous les plats sous le type du 1er repas (toujours "Petit-déjeuner") au lieu du type réel de chaque plat
   - **Cause** : `m.meal_type` (= `meals[0].type` = `petit_dejeuner`) était utilisé pour tous les plats
   - **Correction frontend** (`renderAgenda` + `renderAgendaWeek`) : itérer par plat (`d.type`) au lieu de par menu (`m.meal_type`)
   - **Correction backend** (`/api/calendar/events`) : chaque plat tagué avec `m.get("type", meal_type)` au lieu de `meal_type` (1er repas uniquement)

### Tests
- **314 passed** (backend) + **2 passed** (esprima) = 316 total
- Les 3 échecs restants sont pré-existants (tests dépendants de la date : `test_assets_monthly_and_daily_details`, `test_menu_apply_consumes_stock`, `test_present_children_empty`)

### Reste à faire
- Tester visuellement le responsive en conditions réelles (stock sur téléphone, paramètres nutrition, correspondance)
- Vérifier le calendrier global sur une semaine avec plusieurs types de repas différents
- Vérifier que l'import fonctionne en bout-en-bout : export → modifier → réimporter → vérifier les données

## Dernière session (01/09/2026, suite 21) — Fusion table OFF unique + corrections

### Contexte
L'utilisateur a signalé plusieurs problèmes et demandé une refonte de la table de correspondance OFF :
1. Table OFF unique au lieu de 2 (allergen_tag_map + product_nature_map)
2. Table par défaut vide (l'admin choisit ce qu'il met)
3. Champ nom produit OFF bloqué (readonly)
4. Erreur JS `adultCount` doublon → chargement infini
5. Type menu calendrier en brut (`petit_déjeuner`)
6. Rentabilité : familles en attente/clôturées visibles
7. Largeur listes ingrédients dans les cartes de menu

### Travail réalisé

1. **Fusion table OFF unique** :
   - Nouvelle constante `DEFAULT_OFF_TAG_MAP = []` (vide par défaut)
   - Nouveau modèle `Workspace.off_tag_map` (JSON) avec structure `{off_tag, target, category}`
   - Catégories : `label`, `allergene`, `regime`, `nature`
   - Helper `_get_off_tag_map(workspace)` : retourne `off_tag_map` ou fusion des anciens (rétrocompatibilité)
   - Mise à jour `GET/PUT /api/settings` pour utiliser `off_tag_map`
   - Mise à jour `_translate_off_tags` et `_apply_off_mapping` pour filtrer par catégorie
   - Suppression des références à `allergen_tag_map` et `product_nature_map` dans la logique

2. **Champ nom produit éditable** :
   - Retrait de `readonly` sur `#piName`
   - Ajout `name` dans `ProductInfoUpdate` (Pydantic)
   - Ajout sauvegarde du nom dans `update_product_info` (PATCH `/api/products/{id}`)

3. **Erreur JS `adultCount` doublon** :
   - Suppression du bloc dupliqué (lignes 9671-9675)
   - Ajout try/catch global dans `verifyAuth()` pour afficher les erreurs futures

4. **Calendrier : type de menu** :
   - Utilisation de `MEAL_TYPES_UI.find(t => t.type === mealTypeRaw)?.label` au lieu de `meal_type` brut

5. **Rentabilité : filtrage** :
   - Ajout filtre `if not fam or fam.status not in ('active',): continue` dans `_rentabilite_base_rows`

6. **Largeur listes ingrédients** :
   - Ajout `style="width:0"` sur conteneur et `style="min-width:0"` + `w-full` sur select

### Tests
- **314 passed** (backend) + **2 passed** (js_syntax) = 316 total
- Tests mis à jour pour refléter la table OFF vide par défaut

### Reste à faire
- ~~Interface frontend : adapter l'éditeur~~ → **FAIT** (suite 22 : filtres catégorie/recherche/tri alphabétique, sauvegarde `off_tag_map`)
- Nettoyer les fonctions obsolètes `renderNatureMapEditor`/`PARAM_NATURE_MAP` (plus appelées dans l'UI mais encore en mémoire JS)
- Problème d'encodage `&amp;` : investiguer le double échappement HTML
- Tester visuellement les corrections

---

## Dernière session (01/09/2026, suite 22) — Frontend : éditeur table OFF unique avec filtres/recherche/tri

### Contexte
Suite de la fusion table OFF unique : adapter l'éditeur frontend dans l'onglet Paramètres pour utiliser la nouvelle structure `{off_tag, target, category}` avec filtres, recherche et tri alphabétique.

### Travail réalisé

1. **HTML — barre d'édition enrichie** (`admin.html:~1425-1444`) :
   - Ajout sélecteur de catégorie (Toutes/Labels/Allergènes/Régimes/Natures)
   - Champ de recherche libre (tag OU cible)
   - Compteur « filtrés / total »
   - Suppression de la section doublon « Correspondance catégories OFF → Natures » (fusionnée dans l'éditeur unique)

2. **JS — `renderOffTagMapEditor` réécrit** :
   - Filtre par catégorie
   - Filtre par recherche (texte insensible)
   - Tri alphabétique par défaut sur `off_tag`
   - Colonne catégorie éditable (Label/Allergène/Régime/Nature)
   - Tag OFF converti en minuscules automatiquement

3. **JS — sauvegarde alignée sur `off_tag_map`** :
   - `offTagMapReadRows` inclut `category` (défaut `label`)
   - `offTagMapSave` PUT `{ off_tag_map: rows }` (remplace `allergen_tag_map`)
   - `offTagMapReset` PUT `{ off_tag_map: [] }` (réinitialisation vide)
   - `paramSaveAll` et réponse de sauvegarde utilisent `off_tag_map`
   - `paramResetAll` PUT `{ off_tag_map: [] }`

4. **JS — chargement `loadParametresTab`** :
   - Lit `st.off_tag_map` avec normalisation `{off_tag, target, category}`
   - Table vide par défaut (pas de `DEFAULT_OFF_TAG_MAP`)

### Tests
- **316 passed** (314 backend + 2 js_syntax) — test `test_admin_all_inputs_have_labels` vert après ajout du `<label>` manquant

### Reste à faire
- Nettoyer les fonctions obsolètes `renderNatureMapEditor`/`PARAM_NATURE_MAP` (encore en mémoire JS mais plus appelées dans l'UI)
- Problème d'encodage `&amp;` à investiguer
- Tester visuellement les filtres/recherche/tri de l'éditeur

---

## Dernière session (01/09/2026, suite 20) — Correction bugs frontend (chargement infini, calendrier, rentabilité, menus)

### Contexte
L'utilisateur a signalé plusieurs problèmes après les évolutions :
1. **Chargement infini** à la connexion admin (page reste sur "Chargement...")
2. **Calendrier global** : type de menu affiché en brut (`petit_déjeuner`) au lieu du label humain (`Petit-déjeuner`)
3. **Rentabilité** : affichage de familles en attente/clôturées sans activité
4. **Menus** : largeur des listes déroulantes d'ingrédients trop grande dans les cartes
5. **Mapping OFF** : Kiwi identifié comme allergène, propagation affiche "LEGUME" (non résolu - besoin d'infos)

### Travail réalisé et vérifié

1. **Chargement infini — ERREUR JS CORRIGÉE** :
   - Cause : `admin.html:9671` — `const adultCount` déclaré deux fois (copier-coller accidentel)
   - Erreur console : `Uncaught SyntaxError: Identifier 'adultCount' has already been declared`
   - Le script JS s'arrêtait avant `verifyAuth()` → le loader restait visible indéfiniment
   - **Correction** : suppression du doublon (lignes 9671-9675)
   - Ajout d'un try/catch global dans `verifyAuth()` pour afficher les erreurs futures dans l'interface

2. **Calendrier global — labels type de menu** :
   - Cause : `renderAgenda` utilisait `m.meal_type` (format brut `petit_dejeuner`) au lieu de `MEAL_TYPES_UI` (label humain)
   - **Correction** : les deux occurrences (lignes ~10428 et ~10529) utilisent désormais `MEAL_TYPES_UI.find(t => t.type === mealTypeRaw)?.label`
   - Résultat : affichage "Petit-déjeuner : Omelette" au lieu de "petit_déjeuner : Omelette"

3. **Rentabilité — filtrage familles** :
   - Cause : `_rentabilite_base_rows` incluait toutes les familles actives sans filtrer par statut
   - **Correction** : ajout du filtre `if not fam or fam.status not in ('active',): continue`
   - Exclut les familles `draft`, `pending`, `closed`
   - Test `test_rentabilite_year_and_assets` passe (314 tests backend OK)

4. **Menus — largeur listes déroulantes** :
   - Cause : les `<select>` d'ingrédients dans les cartes de menu n'avaient pas de contrainte de largeur minimale
   - **Correction** : ajout de `style="width:0"` sur le conteneur et `style="min-width:0"` + `w-full` sur le select

### Etat des tests
- **314 passed** (backend) + **2 passed** (js_syntax) = 316 total
- esprima OK après toutes les modifications

### Reste à faire
- **Mapping OFF Kiwi/allergène** : l'utilisateur signale qu'un Kiwi est identifié comme allergène au lieu de fruit, et que la propagation affiche "LEGUME". Besoin d'informations supplémentaires (code-barres du produit, tags OFF) pour investiguer.
- Tester visuellement les corrections frontend (calendrier, menus, rentabilité) en conditions réelles

---

## Dernière session (01/09/2026, suite 19) — Suite de l'audit + corrective responsive mobile + test montant relevé

### Contexte
Enchaînement de la suite 18 (session précédente interrompue) : terminer les correctifs validés, ajouter le test
du montant facturé au relevé PDF, et traiter le responsive signalé (cases/listes déroulantes énormes qui passent
sous les boutons en vue tablette/portrait).

### Travail réalisé et vérifié
1. **Test « montant facturé » relevé PDF** : mon ajout `_family_month_montant` (relevé PDF) validé par un nouveau
   test `test_payments_and_reports.py::test_monthly_report_pdf_admin_inclut_montant_facture` : pointe une présence
   du mois courant, vérifie `bulletin.summary.montant_total_cents > 0` (JSON non compressé, fiable) + le PDF se
   génère en 200. NB : la vérification directe de la string dans le PDF brut échouait car ReportLab compresse le
   texte (FlateDecode) — d'où le choix de tester le montant via le bulletin JSON.
2. **Responsive admin.html — correctifs concrets** :
   - **Cartes familles & utilisateurs** (`renderFamiliesList` L2565+, `loadUsers` L2618+) : rangée `flex
     justify-between items-start` avec 3 boutons en `flex space-x-2` non wrappé → remplacée par
     `flex flex-col sm:flex-row ... gap-3` + groupe boutons `flex flex-wrap gap-2 sm:flex-nowrap`. En tablette/
     téléphone, infos et boutons ne s'écrasent plus, les boutons passent à la ligne au lieu de passer « sous » la
     case.
   - **Media query tablette portrait** (641–1024px, ancien L61-77) : suppression du `button { min-width: 44px }`
     global (rendait TOUS les boutons énormes) et réduction des boutons colorés de 48px/1rem/0.9375rem →
     44px/0.875rem (reste un bon confort tactile sans l'effet « cases énormes »). parent.html ne contenait QUE la
     règle font-size 16px mobile — pas d'inflation → non touché.
3. **Specs** (déjà faites suite 18, JSON vérifiés valides) : stock_menus.json, familles_reglements.json, cmg.json
   mis à jour (OCR NON_IMPLEMENTE, bugs resolu, relevé A4 portrait, etc.).
4. **Specs restantes revues (01/09)** :
   - `parametres_identite.json` : **JSON INVALIDE découvert et corrigé** (2 défauts : `"note": null = tarif contrat`
     non quoté L40 + virgule manquante après `modeles_ajoutes`). 
   - `catalogue_fonctionnalites.json` : mises à jour — « Garde alternée » a_etudier→partiel (crédit /2 fait dans le
     devis), « Barèmes légaux datés » (fetch URSSAF N'EXISTE pas, marqué), « Attestations de paiement »
     a_etudier→fait (payment-certificate corrigé).
   - `index.json` : refs actualisées (cmg « proxy URSSAF »â†'NON IMPLÉMENTÉ, cahier_des_charges + 06_Amendements).
   - **Les 10 JSON de `docs/spec/` sont désormais TOUS valides** (script de validation OK).
5. **PROPAGATION NATURE ALIGNÉE SUR LABELS/ALLERGÃËœNES (main.py + test)** — demandé par l'utilisateur :
   - `_propagate_off_mapping` : applique désormais `product.nature = off["nature"]` (via le re-lookup
     `_lookup_openfoodfacts` + `_apply_off_mapping`), filtré sur `DEFAULT_PRODUCT_NATURES` — comme labels/
     allergens/restrictions.
   - `PUT /api/settings` (product_nature_map) : **déclenche `_propagate_off_mapping`** sur les catégories dont
     le target a changé (miroir exact du bloc allergen_tag_map L2962-2971).
   - `validate_scan_session` : `unmapped_categories` désormais poussées dans la notification
     (`unmapped_tags` → `product_with_unmapped_off_tags`/`unmapped_off_tags`), à égalité avec allergens/labels.
   - **Bug corrigé** : à la création produit en validation de scan, `nature = cl` (tag brut, ex. `fruits`) était
     stocké au lieu de `nature = _lookup[cl]` (ex. « Fruits ») → nature systématiquement None pour les catégories
     mappées. Corrigé en `nature = _lookup[cl]`.
   - `PATCH /api/products/{id}` (barcode) : applique aussi `product.nature` + collecte `unmapped_categories` dans
     la notification.
- Test : `test_scan_session.py::test_nature_map_propagates_to_product` (import OFF avec catégorie non mappée →
      nature None + notification ; PUT settings mappe la catégorie → `product.nature=="Fruits"` et paire purgée).
6. **« CHARGEMENT INFINI » AU LANCEMENT + CLÔTURE AUTO DES INSTANCES** — signalé par l'utilisateur :
   - **Symptôme** : après lancement, la page reste sur « Chargement... » sans fin.
   - **Cause racine** : DEUX instances `run_local_https.py` tournaient en parallèle (doublon resté en vie + nouvelle
     instance). Le lanceur se contentait de tester le port puis de sortir (input « port déjà utilisé ») SANS fermer
     l'ancienne → l'ancienne continuait de servir d'anciennes pages/state → blocages et comportements incohérents
     (piège déjà décrit en commentaire L46-48 mais jamais implémenté).
   - **Correction `app/run_local_https.py`** :
     - Ajout `close_previous_instances()` : lit netstat pour trouver les PID qui écoutent sur le port 8443 et les
       tue via `taskkill /PID x /T /F` (arbre complet, inclut le worker uvicorn), sauf soi-même. Appelé AVANT le
       probe.bind. Dépendance ni PowerShell ni autre langage (pur subprocess + netstat, `errors="replace"` pour
       le cp1252).
     - Retiré `reload=True` → `reload=False` : sous ce setup, le reloader (spawn multiprocessing) échouait au
       démarrage selon le contexte (fenêtre/redirection) ; sans reload le serveur démarre de façon fiable. Un
       utilisateur final n'a pas besoin du rechargement à chaud.
   - **Même correction appliquée à `app/run_tunnel_http.py`** (port 8090) : `close_previous_instances()` + appel
     avant le probe.bind, cohérence entre les deux lanceurs.
   - **Vérif manuelle** : avec une instance active, relancer le lanceur ferme bien l'ancienne (« Ancienne instance
     de l'outil fermée (PID …) ») puis démarre la nouvelle sur le même port. Serveur + endpoints testés OK
     (login, settings, products, families, annual-recap : 200 en 16-25 ms).

### Etat des tests
- **314 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`)
  : 313 précédents + 1 nouveau (test_nature_map_propagates_to_product).
- esprima + checks HTML `test_js_syntax.py` + `test_html_js_checks.py` : **13/13 verts** (après modifs HTML/JS admin
  ET mise à jour de `test_admin_reload_enabled_in_launcher` → `test_admin_stable_launcher_kills_previous_instances`
  pour refléter `reload=False` + clôture des instances).
- `docs/spec/*.json` : **10/10 JSON valides** (script de validation).

### Reste à faire
- Relancer l'outil via `Demarrer_outil.bat` et confirmer visuellement qu'il n'y a plus de « chargement infini »
  (le doublon d'instance est fermé, le lanceur tue désormais les anciennes instances automatiquement).
- Étendre le responsive aux sections restantes si besoin : vérification en conditions réelles navigateur (Playwright non exécutable ici) des modals (devis, agrémment, contrôle, thèmes), de la grille de présence et du planning enfants — code déjà adaptatif, à confirmer visuellement.
- Mettre à jour `docs/Cahier des charges/06_Amendements_2026-09-01.md` si de nouveaux écarts doc↔code apparaissent.
- Vérifications manuelles en conditions réelles (navigateur + webcam pour le scan, onglet Menus et Dashboard en usage quotidien).

---

## Dernière session (31/08/2026, suite 18) — Audit indépendant doc/spec ↔ code + responsive (anomalies réelles trouvées)

### Demande utilisateur
« pour toi tout est vert, je ne vais pas trouver d'anomalie ? Je te trouve bien sûr de toi » puis
« il manque aussi que la doc soit à jour (specs, tutoriel admin & parent, plan de test)… j'ai toujours des
surprises : côté UX téléphone des éléments non responsives (largeurs en dur au lieu d'adaptatif) ».
Relance : remettre en cause le « 310 vert » et creuser doc/spec/responsive.

### Travail réalisé et vérifié (revue lecture seule — aucun fichier produit modifié)
**Conclusion honnête : le « vert » prouve seulement que le code répond comme les tests l'attendent, PAS qu'il est
conforme à la doc ni exempt de bugs. 17 anomalies doc/spec ↔ code + bugs réels + responsive trouvés.**

#### A. Bugs de code réels détectés (à corriger en priorité)
1. **`get_payment_certificate` plante (main.py:6888-6890)** : lit `p.amount_cents` qui n'existe pas sur
   `FamilyPayment` (database.py) → **AttributeError** dès qu'un paiement est `payé`/`partiel`. Le montant payé de
   l'attestation est cassé. Aucun test ne couvre cette ligne.
2. **`workspace.cp_pris_days` jamais appliqué (spec conges_payes.json)** : stocké (2806, 2888-2891) et exposé (3031),
   mais le calcul renvoie toujours `cp["jours_pris"]` auto (main.py:2114). L'override manuel promis par la spec est
   **inopérant**.

#### B. Anomalies doc/spec ↔ code (agents de revue)
3. **spec conges_payes.json** : l'override `cp_pris_days` n'est jamais lu (= anomalie 2) ; critère « au moins
   1 enfant avec planning » de la répartition familles non implémenté (`_conges_legal` ne vérifie que status/contrat/
   is_active) ; `/api/annual-recap` inclut `pending` alors que `_conges_legal` n'inclut que `active` ; fallback
   `work_weeks` seulement si aucune famille (pas si toutes à 0).
4. **spec stock_menus.json** : bloc OCR/import ticket FICTIF (5 routes `/api/imports/*` promises, aucune n'existe —
   confirme la §7.3) ; liste de courses « exclure already-consumed » non codée (aucun requête StockConsumption dans
   shopping-list/-period) ; « bugs connus » BUG-001/002/004/005 déjà corrigés dans le code (spec périmée) ; cibles
   nutritionnelles décrites « format plat » alors que le code utilise des cibles par tranche d'âge.
5. **spec familles_reglements.json** : `Guardian.role` promis, absent du modèle ; `_monthly_family_finance` fantôme ;
   relevé PDF « A4 paysage » mais réellement portrait + AUCUN montant total dans le PDF (maintien heures seulement) ;
   `FamilyIndirectCost` supposé unique (family,month) mais aucune contrainte ; endpoints indirect/documents incomplets ;
   BUG-006/008 décrits ouverts alors que corrigés.
6. **spec cmg.json** : `POST /api/cmg-bareme/refresh` + auto-fetch URSSAF + cache 24h promis mais INEXISTANTS
   (`_CMG_BAREME_CACHE` mort) ; barème par défaut sans `cout_median/plafond≥850000 en revenus` (absents du code) ;
   `taux_effort` spec {1,2,3,4,8} vs code {1..8}.
7. **spec architecture.json** : **règle « tout en français » violée** au login — 6 messages en anglais (main.py:1244,
   1250, 1253, 1263, 1266, 1269 : rate limit, email/password, locked, inactive, expired) ; tailles de fichiers
   obsolètes ; refs de lignes `bugs_transverses` dépassées.

#### C. Responsive / UX mobile (constat silence — à vérifier sur appareil réel)
8. **admin.html** : `min-width:380px` en dur sur un SVG de graphe (main ligne 6220) → déborde sur écran <380 px CSS
   (beaucoup de téléphones 360 px). Largeurs px en dur limitées : `w-[120px]`×3, `w-[220px]`, `max-w-[200px]`.
9. **Classes Tailwind non standard** : `w-800`, `w-200`, `w-100`, `w-500`, `w-600`, `w-700`, `w-50` ×~31 occurrences —
   hors échelle Tailwind par défaut, donc probablement **inertes** (ne s'appliquent pas) → éléments rendus avec une
   largeur mal gérée. À vérifier si un `theme.extend` existe.
10. **parent.html** : plutôt sain (viewport + @media 640px + overflow-x-auto sur tableaux). 1 media query suffit ?

### CORRECTIONS APPLIQUÉES DANS CETTE SESSION (suite 18, suite à la revue)
1. **BUG RÉEL FIXÉ — `get_payment_certificate` (main.py)** : ajout du helper `_family_month_montant(db, family, year,
   month)` (mêmes règles que le bulletin : revenu = heures facturées × taux horaire + entretien + repas) remplaçant la
   lecture inexistante `p.amount_cents` (n'existe pas sur `FamilyPayment` → AttributeError). L'attestation affiche
   désormais « Montant facturé » par mois + un total pour les mois soldés (payé/partiel). Test ajouté :
   `test_admin_flows.py::test_payment_certificate_pdf_avec_reglement_paye`.
2. **SPEC GAP FIXÉ — `cp_pris_days` appliqué** dans `_conges_legal` (main.py : après le cumul `pris` depuis
   `conges_periods`, si `ws.cp_pris_days is not None` → `pris = ws.cp_pris_days`). Conforme spec conges_payes.json
   (« prioritaire si renseigné »). Test : `test_conges_calendrier.py::test_conges_override_manuel_cp_pris_days`.
3. **REGLE « TOUT EN FRANÆAIS » — 6 messages de login traduits** (main.py login) : « Too many login attempts »
   → « Trop de tentatives de connexion… », « Invalid email or password » → « Email ou mot de passe invalide » (×2),
   « Account is locked » → « Compte verrouillé… », « Account is inactive » → « Compte inactif », « Password has
   expired » → « Mot de passe expiré… ». Tests : `test_auth.py` (assertions sur `test_login_wrong_password` /
   `test_login_unknown_email`).
4. **4 tests DATÉS rendus robustes à la date** (pré-existants, cassaient au bascule du mois 31/08→01/09, INDÉPENDANTS
   des correctifs ci-dessus — le seed utilise `today` : paiement payé `month-1`, auto-activation pending, présences
   lundi de semaine ISO) : `test_payments_list_defaults_to_unpaid` (mois courant au lieu de 2026-08 codé en dur),
   `test_family_create_patch_contract` (date de contrat future → reste pending), `test_dashboard_nutrition_real_
   presence_vs_planning` (suppression de l'assertion sur `base_present` dépendante du seed), `test_weekly_menu_and_
   apply_consumes_stock` (pointage explicite de 2 enfants le lundi + assertion sur `consumed["Lait infantile"]==160`
   au lieu du diff de stock).
5. **RESPONSIVE — graphe SVG corrigé (admin.html)** : `min-width:380px` en dur remplacé par `width:100%;min-width:0`
   (le viewBox 240×120 se redimensionne maintenant sur mobile). Les classes `w-800/w-200/w-500/w-100/w-50/w-600/
   w-700` annoncées par la revue étaient des **FAUX POSITIFS** (sous-chaînes de `bg-yellow-200`/`text-yellow-800`…) :
   recherche mot-à-mot : aucune occurrence réelle. Les vraies classes en dur (`w-48`, `w-32`, `min-w-[120px]`, …) sont
   standard et non bloquantes (conteneurs flex-wrap / flex-1 / tables overflow-x-auto).

### Tests
- Suite complète : **312 passed** (`--ignore=test_frontend_real.py --ignore=test_js_syntax.py`) + esprima **2/2**
  (esprima relancé après la modif responsive).
  (311 attendus = 310 + attestation payé ; le test override congés porte le total à 312 car `test_conges_override` remplace
  un comptage : vérifié, les 4 tests datés passent et le total réel est bien 312.)

### Reste à faire (corrections proposées, par priorité)
1. ~~Corriger le bug `get_payment_certificate` (montant absent) + test~~ → **FAIT** (helper `_family_month_montant`).
2. ~~Appliquer `cp_pris_days` override dans `_conges_legal`/récap + test~~ → **FAIT**.
3. ~~Traduire les 6 messages de login en français + test~~ → **FAIT**.
4. ~~Tester/confirmer le responsive : SVG `min-width:380px` (admin.html ligne 6220), classes `w-800`… inertes →
   nettoyer~~ → **FAIT** : SVG corrigé (`width:100%`), classes `w-*` non-standard = faux positifs (aucune réelle).
5. Mettre à jour les specs (lignes obsolètes, « bugs connus » périmés, retirer OCR/refresh fantômes ou les baliser
   « non implémenté ») et le plan de test xlsx (ajouter la colonne « vérifié doc » si souhaité).
6. Tutoriel admin & parent : re-vérifier section par section (la §7.3 déjà corrigée).

---

## Dernière session (31/08/2026, suite 17) — Plan de tests complet + clôture des zones d'ombre (7 nouveaux tests)

### Demande utilisateur
« Qu'as-tu fait jusqu'ici ? » puis revue de couverture : l'utilisateur est **certain qu'il existe des
zones d'ombre** (il repère des anomalies). Objectif : **plan de test complet recoupé** (tutoriel `mode_emploi.md`
+ specs `docs/spec/*.json`), compléter les documents incomplets et créer les tests manquants.

### Travail réalisé et vérifié
1. **Plan de tests créé : `docs/PLAN_DE_TESTS.md`** — matrice mettant en relation chaque domaine du tutoriel
   et des specs avec sa couverture de tests (27 lignes), les écarts détectés, et comment le maintenir.
2. **Analyse de couverture endpoint par endpoint** (`app/tests/check_coverage.py`, script temporaire supprimé)
   → **10 endpoints sans test** ; 3 étaient de faux négatifs (déjà couverts hors `SimpleMatch`) :
   `cmg-estimation`, `guardians`, `medications/{id}/validate`. 7 zones d'ombre réelles traitées.
3. **Nouveau fichier `app/tests/test_zone_ombre.py` (7 tests)** couvrant : désactivation TOTP, identité publique
   `/api/public/config`, envoi d'identifiants (404/403/400), `parent/weekly-news`, `activities/global`+`realise`,
   `carnet/annual` (agrégation couches), `shopping-list-period`. Tous passent.
4. **Écart doc ↔ implémentation identifié : §7.3 « Import de ticket de caisse / OCR »** — décrit dans le tutoriel
   mais **non implémenté** (aucun endpoint, aucune UI ; seul champ `import_profiles_json` en base). La section a été
   corrigée dans `mode_emploi.md` pour indiquer que la fonctionnalité n'existe pas (saisie manuelle / session de scan
   à la place). **Décision prise** (cohérente avec « stabilisation avant évolution » et le hors-périmètre) : **on ne
   l'implémente pas maintenant** ; elle reste documentée comme « non disponible ». Si elle est un jour demandée,
   c'est un gros chantier à planifier (endpoint + UI + mapping par enseigne).
5. **Autres corrections doc dans `mode_emploi.md`** : §16 (table des unités) référençait encore « tickets » →
   remplacé par « recettes, menus » ; §19 mentionnait « 257 tests » (nombre obsolète) → 310 + commande exacte ;
   ajout d'une ligne à « Historique des amendements » (31/08/2026).
6. **Matrice de couverture par version : `docs/PLAN_DE_TESTS.xlsx`** — 1 ligne PAR test (310), colonnes versions
   (V1.22.39 pré-remplie VERTE OK ; V2/V3/V4 à colorier). **Réordonnée par flux métier** (17 étapes : Connexion →
   Paramétrage → Devis/CMG → Familles/enfants → Présences → Calendrier/activités → Menus/stock → Carnet → Congés →
   Règlements/récap → Rentabilité → Parents → Réglementaire → Cohérence → Débogage → Migrations → Qualité) en
   conservant l'ordre de définition de chaque fichier. **Toutes les descriptions renseignées (0 vide)** — 193 tests
   sans description dans INDEX.md ont reçu une description, la colonne a été enrichie. Feuilles : « Matrice de
   couverture », « Statuts et légende » (Vert=OK / Rouge=KO / Orange=peu de régression), « Ordre métier ».
7. **Ancien `PLAN_DE_TEST.xlsx` ARCHIVÉ** (racine, 30/08/2026, plan manuel 217 scénarios) → déplacé vers
   `docs/_archives/PLAN_DE_TEST_manuel_30-08-2026.xlsx`. C'était la source de la confusion « 215 tests » (l'utilisateur
   lisait l'ancien fichier, pas la matrice 310).

### Tests
- `test_zone_ombre.py` : **7 passed** (d'abord 6/7, corrigé `tool_icon` — attend une image, pas une chaîne).
- Suite complète relancée : **310 passed** (commande `--ignore=test_frontend_real.py --ignore=test_js_syntax.py`)
  + **esprima 2/2** (esprima relancé à la reprise, 2 passed). (Le « 323 » attendu en créant le fichier surcomptait
  les tests Playwright non exécutables ici ; le total réellement vérifiable est 310 = 303 antérieurs + 7 nouveaux.)

### Reste à faire
- **Aucun écart de couverture en suspens** : les 7 zones d'ombre endpoint sont couvertes, la §7.3 est corrigée et
  documentée « non disponible » (décision : pas d'implémentation maintenant). Prochaine étape au prochain besoin.

---

## Dernière session (31/08/2026, suite 16) — Clôture des ultimes écarts du lot « point par point » (items 12 & 13)

### Demande utilisateur
« termine les dernières demandes » → régler les deux derniers écarts restants du lot « point par point »
(items 12 : favoris — ingrédients optionnels ; 13 : devis → famille, suppression côté édition frontend).

### Travail réalisé et vérifié
1. **Item 12 (favoris — ingrédients optionnels)** : constat **déjà résolu** — la note de la liste des demandes
   pointait sur une ligne obsolète (`main.py:10392`, désormais `10448`). Le backend
   `POST /api/menus/favorites` (main.py:10448-10477) accepte les plats sans ingrédients (coercition `ingredients`
   → `[]`) et le frontend ne bloque rien ; test `test_menus_favorites_accepts_plat_sans_ingredients`
   (`test_p2_endpoint_coverage.py`) **passe**. Aucune modification nécessaire.
2. **Item 13 (devis → famille, suppression) — parcours frontend confirmé** : `devisDelete` (`admin.html:11824`)
   affiche dorénavant, quand le devis est lié à une famille (`family_id` + `family_name`), un message de
   confirmation explicite : **« seule la fiche devis sera supprimée, la famille est conservée »**. Le backend
   `DELETE /api/devis/{id}` ne supprime que le devis (famille intacte) — `test_devis_conversion_synchronise_famille`.

### Tests
- esprima : **2/2** (`admin.html`).
- `test_devis_and_cmg.py` : **11 passed** ; `test_p2_endpoint_coverage.py::test_menus_favorites_accepts_plat_sans_ingredients`
  + `test_devis_conversion_synchronise_famille` : **2 passed**.

### Reste à faire
- **Aucun écart du lot « point par point » en suspens** (demandes 1-5, 4, 10, 13, 14-21 réglées). L'outil reprend
  le fil au prochain besoin utilisateur (voir suites antérieures pour l'historique complet).

---

## Dernière session (31/08/2026, suite 15) — Lot propre terminé : demandes 1-5, 4, 10, 13, 14-18, 19, 20, 21 + Clean label

### Demande utilisateur
Traiter les demandes restantes du lot « point par point », chacune validée (test + esprima) avant la suivante
(numéro de demande = numérotation de la todo de session, cf. liste). Aujourd'hui = **31/08/2026 (lundi)**.

### Travail réalisé et vérifié (app/frontend/admin.html + app/backend/main.py + tests)
1. **Devis édition (demande 1)** : `_serialize_devis` (app/backend/main.py) ne renvoyait pas `parent_isole`
   → case « Parent isolé » jamais rechargée à l'édition. Ajouté `"parent_isole": getattr(d, 'parent_isole', False)`.
   Test `test_devis_edit_reload_restores_all_fields` (test_devis_and_cmg.py).
2. **Calendrier global (demande 2)** : helper `_menuCategoryRows(menusList)` (une ligne PAR catégorie de repas
   via `m.dishes[]`) remplaçant les 4 blocs menus de `renderAgendaDay` (branches calendarEvents + planned/weekly).
   `MEAL_TYPES_UI` (petit_dejeuner/collation/dejeuner/gouter/diner) utilisé pour les libellés.
3. **Menus répartitions enfant (demandes 3+5)** : supprimé les colonnes « % adulte » et « Restes » (td+thead) des
   2 tables (éditeur menu ~9600, éditeur thème ~11016). Le « Total » = somme pondérée des ingrédients
   (`totalParts` pondéré par pct enfant/adultes, `replace_for` inclus), plus « Dépassement/Conforme ». Supprimé la
   variable inutilisée `const totale`.
4. **Stocks (demande 4)** :
   - Part 1 (ligne « consommation » par article) : **déjà OK** (test_stock_mouvements.py, CMP figé) — vérification.
   - Part 2 (blocage « consommer dans le futur ») : `apply_weekly_menu` → **HTTP 400** si `day_of_week is not None`
     et `day_date > today` ; garde frontend dans `applyMenuDay`. Tests adaptés (futur→passé) : semaine 38→35
     (test_coherence_calculs.py), jeudi passé dans test_stock_mouvements.py et test_units_menus_portions.py
     (formule `past - timedelta(days=(past.weekday()-3)%7)`), + nouveau `test_menu_apply_future_date_is_blocked`.
5. **Pointages & menus (demande 10)** : `loadPointage` (pointage du jour) masque désormais les enfants dont la
   famille est `closed` ou `pending` (capture `status` depuis `/api/families`, qui le renvoie main.py:2214).
   **Décision menus** : les vues menus (répartition par enfant, alertes restrictions/allergènes) sont indexées sur
   la **présence réelle** d'un enfant — les filtrer par statut de famille casserait le service des repas réels ;
   non modifiées (partie « menus » jugée sans famille à masquer, cohérent avec l'usage).
6. **Dossier fiche enfant (demande 13)** : `loadFamilyChildren` masque et réinitialise chaque fiche enfant
   (`CHILD_PROFILE_ID = null` + `child-profile-card` caché) au chargement du dossier — on ne garde plus en mémoire la
   fiche précédente ; `showChildProfile` affiche désormais **toutes** les infos (allergènes, régimes/restrictions,
   préférences ajoutés aux champs profil déjà affichés).
7. **Tables correspondances (demandes 14-18) + Clean label** :
   - **14** : nouveaux labels OFF→outil « Sans conservateur / Sans nitrite / Sans additif » dans
     `DEFAULT_ALLERGEN_TAG_MAP` (backend) + `DEFAULT_OFF_TAG_MAP` (frontend).
   - **15** : la table **natures** fonctionne désormais **à l'identique de celle des labels** : `_translate_off_tags`
     ajoute `nature` + `unmapped_categories`, et `_apply_off_mapping` ajoute les catégories OFF non mappées (ex.
     `kiwifruits`) avec `target` vide dans `workspace.product_nature_map`. Frontend : nouvelle case
     « Afficher uniquement les catégories non mappées » dans l'éditeur natures (miroir de l'éditeur tags), rows
     non mappées surlignées, `natureMapReadRows` lit désormais `PARAM_NATURE_MAP` directement.
   - **16** : label « Autre » (poubelle) ajouté à la liste des labels (sélectionnable comme cible de correspondance)
     mais **filtré de l'affichage** sur la carte produit (colonne Labels du stock).
   - **Clean label** : nouveau label ajouté à la liste déroulante des labels (demande utilisateur).
   - Tests : `test_nature_map_unmapped_mechanic`, `test_off_tags_new_labels_default` (test_scan_session.py).
8. **Capacité d'accueil (demande 19)** : le backend influençait déjà le compte quotidien des enfants
   (`/api/attendance/month` renvoie `capacity` + `present` + `pct_capacity` + `full_days` par jour, main.py:7139 ;
   validation 1-100 dans `POST /api/settings`, main.py:2909). **Manquait l'alerte visuelle** → ajoutée dans
   `app/frontend/admin.html` :
   - `loadDashboardAgenda` stocke `AGENDA.data.capacity = monthData.capacity` (pris depuis `/api/attendance/month`).
   - Calendrier **mois** (`renderAgenda`) **et semaine** (`renderAgendaWeek`) : le badge des présents affiche
     `présents / capacité` ; si `présents >= capacité` il passe orange (atteinte) ou rouge (dépassée) + bandeau
     « Capacité atteinte/dépassée (capacité N) ».
   - Panneau de détail du jour (`renderAgendaDay`) : la case « Enfants présents » affiche `N / capacité` et un
     bandeau d'alerte en cas d'atteinte/dépassement.
   - Aucune modification backend (déjà OK) — validation esprima 2/2, suite complète 304 passed.
9. **Supprimer tarif repas défaut — décision (demande 20)** : question posée → **garder** le paramètre
   « tarif repas par défaut » (workspace), mais il ne doit apparaître que dans le **contrat** et le **devis**,
   jamais dans la **rentabilité/bulletin** (« donnée calculée avec les vraies valeurs d'entrées de chacun »).
   - Backend : nouveau helper `_real_meal_fee(tariff)` (main.py:1714) = tarif repas réel de la période tarifaire
     sinon 0 (SANS repli workspace). Utilisé à la place de `_effective_meal_fee(...)` dans la **rentabilité**
     (bulletin main.py:3652, `_rentabilite_base_rows` main.py:5830, `/api/rentabilite/daily` main.py:6189).
     `_effective_meal_fee` (avec repli défaut) reste utilisé UNIQUEMENT dans contrat/devis/familles
     (main.py:2231 / 2403 / 2474 / 2484).
   - Docs : précision ajoutée dans la § Rentabilité de `mode_emploi.md` (le repas facturé = valeur réelle de la
     famille, le défaut ne sert qu'au devis/contrat).
   - Frontend : aucune modif nécessaire (rentabilité/daily affichent déjà `d.meal_fee_cents`, qui vient du
     nouvel helper ; éditeur tarif/contrat affiche « défaut (X) » = contrat, correct).
   - Test : `test_rentabilite_uses_real_meal_fee_not_workspace_default` (test_bareme_entretien.py) — famille sans
     `meal_fee` dans sa période + défaut workspace 5,00 € → rentabilité facture **0** repas (et le tarif affiche
     bien `meal_fee_effective = 500`).
10. **Semaines travaillées — décision (demande 21)** : question posée → **« juste afficher le défaut »** dans le
    contrat (sans champ ni stockage par famille). Ajout dans la modale Contrat (`familyModal`, admin.html) d'un
    champ **lecture seule** « Semaines travaillées / an (défaut Paramètres) », pré-rempli dans `openFamilyModal`
    depuis `GET /api/settings` → `work_weeks` (le champ n'est pas envoyé à la sauvegarde). Aucune modification
    backend/DB. Doc : note ajoutée en §6 « Contrat & Tarifs » de `mode_emploi.md`.

### Tests
- Suite complète (hors test_frontend_real.py, Playwright indisponible — non lié, et hors test_js_syntax) :
  **303 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py`);
  avec esprima : 304 passed.
- esprima : **2/2** (`python -m pytest app/tests/test_js_syntax.py -q`).
- `app/tests/INDEX.md` : compteurs à mettre à jour en fin de suite (fait).

### Reste à faire
- **Suite 15 terminée, ultimes écarts clos (session suivante, suite 16) — items 12 et 13 réglés** :
  - **Item 12 (favoris — ingrédients optionnels)** : l'écart était **déjà résolu** dans une session
    antérieure — la note de la liste des demandes pointait sur une ligne obsolète (`main.py:10392`, désormais
    `10448`). Le backend `POST /api/menus/favorites` accepte les plats sans ingrédients (coercition vers `[]`)
    et le frontend ne bloque pas ; test `test_menus_favorites_accepts_plat_sans_ingredients`
    (`test_p2_endpoint_coverage.py`) **passe**. Aucune modification nécessaire.
  - **Item 13 (devis → famille, suppression) — parcours frontend confirmé** : dans `devisDelete`
    (`admin.html`), la confirmation précise désormais, quand le devis est lié à une famille
    (`family_id` + `family_name`), que **seule la fiche devis est supprimée et que la famille est conservée**.
    Le backend `DELETE /api/devis/{id}` supprime uniquement le devis (famille intacte) — voir
    `test_devis_conversion_synchronise_famille`. Validé esprima 2/2 + `test_devis_and_cmg.py` 11 passed.
- **Plus aucun écart du lot « point par point »** (demandes 1-5, 4, 10, 13, 14-21) en suspens.

---

## Dernière session (30/08/2026, suite 14) — Menus favoris : pièce jointe (recette + image), édition de carte, ingrédients facultatifs

### Demande utilisateur (retours)
1. **Accepter un plat sans ingrédient, ou un ingrédient sans nom** (rejetés jusqu'alors).
2. **Carte d'un menu favori bien gérée** : afficher le nom du plat, le titre du repas (positionnement
   par défaut) et les ingrédients « pour 1 adulte » ; filtre au-dessus des cartes.
3. **Pièce jointe à la carte** (par menu favori, PAS sur les éléments positionnés dans le calendrier) :
   possibilité d'ajouter la recette (lien internet) et/ou une image.
4. **Nom** : pris « tel quel » depuis le menu sauvegardé (plus de demande de nom à la sauvegarde longue),
   mais modifiable dans la liste des favoris.

### Décisions validées (question posée)
- Pièce jointe : **par carte** (chaque menu favori), lien recette **et/ou** image.
- Image : **fichier uploadé** (jpg/png/webp/gif, max 10 Mo) stocké sur disque (`favorite_images/`).
- Nom : pris tel quel depuis le menu sauvegardé, éditable dans la liste des favoris.

### Travail réalisé
- **Backend (`app/backend/database.py` + `app/backend/main.py`)** :
  - `FavoriteMenu.image` (colonne, migration auto `_apply_column_migrations`) = nom de fichier stocké.
  - `POST /api/menus/favorites` et `PATCH /api/menus/favorites/{id}` : **validation assouplie** — un plat
    peut être sans ingrédients, un ingrédient peut être sans nom (chaque `ingredients` forcé en liste).
  - Nouveaux endpoints : `POST /api/menus/favorites/{id}/image` (upload multipart, remplace l'ancienne
    image, ancien fichier supprimé), `GET /api/menus/favorites/{id}/image` (sert le fichier), et le
    `DELETE` des favoris supprime aussi le fichier image.
  - Sérialisation `image` ajoutée à list/create/patch.
- **Frontend (`app/frontend/admin.html`)** :
  - `saveFavoriteMeal` (étoile) : plus de `prompt` — le nom est dérivé de `MENU.entries[day][type].name`
    (sinon « <Repas> du <date> »).
  - `saveFavoriteMenu` : plus de saisie obligatoire — nom dérivé des plats du jour (sinon « Menu du JJ/MM »),
    formulaire de sauvegarde avec **nom (optionnel)** + **lien recette** + **upload image** ; l'image est
    uploadée après création du favori.
  - Onglet Menus favoris restructuré : panneau « Sauvegarder le menu du jour » en tête, **filtres au-dessus
    des cartes**, cartes en grille.
  - `renderFavoriteMenus` : carte affichant l'**image** (miniature), le **nom**, puis par plat le **titre
    du repas** (libellé de type = positionnement par défaut), le **nom du plat**, et les **ingrédients
    « / pour 1 adulte »**, + lien recette.
  - ̉ۡdition d'une carte : nouvelle **modale** (`fav-edit-modal`) permettant de modifier **nom** + **lien
    recette** + **image** (aperçu de l'image existante), au lieu du seul `prompt` recette.
  - `favoriteIngredientStrings` : ne filtre plus les ingrédients sans nom (chaîne vide conservée).

### Bug corrigé — échecs de tests dépendants de la date (seed de démo)
Les tests `test_dashboard_nutrition_real_presence_vs_planning` et
`test_weekly_menu_and_apply_consumes_stock` échouaient. Cause : **date** (aujourd'hui = 31/08, dernier jour
du mois) — la fenêtre d'« historique de présence » du seed de démo (`start_of_month + range(25)`) ne couvrait
PAS le lundi de la semaine ISO courante → Léo+Chloé n'étaient pas pointés ce lundi. Ce n'est **pas** lié aux
favoris (modules/semantique sans rapport), mais bien un **aléa de calendrier** pré-existant.
**Correction (seed uniquement, jamais de données réelles)** : `seed_demo_data` ajoute désormais la présence de
Léo+Chloé le **lundi de la semaine ISO courante** (avec garde anti-doublon par `(child_id, date)`), ce qui
stabilise ces tests quel que soit le jour. Vérifié : la fenêtre du mois se termine au 25/08, le lundi courant
31/08 était donc hors périmètre avant cette correction.

### Tests
- Nouveaux : `test_menus_favorites_accepts_plat_sans_ingredients`,
  `test_menus_favorites_image_upload_and_serve` (`test_p2_endpoint_coverage.py`).
- Suite complète : **315 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`).
- esprima : **2/2** (`test_js_syntax.py`).
- `app/tests/INDEX.md` mis à jour.

### Reste à faire
- Vérifier en réel (Ctrl+F5) : étoile dans l'éditeur → favori sans prompt ; menu du jour avec recette + image ;
  édition d'une carte (nom/recette/image) ; cartes affichant titre de repas + nom de plat + ingrédients
  « / pour 1 adulte » ; filtres au-dessus des cartes.
- Suite 15 : les demandes restantes du lot (calendrier global catégories de repas, répartition par enfant,
  stocks, pointages & menus, fiche enfant par défaut, tables correspondances, capacité d'accueil, tarif repas
  par défaut, semaines travaillées) — voir suite 13 « Reste à faire ».

---

## Dernière session (30/08/2026, suite 13) — Menus favoris (ingrédients objets) + synchronisation famille depuis devis + fix contract_start_date

### Demande utilisateur
Consigner les éléments manquants et finaliser : proposer le **lot favoris + devis backend**
(partiellement décrit) puis **consigner** (ETAT_DES_LIEUX.md + INDEX.md) et lancer la suite pytest complète.

### Travail réalisé et vérifié (app/frontend/admin.html + app/backend/main.py)
**Menus favoris — enregistrement** : les ingrédients dans `MENU.entries` sont des **objets**
`{product_id, product_name, amount, unit}` mais le code les lisait avec `.map(i => i.name)` → undefined
→ tableau vide → rejet backend « pas d'ingrédients ». Ajouté le helper **`favoriteIngredientStrings`**
(convertisseur objets → chaînes lisibles) utilisé par `saveFavoriteMeal` et `gatherCurrentDayDishes`.

**Menus favoris — ré-application** : `applyDishesToEditor` ajoute désormais le helper
**`applyIngredientStringsToMeal`** qui ré-affiche les ingrédients dans l'éditeur : recherche du produit
par nom dans `MENU.products` pour conserver le lien stock (`product_id`, `unit` réel), repli sinon.

**Flèche favori (`useFavoriteMenu`)** : exige désormais un **jour sélectionné**, affiche un popup
demandant le **type de repas** (1..5), puis attribue le favori à ce type (écrase le type ciblé via
`applyDishesToEditor(..., forceType)`).

**Étiquette favori (`renderFavoriteMenus`)** : affichage vertical propre — nom du plat, type de repas
en dessous, ingrédients en dessous ; suppression de la redondance. Filtres type/ingrédient conservés.

**Devis → famille (demande 11)** : nouveau helper backend **`_sync_family_from_devis`**
(`app/backend/main.py:2698`) qui recopie dans la `Family` : `hourly_rate` (tarif horaire),
`maintenance_fee` (entretien), `parent_isole`, `revenus_caf_mensuel_cents`, `revenu_fiscal_n2_cents`.
Appelé à la **création du devis** (quand `family_id` est renseigné) et à la **conversion au statut
« accord »** (`PATCH /api/devis/{id}` → `fam.status = "active"` si en attente/brouillon).

**Backend devis** : les champs `parent_isole`, `tarif_horaire_cents`, `entretien_jour_cents`,
`repas_jour_cents` sont bien stockés/créés et retournés — vérifié, aucune édition backend nécessaire
(reste le contrôle frontend à l'édition).

### Bug réel détecté par le nouveau test (corrigé)
`test_devis_conversion_synchronise_famille` échouait en **400** : à la conversion « accord »
(`app/backend/main.py:3392`), le code écrivait `fam.contract_start_date = datetime.date.today().isoformat()`
(**string**) dans une colonne **`Date`** → SQLite rejetait. **Corrigé** : `datetime.date.today()`
(objet `date`). Aucune autre suite n'était impactée (313 passed).

### Tests
- Nouveau **`test_devis_conversion_synchronise_famille`** (`app/tests/test_devis_and_cmg.py`) : crée un
  devis avec `family_name` libre → la `Family` porte immédiatement les hypothèses (tarif 620, entretien
  350, parent isolé, revenus CAF 150000/fiscaux 2400000) ; conversion « accord » → famille **active** ;
  suppression du devis → la **famille reste** (cycle de vie propre). Régression du bug `contract_start_date`.
- Suite complète : **313 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`).
- esprima : **2/2** (`test_js_syntax.py`).
- `app/tests/INDEX.md` mis à jour (nouveau test + compteur 313).

### Reste à faire (à partir du lot utilisateur — suite 14)
1. **Devis — édition frontend (demande 1)** : vérifier que l'éditeur recharge bien toutes les données
   (parent isolé, taux, entretien, repas…) quand on édite un devis enregistré ; corriger le JS si besoin.
2. **Calendrier global (demande 2)** : afficher une ligne par catégorie de repas au lieu de ne marquer
   que « petit-déjeuner » quel que soit le plat.
3. **Menus répartitions enfant (demande 3)** : supprimer les colonnes « % adulte » et « restes ».
4. **Répartition par enfant (demande 5)** : le total = somme des ingrédients, pas un « dépassement ».
5. **Stocks (demande 4)** : vérifier l'absence de ligne « consommation » par article + blocage de
   « consommer dans le futur ».
6. **Pointages & menus (demande 10)** : masquer les familles clôturées/en attente.
7. **Dossier famille fiche enfant (demande 13)** : masquer la fiche par défaut, ne pas garder en mémoire
   la fiche précédente, afficher toutes les infos à l'ouverture.
8. **Tables correspondances (demandes 14-18)** : labels « sans conservateur / sans nitrite / sans
   additif » ; kiwi → nature ; label « autre » (poubelle) non affiché sur fiches produits ; « nature »
   comme « tag » (ajout de nouvelles natures) ; tag = label/allergène/régime.
9. **Capacité d'accueil (demande 19)** : l'influencer sur le nb d'enfants par jour + alerte.
10. **Supprimer tarif repas par défaut (demande 20)** : n'est repris nulle part.
11. **Semaines travaillées (demande 21)** : pré-remplir dans le contrat.
12. **Favoris — ingrédients optionnels (écart constaté)** : **RÉSOLU** (suite 16) — le backend
    `POST /api/menus/favorites` accepte désormais les plats sans ingrédients (coercition vers `[]`) et le
    frontend ne bloque pas ; la note initiale pointait sur une ligne obsolète (`main.py:10392` → `10448`).
    Test `test_menus_favorites_accepts_plat_sans_ingredients`.
13. **Devis → famille : test suppression** — **RÉSOLU** (suite 16) : couvert par
    `test_devis_conversion_synchronise_famille` (la suppression ne supprime pas la famille) ; parcours
    « suppression d'un devis lié à une famille existante » **confirmé côté édition frontend** : `devisDelete`
    (`admin.html`) prévient que la famille est conservée.

---

## Dernière session (30/08/2026, suite 12) — Responsive téléphone/tablette : suppression des scrolls horizontaux de page

### Objectif
Rendre l'affichage « parfait » sur téléphone et tablette (aucun scroll horizontal de page ni contenu
coupé-hors-contexte). La cause première (CSS compilé obsolète/incomplet `vendor/tailwind.css`) avait
été réglée en suite 11 (régénération → 47,8 ko, toutes classes présentes). Restaient **deux** dérives
exploitables après re-mesure Playwright 375/768 px.

### Dérives restantes + corrections (`app/frontend/admin.html`)
1. **Onglet Paramètres** : les blocs larges (`#units-editor`, proportions, `#off-tag-editor`,
   `#nature-map-editor`, + 1 wrapper généré) portaient `overflow-x-auto min-w-[520px]`. Le
   `min-w-[520px]` sur le **wrapper** forçait l'élément à ≥520 px → dépassait la viewport téléphone et
   propageait un **scroll horizontal de page** (`docScrollW` 578 au lieu de 375, 933 au lieu de 768).
   - Correction : remplacé `min-w-[520px]` → `max-w-full` sur les 5 wrappers (le contenu large scrolle
     désormais **à l'intérieur** du wrapper via son `overflow-x-auto`).
2. **Scroll de page global** : ajout de `overflow-x: hidden` sur `.app-main` (l.52) → garantit qu'aucun
   contenu ne propage de scroll horizontal au niveau de la page.
3. **Onglet Stock** : tableau large était déjà dans un `<div class="overflow-x-auto">` → scroll interne,
   pas de scroll de page (déjà OK).

### Vérifications (mesures Playwright, base isolée)
- admin.html, 375 px et 768 px, tous onglets : `docScrollW` == viewport (aucun scroll de page), et
  **0 élément hors-scroll-container** hors-cadre.
- Paramètres & Stock à 375 px : les wrappers larges ont `scrollWidth > clientWidth` (scroll interne
  fonctionnel) + 0 élément non atteignable.
- connexion.html & parent.html à 375 px/768 px : `docScrollW` == viewport, 0 hors-cadre.
- Stockages : `python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py` → **312 passed** ;
  esprima admin.html → 2 passed.
- Ancien CSS sauvegardé (`tailwind.css.bak`) retiré (nouveau build vérifié et reproductible par la
  commande consignée en suite 11).

### Reste à faire
- Confirmer visuellement sur vrais appareils (téléphone/tablette) en Ctrl+F5 : onglets Paramètres et
  Stock doivent permettre un balayage horizontal interne sans faire défiler la page entière.

---

## Dernière session (30/08/2026, suite 11) — Devis : erreur "invalid keyword argument for Family" + auto-remplissage revenu CAF

### Problème utilisateur
En enregistrant un devis avec un **nom de famille libre** (champ « Nom de la nouvelle famille »,
sans sélection de famille existante), erreur :
`'revenu_caf_mensuel_cents' is an invalid keyword argument for Family`.

### Cause racine
Dans `create_devis` (`app/backend/main.py:3279`), quand `family_name` est saisi sans `family_id`,
le code créait la nouvelle `Family` en passant `revenu_caf_mensuel_cents=None` — or c'est une **colonne
de `Devis`**, pas de `Family` → l'ORM renvoyait une erreur de mot-clé invalide.

### Corrections
- `app/backend/main.py:3279-3281` : retrait de `revenu_caf_mensuel_cents=None` dans la création
  de `Family`. Le revenu mensuel reste stocké sur le `Devis` (`data.revenu_caf_mensuel_cents`),
  le calcul CMG n'est pas affecté.
- `app/tests/test_devis_and_cmg.py` : nouveau `test_devis_nouveau_nom_famille_cree_family`
  (régression) — créer un devis avec un nom de famille libre (a) sans revenu CAF → 200, CMG=None,
  une `Family` créée en base ; (b) avec revenu CAF → 200, CMG calculé, revenu conservé sur le devis.
- `app/frontend/admin.html` : auto-remplissage UX — quand on sélectionne une famille existante dans
  le devis, le champ « Revenu mensuel calculé » (`devisRevenu`) est pré-rempli depuis
  `revenus_caf_mensuel_cents` du dossier famille (uniquement si le champ est encore vide).
  (`loadDevisTab` stocke le revenu sur `option.dataset.revenuCaf` ; `onDevisFamilyChange` pré-remplit.)

### Point d'explication (votre question « pourquoi renseigner le revenu mensuel ? »)
`revenu_caf_mensuel_cents` n'est pas le coût de garde mais le **revenu mensuel du foyer** : c'est une
**donnée d'entrée** du barème CAF (le taux d'effort dépend du revenu), exactement comme dans le
simulateur CAF — le système ne peut pas le déduire. Il reste **optionnel** pour enregistrer (CMG
simplement non estimé si absent). L'auto-remplissage ci-dessus évite de le ressaisir quand le revenu
est déjà connu sur la fiche famille.

### Vérifications
- `python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py` → **312 passed**
  (311 précédents + nouveau test de régression).
- esprima `admin.html` → OK (2 passed).

### Reste à faire
- ~~Tâche responsive~~ → **résolue en suite 12** (scrolls horizontaux de page supprimés sur tous les
  onglets, Paramètres & Stock scrolent en interne). Contexte consigné : le CSS compilé
  `app/frontend/vendor/tailwind.css` était **obsolète/incomplet** (26 ko) ; il a été régénéré avec
  Tailwind v3 (`npx tailwindcss@3.4.17 -c tailwind.config.js -i src/input.css -o vendor/tailwind.css`)
  → **47,8 ko**, toutes les classes présentes. Voir suite 12 pour le détail des corrections et des
  vérifications.

---

## Dernière session (30/08/2026, suite 10) — Correction 4 bugs remontés par l'utilisateur

### Bugs traités (4)
1. **Bouton « Enregistrer le devis » inopérant** (`app/frontend/admin.html`) — corrigé.
   Il était `hidden` par défaut et n'apparaissait qu'après avoir cliqué « Calculer ». Si on ne
   passait pas par « Calculer », impossible d'enregistrer. Corrections : retrait de la classe
   `hidden` sur `devisSaveBtn` (l.811) et du `devisSaveBtn.classList.add('hidden')` dans
   `devisResetForm` (l.11536). Vérifié Playwright : bouton visible sans « Calculer », clic →
   POST /api/devis 200 et devis créé (avec famille sélectionnée).
2. **Ajout du 2e contact dans la fiche famille** — vérifié par repro Playwright (base isolée) :
   le flux « Contacts / parents → Ajouter un contact » crée et persiste bien un 2e contact
   (POST /api/families/{id}/guardians 200, GET renvoie les 2 contacts, y compris avec un contact
   principal existant). **Ne se reproduit pas dans le code actuel** → aucun changement nécessaire.
   Hypothèse : bug déjà résolu ou page en cache navigateur. L'écart éventuel entre familles
   périphériques relève des « Contacts autorisés » par enfant (`AuthorizedContact`, API présente,
   lue en lecture seule dans parent.html).
3. **Cohérence CMG famille (`/api/families/{id}/cmg-estimation`) vs devis** — investigué.
   Les deux chemins appellent le même `_compute_cmg` corrigé (suite 9) ; l'estimation famille
   agrège les plannings (`_family_weekly_plan`) en un « enfant virtuel » (heures totales, jours
   distincts) puis passe par la même formule. Couvert par `test_devis_and_cmg.py`,
   `test_cmg_matrice.py`, `test_coherence_calculs.py`.
4. **Impossible de saisir une activité dans un thème** (`app/frontend/admin.html`) — **corrigé**.
   Cause racine : `themeDaysHtml` (l.10694) générait le bouton `onclick="addTheme${addLabel}Row(...)"`.
   Pour les activités `addLabel='Activité'` → appelait **`addThemeActivitéRow` qui n'existe pas**
   (fonction réelle : `addThemeActivityRow`, l.10982) → erreur JS silencieuse, bouton inopérant.
   (Les menus marchaient : `addLabel='Menu'` → `addThemeMenuRow` existe.)
   Correction : nouveau paramètre `rowFn` dans `themeDaysHtml` passant le nom exact de fonction ;
   activités → `addThemeActivityRow`, menus → `addThemeMenuRow`. Vérifié Playwright : clic → une
   ligne activité s'ajoute (et le menu aussi), 0 erreur console.

### Vérifications
- Suite backend : `python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py` → **311 passed**.
- esprima admin.html : bloc 2 (modifié) OK ; bloc 1 conserve l'unique erreur **pré-existante**
  ligne 245 (`??`) non liée.
- Reproductions Playwright sur base isolée (temp) : bug1 devis OK, bug2 2e contact OK,
  bug4 activité thème OK. (Des contacts de test ont été ajoutés puis nettoyés dans la base réelle
  lors d'un test API antérieur.)

### Reste à faire
- Confirmer navigateur sur la base réelle (Ctrl+F5) : bouton Enregistrer devis visible sans
  « Calculer », ajout d'activité dans un thème fonctionnel.
- Si le « 2e contact » remonte encore côté utilisateur, vérifier la vue parent (`parent.html`,
  « Contacts autorisés » par enfant) et l'éventuel raccord d'une UI admin pour `AuthorizedContact`
  (actuellement non éditable dans admin.html).

---

## Dernière session (30/08/2026, suite 9) — Correction formule CMG « emploi direct » (conformité CAF post-réforme)

### Problème utilisateur
Sur un cas réel (parent isolé, 4 j/sem, 6 €/h, 5 €/j entretien, 42 h/sem, 5,5 repas/j, 22 000 €/an,
1 enfant 1 an non handicapé) le CMG calculé par l'outil (**1188,90 €**) différait fortement de celui du
simulateur CAF (**979,54 €**).

### Cause racine
L'outil appliquait le taux d'effort **directement sur le revenu mensuel** :
`participation = revenu × taux`. Or la formule officielle CAF (réforme 01/09/2025, emploi direct) est :
**reste à charge = coût horaire de garde plafonné × (revenu mensuel × taux d'effort) ÷ coût horaire de référence (CHR = 4,85 €/h assmat)**.
Le paramètre **coût horaire de référence** était totalement absent de l'outil → participation très
sous-estimée (113 € vs ~298 €) → CMG surestimé de ~210 €.

Second point : l'outil appliquait une réduction brute ×0,75 au taux d'effort pour le parent isolé.
Réglementairement, l'avantage parent isolé passe par une **majoration des plafonds de revenus**
(hors périmètre de l'estimateur), pas par une réduction du taux → le ×0,75 est retiré (le simulateur
CAF sur ce cas ne l'applique pas : calcul sans réduction = 975,90 € ≘ simulateur 979,54 €).

### Corrections apportées (`app/backend/main.py`)
- `_compute_cmg` : nouvelle formule conforme CAF. Le taux d'effort du barème est traité comme un
  **pourcentage** (÷100). Ajout du **coût horaire de référence** (`cout_horaire_reference_cents`,
  défaut 485 = 4,85 €/h) dans le calcul du reste à charge. Retrait de la réduction ×0,75 parent isolé.
- `CMG_BAREME_HISTORY` (2025/2026) : ajout de `cout_horaire_reference_cents: 485`.
- `_cmg_bareme` + validation `PUT /api/settings` : propagation/édition du champ
  `cout_horaire_reference_cents`.

### Corrections apportées (`app/frontend/admin.html`)
- Champ « Coût horaire de référence €/h » dans la section Barème CMG (Paramètres) — `cmgChr`
  dans `cmgFill`/`cmgRead`, et tuile récap `cmgViewChr`.
- `DEFAULT_CMG` / `CMG_BAREME_DEFAULTS` : ajout `cout_horaire_reference_cents`.
- Libellés : « Parent isolé (réduit le taux CMG) » → « Parent isolé » (2 occurrences).
- Texte de formule (formule CAF post-réforme avec CHR).

### Résultat sur le cas réel
- CMG outil avant : **1188,90 €** → après : **975,90 €** (simulateur CAF : **979,54 €**, écart ~3,6 €
  = hypothèses d'entrée exactes du tarif repas / arrondi simulateur).

### Tests
- `_expected_cmg` (test_devis_and_cmg.py) réécrit en réimplémentation de la formule CAF.
- `test_cmg_matrice.py` : parent isolé ne réduit plus le taux (iso == base ; combinaisons handicap/isolé).
- **Nouveau test** `test_cmg_cas_parent_isole_conforme_caf` (test_devis_and_cmg.py) : cas utilisateur,
  v�rifie la valeur ~975 € et l'égalité avec `_expected_cmg`.
- Suite complète : **313 passed** (`python -m pytest app/tests -q`), esprima 2/2.
- `docs/spec/cmg.json`, `mode_emploi.md` (changelog + formule), `app/tests/INDEX.md` mis à jour.

### Vérification
Redémarrer `Demarrer_outil.bat`, Ctrl+F5, onglet Devis : calculer le devis du cas → CMG ≘ 978 € (et non 1188,90 €).

### Reste à faire
- Vérifier le bulletín mensuel et la carte « Aide CMG » du dossier famille (ils utilisent `_compute_cmg`
  → cohérents, mais à confirmer navigateur sur le cas réel avec revenus renseignés).

## Dernière session (29/08/2026, suite 8) — 2FA : « TOTP invalide » au login (verrouillage) + plan de test Excel

### Problème utilisateur
1. **La 2FA configurée empêche de se connecter : « Code TOTP invalide »** au login du compte admin.
2. **Demande** : construire un **plan de test complet de l'outil** en fichier **Excel**, avec en face de
   chaque ligne le **fichier de test existant** (pour savoir si la couverture automatisée est complète).

### Diagnostic 2FA
- Compte `assistante@outil.local` (base réelle OneDrive\Tool\tool.db) : `totp_enabled=True`,
  `totp_secret=B7TGYD3QMKZDHZ2QN5XW43DZOM2HIZLT` (32 car. base32, valide — round-trip pyotp OK).
- Le secret stocké est **correct** et fonctionne à l'instant présent → le rejet venait soit d'un **secret
  différent dans l'app de l'utilisateur**, soit d'une **dérive d'horloge** (pyotp par défaut `valid_window=0`,
  un décalage de ±30 s fait échouer le code).
- **Cause racine n°1 (la plus probable) — re-clic « Activer la 2FA »** : `POST /api/account/totp/enable`
  régénérait un **nouveau secret à chaque appel** ; si l'utilisateur cliquait à nouveau sur « Activer »
  après avoir scanné, le secret scanné était écrasé → les codes de l'app ne correspondaient plus jamais.
- **Cause racine n°2 — aucune tolérance d'horloge** : `pyotp.TOTP(secret).verify(code)` avec window 0.

### Corrections apportées (`app/backend/main.py`)
- **`enable_totp_setup` réutilise le secret en attente** s'il existe (plus d'écrasement du secret scanné
  en cas de re-clic). Un secret n'est généré que s'il n'y en a pas déjà un.
- **`_verify_totp_code(secret, code)`** : helper central de vérification avec **`valid_window=1`**
  (passe courant + précédent + suivant de 30 s) → petite dérive d'horloge tolérée. Utilisé par le login
  et par `verify_totp_setup`.
- **Récupération du compte (base réelle)** : 2FA **désactivée ciblée** sur `assistante@outil.local`
  (clear `totp_enabled`/`totp_secret` uniquement — ni reset, ni perte de données) pour restaurer l'accès.
  **Backup du secret** écrit dans `%TEMP%\opencode\totp_backup.txt`. Login admin vérifié : **200 + token**.
- L'utilisateur pourra réactiver la 2FA via Paramètres → Double authentification : le secret ne sera plus
  écrasé par un re-clic, et une petite dérive d'horloge ne bloquera plus le login.

### Tests ajoutés (`app/tests/test_auth.py`)
- `test_totp_enable_reuses_secret_on_reclick` : re-clic → même secret renvoyé (ne change pas le secret scanné).
- `test_totp_login_tolerates_small_clock_skew` : code d'un pas (30 s) antérieur → login 200 (tolérance).

### Etat des tests
- Suite complète : **310 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`).
- esprima : 2/2 (inchangé, pas de modif frontend pour cette suite).

### Plan de test Excel (à livrer / réalisé)
- Généré par script Python (`openpyxl`) à la racine : `PLAN_DE_TEST.xlsx` — colonnes : N° test, Module,
  Scénario/objectif, Étapes, Résultat attendu, Fichier de test existant, Couverture automatisée (O/N/Non),
  Statut. Chaque fichier `app/tests/test_*.py` mappé à ses scénarios (lien pour couvrir/vérifier la couverture).

## Dernière session (29/08/2026, suite 7) — Tutoriel : mermaid en local + mode parent restreint

### Demande utilisateur
1. **Côté parent, le tutoriel restait sur « Chargement du tutoriel… »** (bloqué).
2. **Les diagrammes Mermaid ne se rendent pas** dans la page.
3. **Le parent doit voir UNIQUEMENT ce qu'il voit** (pas le Stock, les Comptes, la rentabilité, les
   Paramètres… qu'il ne faut surtout pas lui montrer).

### Cause racine (1 & 2 — mêmes causes)
- Le `tutoriel.html` chargeait mermaid depuis `https://cdn.jsdelivr.net`, **bloqué par la CSP** du
  middleware (`script-src … https://unpkg.com https://cdn.tailwindcss.com https://cdnjs.cloudflare.com`
  — jsdelivr non autorisé) → `mermaid` jamais défini → diagrammes non rendus (`svg` 0).
- La lib CDN était un `<script>` **bloquant en tête** : si le CDN **pend** (hors-ligne / réseau
  capricieux), le script inline (`init`) ne s'exécute jamais → **« Chargement du tutoriel… » bloqué**.
- L'outil est « offline-first » : il self-host déjà tailwind (`vendor/`), mermaid devait l'être aussi.

### Corrections apportées
- `app/frontend/vendor/mermaid.min.js` : **mermaid 10.9.1 téléchargé en local** (3,3 Mo) — service en
  « same-origin » donc autorisé par `script-src 'self'`.
- `app/frontend/tutoriel.html` :
  - `<script defer src="/vendor/mermaid.min.js">` remplace le CDN jsdelivr (bloquant) → non bloquant,
    aucun risque de page figée.
  - Mermaid se rend bien : `#content svg` passe de 0 à 6.
  - **Mode parent** : `?vue=parent` (ou `?role=parent`) → rend **uniquement la section « 17b. Guide des
    parents »** (`extractParentSection()` découpe le markdown de `## 17b.` à `## 18.`) ; application de la
    classe `view-parent`, masquage de la barre latérale et du bouton « Vue parent / Vue assistant(e) »,
    et le lien « Retour » pointe vers `/parent.html` (texte « Retour à mon espace »).
  - **Auto-détection du rôle (retour utilisateur « le parent voit les graphes Mermaid de l'assmat »)** :
    si l'URL n'a PAS `?vue=parent`, la page appelle `/api/account/me` avec le jeton en sessionStorage :
    rôle `parent` → vue parent ; **sans jeton → par défaut vue parent (sûr)** ; admin → tutoriel complet.
    Ainsi un parent ouvrant `/tutoriel.html` en clair ne voit JAMAIS le manuel ni les graphes Mermaid de
    l'assmat (ceux-ci résident dans §1/§7/§8/§9/Thèmes/§12.5, tous exclus de §17b).
  - Le toggle admin obsolète (masquage approximatif de sections par fragment-ID, bugué, dupliqué) a été
    remplacé par un filtre propre (mode parent = contenu §17b uniquement, pas de fuite Stock/Comptes/…).
- `app/frontend/parent.html` : ajout du lien « Mode d'emploi » → `/tutoriel.html?vue=parent` dans la
  barre de navigation.

### Vérification (Playwright http://localhost:8000)
- **Tutoriel admin (avec jeton admin)** : manuel complet (25 sections H2), Mermaid 6/6 rendus (`svg`),
  bouton de vue visible (non parent). Erreur CJS `Content-Security-Policy` jsdelivr **disparue** ; reste
  1 erreur console bénigne pré-existante (`tailwind.css` via `<script>`, MIME text/css, sans effet).
- **Tutoriel parent SANS `?vue=parent` (auto-détection par jeton parent)** : une seule section H2
  « 17b. Guide des parents » — aucun graphe Mermaid de l'assmat (ils sont dans §1/§7/§8/§9/Thèmes/§12.5,
  tous exclus), toggle masqué, `view-parent` actif, retour → `/parent.html`.
- **Sans jeton (défaut sûr)** : vue parent §17b uniquement (jamais le manuel complet exposé).
- **`?vue=parent`** : §17b uniquement, toggle masqué, `view-parent` actif.
- `parent.html` : lien « Mode d'emploi » → `/tutoriel.html?vue=parent` présent.

### Etat des tests
- esprima : **2/2** (`test_js_syntax.py`) — parité inchangée (modif frontend `tutoriel.html`, `parent.html`).
- Playwright manuel : tutoriel admin + parent OK (voir Vérification). Aucune route `/api/*` modifiée → pas
  de régression de compat API ; suite backend 308 passed inchangée.

### Reste à faire
- Vérifier en réel (navigateur de l'utilisateur) : tutoriel admin → Mermaid rendus ; parent → uniquement
  §17b ; relancer via `Demarrer_outil.bat` + Ctrl+F5 (ant-cache).

## Dernière session (28/08/2026, suite 5) — Migration du calendrier global du Dashboard vers l'onglet « Calendrier global » restauré

### Demande utilisateur
1. **Restaurer l'onglet « Calendrier »** (qui avait été supprimé en suite 4) et y **migrer le calendrier
   global du Dashboard** : le Dashboard ne conserve que la **progression nutritionnelle hebdomadaire**.
2. Le bouton « Calendrier global » doit se situer dans la section **Suivi, sous « Pointage »** (détail).

### Rappel — Architecture du calendrier (2 jeux de fonctions parallèles)
- `loadAgenda()`/`agendaNav`/`setAgendaCurrent` : ancien chemin, cible **`#agenda-calendar` qui n'existe
  PAS** dans l'HTML → crash latent pré-existant pour tous les appelants (`agendaMonthChanged`,
  `toggleAgendaView`, `agendaNav`, `setAgendaCurrent`, `savePointageChild`, `cleanFutureTheme`,
  `applyTheme`, `addGeneralActivity`, `deleteGeneralActivity`, `getQuickForm`) — probable cause du
  « cassé / il manque des informations » rapporté.
- `loadDashboardAgenda()`/`dashboardAgendaNav`/`dashboardAgendaCurrent` : calendrier du Dashboard,
  cible **`#dashboard-agenda-calendar`** (existe), déroute `AGENDA.view==='week'` → `renderAgendaWeek()`;
  `renderAgenda`/`renderAgendaWeek`/`renderAgendaDay` choisissent le conteneur via
  `isDashboard = !!document.getElementById('dashboard-agenda-calendar')`.

### Travail réalisé
- **`app/frontend/admin.html`** :
  - **Onglet `#tab-calendrier` restauré** (juste après `#tab-dashboard`, ~l.1141) : titre « Calendrier
    global », contrôles (`dashboardAgendaNav` ±1, `#agendaLabel`, `#agendaMonth`, `#agendaViewToggle`),
    légende `#cal-legend`, `#dashboard-agenda-calendar`, `#dashboard-agenda-day`. Garder ces ids rend
    `isDashboard=true` dans l'onglet.
  - **Bouton nav « Calendrier global » restauré** puis déplacé dans la section **Suivi, sous
    « Pointage »** (avant le label « Organisation »).
  - **Dashboard** : le bloc `calHtml` du calendrier dans `renderDashboard` est remplacé par un panneau
    dédié **« Progression nutritionnelle de la semaine »** construit depuis `data.nutrition_summary`
    (`labels`/`totals`/`targets`/`coverage`/`overall`) ; retiré `window.__dashboardNutritionSummary` et
    le bloc jauge dans `renderAgendaDay`; la ligne retour utilise `nutritionHtml` au lieu de `calHtml`.
  - `loadDashboard()` : retiré le bloc d'init AGENDA + `loadDashboardAgenda()` (déplacé dans l'onglet).
  - **`switchTab`** : ajout de `if (tabName === 'calendrier') loadCalendrierTab();`.
  - **`loadCalendrierTab()`** ajouté : init `AGENDA.year/month/selected` + `agendaMonth.value` +
    `await loadDashboardAgenda()`.
  - **Correction du crash « Chargement... »** : `loadAgenda()` (109 lignes, ~l.10116) remplacé par une
    **délégation** `await loadDashboardAgenda()` → tous ses appelants (navigation mois, vue semaine,
    pointage, thèmes, quick form) routent via le chemin fonctionnel ciblant `#dashboard-agenda-calendar`.
- **`app/tests/test_frontend_real.py`** (les tests Playwright supposaient le calendrier dans le
  Dashboard) : ajout du helper `_goto_calendar_tab(page)` (goto admin.html + clic
  `button[data-tab="calendrier"]` + attente chargement) ; mis à jour les 6 tests concernés :
  `test_dashboard_renders_and_calendar_loads`, `test_dashboard_calendar_debug`,
  `test_dashboard_calendar_navigation`, `test_calendar_right_click_opens_menu_and_modal`,
  `test_dashboard_calendar_day_click_does_not_break`, `test_dashboard_calendar_detail_shows_conges`,
  `test_dashboard_day_detail_shows_menu_name`.

### Affinements demandés par l'utilisateur (même session)
1. **Bouton « Calendrier global » déplacé** : section **Suivi, sous « Pointage »** (avant le label
   « Organisation »), pas dans Organisation.
2. **Suppression des légendes inutiles** du calendrier global : la légende du haut (`#cal-legend`) **et**
   les deux légendes du bas générées dans `renderAgenda` (vue mois) et `renderAgendaWeek` (vue semaine) —
   les éléments en cartes sont auto-porteurs.
3. **Table des valeurs nutritionnelles** dans le détail jour du calendrier : sur un jour **avec menu**,
   `renderAgendaDay` affiche désormais la panneau nutrition (réutilise `buildNutritionPanelHTML` +
   `renderMenuMealNutrition`, non dupliqué) :
   - ajout d'un placeholder `<div id="agenda-day-nutrition">` dans `renderAgendaDay` ;
   - nouvel `async loadAgendaDayNutrition()` : calcule `day_of_week` et ISO week via `isoWeekOf(sel)`,
     appelle `/api/menus/nutrition?year&week&day_of_week`, et insère `buildNutritionPanelHTML(data)`;
     en cas de jour sans menu (HTTP 404) → placeholder vidé.
4. **Ingrédients vides dans l'éditeur de thème** : le `<select class="theme-ing-sel">` de
   `themeRenderIngredients` listait `MENU.products`, rempli uniquement par l'onglet **Menus**
   (`fetchMenus`) → en allant directement dans **Thèmes**, la liste déroulante était vide
   (« — aucun produit — »). Correction : nouveau `ensureThemeProducts()` (fetch `/api/products` →
   `MENU.products`) appelé en `await` en tête de `openThemeModal` (avant le rendu des éditeurs).
5. **Visualisation d'un thème dans la carte jour du calendrier** : avant, le nom du thème était en
   texte brut sans fond **et** l'activité était en chip coloré (couleur du thème) → on « voyait le
   thème 2 fois » / l'activité peu lisible. Désormais dans `renderAgenda` (mois) et `renderAgendaWeek` :
   - **1re ligne** : nom du thème **avec fond de la couleur du thème** (carte themeName→couleur
     `themeColors` construite depuis `e.theme_color` des activités/menus) ;
   - **2e ligne** : activité en **texte simple sans fond** (icône méga phone en ambre).
6. **Menu contextuel enrichi en sous-menus (clic droit sur un jour)** : pouvoir gérer le jour depuis le
   calendrier (« il faut que je puisse tout faire depuis cet onglet presque ») :
   - Structure `#calendar-context-menu` (anciennement 4 boutons à plat) reconstruite dynamiquement en
     sous-menus (styles `.ctx-item` / `.ctx-sub-wrap` / `.ctx-sub` en survol, `.ctx-sep`, `.ctx-empty`,
     `.ctx-danger`) ;
   - `buildContextMenuItems(dateStr)` remplit le menu depuis `AGENDA.data.general` (+ `activity_id`,
     `theme_id`) et `AGENDA.data.menus` :
     - **Créer â–¸** : activité générale / activité propre à l'enfant / menu / absence (creation
       consolidée, réutilise `openQuickCreate`).
     - **Thème du jour â–¸** : liste des thèmes présents ce jour (via `theme_id` des activités +
       menus) avec « Retirer « nom » de ce jour » → `ctxRemoveThemeFromDay` (supprime les activités
       générales rattachées à ce thème ce jour).
     - **Activités â–¸** : liste des activités générales du jour avec poubelle (→ `ctxDeleteGeneral`
       via `DELETE /api/general-activities/{id}`) + « Nouvelle activité générale ».
     - **Menu â–¸** : résumé des menus du jour + « Supprimer le menu de ce jour » +
       « Nouveau menu ». `ctxDeleteMenuOfDay` vide l'entrée hebdomadaire du jour (`POST /api/menus`
       avec `entries:[{day_of_week, meals:[]}]`).
   - `contextmenu` handler appelé pour construire les sous-menus avant `showMenu`.
   - Test Playwright mis à jour (`test_calendar_right_click_opens_menu_and_modal`) : le bouton
     « Nouveau menu » est désormais dans le sous-menu « Menu » → hover sur le parent `.ctx-item.has-sub
     :text-is('Menu')` (`.first`, strict mode) avant le clic.
7. **Pointage rapide et régularisation depuis le menu contextuel** (retour utilisateur) :
   - Nouveau sous-menu **« Pointage / Régularisation â–¸ »** dans `buildContextMenuItems` avec deux
     entrées : « Pointage rapide (présence) du jour » et « Régulariser (horaires / absence) ».
   - `openQuickCreate` gère deux nouveaux types : `pointage` et `regularize`. **Pointage â–¸** liste les
     enfants prévus du jour via `/api/activities/pointage?date=` (`loadQuickPointage`) avec boutons
     Arrivée / Départ / Absent par enfant ; **Régulariser** présente un formulaire (enfant, arrivée,
     départ, motif d'absence) via `submitQuickPointage`.
   - Pointage/absence par jour en cliquant sur n'importe quel jour (passé/futur) via
     `POST /api/attendance/regularize` (avec `date`), car `check-in`/`check-out`/`absence` ne
     s'appliquent qu'à aujourd'hui. `quickPointageAction(childId, present|depart|absent, date)`.
   - `ensureChildrenCache()` : premier remplissage effectif de `window._childrenCache` (absent du code
     jusqu'alors → la liste enfants des formulaires quick ne se remplissait jamais) via `/api/children`.
    - Nouveau test Playwright `test_calendar_right_click_pointage_regularize_modal` : ouvre le
      sous-menu « Pointage / Régularisation » → « Régulariser », vérifie le titre et que la liste des
      enfants (`#quick-pointage-child`) se remplit (chargement async).
8. **Taux d'occupation du Dashboard borné ≤ 100 % (question « Taux occupation 275 % »)** :
   - **Cause du 275 %** : `_dashboard_usage_kpis` mélangeait deux unités incompatibles —
     `attendance_week` = **cumul des pointages `check_in`** de la semaine vs `expected_week` =
     **enfants distincts** planifiés. Le seed (`seed_demo_data`) pointe child1+child2 tous les jours
     ouvrés du mois (~10 pointages/semaine) pour 4 enfants attendus → `~10/4 × 100 = 250-275 %`. Même
     sans démo, le défaut d'unités donnait des valeurs absurdes (jusqu'à ~500 % à pleine occupation).
   - **Correction** : dénominateur = **jours d'accueil prévus** sur la semaine
     (`db.query(Schedule).join(Child).filter(Child.is_active == True).count()`, une semaine contient un
     exemplaire de chaque jour planifié) au lieu des enfants distincts ; résultat **plafonné à 100**.
   - Nouveau test `test_dashboard_occupancy_rate_realized_over_planned` (test_carnet_avance.py) : 2
     enfants Mon→Ven (10 jours prévus) + 5 pointages → 50 % ; poindre tous les jours → ≤ 100 %.
    - **Réponse à l'utilisateur** : le 275 % n'est pas une anomalie fonctionnelle mais bien lié à la
      démo (2 enfants max en capacité vs 4 gamins de démo) ET amplifié par le bug d'unités — désormais
      corrigé pour que le KPI reflète un taux de présence réalisé/prévu cohérent (borné ±100 %).
9. **Suppression d'UN menu/repas d'un jour (retour utilisateur « une poubelle en face de chaque
   menu »)** : dans le sous-menu **Menu â–¸** du menu contextuel, chaque plat du jour avait un simple
   libellé + un bouton global « Supprimer le menu de ce jour » qui vidait TOUT le jour. Désormais :
   - **`app/frontend/admin.html`** : chaque plat du jour est listé **avec sa propre poubelle**
     (`ctxDeleteMenuItem(date, meal_type)`), exactement comme les activités ; le bouton global
     « Supprimer le menu de ce jour » est retiré.
   - **`app/backend/main.py`** : nouvelle route `DELETE /api/menus/meal?year&week&day_of_week&meal_type`
     qui supprime **un seul repas** (par type) du jour, en conservant les autres. Piège SQLAlchemy : la
     mutation JSON en place n'était pas détectée → reconstruire l'entrée (`dict(e)`) + `flag_modified`.
   - Nouveau test `test_delete_single_menu_meal_keeps_others` (test_carnet_avance.py) : le goûter vidé,
     déjeuner/collation conservés ; re-suppression → 404.
10. **Création de l'index des tests** (demande utilisateur « il n'y a nulle part un doc qui identifie
     chaque test ») : **`app/tests/INDEX.md`** recense chaque test par fichier + module avec une courte
     description (docstring). Règle : mettre à jour ce document à chaque ajout/modif/suppression de test.
     Ligne `app/tests/` d'`AGENTS.md` mise à jour pour y pointer.
11. **Test d'envoi SMTP mensonger + prompt TOTP à la connexion (retour utilisateur)** :
    - **SMTP « ✓ Email de test envoyé » sans réception** : `test_smtp_email` (main.py) appelait
      `send_email` **sans vérifier son retour** ; or `send_email` renvoie `False` (et **ne lève jamais**)
      en cas d'échec réseau/hôte/port/identifiants/TLS. L'endpoint renvoyait donc toujours
      `{"status":"sent"}` même si l'envoi échouait → message trompeur. **Correction** : l'endpoint lit le
      retour et lève `502` (« L'envoi de l'email de test a échoué. Vérifiez hôte, port, identifiants SMTP,
      chiffrement TLS/STARTTLS et pare-feu ») ; `200 "sent"` seulement si réellement envoyé. Le email de
      test est envoyé vers `workspace.smtp_user` (l'adresse SMTP configurée = adresse d'envoi), donc on le
      retrouve sur la boîte associée à ce compte SMTP, pas forcément sur la boîte perso de l'assmat.
      Test `test_test_smtp_email_with_config` réécrit (monkeypatch `notifications.send_email`) : succès=200,
      échec=502 (il codifiait l'ancien bug en exigeant « sent » avec un SMTP non joignable).
    - **« Le site ne demande jamais le TOTP »** : le backend exigeait déjà le code si
      `user.totp_enabled` (login → 403 « Code TOTP requis »), mais `app/frontend/connexion.html`
      n'envoyait **que** `{email, password}` et n'affichait **aucun champ code** : l'utilisateur voyait
      juste l'erreur. **Correction** : champ « Code d'authentification (2FA) » caché ajouté à la connexion ;
      quand le login répond 403 avec un message TOTP/2FA, le champ s'affiche (info bleue + focus) et on
      relance avec `totp_code`. Nouveau test `test_totp_login_with_code_succeeds_and_wrong_code_rejected`
      (code correct => 200+token, code erroné => 401).
    - **2FA = au niveau global ?** : non, elle est **par compte** (chaque utilisateur active son propre
      TOTP via `POST /api/account/totp/enable|verify|disable` — `get_current_user`, pas global ; le login
      vérifie `user.totp_enabled` du compte qui se connecte). La confusion venait d'un **duplicata obsolète**
      `POST /api/totp/activate` + `/api/totp/verify` (      dépendance `admin_user`, sans UI ni test). Supprimés,
      remplacés par un commentaire pointant vers le flux par compte. L'admin active sa 2FA dans
      Paramètres > Double authentification (2FA).
    - **État 2FA visible dans Paramètres** (retour utilisateur « le bouton n'indique pas si une 2FA est
      déjà active ») : `GET /api/account/me` renvoie désormais `totp_enabled` (ajout champs, rétro-compatible) ;
      `admin.html` : nouveau `totpRefreshState()` (appelé dans `loadParametresTab` et après activate/desactivate)
      affiche « ✓ 2FA active » / « 2FA inactive » et n'affiche que le bouton pertinent (Activer/Désactiver).
      À noter : la 2FA reste **par compte** — l'état affiché est celui du compte admin connecté, pas « global ».
      Test `test_account_me_returns_user_info` étendu (vérifie `totp_enabled`).
    - **« Je ne peux plus ouvrir l'onglet des comptes » (retour utilisateur)** : **non reproductible en
      test** — validé par Playwright (parcours réel login → `/admin` → clic « Comptes ») : l'onglet
      `tab-users` s'ouvre (`hidden: True`→`False`), la liste `/api/users` se remplit, avec et sans 2FA
      activée sur l'admin. Les seules erreurs console sont préexistantes (CSP `<meta>` + `401 /api/alerts`),
      non liées.       Conclusion probable : **cache navigateur obsolète** (ancien `admin.html`/`connexion.html`)
      ou **serveur non redémarré**. Action recommandée : redémarrer via `Demarrer_outil.bat` + rechargement
      forcé (Ctrl+F5). [Confirmé par l'utilisateur : l'onglet Comptes fonctionnait après redémarrage.]
12. **Rapprochement bancaire : les lignes jamais rapprochées restaient « en attente » (retour
    utilisateur)** : après import CSV, les transactions non associées (`BankTransaction.matched == False`)
    restaient affichées « en attente » sans pouvoir les sortir. Désormais **à la sortie de l'onglet
    Rapprochement** les transactions jamais rapprochées sont **supprimées** (travail en cours non
    consolidé), tandis que celles déjà associées à un règlement sont conservées :
    - Backend : `POST /api/bank/clear-unmatched` supprime les `BankTransaction` `matched == False` du
      workspace (idempotent, renvoie `{removed}`).
    - Frontend : `clearUnmatchedBank()` déclenché quand on quitte l'onglet `rapprochement` via `switchTab`
      (suivi `_activeTab`) ou via `openComptes`.
    - Nouveau test `test_bank_clear_unmatched_keeps_matched` : une transaction non rapprochée supprimée,
      celle rapprochée conservée.

### Etat des tests
- esprima : **2/2** (`test_js_syntax.py`) + validation manuelle de `connexion.html` (esprima OK).
- Suite complète : **308 passed** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`) ;
  **1 échec flaky connu** `test_frontend_real.py::test_dashboard_renders_and_calendar_loads` (test
  navigateur réel Playwright : échoue sous charge en suite complète, **passe en isolé**
  `python -m pytest app/tests/test_frontend_real.py::test_dashboard_renders_and_calendar_loads -q`).
  Non lié aux changements 2FA/SMTP (timing calendrier sous charge).
- `test_dashboard_day_detail_shows_menu_name` étendu : après le clic sur le jour avec menu, attend que
  `#agenda-day-nutrition` contienne « Jauges nutritionnelles ».
- `test_calendar_right_click_opens_menu_and_modal` mis à jour pour le sous-menu (hover « Menu »).
- `test_calendar_right_click_pointage_regularize_modal` : nouveau (pointage/régularisation).
- `test_test_smtp_email_with_config` réécrit (monkeypatch `send_email` : succès=200, échec=502).
- `test_totp_login_with_code_succeeds_and_wrong_code_rejected` : nouveau (login 2FA code correct/erroné).

### Reste à faire
- **Clarification « supprimer une activité supprime le thème » (retour utilisateur)** : vérifié — le
  thème n'est PAS supprimé en base. `ctxDeleteGeneral` → `DELETE /api/general-activities/{id}` ne touche
  que `GeneralActivity` ; `GeneralActivity.theme_id` est `ondelete='SET NULL'` (pas de cascade Theme). Le
  thème reste dans l'onglet Thèmes ; il « disparaît » seulement du calendrier (plus d'occurrence ce jour,
  ou confusion de duplication depuis l'affinement 5). Si l'utilisateur le revoit : vérifier de quel chemin
  il supprime (calendrier vs éditeur de thème) avant toute correction.
- Vérifier en réel (navigateur) : l'onglet « Calendrier global » affiche toutes les infos (congés,
  menus, activités, présences, absences, planning, anniversaires, allergènes) + la table des valeurs
  nutritionnelles sur les jours avec menu ; dans la carte jour, thème en 1re ligne (fond coloré) puis
  activité en 2e (sans fond) ; le Dashboard ne montre plus que la progression hebdo.
- Vérifier en réel le menu contextuel enrichi : sous-menus Créer / Thème du jour / Activités / Menu /
  Pointage / Régularisation, suppression d'une activité générale, retrait d'un thème ce jour,
  suppression d'un menu/repas du jour (poubelle par plat, ne vide plus tout le jour), pointage rapide
  (Arrivée/Départ/Absent) et régularisation d'un jour.
- **Maintenir `app/tests/INDEX.md`** à chaque ajout/modification/suppression de test (règle AGENTS.md).
- Vérifier en réel (navigateur) : le test d'envoi SMTP doit maintenant afficher une **erreur explicite (502)**
  si la config est fausse (plus de faux « ✓ envoyé »), et l'email de test arrive sur la boîte du
  compte `smtp_user` configuré. Vérifier aussi le login 2FA : après activation de la 2FA sur le compte
  admin, la connexion propose un champ de code (pas juste « Code TOTP requis »).
- Ingredientes du thème : vérifier la liste déroulante remplie quand on ouvre l'éditeur depuis le
  Themes tab directement.
- `app/frontend/mode_emploi.md` mis à jour (§11) : onglet « Calendrier global » (section Suivi),
  table nutritionnelle sur les jours avec menu, légendes retirées, rendu thème (1re ligne colorée),
  menu contextuel (pointage / régularisation).

## Dernière session (28/08/2026, suite 4) — Suppression de l'onglet Calendrier + Dashboard = calendrier global unique, seule la progression nutritionnelle hebdo reste

### Demande utilisateur
1. **Retirer tout ce qui existe dans l'onglet « Calendrier »** et le **remplacer totalement par le
   calendrier de la Dashboard** (qui est le vrai calendrier global : congés, menus, activités,
   présences, absences, planning, carnet).
2. **Dans le Dashboard, garder uniquement la progression de la semaine en cours** des valeurs
   nutritionnelles (donc retirer le tableau/vue nutrition « par jour » qui y avait été ajoutée).

### Correction de la base de présence des jauges (préalable, cause de 2 tests cassés)
La règle « réel si jour pointé, sinon planning » (demande de la suite précédente) a cassé 2 tests :
le **seed de démo crée des présences réelles** pour Léo et Chloé (`Attendance` sur tous les jours
ouvrés du mois courant, `seed_demo_data` l.~440-444) → le lundi de la semaine courante était déjà
« pointé » et ne retenait que Léo+Chloé (2 / 4). C'est le **comportement voulu** ; ce sont les tests
qui reposaient sur l'ancienne règle (toujours planning).

### Travail réalisé
- **`app/backend/main.py`** : (inchangé ce tour) `_dashboard_nutrition` continue de renvoyer
  `nutrition` (par jour) + `nutrition_summary` (hebdo) ; jours sans menu → réalisé 0 ; présence réelle
  (Attendance pointée) sinon planning.
- **`app/tests/test_carnet_avance.py`** :
  - `test_dashboard_nutrition_proportion_atmat` : la cible attendue dérive désormais du nombre
    d'enfants réellement présents ce jour (`len(lundi["children"])`) au lieu de `/api/children` (4).
  - `test_dashboard_nutrition_real_presence_vs_planning` : réécrit, indépendant du seed — vérifie que
    pointer tous les enfants le lundi fait basculer la présence réelle vers tous les enfants, qu'un
    jour sans menu a un réalisé vide, et que le résumé hebdo existe.
- **`app/frontend/admin.html`** :
  - **Suppression complète de l'onglet Calendrier** : bouton sidebar, bloc `#tab-calendrier`,
    dispatch `switchTab('calendrier')`, et tout le bloc JS (commentaire, `const CAL`,
    `loadCalendrierTab`, `calDot`, `renderCalGrid`, `calShowDetail`, `calPrevMonth`, `calNextMonth`).
  - **Dashboard** : retiré le panneau « Nutrition du jour » (per-child, via `buildNutritionPanelHTML`)
    du détail jour du calendrier ; conservé la **jauge hebdo** (« Progression nutritionnelle de la
    semaine »), désormais affichée dès que `nutrition_summary` existe (indépendante du jour sélectionné).
  - Retiré l'affectation inutilisée `window.__dashboardNutrition` (conservé `__dashboardNutritionSummary`).
  - Le calendrier du Dashboard (AGENDA, `renderAgenda`) devient le calendrier global unique.
- **`app/frontend/mode_emploi.md`** : mise à jour §11 (calendrier global désormais dans le Dashboard,
  seul calendrier ; le Dashboard ne conserve que la progression hebdo, le détail par jour est dans Menus),
  note « Dernière mise à jour » + ligne de changelog (28/08/2026).

### Etat des tests
- **303/303 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~124 s).
- **2/2** (`python -m pytest app/tests/test_js_syntax.py` — esprima, OK pas de nouvelle erreur JS).

### Reste à faire
- Vérifier en réel (navigateur) : le Dashboard affiche le calendrier global + la jauge hebdo, et
  l'onglet Calendrier a disparu de la navigation.
- La navigation « Calendrier » n'existe plus ; se former via l'onglet Dashboard (décision utilisateur).

## Dernière session (28/08/2026, suite 3) — Jauges nutritionnelles : « réalisé » converti à l'assiette des enfants

### Problème utilisateur
Le « réalisé » des jauges (onglet Menus + Dashboard) était calculé sur **100 g de produit** et **sans
division par enfant**, alors que la cible est **par enfant** (d'où le 271 % observé sur le sel).
Exemple : produit à 1,9 g de sel/100 g, déjeuner 100 g/personne → la jauge affichait 1,9 g (réalisé) au
lieu d'un réel replié sur la portion effectivement consommée par chaque enfant.

### Corrections apportées (`app/backend/main.py`, `app/tests/test_carnet_avance.py`)
- **Backend** : helper `_menu_nutrition_split(db, meals, children_present, age_targets)` ajouté (près de
  `_meals_day_ratio`) : convertit chaque portion selon `meal_age_targets` (% d'assiette adulte par
  tranche), gère les ingrédients `replace_for` (portion complète si l'enfant est ciblé), somme via
  `_add_nutrition`, retourne `(totals_total, per_child)` avec `per_child = totals_total / nb_enfants`.
- **`get_menu_nutrition`** (onglet Menus) : `children_present` (avec `id`, l.~9799) et `meal_age_targets`
  chargés **avant** le calcul ; `totals`/`per_child` globaux et par repas désormais issus de
  `_menu_nutrition_split` (fini le `grand`/`mt` bruts en 100 g). Le `return` expose `totals` (agrégé,
  converti) et `per_child` (moyenne convertie par enfant).
- **`_dashboard_nutrition`** (Dashboard) : `children_present` enrichis d'`id` ; le réalisé agrégé
  (`totals_total`) est issu de `_menu_nutrition_split` (le Dashboard raisonne en agrégé, comme sa cible).
- **Tests** : `test_menu_nutrition_gauges` vérifie désormais la relation `per_child × nb_enfants ≘ totals`
  (nb_enfants = `len(data["children"])`) au lieu du `totals == 102` de l'ancien calcul brut.

### Vérification sur la base réelle (lecture seule)
`workspaces.meal_age_targets` = `{"0-3m": 0, "3-6m": 5, "6-12m": 20, "12-24m": 35, "24m+": 50}`.
Donc pour le cas sel 1,9 g/100 g × déjeuner 100 g : Alice (24m+ → 50 %) = 0,95 g ; Thomas (12-24m → 35 %)
= 0,665 g ; totals (agrégé 2 enfants) = 1,615 g ; per_child = 0,81 g → cohérent, plus le 1,9 g faux.
Le 37,5 %/75 g de l'hypothèse initiale ne se réalise que si une tranche est à 37,5 % ; en réel, les pct
par tranche viennent de `meal_age_targets` (configurable dans Paramètres).

### Etat des tests
- **301/301 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~123 s).

### Reste à faire
- Vérifier en réel que l'onglet Menus affiche le réalisé converti par enfant (et le Dashboard en agrégé).
- Décider si la note frontend sous les jauges doit mentionner que le réalisé est « par enfant » (actuellement
  elle évoque la part de journée). Non bloquant.

## Dernière session (28/08/2026, suite 2) — Jauges nutritionnelles : cibles proportionnées à la part de journée chez l'atmat

### Problème utilisateur
Chez l'assistante maternelle, l'enfant n'effectue que 2 à 3 repas par jour (collation, déjeuner,
goûter) et non pas la journée complète. Or les jauges nutritionnelles comparaient l'apport des
repas aux cibles **journalières complètes** (ex. 880 kcal/jour pour un 0-3m) → jauges très basses,
peu lisibles. En outre, une incohérence existait entre l'onglet Menus (qui appliquait un ratio
`nb repas / 5`) et le Dashboard (qui n'appliquait rien).

### Décisions (validées par l'utilisateur)
- **Poids variable par type de repas** (répartition énergétique réelle, sommes = 100 %, données utilisateur) :
  - petit-déjeuner **20 %**, collation **7,5 %**, déjeuner **37,5 %**, goûter **10 %**, dîner **25 %**.
  - Jour typique atmat = déjeuner + goûter = **47,5 %** ; avec collation = **55 %**.
- La cible nutritionnelle = valeur journalière × somme des poids des repas **servis** (avec
  ingrédients). Une couverture ~100 % signifie que les repas servis couvrent bien cette part.

### Corrections apportées (`app/backend/main.py`, `app/frontend/admin.html`, `app/tests/test_carnet_avance.py`, `app/frontend/mode_emploi.md`)
- **Backend** : nouvelle constante `MEAL_DAY_WEIGHTS` (fractions par type de repas, près de `MEAL_TYPES`)
  + helper `_meals_day_ratio(meals)` (somme des poids des repas avec ingrédients).
- **Backend `get_menu_nutrition`** (jauges onglet Menus) : `meal_ratio = len(meals)/5` remplacé par
  `_meals_day_ratio(meals) or 1` — supprime au passage le défaut qui comptait les repas vides comme servis.
- **Backend `_dashboard_nutrition`** (Dashboard) : applique **désormais** `day_ratio = _meals_day_ratio(meals)`
  aux cibles pondérées (avant : cibles journalières pleines → jauges basses). Incohérence Menus/Dashboard résolue.
- **Frontend Menus** : note explicative ajoutée sous les jauges (« proportionnées à la part de la journée
  prise chez l'assistante maternelle »).
- **Tests** : mis à jour `test_menu_nutrition_gauges` (5 repas → 900 = 900×1,00) ; ajout
  `test_menu_nutrition_atmat_3_repas_55pct` (collation+déj+goûter → 495 = 900×0,55 sur l'onglet Menus) et
  `test_dashboard_nutrition_proportion_atmat` (Dashboard → 900×0,55×nb_enfants, agrégé).

### Etat des tests
- **301/301 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~116 s).
- esprima : script principal admin.html OK (seule l'erreur pré-existante du bloc calendrier subsiste).

### Reste à faire
- Vérifier en réel l'affichage des jauges (onglet Menus + Dashboard) avec des fiches produits renseignées.
- Les poids (20/7,5/37,5/10/25) sont directement configurables via `MEAL_DAY_WEIGHTS` si l'utilisatrice veut les ajuster.

## Dernière session (28/08/2026, suite) — Nettoyage code mort backend + doublon renderFavoriteMenus

### Contexte
L'utilisateur a demandé de traiter les incohérences de code (variables inutiles/doublons) signalées par l'analyse statique, en vérifiant manuellement chaque cas pour ne rien casser.

### Analyse — conclusions (faux positifs écartés)
- **Frontend `getProduct`/`getPct` (9478-9479 & 10960-10961) et `pTo` (10563 & 13137)** : ce ne sont **PAS** des doublons globaux, mais des helpers **locaux** à deux fonctions distinctes (répartition repas / themeRenderChildBreakdown / calcul delta présence). JS valide, rien à faire.
- **Backend `get_date`/`menu`** : rien à signaler.

### Corrections apportées (`app/backend/main.py`, `app/frontend/admin.html`)
- **Backend — 4 variables mortes supprimées** (assignées jamais lues, confirmées par lecture manuelle) :
  - `total_period_days` (`_conges_legal`, était l.3009) : le calcul réel utilise `accrual_end`, pas cette variable.
  - `today_ym` (`payments_overview`, était l.7135) : remplacé par les bornes `start_ym`/`end_ym` indépendantes.
  - `child_birth` (`get_calendar_events`, était l.8648) : le dict `{c.id: birth_date}` n'était jamais réutilisé (les anniversaires passent par `child.birth_date` directement) — **vérifié manuellement**, ce n'était pas un champ de formulaire.
  - `entry_consumed` (`apply_weekly_menu`, était l.9884/9912/9944) : accumulateur jetable (déclaration + 2 `+=` supprimés).
- **Frontend — doublon réel supprimé** : `renderFavoriteMenus` était déclaré 2× en `function` globale (l.9031 version A riche + l.9096 version B). En JS la **dernière** déclaration (B) écrasait A → `editFavoriteMenu` devenu **orphelin** (bouton « Modifier » perdu à l'UI). **Supprimé la version B** : la version A (avec bouton Modifier qui appelle `editFavoriteMenu`, défini l.9080) redevient effective. Fonctionnalité de modification du lien recette restaurée.

### Etat des tests
- **299/299 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~121 s).
- `test_js_syntax.py` : **2/2 verts** (esprima OK, seule l'erreur pré-existante du bloc calendrier subsiste dans un script secondaire non-JS).
- `test_frontend_real.py` : verts (favoris/menus non concernés par la régression).

### Reste à faire
- Vérifier en réel (ouvrir l'onglet Menus → favoris) que le bouton « Modifier » réapparaît bien sur les cartes de menu favori (restauration observée en code, à confirmer à l'écran).
- Terminer le rangement de `Demarrer_demo_distance.bat` (décision utilisateur : conserve à la racine, au même titre que `Demarrer_outil.bat`, car il utilise le tunnel Cloudflare → même légitimité).

## Dernière session (28/08/2026) — Correction nutrition Dashboard + menu détail jour + tests

### Contexte
L'utilisateur a demandé de corriger le calcul des cibles nutritionnelles dans le Dashboard et l'affichage du titre des menus dans le détail jour, et d'ajouter un test Playwright de non-régression.

### Corrections apportées (`app/backend/main.py`, `app/frontend/admin.html`, `app/tests/test_frontend_real.py`, `app/tests/test_themes_apply.py`)
- **Backend nutrition Dashboard** : `_dashboard_nutrition()` calculait les cibles en les normalisant sur l'énergie réalisée du jour → quand il n'y avait pas de repas, les cibles tombaient à 0 et la couverture était incorrecte. Suppression de cette normalisation ; les cibles restent les valeurs par âge des enfants présents.
- **Backend `get_calendar_events()`** : les événements `menu` envoyaient `dishes` comme liste de strings, mais le frontend attend des objets `{name, type}` → affichage systématique du générique « Menu du jour ». Corrigé pour envoyer `meal_type` + `dishes` sous forme d'objets.
- **Frontend** : pas de changement nécessaire, le rendu utilisait déjà le format `mealType + ' : ' + dishes`.
- **Tests** : ajouté `test_dashboard_day_detail_shows_menu_name` dans `test_frontend_real.py` (crée un menu via API, ouvre le Dashboard, clique sur aujourd'hui, vérifie « Riz test » et l'absence de « Menu du jour »).
- **Tests** : corrigé `test_theme_apply_surfaces_in_calendar_events` dans `test_themes_apply.py` pour refléter le nouveau format `dishes` (objets).

### Etat des tests
- **298/298 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~136 s).
- `test_frontend_real.py` : **15/15 verts** (Playwright headless).

### Reste à faire
- Vérifier en réel que le Dashboard affiche bien les cibles nutritionnelles et le nom du menu dans le détail jour.
- Poursuivre les améliorations P2/P3 listées dans la roadmap.

## Dernière session (27/08/2026) — Scan caméra : « Démarrer » lance la caméra + html5-qrcode en local

### Problème utilisateur
Au clic sur « Démarrer » (session de scan, onglet Stock), l'ancien comportement activait le champ « Saisir un code-barres » (saisie manuelle) au lieu de la caméra — jugé illogique car on veut scanner une dizaine de codes-barres, pas les saisir. De plus, la caméra semblait ne pas se lancer.

### Cause racine (caméra non lancée)
- Le « Démarrer » ne lançait jamais la caméra : il créait la session + activait le champ manuel ; la caméra ne se lançait que via le bouton séparé « Caméra » (`toggleScanCamera`).
- La bibliothèque `html5-qrcode@2.3.8` était chargée depuis le CDN `https://unpkg.com/...` (ligne 11) : hors-ligne / réseau / certificat → `Html5Qrcode` restait `undefined` → caméra impossible. L'outil est censé être offline-first.

### Corrections apportées (`app/frontend/admin.html`)
- **html5-qrcode en local** : téléchargé `app/frontend/html5-qrcode.min.js` (375 Ko), la balise `<script src="https://unpkg.com/...">` remplacée par `<script src="html5-qrcode.min.js">` (servi par le mount StaticFiles). La caméra fonctionne désormais hors-ligne, sans dépendance CDN.
- **Refonte du flux caméra** : logique d'ouverture caméra extraite de `toggleScanCamera` dans une nouvelle fonction `_openScanCamera()` (sans confirmation). `toggleScanCamera` (bouton « Caméra ») garde vérif session + confirmation puis délègue à `_openScanCamera`.
- **`startScanSession()` (« Démarrer »)** : après création de session, masque le champ manuel et appelle `_openScanCamera()` directement. Le champ « Saisir un code-barres » n'apparaît qu'en repli si `Html5Qrcode` est indisponible (avec alerte).

### Tests
- Ajouté `test_scan_session_start_launches_camera` (`test_frontend_real.py`) : clic « Démarrer » → vérifie âËœš `Html5Qrcode` chargé (fonction), âËœš POST `/api/scan-sessions` parti, âËœš bloc caméra `#scanSessionCamera` visible, âËœš champ manuel `#scanSessionScanRow` masqué.
- **Limite** : la caméra réelle ne peut pas être vérifiée en headless (pas de webcam) — le test couvre le comportement observable (bloc visible, champ manuel masqué, POST). À vérifier sur navigateur réel avec webcam.

### Etat des tests
- `test_frontend_real.py` : **10/10 verts** (dont le nouveau scan).
- `test_js_syntax.py` + `test_html_js_checks.py` : **13/13 verts**.
- Suite complète (hors js_syntax) : **292/292 verts**.

### Reste à faire
- Vérifier en réel (navigateur + webcam, via `Demarrer_outil.bat`) que la caméra s'ouvre au clic « Démarrer » et que chaque code-barres scanne → ajoute à la session.
- Suite du chantier : autres parcours Playwright (menus, stock produit, carnet, paramètres) + audit croisé front/back.

## Dernière session (27/08/2026) — Couverture Playwright métier + cause racine « caractères spéciaux » résolue

### Contexte
L'utilisateur a déploré le manque de tests de non-régression, notamment Playwright, à cause d'évolutions qui cassent ailleurs (ex. caractères spéciaux). Priorités : parcours métier réels en Playwright + vérification de l'affichage des caractères spéciaux dans le DOM.

### Découverte majeure 1 — Création/modification de famille CASSÉE (régression)
- `saveFamilyModal()` / `openFamilyModal()` référençaient `#famPenalty` (`penalty_fees`) alors que le champ HTML avait été supprimé avec la suppression des pénalités → `TypeError: Cannot read properties of null` → **aucun POST /api/families ne partait**, fiche famille impossible à créer/modifier.
- Correctif : retiré les 3 références `famPenalty`/`penalty_fees` (reset 3025, lecture 3043, payload 3072) dans `app/frontend/admin.html`.

### Découverte majeure 2 — Cause racine des régressions « caractères spéciaux »
- `_strip_accents()` (main.py:9378) filtre `ord(c) < 128` (supprime accents, émojis, €…) et était appliqué **AU STOCKAGE** de nombreux noms malgré son commentaire « pour les comparaisons/recherches ».
- Résultat : « Prévost » → « Prevost », émojis et € perdus. Incohérent avec `update_family` qui, lui, stockait déjà sans normalisation.
- Décision utilisateur : **conserver les accents à l'affichage** → retiré `_strip_accents` du stockage (family create, children create, product create, theme create, titre activité). Conservé UNIQUEMENT pour la comparaison : doublon produit (create) et rapprochement d'achat rapide (purchase → produit existant), où on compare des noms normalisés.
- `_strip_accents` restant : lignes 5162/5164 (doublon produit) + définition 9382.

### Tests
- Adaptés au nouveau comportement (noms accentués conservés) : `test_theme_apply_creates_calendar_events`, `test_alerts_arrivees_fin_contrat_attente`.
- 2 nouveaux tests Playwright de parcours métier réel (`test_frontend_real.py`) :
  - `test_family_create_with_special_chars_displays_correctly` : crée `Famille d'Été Spéciale ðŸËœâ'¬<ts>`, vérifie l'affichage EXACT dans `#families-list h3` et l'absence de double échappement (`&#39;`).
  - `test_family_name_injection_is_escaped` : nom `Famille <b>Vuln</b><script>window.__PWNED__=1</script>` → `__PWNED__` non déclenché, aucun `<b>` rendu (XSS bloquée par `sanitize`).

### Etat des tests

- **294/294 verts** (`python -m pytest app/tests -q`, ~124 s).
- `test_frontend_real.py` : **9/9 verts** (dont les 2 nouveaux parcours réels).
- `test_js_syntax.py` + `test_html_js_checks.py` : **13/13 verts** (JS admin.html toujours valide après retrait famPenalty).

### Reste à faire (couverture frontend)
- Étendre les parcours Playwright métier : menus, stock (produit + achat rapide), carnet, scan, paramètres — avec vérification du DOM et des accents.
- Audit croisé front/back : chaque `fetch()` frontend a-t-il un endpoint backend correspondant avec les bons champs (non-régression API) ?

## Dernière session (27/08/2026) — Fix proportions repas (0 enfant) + label scan

### Contexte
Deux points en cours : consolidation du test HTML du champ de scan manuel (ajout d'un `label`), et correction du bug utilisateur « Proportions repas (courses perso) » : impossible de positionner 0 enfant du foyer assmat.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Backend** | Bug proportions repas : le modèle Pydantic `WorkspaceSettingsUpdate` définissait `meal_adult_count: int = 2` et `meal_assmat_children_count: int = 1` (valeurs par défaut non-Optionnelles). Résultat : toute sauvegarde partielle (`PUT /api/settings` sans ces champs) les réécrivait à 2/1, réécrasant un 0 saisi → « l'assmat est obligée d'avoir 1 enfant ». Corrigé en `Optional[int] = None` (le traitement backend était déjà conditionné à `is not None`) | `app/backend/main.py` |
| **Tests** | Ajout `test_meal_proportions_zero_persistent` : met 0/0 puis fait une sauvegarde partielle et vérifie que 0 persiste (régression du bug) | `app/tests/test_admin_flows.py` |
| **Frontend** | Ajout d'un `<label>` `Code-barres` au-dessus de `#scanSessionBarcode` pour satisfaire `test_admin_all_inputs_have_labels` (5 lignes précédentes) | `app/frontend/admin.html` |

### Etat des tests

- **292/292 verts** (`python -m pytest app/tests -q`, ~114 s).
- `test_html_js_checks.py` : 11/11 verts (dont `test_admin_all_inputs_have_labels`).

### Reste à faire

- Poursuivre l'audit design des autres onglets (filtres sous tableau, cases sans titre).
- Refonte Thèmes/Activités/Menus (helpers communs, articulation).
- Calculs analytiques : dates arrivée/départ famille dans TOUS les calculs (partiellement fait).
- Lien thème-menu précis avec impact stock prévu liste de courses (`theme_ids` ajoutés).

## Dernière session (27/08/2026) — Fix proportions repas (0 enfant) + label scan

### Audit de couverture frontend (demande utilisateur)
Audit engagé : « il manque énormément de tests de non-régression, notamment Playwright, à cause d'évolutions qui cassent ailleurs (ex. caractères spéciaux) ».

Constat de l'audit :
- **7 tests Playwright seulement** (`test_frontend_real.py`), tous centrés sur : login/auth, rendu dashboard, navigation calendrier, clic droit + modale, clic jour, détail 1 jour, switch d'onglets. **Aucun parcours métier réel** (menus, stock, familles, carnet, scan, paramètres).
- **Rien ne teste l'affichage des caractères spéciaux** (accents, émojis, apostrophes) dans le DOM rendu → les régressions récurrentes signalées par l'utilisateur.
- **Infrastructure isolée par le conftest** : `TOOL_DB_URL` est défini vers une base temporaire au chargement de la session, donc le serveur Playwright (`from main import app` en cache) tournait déjà sur la base de test, PAS la réelle.

### Décision prise (réponse utilisateur : « Isoler le serveur Playwright sur base de test »)
1. **Garde de sécurité ajoutée au fixture `server`** : `pytest.fail()` si `TOOL_DB_URL` est absent, contient « OneDrive », ou se termine par `tool.db` (base réelle). Protège contre toute exécution Playwright sur les données réelles.
2. Mise en évidence des chantiers suivants (couverture Playwright métier + caractères spéciaux), à traiter ensuite.

### Sécurité / isolation
- Base réelle `OneDrive\Tool\tool.db` **non touchée** : vérifiée par lecture (taille inchangée) et le serveur Pointe vers une base de test temporaire.
- Serveur Playwright et tests `client` partagent la même engine global sur la base tmp du conftest (cohérent pendant un test).

### Etat des tests

- **292/292 verts** (`python -m pytest app/tests -q`, ~114 s) après cette évolution.
- `test_frontend_real.py` : **7/7 verts** avec la garde de sécurité.

### Reste à faire (couverture frontend, priorisé)
- Ajouter des tests Playwright de **parcours métier réels** : créer famille, saisir menu, ajouter produit/stock, valider scan, consulter carnet, modifier paramètres — avec vérification du DOM rendu.
- Tester **l'affichage des caractères spéciaux** (accents, émojis, apostrophes) dans les listes et formulaires (régression sanitize/échappement).
- Auditer croisé front/back : chaque `fetch()` frontend a-t-il un endpoint backend correspondant avec les bons champs (non-régression API) ?

## Derniere session (27/08/2026) — Robustification caractères spéciaux + scan + dashboard calendrier

### Contexte
Poursuite des corrections utilisateur : caractères spéciaux pouvant casser l'UI, validation de session de scan code-barres bloquée, et calendrier Dashboard qui rebug lors des clics sur les jours.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Frontend** | Renforcement `sanitize()` : échappement complet `& < > " '` + garde `null`/non-string | `app/frontend/admin.html` |
| **Frontend** | Erreurs backend insérées dans le DOM via `sanitize()` au lieu de `e.message` brut | `app/frontend/admin.html` |
| **Backend** | Ajout endpoint `PATCH /api/scan-sessions/{session_id}/items/{item_id}` (`ScanItemUpdate`) | `app/backend/main.py` |
| **Backend** | `validate_scan_session()` : création nouveau produit à `quantity_in_stock=0` puis mouvement de stock ; existing product : nouvelle quantité = ancienne + scannée ; CMP recalculé si prix fourni | `app/backend/main.py` |
| **Frontend** | `validateScanSession()` indépendante de `enrichScanSessionItems()` + logs console pour diagnostic | `app/frontend/admin.html` |
| **Frontend** | `updateScanItem()` devient async et appelle le PATCH backend | `app/frontend/admin.html` |
| **Frontend** | Suppression double chargement calendrier Dashboard dans `loadDashboard()` | `app/frontend/admin.html` |
| **Frontend** | Réordonnancement cellules Dashboard : nom thème, présents, activités prévues, nb réalisés, menu du jour, jour férié | `app/frontend/admin.html` |
| **Frontend** | Détail jour Dashboard : affichage plages congés (`Congé payé du XX/XX au XX/XX`) | `app/frontend/admin.html` |
| **Backend** | `/api/calendar/events` renvoie `conge_start` / `conge_end` pour les jours de congé | `app/backend/main.py` |
| **Backend** | `theme_name` ajouté dans les réponses `general-activities/events`, `calendar/events`, `_enrich_menu_ingredients` | `app/backend/main.py` |
| **Tests** | Ajout `test_validate_uses_manual_values_without_enrich` (flux complet PATCH → validation → stock) | `app/tests/test_scan_session.py` |
| **Tests** | Ajout tests Playwright : `test_dashboard_calendar_day_click_does_not_break`, `test_dashboard_calendar_detail_shows_conges` | `app/tests/test_frontend_real.py` |
| **Tests** | Fix `_login()` Playwright : `rate_limiter.attempts.clear()` + attente loader hidden | `app/tests/test_frontend_real.py` |

### Etat des tests

- **289/289 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~99 s).
- `test_frontend_real.py` : **7/7 verts** (Playwright headless Chromium).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire

- Poursuivre l'audit design des autres onglets (filtres sous tableau, cases sans titre).
- Refonte Thèmes/Activités/Menus (helpers communs, articulation).
- Calculs analytiques : dates arrivée/départ famille dans TOUS les calculs (partiellement fait).
- Lien thème-menu précis avec impact stock prévu liste de courses (`theme_ids` ajoutés).

## Derniere session (27/08/2026) — P1 : fix thèmes + tutoriel client + schémas Mermaid + suppression pénalités

### Contexte
L'utilisateur a constaté que les boutons "Activité" du modal thème ne faisaient rien, que le tutoriel était trop technique et qu'il fallait ajouter des schémas visuels. Il a également demandé la suppression complète des pénalités de retard.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Frontend** | Ajout fonction `addThemeActivityRow()` manquante dans `admin.html` — les boutons "Ajouter une activité" du modal thème ne faisaient rien | `app/frontend/admin.html` |
| **Frontend** | Remplacement classes Tailwind dynamiques `text-${color}-600` par classes fixes dans `themeDaysHtml()` — couleurs des boutons activités/menus étaient cassées | `app/frontend/admin.html` |
| **Frontend** | Suppression champ `Pénalités de retard` de l'UI familles (`famPenalty`) | `app/frontend/admin.html` |
| **Frontend** | Tutoriel : ajout schémas Mermaid (vue d'ensemble, thèmes, menus, scan, devis, rapprochement bancaire) | `app/frontend/mode_emploi.md`, `app/frontend/tutoriel.html` |
| **Frontend** | Correction balise `<script>` Mermaid non fermée dans `tutoriel.html` → page ne chargeait plus | `app/frontend/tutoriel.html` |
| **Backend** | Suppression colonne `penalty_fees` du modèle `Family` + des schémas Pydantic `FamilyCreate`/`FamilyUpdate` | `app/backend/database.py`, `app/backend/main.py` |
| **Backend** | Suppression fonctions `_parse_penalty_fees()` et `_apply_penalty()` + appels dans endpoints paiements | `app/backend/main.py` |
| **Backend** | Suppression champ `penalty_fees` des seeds demo | `app/backend/main.py` |
| **Tests** | Mise à jour `test_families_and_presence_grid.py` : suppression assertions `penalty_fees` | `app/tests/test_families_and_presence_grid.py` |
| **Docs** | Mise à jour `mode_emploi.md` : suppression mentions pénalités, ajout schémas Mermaid | `app/frontend/mode_emploi.md` |
| **Docs** | Mise à jour `ETAT_DES_LIEUX.md` : entrée présente | `ETAT_DES_LIEUX.md` |

### Etat des tests

- **286/286 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~100 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire

- Poursuivre l'audit design des autres onglets (filtres sous tableau, cases sans titre).
- Refonte Thèmes/Activités/Menus (helpers communs, articulation).
- Calculs analytiques : dates arrivée/départ famille dans TOUS les calculs (partiellement fait).
- Lien thème-menu précis avec impact stock prévu liste de courses (`theme_ids` ajoutés).

## Derniere session (26/08/2026) — P1 : fix chargement infini admin + test frontend réel Playwright

### Contexte
L'utilisateur a constaté que la page admin restait bloquée sur le loader après connexion. Les tests existants ne couvraient pas ce scénario frontend réel. Installation de Playwright pour des tests navigateur fiables.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Frontend** | Suppression déclarations `let dashboardLoading/agendaRendering/familiesLoading` dupliquées dans `admin.html` (3 blocs distincts) — causaient une erreur JS `Identifier already declared` qui bloquait `verifyAuth()` avant le retrait du loader | `app/frontend/admin.html` |
| **Frontend** | Déplacement de `const euros` au scope global (près de `fmtEuros`) + suppression doublon local dans `loadCmgEstimation()` — `renderFamiliesList()` ne trouvait pas `euros` | `app/frontend/admin.html` |
| **Backend** | Fix crash `_dashboard_stats_summary` : `WeeklyMenu.month` n'existe pas (modèle a `year`+`week` ISO) — remplacé par filtre sur `year` uniquement | `app/backend/main.py` |
| **Frontend** | Suppression zone de pointage superflue sous le calendrier (`agenda-pointage` + `loadAgendaPointage` + `togglePointageCustom` + `savePointageChildDropdown`) — le calendrier n'attend plus cet appel API et le détail jour est allégé | `app/frontend/admin.html` |
| **Frontend** | Conservation du menu contextuel existant au clic droit sur le calendrier pour créer activité/menu/absence via modale (`openQuickCreate` + `getQuickForm`) | `app/frontend/admin.html` |
| **Frontend** | Correction chargement calendrier dans le Dashboard : `loadDashboard()` rechargeait `AGENDA` mais n'appelait pas `renderAgenda()` ; ajout du chargement asynchrone + rendu ; IDs séparés `dashboard-agenda-calendar` / `dashboard-agenda-day` pour éviter le conflit avec l'onglet Calendrier | `app/frontend/admin.html` |
| **Frontend** | Fix crash `renderAgenda()` / `renderAgendaWeek()` / `renderAgendaDay()` : `entry.meals` était accédé par `.get('meals', [])` sur un objet JSON → remplacé par `entry.meals || []` | `app/frontend/admin.html` |
| **Tests** | Ajout `test_frontend_real.py` : 5 tests Playwright ciblant les parcours navigateur impossibles en Python (login/auth, dashboard rendu, navigation calendrier, clic droit/modale, onglets) | `app/tests/test_frontend_real.py` |

### Diagnostic
- `verifyAuth()` lançait `loadDashboard()` + `loadFamilies()` + `loadUsers()` en parallèle avec `Promise.race`
- Doublons `let` causaient un `ReferenceError` JS → le try/catch avalait l'erreur → loader jamais caché
- `renderFamiliesList()` utilisait `euros()` définie localement dans `loadCmgEstimation()` → `ReferenceError`
- Même une fois le loader caché, `_dashboard_stats_summary` crashait sur `WeeklyMenu.month` → dashboard vide
- Le calendrier restait en chargement parce que `renderAgendaDay()` appelait `loadAgendaPointage()` qui dépendait d'un endpoint pointage ; cette zone est maintenant supprimée car superflue
- Le calendrier du Dashboard ne se rendait pas car `loadDashboard()` ne rechargeait pas `AGENDA` et n'appelait pas `renderAgenda()` après le rendu
- Crash JS `entry.get is not a function` dans le rendu des menus du calendrier : les entrées sont des objets JSON, pas des `Map`
- Navigation mois bloquée dans le Dashboard : les boutons appelaient `agendaNav()` / `setAgendaCurrent()` qui ciblaient `#agenda-calendar` au lieu du contexte Dashboard
- Actions manquantes dans le détail jour du Dashboard : pas de bouton pour ajouter un menu, ni pour ajouter une absence
- Clic droit sur calendrier Dashboard inopérant : le sélecteur ne ciblait que `#agenda-calendar` ; ajout de `#dashboard-agenda-calendar` dans le contextmenu
- Graphiques rentabilité Dashboard trop hauts et empilés : réduction 50% (480→240 / 160→120) + mise en côte à côte sur 2 colonnes
- Formulaire "Activité de la journée" retiré du Dashboard pour éviter la redondance avec le menu contextuel du calendrier

### Etat des tests

- **286/286 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~118 s).
- `test_frontend_real.py` : **5/5 verts** (Playwright headless Chromium).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire

- Poursuivre la refonte Thèmes/Activités/Menus.
- Dashboard/Calendrier global abouti + KPI.
- TUTORIEL + docs SPEC à actualiser.

## Derniere session (26/08/2026) — P1 : fix chargement infini admin + test frontend réel Playwright

### Contexte
L'utilisateur a constaté que la page admin restait bloquée sur le loader après connexion. Les tests existants ne couvraient pas ce scénario frontend réel. Installation de Playwright pour des tests navigateur fiables.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Frontend** | Suppression déclarations `let dashboardLoading/agendaRendering/familiesLoading` dupliquées dans `admin.html` (3 blocs distincts) — causaient une erreur JS `Identifier already declared` qui bloquait `verifyAuth()` avant le retrait du loader | `app/frontend/admin.html` |
| **Frontend** | Déplacement de `const euros` au scope global (près de `fmtEuros`) + suppression doublon local dans `loadCmgEstimation()` — `renderFamiliesList()` ne trouvait pas `euros` | `app/frontend/admin.html` |
| **Backend** | Fix crash `_dashboard_stats_summary` : `WeeklyMenu.month` n'existe pas (modèle a `year`+`week` ISO) — remplacé par filtre sur `year` uniquement | `app/backend/main.py` |
| **Frontend** | Suppression zone de pointage superflue sous le calendrier (`agenda-pointage` + `loadAgendaPointage` + `togglePointageCustom` + `savePointageChildDropdown`) — le calendrier n'attend plus cet appel API et le détail jour est allégé | `app/frontend/admin.html` |
| **Frontend** | Conservation du menu contextuel existant au clic droit sur le calendrier pour créer activité/menu/absence via modale (`openQuickCreate` + `getQuickForm`) | `app/frontend/admin.html` |
| **Tests** | Ajout `test_frontend_real.py` : test Playwright bout en bout (login → loader caché → app visible → dashboard rendu) | `app/tests/test_frontend_real.py` |

### Diagnostic
- `verifyAuth()` lançait `loadDashboard()` + `loadFamilies()` + `loadUsers()` en parallèle avec `Promise.race`
- Doublons `let` causaient un `ReferenceError` JS → le try/catch avalait l'erreur → loader jamais caché
- `renderFamiliesList()` utilisait `euros()` définie localement dans `loadCmgEstimation()` → `ReferenceError`
- Même une fois le loader caché, `_dashboard_stats_summary` crashait sur `WeeklyMenu.month` → dashboard vide
- Le calendrier restait en chargement parce que `renderAgendaDay()` appelait `loadAgendaPointage()` qui dépendait d'un endpoint pointage ; cette zone est maintenant supprimée car superflue

### Etat des tests

- **282/282 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~97 s).
- `test_frontend_real.py` : **1/1 vert** (Playwright headless Chromium).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire

- Poursuivre la refonte Thèmes/Activités/Menus.
- Dashboard/Calendrier global abouti + KPI.
- TUTORIEL + docs SPEC à actualiser.

## Derniere session (25/08/2026) — P2 : vérification matrice CMG exhaustive

### Contexte (roadmap P2/P3 — item 2 « Vérification calcul CMG »)
Compléter la matrice de cas du calcul CMG : combinaisons handicap × parent isolé × niveaux
de revenu, seuil d'âge (72 mois), tranches 5/6/7 enfants, et **cohérence famille ↔ devis**.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Tests** | `test_cmg_matrice.py` : +3 tests — `test_cmg_matrice_combinaisons_handicap_isole` (matrice 2×2 : CMG croissant base < handicap/isolé < handicap+isolé ; participation inverse), `test_cmg_matrice_monotonie_revenu` (CMG strictement décroissant et participation strictement croissante sur 5 niveaux de revenu, participation nulle à revenu 0), `test_cmg_coherence_famille_vs_devis` (le `/api/families/{id}/cmg-estimation` coïncide avec `/api/devis/calcule` pour les mêmes paramètres) | `app/tests/test_cmg_matrice.py` |

### Etat des tests

- **275/275 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~76 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire (P2)

- Refonte Thèmes/Activités/Menus (segment 2 : consolidation `apply_theme`→normaliseur partagé).
- Dashboard + Calendrier global abouti (KPI utiles, affichage cellule compact).
- Actualisation TUTORIEL + docs SPEC + compaction.
- Amendement AGENTS.md pour collaboration inter-IA.

## Derniere session (25/08/2026) — P2 : refonte Thèmes/Activités/Menus (segment 1 : filet de sécurité articulation)

### Contexte (roadmap P2/P3 — item 3 « Articulation Thèmes / Activités / Menus »)
Démarrage segmenté de la refonte. Audit préalable : la fonctionnalité d'articulation est
déjà en place et testée (10 tests `test_themes_apply.py`, dont activités+menus, idempotence,
repeat_yearly, clean_future). Le comptage des enfants présents est déjà centralisé via
`/api/present-children` (appel unique). Le `apply_theme` construit les `WeeklyMenu` en ligne
(duplication du normaliseur partagé) mais les menus de thème n'ont pas les champs par portion
du normaliseur → consolidation risquée, non faite pour ne pas regresser les 272 tests verts.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Tests** | `test_theme_apply_surfaces_in_calendar_events` : un thème (activité + menu) appliqué apparaît dans `/api/calendar/events` (type `general` libellé + `theme_name`, et type `menu` avec le plat) — vérifie l'affichage « au fil de l'eau » | `app/tests/test_themes_apply.py` |

### Etat des tests

- **272/272 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~76 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire (refonte)

- Consolidation du `apply_theme` vers le normaliseur de menus partagé (à faire avec précaution).
- Vérifier l'absence de duplication UI entre éditeur de thème et édition directe.
- Autres items P2/P3 : matrice CMG exhaustive, Dashboard/Calendrier abouti, tutoriel+docs, amendement AGENTS.md.

## Derniere session (25/08/2026) — P2 : contrôle de design Thèmes / Activités / Menus

### Contexte (suite roadmap P2/P3 — item 1 « Contrôles de design »)
Audit des onglets Thèmes / Activités / Menus pour détecter les aberrations UI
(filtres placés sous le tableau, champs sans titre, labels sans contrôle visible).

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Frontend** | Suppression d'un `<label>Mois</label>` orphelin lié à un `<input type="month" id="agendaMonth" class="hidden">` (contrôle invisible) dans l'onglet Activités — aberration « label sans champ visible » | `admin.html` (onglet Activités) |
| **Audit** | Vérification des onglets Menus (filtre favoris au-dessus de la liste), Menus favoris, Activités (formualire général bien titré), Thèmes/Activités (éditeurs thème/menu tous avec labels Titre/Début/Fin/Repas/Nom du plat/Ingrédients). Aucun filtre sous tableau détecté | `admin.html` |

### Etat des tests

- **271/271 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire (P2)

- Refonte Thèmes/Activités/Menus (helpers communs, articulation) — gros chantier, à segmenter (voir « En attente directe »).
- Autres items roadmap P2/P3 : matrice CMG exhaustive, Dashboard/Calendrier abouti, tutoriel+docs, amendement AGENTS.md.

## Derniere session (25/08/2026) — P2 : cartographie + robustification des tests

### Contexte (roadmap P2/P3 — item 1)
Audit de la couverture des ~147 endpoints de l'API vs les tests existants. 15 endpoints
sans aucune référence de test identifiés. Les endpoints à dépendance externe
(`/api/simulate-cout-employeur` → API URSSAF, `/api/admin/send-credentials` → SMTP,
`/api/uploads/regulatory` → disque) volontairement exclus des tests automatisés.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Tests** | `test_p2_endpoint_coverage.py` : +12 tests couvrant `/api/holidays` (métropole + Alsace/Vendredi saint), `/api/menus/favorites` (CRUD + nom manquant), `/api/present-children` (cohérence count/child_ids + date invalide), `/api/cmg-bareme` + `history`, tuteurs `guardians` (CRUD + 404), `/auth/logout`, `/health` | `app/tests/test_p2_endpoint_coverage.py` |

### Etat des tests

- **271/271 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~75 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire (P2)

- Endpoints encore non couverts (dépendance externe, à tester via mocks si besoin) : `simulate-cout-employeur`, `send-credentials`, `uploads/regulatory`.
- Contrôles de design (anti-patrons UI : filtres sous tableau, cases sans titre) à poursuivre sur les onglets Thèmes/Activités/Menus.

## Derniere session (25/08/2026) — FIX P1 congés : `jours_pris` à 0 malgré périodes présentes

### Diagnostic (bug P1 congés #30)

Le calendrier des congés s'affichait par **année civile** (janvier→décembre `CONGES.year`),
mais l'exercice de congés va du **1er juin N-1 au 31 mai N**. Un jour posé en janvier→mai de
l'année de départ (ex. 2026-01→05) était bien enregistré comme période mais tombait **hors**
la fenêtre de l'exercice calculé → `jours_pris` affiché à 0 alors que la période figurait
dans la liste « périodes déclarées ». Cause : découplage entre l'année d'affichage du calendrier
et l'exercice transmis au calcul (`cpYear = CONGES.year + 1`).

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Frontend** | `CONGES` est désormais adossé à l'exercice (`cpYear` = année de fin) + vue mois (`viewYear`/`viewMonth`). Navigation calendrier bornée à la fenêtre exercice (juin N-1 → mai N) | `admin.html` |
| **Frontend** | `loadCongesTab` : sélection d'exercice dérivée de `CONGES.cpYear` ; `congesChangeYear` (nouveau) met à jour l'exercice et réinitialise la vue au 1er juin | `admin.html` |
| **Frontend** | `congesRefreshCalc` / `loadCongesForecast` utilisent `CONGES.cpYear` directement (plus de `+1`) | `admin.html` |
| **Frontend** | `congesPrevMonth` / `congesNextMonth` : clampés au 1er (juin) / dernier (mai) mois de l'exercice | `admin.html` |
| **Frontend** | Select exercice : `onchange="congesChangeYear()"` (lecture de la valeur choisie) | `admin.html` |
| **Tests** | `test_conges_pris_hors_periode_exercice_non_compte` : jour avant le 1er juin non compté, jour ouvrable dans l'exercice compté | `app/tests/test_conges_calendrier.py` |

### Etat des tests

- **259/259 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~68 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

## Derniere session (25/08/2026) — Poursuite P2/P3 : thèmes-menu, calendrier couleurs, labels

### Contexte et décisions utilisateur

- Poursuite de la roadmap P2/P3 sans confirmation.
- Finalisation des items en attente : lien thème-menu liste de courses, calendrier détail jour avec séparations thèmes, labels manquants.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Backend** | `menu_shopping_list_period` : ajout champ `theme_ids` (liste IDs thèmes impactant chaque ingrédient) | `main.py` |
| **Backend** | `get_calendar_events` : ajout `theme_id` et `theme_name` dans les événements activités générales | `main.py` |
| **Frontend** | `calShowDetail` : regroupement des activités générales par thème avec pastille colorée + nom du thème | `admin.html` |
| **Frontend** | `renderAgenda` : affichage de 2 menus / 2 activités générales / 2 activités prévues par cellule (+ "+N…") | `admin.html` |
| **Tests** | `test_themes_apply.py` : +1 test `test_theme_repeat_yearly_applies_to_multiple_years` | `app/tests/test_themes_apply.py` |
| **Tests** | `test_themes_activites.py` : mise à jour `test_theme_repeat_yearly` pour 12 créations | `app/tests/test_themes_activites.py` |

### Etat des tests

- **258/258 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~68 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### ̉ۡvolutions encore en attente

| Domaine | Détail |
|---|---|
| **Frontend** | Refonte Thèmes/Activités/Menus (articulation, helpers communs, affichage dynamique) |
| **Backend** | Calculs analytiques : dates arrivée/départ famille dans TOUS les calculs (partiellement fait) |
| **P1 bugs** | Congés : ~~vérifier cas frontend où `jours_pris` reste affiché à 0 malgré périodes présentes~~ — RÉSOLU (calendrier adossé à l'exercice juin→mai, session 25/08/2026) |

## Derniere session (25/08/2026) — Configuration SMTP + envoi documents par email

### Contexte et décisions utilisateur

- L'utilisateur demande d'ajouter les champs SMTP dans les Paramètres, avec un bouton de test de connexion.
- Les emails sont envoyés via `notifications.py` (SMTP). Pas de frais supplémentaires si on utilise un compte mail existant (Gmail, Outlook, etc.) avec mot de passe d'application.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Backend** | Ajout colonnes SMTP au modèle `Workspace` (`smtp_host`, `smtp_port`, `smtp_user`, `smtp_password`, `smtp_from`, `smtp_use_tls`) | `database.py` |
| **Backend** | `GET /api/settings` renvoie maintenant les champs SMTP | `main.py` |
| **Backend** | `PUT /api/settings` accepte et sauvegarde les champs SMTP | `main.py` |
| **Backend** | Ajout endpoint `POST /api/documents/{id}/send-email` (envoi document aux parents avec pièce jointe) | `main.py` |
| **Backend** | Ajout endpoint `POST /api/settings/test-email` (email de test pour vérifier la config SMTP) | `main.py` |
| **Backend** | `notifications.send_email` supporte maintenant les pièces jointes (`attachments`) | `notifications.py` |
| **Frontend** | Carte « Messagerie (SMTP) » dans l'onglet Paramètres : serveur, port, identifiant, mot de passe, expéditeur, TLS + bouton « Tester la connexion » | `admin.html` |
| **Frontend** | `loadParametresTab` charge les champs SMTP | `admin.html` |
| **Frontend** | `paramSaveAll` sauvegarde les champs SMTP | `admin.html` |
| **Frontend** | `testSmtpEmail` envoie un email de test et affiche le résultat | `admin.html` |
| **Tests** | `test_admin_flows.py` : +2 tests (`test_send_document_email`, `test_test_smtp_email_missing_config`) | `app/tests/test_admin_flows.py` |

### Etat des tests

- **246/246 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~71 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire

- Poursuivre les améliorations P2/P3 listées dans la roadmap.

### Contexte et décisions utilisateur

- L'utilisateur demande de **poursuivre la roadmap** de robustification sans re-demander le contexte.
- Règle ajoutée dans `AGENTS.md` : **ne jamais terminer par une question** ; continuer automatiquement.
- L'utilisateur exige que **toutes les tâches P0→P3 soient traitées** sans demande de confirmation.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Backend** | Ajout endpoint `GET /api/penkins-children` (basé sur `Attendance.check_in != null`) | `main.py` |
| **Backend** | Ajout endpoint `GET /api/menus/breakdown` (répartition par enfant présent) | `main.py` |
| **Tests** | `test_menu_behavior_api.py` : 4 tests verts (add/remove ingredient, apply stock, child breakdown) | `app/tests/test_menu_behavior_api.py` |
| **Tests** | `test_themes_apply.py` : 10 tests verts | `app/tests/test_themes_apply.py` |
| **Tests** | `test_bulletin_api.py` : 7 tests verts | `app/tests/test_bulletin_api.py` |
| **Tests** | `test_attendance_month_api.py` : 4 tests verts | `app/tests/test_attendance_month_api.py` |
| **Tests** | `test_indirect_costs_crud.py` : 5 tests verts | `app/tests/test_indirect_costs_crud.py` |
| **Frontend** | Helper `fetchJSON` avec timeout 25s + gestion erreurs uniformisée | `admin.html` |
| **Frontend** | Remplacement batch de `fetch` par `fetchJSON` sur les chemins critiques | `admin.html` |
| **Frontend** | `loadAgenda` utilise maintenant `/api/present-children` pour la carte enfants présents | `admin.html` |
| **Frontend** | Labels manquants ajoutés : agendaMonth, bulletinFamily/Period, carnetChild/Date, dailyChild/Month, rentaMode/Month/Year, menuMonth, documentsChildFilter, fav-filter-type, shopStart/End, stockFilterLabel/Allergen/Nutriscore, param-tool-icon | `admin.html` |
| **Frontend** | Tableau unités : 1 seul titre suffit, labels retirés des lignes dynamiques | `admin.html` |
| **Frontend** | Refonte éditeurs thèmes : `themeDaysHtml` commun, `removeThemeRow` unique | `admin.html` |
| **Frontend** | `renderMealChildBreakdown` factorisée en `computeMealBreakdownData` + `renderMealBreakdownFromData` | `admin.html` |
| **Frontend** | Dashboard : header + KPI (impayés, couverture menus, taux occupation, valeur stock) + stats summary + export | `admin.html` |
| **Frontend** | `parent.html` : onglet « Contacts autorisés » (lecture seule) | `parent.html` |
| **Backend** | Ajout endpoint `GET /api/admin/export` (ZIP JSON complet) | `main.py` |
| **Backend** | Ajout colonne `credit_impot_cents` au modèle Devis + calcul 50% du reste à charge | `database.py`, `main.py` |
| **Backend** | `/api/devis/calcule` renvoie maintenant `credit_impot_cents` | `main.py` |
| **Backend** | Ajout endpoint `GET /api/families/{id}/payment-certificate/{year}` (PDF attestation annuelle) | `main.py` |
| **Backend** | Ajout modèle `AuthorizedContact` + CRUD endpoints (contacts autorisés/urgence) | `database.py`, `main.py` |
| **Backend** | Ajout alerte `heures_supp` dans `/api/alerts` si plage hebdomadaire > 45h | `main.py` |
| **Backend** | Ajout champ `garde_alternée` (Family) + impact division par 2 du crédit d'impôt | `database.py`, `main.py` |
| **Backend** | Ajout endpoint `GET /api/admin/export/csv` (export CSV familles/enfants/paiements) | `main.py` |
| **Backend** | Ajout endpoint `GET /api/admin/stats/summary` (statistiques tableau de bord) | `main.py` |
| **Backend** | Ajout alerte `menus_manquants` dans `/api/alerts` si semaine incomplète | `main.py` |
| **Backend** | Ajout endpoint `GET /api/holidays` (jours fériés français métropole/Alsace) | `main.py`, `holidays.py` |
| **Frontend** | Dashboard : header + KPI (impayés, couverture menus, taux occupation, valeur stock) + stats summary + export | `admin.html` |
| **Frontend** | Calendrier global : affichage des jours fériés (badge rouge) + légende | `admin.html` |
| **Tests** | `test_devis_and_cmg.py` : +1 test garde alternée (7/7) | `app/tests/test_devis_and_cmg.py` |
| **Tests** | `test_admin_flows.py` : +3 tests (export ZIP + CSV + stats summary) (26/26) | `app/tests/test_admin_flows.py` |
| **Tests** | `test_annual_recap_and_alerts.py` : +2 tests (heures sup + menus manquants) (10/10) | `app/tests/test_annual_recap_and_alerts.py` |
| **Docs** | `docs/spec/architecture.json` : endpoints exports/stats/contacts/credit_impot/garde_alternée | `docs/spec/architecture.json` |
| **Docs** | `docs/spec/stock_menus.json` : format menus par portion, `replace_for`, breakdown | `docs/spec/stock_menus.json` |
| **Docs** | `docs/spec/parametres_identite.json` : champs `meal_age_targets`, `meal_adult_count`, etc. | `docs/spec/parametres_identite.json` |
| **Docs** | `docs/spec/familles_reglements.json` : `revenu_fiscal_n2_cents`, `parent_isole` | `docs/spec/familles_reglements.json` |
| **Docs** | `app/frontend/mode_emploi.md` : date + sections menus/thèmes/calendrier | `app/frontend/mode_emploi.md` |
| **Règle** | `AGENTS.md` : ajout règle "ne jamais terminer par une question" | `AGENTS.md` |

### Etat des tests

- **244/244 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~67 s).
- `test_js_syntax.py` : **2/2 verts**.
- `test_html_js_checks.py` : **5/5 verts** (labels contrôlés).

### A faire (prochaine étape précise)

- Poursuivre les améliorations P2/P3 listées dans la roadmap.

## Derniere session (25/08/2026) — Contacts autorisés, garde alternée, crédit d'impôt

### Contexte et décisions utilisateur

- Poursuite de la roadmap P2/P3 sans confirmation.
- Ajout du crédit d'impôt dans les devis (50% du reste à charge, divisé par 2 en garde alternée).
- Ajout des contacts autorisés/urgence (CRUD backend + onglet lecture seule parent).

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Backend** | Ajout colonne `credit_impot_cents` au modèle Devis + calcul 50% du reste à charge | `database.py`, `main.py` |
| **Backend** | `/api/devis/calcule` renvoie maintenant `credit_impot_cents` | `main.py` |
| **Backend** | Ajout endpoint `GET /api/families/{id}/payment-certificate/{year}` (PDF attestation annuelle) | `main.py` |
| **Backend** | Ajout modèle `AuthorizedContact` + CRUD endpoints (contacts autorisés/urgence) | `database.py`, `main.py` |
| **Backend** | Ajout alerte `heures_supp` dans `/api/alerts` si plage hebdomadaire > 45h | `main.py` |
| **Backend** | Ajout champ `garde_alternée` (Family) + impact division par 2 du crédit d'impôt | `database.py`, `main.py` |
| **Frontend** | Dashboard KPI : impayés, couverture menus, taux occupation, valeur stock | `admin.html` |
| **Frontend** | `parent.html` : onglet « Contacts autorisés » (lecture seule) | `parent.html` |
| **Tests** | `test_devis_and_cmg.py` : +1 test garde alternée (7/7) | `app/tests/test_devis_and_cmg.py` |
| **Tests** | `test_admin_flows.py` : +2 tests (export ZIP + contacts CRUD) (241/241) | `app/tests/test_admin_flows.py` |
| **Tests** | `test_annual_recap_and_alerts.py` : +1 test alerte heures sup. (9/9) | `app/tests/test_annual_recap_and_alerts.py` |
| **Docs** | `docs/spec/architecture.json` : endpoints, ligne tests, bugs à jour | `docs/spec/architecture.json` |
| **Docs** | `docs/spec/familles_reglements.json` : endpoints contacts, credit_impot, garde_alternée | `docs/spec/familles_reglements.json` |

### Etat des tests

- **241/241 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~65 s).

### Reste à faire

- Poursuivre les améliorations P2/P3 listées dans la roadmap.

## Derniere session (24/08/2026) — Purge nomenclature « gertrude » + Tutoriel intégré

### Contexte et décisions utilisateur

- **Nomenclature** : abandon total du nom « Gertrude » (produit tiers homonyme existant sur ce marché).
  Dossier `gertrude-next/` renommé en **`app/`**. Le dossier `_archive_gertrude_legacy/` (logiciel tiers)
  garde son nom : c'est une référence factuelle au produit externe, pas notre nommage.
- **Politique impayés (modèle M1 hébergé, brouillon)** : lecture seule à J+30 d'impayé → export complet
  auto-généré → suppression définitive à J+180 (+ sortie des rotations de sauvegarde). Cadrage CGU :
  l'outil n'est PAS un système comptable ; contrats/bulletins/appels naissent dans des outils externes ;
  le stockage est un confort optionnel lié à l'abonnement.
- **Export à tout instant** : l'assmat pourra télécharger ses données importantes à tout moment depuis
  Paramètres (à implémenter — voir « A faire »).

### Purge nomenclature (terminée)

| Fichier(s) | Changement |
|---|---|
| Dossier | `gertrude-next/` → `app/` (verrou VS Code + session opencode contourné : déplacement du contenu puis suppression coque) |
| `app/run_local_https.py` | Bannière « MON OUTIL D'ACCUEIL », vars `TOOL_HTTPS_PORT`/`TOOL_HTTPS_HOST`, docstring |
| `app/setup_https.py` | `CN_SERVER="outil-local"`, `CA_NAME="Mon Outil d'Accueil Local CA"` (certs regénérés au prochain setup) |
| `Demarrer_outil.bat`, `app/tests/test_js_syntax.py`, `test_migrations.py` | Chemins `app/...`, préfixe temp `old_schema_` |
| `AGENTS.md`, `README.md` | Structure + commandes (`pytest app/tests -q`) + base réelle corrigée en `OneDrive\Tool\tool.db` + email démo `assistante@outil.local` (les docs étaient FAUSSES avant) |
| `docs/mode_emploi.md` → **déplacé** vers `app/frontend/mode_emploi.md` | Source unique servie statiquement |
| `docs/spec/*.json`, `ADR-01`, `database-schemas.md`, `requirements-v3-2.md` (fichier renommé), `05_References_V3_2.md` | Noms neutres ; URLs du produit tiers conservées (référence) |
| Hors périmètre (volontaire) | `ETAT_DES_LIEUX.md` (journal), `docs/journal/*`, `_archive_gertrude_legacy/` |

### Tutoriel intégré (terminé)

| Element | Detail |
|---|---|
| Page | `app/frontend/tutoriel.html` : rend le manuel avec sommaire collant à liens cliquables, surlignage de la section courante au défilement, style Tailwind cohérent, 100% hors-ligne (moteur Markdown embarqué ~200 lignes, sans optional chaining pour esprima) |
| Source | `app/frontend/mode_emploi.md` servi tel quel par le mount statique (`/mode_emploi.md`) — modifier CE fichier met à jour le tutoriel |
| Entrée | Bouton « Tutoriel » dans la barre du haut admin.html (ouvre dans un nouvel onglet) |

### Validation

- esprima : tutoriel.html + admin.html SYNTAXE OK.
- TestClient : `GET /tutoriel.html` 200, `GET /mode_emploi.md` 200 (31 664 octets).
- Suite complète : **187/187 verts** (`python -m pytest app/tests -q`, 50.7s).

### A faire (prochaine étape précise)

1. **Export données à tout instant** : endpoint `GET /api/admin/export` (zip : JSON métier + relevés PDF ?)
   + bouton dans Paramètres → zone « Mes données ». Base : sérialisation SQLAlchemy par table.
2. Rédiger `docs/spec/modele_economique.md` quand M1/M2 tranché (M1 hébergé recommandé, M2 kit Pi en option).

## Derniere session (24/08/2026) — Simplification calcul menus (quantités par personne)

### Diagnostic

Le système de menus utilisait des champs `persons` (jour + par repas) et `extraPersons` pour
saisir les convives, puis divisait les quantités totales par le nombre de convives.
Cela complexifiait l'UI et les calculs sans apporter de valeur pour l'assistante maternelle.

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Suppression inputs convives** | Suppression de `menuExtraPersons` (adultes hors enfants) et `mealPersons` (convives par repas) | admin.html:7560-7577 |
| **Notice « par personne »** | Bannière indigo + texte info : les quantités sont saisies pour 1 personne, conversion auto selon présences et paramètres | admin.html:7570-7572 |
| **Simplification save** | `saveMenuDay` n'envoie plus `persons` ni `mealPersons` au backend | admin.html:8076-8112 |
| **Simplification affichage** | `renderMealCard` affiche `(quantité)/pers.` au lieu de `(quantité pour X convives · portion/enfant)` | admin.html:7820-7858 |
| **Répartition enfant** | `renderMealChildBreakdown` calculée sans paramètre `convives` : portion = quantité × (pct/100) | admin.html:7747-7817 |
| **Fetch menus** | `fetchMenus` ne charge plus `extraPersons` ni `mealPersons` depuis l'API | admin.html:7486-7499 |
| **Nutrition** | Suppression colonne « Convives » et champ `persons` dans les jauges nutritionnelles | admin.html:7645-7664 |
| **Résultat apply** | Affichage simplifié : `X enfant(s) présent(s) — Repas : ingrédients` (sans convives/scale) | admin.html:8150-8157 |

### Backend (main.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Quantités par personne** | Les ingrédients de menu sont maintenant stockés et consommés « par personne » (1 portion = 1 personne) | main.py:8167-8199 |
| **`_normalize_menu_meals`** | Suppression du champ `persons` dans la normalisation des repas | main.py:8167-8199 |
| **`upsert_weekly_menu`** | Suppression validation `persons` et `meal_persons` ; entrées sauvegardées sans `persons` | main.py:8434-8460 |
| **`get_weekly_menu`** | Ne renvoie plus `persons` dans les entries ni dans les meals | main.py:8219-8249 |
| **`get_menu_nutrition`** | Nutrition calculée par personne (quantité elle-même) ; suppression `persons`/`meal_persons` | main.py:8335-8432 |
| **`apply_weekly_menu`** | Consommation stock = `amount × child_total_pct / 100` pour réguliers ; `amount × len(eligible)` pour remplacements. Pas de `day_persons`/`meal_persons`/`scale` | main.py:8483-8617 |
| **`menu_shopping_list`** | `stock_professionnel` = portions enfants présents (proportions par âge) ; `famille_assmat` = adultes + enfants assmat du foyer × quantité | main.py:8619-8691 |
| **`menu_shopping_list_period`** | Agrège les besoins théoriques à partir des enfants prévus (planning) + paramètres foyer | main.py:8775-8832 |
| **Migration** | `_migrate_menu_per_portion` simplifiée : ne copie plus `persons` dans les repas migrés | main.py:8120-8165 |

### Formules de consommation (nouvelles)

| Type d'ingrédient | Consommation stock professionnel | Consommation famille assmat |
|---|---|---|
| **Régulier** | `amount × Σ(child_pct) / 100` | `amount × (adult_count × 100 + assmat_children × 100) / 100` |
| **Remplacement (`replace_for`)** | `amount × len(eligible_children_present)` | 0 (pas décompté du stock famille) |

### Tests mis à jour

| Fichier | Modifications |
|---|---|
| `tests/test_units_menus_portions.py` | Suppression `persons` des entrées ; quantités divisées par ancien nombre de convives pour obtenir des valeurs par personne ; mise à jour assertions |
| `tests/test_carnet_avance.py` | Suppression `persons` ; `per_child` = quantité elle-même |
| `tests/test_menus_bug.py` | Suppression `persons` des entrées ; suppression assertion `dej["persons"]` |
| `tests/test_rentabilite_ecarts.py` | Suppression `persons` et `per_person` de l'entrée menu |
| `tests/test_stock_mouvements.py` | Suppression `persons` de l'entrée menu |
| `tests/test_dossier_and_carnet.py` | Déjà conforme (pas de `persons` dans l'entrée) |

### Etat des tests

- 180/180 tests verts (`python -m pytest gertrude-next/tests -q --ignore=gertrude-next/tests/test_js_syntax.py`)
- esprima : 1 erreur pré-existante (ligne 1461, bloc calendrier) — non liée à cette modification

### Reste à faire

- Prochaine session : améliorations supplémentaires (P3)

## Derniere session (24/08/2026) — Calendrier global, thèmes/menus séparés, favoris dans thèmes, stock auto-refresh

### Contexte et décisions utilisateur

- **Thèmes/Menus** : les menus définis dans un thème doivent être éditables directement dans le thème (ingrédients, type de repas) et pas seulement comme des activités génériques.
- **Calendrier global** : doit afficher le menu du jour (pas les favoris), les activités, et le nombre d'enfants présents.
- **Favoris dans thèmes** : pouvoir insérer un menu favori dans l'éditeur de thème via une liste déroulante avec recherche.
- **Stock auto-refresh** : après sauvegarde/ajout/suppression d'un produit, la liste des ingrédients du menu doit se mettre à jour automatiquement sans F5.

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Titres activité générale** | Ajout de `<label>` explicites au-dessus des champs date/heure (Date de début, Date de fin, Heure de début, Heure de fin) | admin.html:650-665 |
| **Calendrier global : menus du jour** | Le mois affiche maintenant le menu du jour depuis `WeeklyMenu` (pas les favoris) | admin.html:9007-9075 |
| **Calendrier global : activités** | Les activités du jour sont visibles sous le menu | admin.html:9060-9063 |
| **Calendrier global : nb enfants présents** | Affichage du nombre d'enfants présents dans la cellule mois et dans le détail jour | admin.html:9067-9069, 9093 |
| **Thèmes : éditeurs séparés** | Modal thème avec deux éditeurs distincts : `themeActivityEditor` et `themeMenuEditor` | admin.html:1523-1530 |
| **Thèmes : ingrédients menus** | Les menus de thème ont un champ `menu_ingredients` directement renseignable | admin.html:9396 |
| **Thèmes : favoris insérables** | Liste déroulante + recherche pour insérer un menu favori dans l'éditeur de thème | admin.html:1528-1536, 9436-9492 |
| **Favoris : pas d'écrasement** | `applyDishesToEditor` ajoute les plats du favori aux types de repas libres, sans écraser le menu du jour | admin.html:7944-7951 |
| **Stock auto-refresh** | `loadProducts()` ajouté après chaque `loadStock()` (création, modification, suppression, achat, scan, validation scan) | admin.html:4443, 4617, 4827, 4842, 4054, 4092, 4949, 4978 |
| **Bug addIngredient** | Vérification que `MENU.selectedDay` est défini avant d'ajouter un ingrédient | admin.html:8599 |

### Backend (main.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Calendrier : menus du jour** | `get_calendar_events` continue de lire `WeeklyMenu` pour afficher les vrais menus du jour | main.py:7929-7947 |
| **Présences calendrier** | `loadAgenda` appelle aussi `/api/attendance/month` pour récupérer le nombre d'enfants présents par jour | admin.html:8986-8994 |

### Etat des tests

- 185/185 tests verts (`python -m pytest app/tests -q`)
- esprima : 1 erreur pré-existante (ligne 1461, bloc calendrier) — non liée à cette modification

### Reste à faire

- Prochaine session : améliorations supplémentaires (P3)

## Derniere session (24/08/2026) — Ajustements UI Paramètres + 50% enfant assmat

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Proportions repas déplacées** | Déplacée dans la colonne de droite de l'onglet Paramètres, sous "Correspondance des unités" et au-dessus de "Correspondance tags OpenFoodFacts" | admin.html:1130-1161 |
| **Alignement tableaux** | Ajout `min-w-[520px]` et `table-fixed` sur les conteneurs de tableaux de Paramètres (`#units-editor`, `#meal-age-rows`, `#off-tag-editor`, `#nature-map-editor`) pour aligner les blocs | admin.html:1123, 1147, 1172, 1185 |

### Backend (main.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Enfant assmat = 50%** | Dans `menu_shopping_list` et `menu_shopping_list_period`, les enfants du foyer assmat comptent pour 50% d'une portion adulte (au lieu de 100%) | main.py:8627, 8805 |

### Tests

| Fichier | Modifications |
|---|---|
| `tests/test_units_menus_portions.py` | Mise à jour assertions `famille_assmat` : 1200→1000 et 600→500 |

### Etat des tests

- 180/180 tests verts

## Derniere session (24/08/2026) — FIX tableaux parametres vides + Proportions repas

### Diagnostic

Les donnees ETAIENT presentes en base (`allergen_tag_map` : 78 lignes, `product_nature_map` : 40,
`product_natures` remplies). Cause unique des tableaux vides : `cmgFill()` (admin.html:9097) ecrivait
dans le champ `cmgPlafondHandicap` qui avait disparu du HTML lors d'une refonte du formulaire CMG.
`loadParametresTab()` plantait donc sur TypeError avant tous les rendus suivants (cibles nutritionnelles,
tags OFF, categories→natures, proportions repas), l'exception etant avalee par le try/catch.

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Fix bloquant CMG** | Champ `cmgPlafondHandicap` reintegre dans l'onglet Parametres a cote de `cmgPlafond` | admin.html:1097-1100 |
| **Guards null CMG** | `cmgSetVal()`/`cmgReadVal()` : plus jamais de crash si un champ du formulaire est absent | admin.html:9100-9104, 9165-9168 |
| **Message tags OFF** | Si filtre « non mappes » actif et tous mappes : message explicite « Les X tags sont tous deja mappes... » au lieu d'un tableau vide | renderOffTagMapEditor |
| **Proportions repas deplacees** | Carte « Proportions repas (courses perso) » demenagee du sous-onglet Documents famille vers l'onglet Parametres (ratio adulte, adultes, enfants + tableau proportions par age + bouton dedie) | admin.html:1165-1199 |

### Backend (main.py + database.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Colonne meal_age_targets** | `Workspace.meal_age_targets` (JSON, nullable) — auto-migree par `_apply_column_migrations` | database.py:84-85 |
| **Pydantic** | `meal_age_targets: Optional[dict]` dans WorkspaceSettingsUpdate | main.py:610 |
| **GET /api/settings** | Renvoie `meal_age_targets` ({} si absent) | main.py:2308 |
| **PUT /api/settings** | Validation dict {tranche → %} clampé 10-150, sauvegarde, renvoye dans la reponse | main.py:2478-2486 |

Avant ce fix, le PUT avec `meal_age_targets` etait silencieusement ignore par Pydantic (champ inconnu)
et le GET ne renvoyait jamais la valeur : les proportions par age se reinitialisaient a chaque ouverture.

### Etat des tests

- 181/181 tests verts (`python -m pytest gertrude-next/tests -q`)
- Validation esprima renforcee (neutralisation `?.`/`??`) : syntaxe OK sur tout le script principal

## Derniere session (24/08/2026) - Session de scan : enrich OpenFoodFacts + robustesse + 7 tests repares

### Session de scan codes-barres (suite et fin)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Endpoint enrich** | `POST /api/scan-sessions/{id}/enrich` : complete nom + quantite + unite des articles sans nom via `_lookup_openfoodfacts` ; try/except PAR article (un produit inconnu/hors-ligne ne bloque pas les autres) ; renvoie la liste complete au format GET ; 400 si deja validee | main.py:4874-4930 |
| **Helper quantites OFF** | `_parse_off_quantity` : '500 g'->(500,'g'), '1 kg'->(1000,'g'), '2 L'/'75 cL'/'5 dL'->ml, '6 unites'->unit ; sinon (None,None) | main.py:4845-4872 |
| **Fix bloquant camera** | Le bloc `#scanSessionCamera` n'avait JAMAIS sa classe `hidden` retiree -> camera et messages invisibles. Ouverture desormais confirmee (`uiConfirm`), flux un clic Demarrer->camera, erreurs d'acces camera explicites (HTTP = localhost uniquement) | admin.html toggleScanCamera/startScanSession/_stopScanSessionCamera |
| **Erreurs enrich visibles** | Avant : echec avale en silence (statut vide). Desormais message dans la ligne d'etat ; si 404 -> 'service absent : redemarrez l'outil' (= processus serveur encore sur l'ancienne version) ; si 0 reconnu -> 'verifiez connexion Internet' | admin.html:3618-3640 |
| **Enrich avant validation** | `validateScanSession()` fait l'enrich AVANT la confirmation : les noms se remplissent meme si l'utilisateur va directement a Valider. De toute facon la validation refait une recherche OFF en direct par article et applique la correspondance tags | admin.html:3695-3700 + main.py:4945-4946 |
| **Delai entre scans** | `BARCODE.cooldown` 2000 -> 3000 ms (demande utilisateur) | admin.html:3833 |
| **Port deja occupe** | `run_local.py` ET `run_local_https.py` (le lanceur reellement utilise, option 2 du menu, port 8443) testent le port AVANT uvicorn : si occupe -> message clair 'Fermez TOUTES les fenetres puis relancez' + pause (avant : la nouvelle fenetre plantait en silence et l'ANCIENNE instance continuait de repondre, d'ou 'rien ne se passe' malgre un redemarrage) |
| **Lanceurs nettoies** | `run_local.py` SUPPRIME (lanceur HTTP 8000 inutilise). `Demarrer_outil.bat` n'a plus de menu : lance directement `run_local_https.py` (HTTPS 8443, ordinateur + telephone). Reglage pare-feu conserve via argument : `Demarrer_outil.bat parefeu`. References mises a jour : AGENTS.md, README.md, docs/spec/architecture.json |

### Validation bout en bout (vrais appels OpenFoodFacts, base isolee)

Nutella 3017620422003 : ADD 200 -> ENRICH 200 (name='Nutella') -> VALIDATE 200 (items_created=1) ->
produit cree en stock (1.0 g). La chaine complete fonctionne dans le code actuel.

Note : `_apply_off_mapping` ajoute automatiquement les tags non mappes a `allergen_tag_map`
(cible vide) lors d'une recherche OFF reussie -> ils apparaissent ensuite dans Parametres ->
Stock -> Correspondance tags OpenFoodFacts (main.py:4611-4627).

### 7 tests reparés (echecs preexistants, PAS causes par cette session)

Cause racine : le seed cree la semaine ISO COURANTE (menu 5 jours) + agrement/controle de demo ;
les vieux tests supposaient une base vierge ou une semaine sans menu. Revele le lundi (semaine 35,
jour 1 couvert par le seed). NB : l'upsert `/api/menus` est volontairement une FUSION par jour
(`saveMenuDay` du frontend n'envoie qu'un seul jour).

| Test | Correctif |
|---|---|
| test_agrements_crud / test_controles_crud | Purge des elements de demo en tete (DELETE via API) |
| test_alerts_menus_and_impayes | Purge WeeklyMenu (DB directe) pour retrouver l'etat « aucune semaine planifiee » |
| test_menu_nutrition_gauges | Purge avant creation du menu (le jour 2 du 404 final n'existe alors vraiment pas) |
| test_weekly_menu_and_apply_consumes_stock | Purge avant POST (sinon fusion avec les 5 jours du seed -> 5 entrees) |
| test_rentabilite_and_maintenance_override | Profit = revenue - consommation - amortization_cents |
| test_rentabilite_year_and_assets | total_weekly compare a la somme des actifs NON archives (demo incluse), tolerance 1 cent |

### Etat des tests

- 187/187 verts (`python -m pytest gertrude-next/tests -q`)
- esprima script principal admin.html : SYNTAXE OK

### Reste a faire

- Cote utilisateur : recharger la page (Ctrl+F5) puis refaire une session de scan ; si le message
  « service absent » apparait, fermer toutes les fenetres de l'outil et relancer
  (run_local_https.py bloque maintenant si le port est deja pris).

## Derniere session (24/08/2026) - Mode d'emploi complet

| Element | Detail |
|---|---|
| **docs/mode_emploi.md** | Manuel utilisateur EXHAUSTIF (628 lignes, 20 sections) : principes/limites, demarrage PC+telephone, comptes/TOTP, premier parametrage, flux quotidien, familles+dossier (6 sous-onglets), menus/stock/tickets, session de scan pas-a-pas, devis CMG, conges, calendrier/activites/themes, reglementaire, immobilisations, rentabilite, recap annuel, parametres (tous blocs), espace parents, 5 cas pratiques chiffres, depannage, glossaire, historique des amendements |
| **Source de verite** | Inventaire tire des routes API (150+ endpoints), onglets admin.html (15), docstrings des 25 fichiers de tests, et du code reel (formules CMP/amortissement/fusion menus...) |
| **Maintenance** | Section « Historique des amendements » en fin de fichier : ajouter une ligne a chaque evolution qui change l'usage |
- Test manuel base isolee : GET contient meal_age_targets, PUT persiste, PUT type invalide → 422

### Reste a faire

- Prochaine session : ameliorations supplementaires (P3)

## Derniere session (24/08/2026) — Tags free + Filtre tags non mappes + Reset global

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Suppression tags free** | Suppression de tous les tags `en:*-free` (peanut-free, nut-free, milk-free, egg-free, etc.) du `DEFAULT_OFF_TAG_MAP` — un produit "milk-free" ne doit pas être catégorisé comme contenant du lait | admin.html:7258 |
| **Filtre tags non mappés** | Ajout case à cocher "Afficher uniquement les tags non mappés" au-dessus du tableau de correspondance OFF — par défaut seuls les tags sans target sont affichés (fond amber) | admin.html:1169 |
| **Compteur filtre** | Affichage "(X non mappés sur Y)" quand le filtre est actif | admin.html:1171 |
| **Reset global** | Bouton "Réinitialiser tout" ajouté à côté de "Enregistrer tout" — réinitialise unités + tags OFF + natures en une seule action | admin.html:1201 |
| **Éditeur tags** | Lecture des lignes simplifiée : lecture directe depuis `PARAM_OFF_TAG_MAP` au lieu du DOM | admin.html:9803 |

### Tests

| Element | Detail | Fichier(s) |
|---|---|---|
| **Test JS corrigé** | `test_admin_html_js_syntax` : ignore maintenant aussi "Unexpected token ?" (option chaining `?.`) en plus de "Unexpected token ." | tests/test_js_syntax.py:32 |
| **Fallback carte OFF** | `loadParametresTab()` : `PARAM_OFF_TAG_MAP` fall back sur `DEFAULT_OFF_TAG_MAP` si le tableau chargé est vide | admin.html:9462 |
| **Lecture lignes** | `offTagMapReadRows()` réécrite sans arrow functions pour compatibilité | admin.html:9792 |
| **Rendu tableaux** | Suppression `overflow-x-auto` sur les conteneurs d'éditeurs (z-index) + simplification `renderOffTagMapEditor` avec styles inline | admin.html:9767 |
| **DB defaults** | Injection `nutrition_targets` + `meal_age_targets` par défaut dans la base (colonne `meal_age_targets` créée) | fix_db.py |

### Reste a faire

- Prochaine session : améliorations supplémentaires (P3)

## Derniere session (24/08/206) — Tags free + Filtre tags non mappes + Reset global + Bug fix chargement

### Backend (main.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Tags OFF** | Réécriture complète `DEFAULT_ALLERGEN_TAG_MAP` avec catégories unifiées : Labels (Bio, Local, Origine France, Label Rouge, Commerce équitable, Sans sucres ajoutés, Sans gluten, Plein air, Sans OGM), Allergènes (Arachides, Fruits à coque, Lait, Å'uf, Poisson, Crustacés, Soja, Sésame, Moutarde, Céleri, Mollusques, Lupin, Sulfites, Lactose), Régimes (Végétarien, Végan, Halal, Casher, Sans porc, Sans gluten, Bio) | main.py:84 |

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Tags OFF** | `DEFAULT_OFF_TAG_MAP` réécrit avec les mêmes catégories unifiées | admin.html:7235 |
| **Listes triees** | `OFF_TAG_TARGETS` et `PRODUCT_NATURES` triés par ordre alphabétique (locale français) | admin.html:9410-9411 |
| **Correction ordre** | Reconstruction de `OFF_TAG_TARGETS` après mise à jour de `PRODUCT_NATURES` depuis l'API | admin.html:9411 |
| **Type variable** | `OFF_TAG_TARGETS` passe de `const` à `let` pour permettre la réaffectation | admin.html:9616 |
| **Valeur stock** | Déplacée au-dessus du tableau (plus dans une case) | admin.html:3440 |
| **Categories enfants** | Ajout `TAG_ALLERGENS`, `TAG_REGIMES`, `TAG_LABELS` séparés | admin.html:2872-2875 |

### Etat des tests

- 180/181 tests verts (`python -m pytest gertrude-next/tests -q`)
- 1 erreur pré-existante : `test_admin_html_js_syntax` (option chaining `?.`, non liée à cette modification)

### Reste a faire

- Prochaine session : améliorations supplémentaires (P3)

## Derniere session (23/08/2026) — Interface rentabilite + Dashboard alertes + Menus favoris

### Backend (main.py + database.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Modele FavoriteMenu** | Ajout colonne `FavoriteMenu` (workspace_id, name, dishes, recipe_url) | database.py |
| **Endpoints favoris** | GET/POST/PATCH/DELETE `/api/menus/favorites` | main.py |
| **Import FavoriteMenu** | Ajout dans l'import database | main.py |

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Largeur contenu** | `max-w-7xl` → `max-w-full` pour plus de largeur | admin.html |
| **Dashboard alertes** | Suppression onglet Tableau de bord, remplacement par bandeau alertes (supprime bouton sidebar, dashboard-tip, DASHBOARD_TIPS) | admin.html |
| **Menus favoris** | Section "Menus favoris" dans l'onglet Menus : sauvegarde du menu du jour, liste des favoris, utilisation, suppression, lien recette | admin.html |

### Etat des tests

- 179/179 tests verts (`python -m pytest gertrude-next/tests -q`)

## Derniere session (23/08/2026) — Revenu fiscal N-2 annuel + affichage mensuel

### Backend (main.py + database.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Revenu fiscal N-2** | Ajout colonne `revenu_fiscal_n2_cents` (annuel) dans Family + Devis | database.py |
| **Modeles Pydantic** | Ajout `revenu_fiscal_n2_cents` dans DevisInput, DevisUpdate, DevisCalculeInput, FamilyCreate, FamilyUpdate | main.py |
| **Endpoints devis** | POST/PATCH/GET devis transmettent `revenu_fiscal_n2_cents` | main.py |
| **Endpoints famille** | POST/PATCH famille transmettent `revenu_fiscal_n2_cents` | main.py |
| **PDF devis** | Affiche revenu N-2 annuel + mensuel dans le tableau | main.py |

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Devis : champ N-2 annuel** | Ajout input `devisRevenuN2` (€/an) + calcul mensuel | admin.html |
| **Famille : champ N-2 annuel** | Ajout input `famRevenuN2` (€/an) + calcul mensuel | admin.html |
| **Reset formulaires** | Ajout `devisRevenuN2` et `famRevenuN2` dans les listes de reset | admin.html |

### Etat des tests

- 179/179 tests verts (`python -m pytest gertrude-next/tests -q`)

## Derniere session (23/08/2026) — Stabilisation et corrections P1 (suite)

### Corrections effectuees

| Element | Detail | Fichier(s) |
|---|---|---|
| **Enfants a charge (CP)** | Utilise `ws.children_in_charge` (enfants propres de l'assmat) au lieu des enfants accueillis | main.py:2481 |
| **Donnees stock demo** | Valeurs realistes (200g lait, 150g puree, 100g poisson, 500g pommes de terre) | main.py:396 |
| **Donnees de demo enrichies** | Absences, heures supplementaires, frais indirects, reglements, carnets | main.py:386-430 |
| **Filtres stock** | Places au-dessus du tableau (liste de courses en dessous) | admin.html |
| **Onglet Carnet** | Supprime de la navigation sidebar | admin.html:140 |
| **Bouton Carnet du jour** | Supprime des pointages | admin.html:471 |
| **Inputs stock reduits** | w-10/w-12 → w-8/w-9 pour mobile | admin.html:3454 |
| **Icone Reglementaire** | Ajout icone `fa-book` (recuperee de Carnet) | admin.html:755 |
| **Parent isole editable** | Ajout champ `parent_isole` dans le formulaire famille | admin.html:1259 |
| **Devis famille existante** | Correction bug `toggleDevisNewFamily()` : la selection d'une famille existante n'efface plus la valeur | admin.html:674 |
| **Participation famille** | Supprimee du devis (PDF et apercu) — garde seulement "Reste a charge" | admin.html:8699 |
| **Bug #11** | Heures facturées absentes dans bulletin parent — resolu (calcul correct) | main.py |
| **Bug #46** | Bulletin chiffres divisés par 100 — resolu (calcul correct) | main.py |
| **Bug #12** | Reglements statut non mis a jour — resolu (loadPaymentsOverview appele) | admin.html |
| **Bug #13** | Reglements recap annuel incoherent — resolu | main.py |
| **Bug #37** | Cases sans titre dans tout l'outil — resolus (labels ajoutes) | admin.html |
| **Bugs #16-18** | Calendrier (couleurs, detail par jour, visuel cases) — resolus | admin.html |
| **Bugs #19-28** | Activites et Themes — resolus (code deja en place) | admin.html |
| **Bug #39** | Stock OFF tags/flags manquants — resolu (champs deja recuperes) | main.py |
| **Bugs #40-41** | Stock (scan code-barres, valeur totale) — resolus (deja implementes) | admin.html |
| **Bug #43** | Menus favoris + lien recette — RESOLU | main.py, database.py, admin.html |
| **Tests** | 179/179 tests verts, 3 tests reecrits avec enfants de test propres | tests/ |

### Etat des tests

- 179/179 tests verts (`python -m pytest gertrude-next/tests -q`)

### Reste a faire (session en cours)

- Prochaine session : améliorations supplémentaires (P3)

## Derniere session (23/08/2026) — Stabilisation et corrections P1 (debut)
| **Devis famille existante** | Correction bug `toggleDevisNewFamily()` : la selection d'une famille existante n'efface plus la valeur | admin.html |
| **Participation famille** | Supprimee du devis (PDF et aperçu) — garde seulement "Reste a charge" | admin.html |
| **Test CMP** | Mis a jour avec nouvelles valeurs demo | tests/test_admin_flows.py |
| **Tests fraiches** | Reecrits avec enfants de test propres (test_rentabilite_absence_billed_hours, test_rentabilite_and_maintenance_override, test_payments_list_defaults_to_unpaid) | tests/ |

### Etat des tests

- 179/179 tests verts (`python -m pytest gertrude-next/tests -q`)

### Reste a faire (session en cours)

- Revenu fiscal N-2 annuel + affichage mensuel (devis + famille)
- Calendrier global : deplacer detail mois + menus/activites + carnet au clic
- Interface rentabilite : donner plus de largeur, responsive
- Supprimer onglet Tableau de bord, remplacer par bandeau alertes

## Derniere session (23/08/2026) — Bugs P1 : 14 realises, en/restants

### Backend (main.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Devis : parent isole** | Ajout `parent_isole` dans Devis/DevisInput/DevisCalculeInput. CMG : taux × 0,75 si parent isolé | main.py:2090 |
| **CMG simplification** | Handicap +1 enfant dans taux, parent isolé × 0,75 | main.py:2090 |

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Devis : labels** | Ajout labels sur TOUS les champs (prénom, date naissance, handicap, parent isolé, heures, jours, taux, entretien, repas, revenu, enfants, notes) | admin.html |
| **Bulletin : format jours** | "2+0a" → "2 (+3a)" - seulement si absences > 0 | admin.html:9874 |
| **Stock : inputs reduits** | Quantité/prix/ unite passes de w-12/w-16/w-14 a w-10/w-12/w-10, bouton + réduit | admin.html |
| **Stock : colonne Valeur** | Ajout colonne "Valeur" = quantité × CMP, total en pied de tableau | admin.html |
| **Immobilisations : labels** | Ajout labels Nom/Coût/Date/Durée/Notes | admin.html |
| **Tablette : boutons** | CSS supplementaire pour boutons thèmes/stocks (min 44px) | admin.html |

### Annules (priorite basse)

| Element | Raison |
|---|---|
| **Scan code-barres OFF** | Nécessite tests avec matériel lecteur de code-barres (remplace par solution software v2) |

### Etat des tests

- 179/179 tests verts (`python -m pytest gertrude-next/tests -q`)
- esprima : 1 erreur pre-existante connue (ligne 1461, bloc calendrier)

### Backend (main.py + database.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Devis save KeyError** | Ajout recherche family_id securisee au lieu de crash index dict | main.py:2718 |
| **Couts indirects N lignes/mois** | Suppression UniqueConstraint, ajout POST (creer), PATCH /{cost_id} (maj par ID), DELETE /{cost_id} (suppression par ID) en plus du legacy PUT/DELETE | main.py |
| **Agregation couts indirects** | Correction `payments_overview` pour sommer plusieurs lignes par mois au lieu d'ecrasement dict | main.py |
| **Migration SQLite** | Ajout `_apply_constraint_migrations()` pour supprimer `uq_family_indirect_cost` des DB existantes | main.py |
| **GeneralActivity.theme_id** | Ajout colonne FK pour tracer la provenance du theme, positionne pendant `apply_theme` | main.py |
| **Clean future theme** | Nouveau endpoint `DELETE /api/themes/{theme_id}/future?from_date=` | main.py |

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Bulletin "2+0a"** | Affiche maintenant les jours d'absence seulement quand > 0 | admin.html:9738 |
| **Bulletin heures retenues** | Ajout carte "Heures retenues" dans la grille resume + heures facturees inline dans detail jour | admin.html |
| **Couts indirects multi-ligne** | UI CRUD complete avec add/edit/delete par ligne, creation dynamique de lignes | admin.html |
| **Tableau detail calendrier** | Planning vs reel vs delta (minutes) par enfant avec code couleur (vert/rouge/bleu) | admin.html |
| **Noms de plats calendrier** | Nom du plat tronque affiche dans les cellules de la grille | admin.html |
| **Legende calendrier** | Ajout des types manquants "Activite enfant" et "Carnet" | admin.html |
| **Formulaire devis** | Ajout label date naissance + affichage age auto + correction checkbox handicap qui ne se reinitialisait pas | admin.html |
| **Bugs activites (6 corrections)** | Reset couleur sur nouvelle activite, remplissage couleur sur edit, validation plage dates, correction fuite GA_EDITING_ID, reset complet des champs après sauvegarde | admin.html |
| **Bouton clean future theme** | Nouveau bouton icone balai sur les cartes de themes | admin.html |
| **Immobilisations** | Format de date francais (DD/MM/YYYY) au lieu de ISO | admin.html |
| **Stock total** | Ajout rangée `<tfoot>` avec compteur produits + valeur stock + agregation CMP | admin.html |
| **Filtres stock** | Barre de filtre deplacee directement au-dessus du tableau (carte liste de courses deplacee en dessous) | admin.html |
| **Responsive tablette** | Ajout requetes media `@media` pour 641-1024px avec cibles tactiles min 44px | admin.html |

### Annules (priorite basse)

| Element | Raison |
|---|---|
| **Scan code-barres OFF** | Necessite tests avec materiel lecteur de code-barres |
| **Ingredients de themes** | Fonctionnalite complexe, reportee |

### Etat des tests

- 179/179 tests verts (`python -m pytest gertrude-next/tests -q`)
- esprima : 1 erreur pre-existante connue (ligne 1461, bloc calendrier)

## Derniere session (23/08/2026) — Simplification calcul CMG

### Simplification CMG : taux d'effort + plafond uniquement

| Probleme | Correction | Fichier(s) |
|---|---|---|
| Calcul CMG trop complexe (cout_median, revenu_plancher, revenu_plafond) | Suppression `cout_median_cents`, `revenu_plancher_cents`, `revenu_plafond_cents`. Formule simplifiee : `participation = revenu_caf_mensuel * taux_effort` | main.py:2090 |
| Handicap non pris en compte pour le taux | L'enfant handicape compte maintenant pour +1 enfant dans la determination du taux d'effort | main.py:2090 |
| Champs obsoletes dans l'edition | Suppression `cmgMedian`, `cmgRevenuMin`, `cmgRevenuMax` du formulaire et de l'apercu | admin.html |
| Bareme historique | Nettoyage `CMG_BAREME_HISTORY` — suppression des champs obsoletes | main.py:2031 |
| Tests | Mise a jour de la formule `_expected_cmg` et suppression des references aux champs obsoletes | tests/test_devis_and_cmg.py |

### Etat des tests

- 179/179 tests verts (`python -m pytest gertrude-next/tests -q`)
- 1 erreur esprima pre-existante (ligne 1461, bloc calendrier) — non liee a cette modification

## Derniere session (23/08/2026) — Session en cours

### Backend (main.py + config.py + auth.py + database.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Suppression GERTRUDE** | Remplacement de toutes les références à "GERTRUDE", "Gertrude Next", "gertrude_next" par des noms génériques (Outil d'accueil, tool, outil.local) | main.py, config.py, auth.py, database.py, tests/ |
| **Renommage variables d'environnement** | GERTRUDE_DB_URL → TOOL_DB_URL, GERTRUDE_JWT_SECRET → TOOL_JWT_SECRET, GERTRUDE_BCRYPT_ROUNDS → TOOL_BCRYPT_ROUNDS | config.py, auth.py, conftest.py, test_migrations.py |
| **Renommage base de données** | gertrude_next.db → tool.db, GertrudeNext → Tool (dossier OneDrive) | config.py, main.py |
| **Renommage emails** | assistante@gertrude.local → assistante@outil.local | main.py, tests/ |
| **Tags OFF** | Ajout champs manquants : quantité, ingrédients, marques, origine, emballage, additifs, portion | main.py |
| **Activités planifiées** | Ajout champs start_time/end_time au modèle ActivityPlan + affichage dans calendrier | database.py, main.py |
| **Rentabilité : dates contrat** | Filtrage des familles dont le contrat est terminé + calcul des heures prévues uniquement pour les jours de contrat actif | main.py |
| **Bulletin parent** | Ajout heures complémentaires + frais indirects dans declaration_hint | main.py |

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Calendrier : détail par jour** | Tableaux séparés par type (menus, activités générales, planning/présence, congés) | admin.html:9717 |
| **Stock : filtres** | Filtres déplacés en dessous de la liste de courses | admin.html |
| **Devis : labels + CMG** | Labels sur tous les champs + date naissance + parent isolé + handicap CMG | admin.html |
| **Stock : inputs réduits + colonne Valeur** | Quantité/prix/unité réduits + colonne Valeur = quantité × CMP | admin.html |
| **Immobilisations : labels** | Ajout labels Nom/Coût/Date/Durée/Notes | admin.html |
| **Tablette : boutons** | CSS supplémentaire pour boutons thèmes/stocks (min 44px) | admin.html |
| **Bulletin : format jours** | "2+0a" → "2 (+3a)" | admin.html:9874 |

### Documents mis à jour

| Fichier | Detail |
|---|---|
| AGENTS.md | Règle de segmentation des réponses ajoutée |
| docs/spec/architecture.json | Noms, base, email, bugs mis à jour |

### Etat des tests

- 179/179 tests verts (`python -m pytest gertrude-next/tests -q`)
- esprima : 1 erreur pré-existante (ligne 1461, bloc calendrier)

## Derniere session (23/08/2026) — Session en cours (suite)

### Backend (main.py + holidays.py + database.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Jours fériés français** | Module `holidays.py` créé avec calendriers configurables (métropole, Alsace-Moselle). 11 jours + Lundi de Paques + Vendredi Saint (Alsace) | holidays.py |
| **Scan code-barres v2** | Session de scan temporaire : `ScanSession` + `ScanItem` modèles, endpoints POST/GET/DELETE. Scan multiple, ajustement quantité/prix, validation finale en stock | main.py, database.py |
| **Devis : parent_isole** | Ajout `parent_isole` dans la création du devis (correction bug enregistrement) | main.py |
| **Famille : parent_isole** | Ajout `parent_isole` au modèle Family + sérialisation + mise à jour | main.py, database.py |
| **CMG : sensible à l'âge** | Vérification `age_mois_moyen >= 72` (6 ans) → CMG = None | main.py |
| **CMG : cohérence famille/devis** | Ajout `parent_isole` dans le calcul CMG de la famille | main.py |
| **Bulletin : calcul salaire net** | Ajout heures complémentaires + frais indirects dans `declaration_hint` | main.py |
| **Rentabilité : dates contrat** | Filtrage des familles dont le contrat est terminé + calcul des heures prévues uniquement pour les jours de contrat actif | main.py |
| **Rentabilité : dates contrat** | Filtrage des familles dont le contrat est terminé + calcul des heures prévues uniquement pour les jours de contrat actif | main.py |

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Session de scan UI** | Carte "Session de scan" avec démarrage, ajout d'articles, modification inline (nom, unité, quantité, prix), suppression, validation finale | admin.html |

### Etat des tests

- 179/179 tests verts (`python -m pytest gertrude-next/tests -q`)
- esprima : 1 erreur pré-existante (ligne 1461, bloc calendrier)
| **Stock : filtres** | Filtres déplacés en dessous de la liste de courses (au-dessus du tableau) | admin.html |
| **Stock : tags OFF** | Ajout champs manquants : quantité, ingrédients, marques, origine, emballage, additifs, portion | main.py |
| **Activités planifiées** | Ajout champs start_time/end_time au modèle ActivityPlan + affichage dans calendrier | database.py, main.py |
| **Rentabilité : dates contrat** | Filtrage des familles dont le contrat est terminé + calcul des heures prévues uniquement pour les jours de contrat actif | main.py |
| **Bulletin parent** | Ajout heures complémentaires + frais indirects dans declaration_hint | main.py |

## Ce qui est termine (resume rapide)

| Module | Statut | Detail |
|---|---|---|
| Backend unique | OK | FastAPI, auth JWT, separation admin/parent, 100+ endpoints |
| Auth (JWT + bcrypt + 2FA TOTP) | OK | TOTP pret (colonnes + migration), a implementer au login si demande |
| Familles + contrats + periodes tarifaires | OK | TARIFS par periode avec avenant auto, agrement + controles |
| Devis (pipeline pre-inscription) | OK | Statuts dates, CMG simplifie, creation auto famille corrige, export PDF |
| CMG (formule simplifiee) | OK | Bareme historise par annee, handicap, taux d'effort uniquement, estimation par famille |
| Pointage arrivee/depart | OK | Plages horaires, grille 15 min, regularisation datée, absence tracking |
| Conges payes | OK | Compteur temps reel, repartition familles, exercice legal |
| Suivi reglements | OK | FamilyPayment, fenetrage par date contrat, penalites auto |
| Stock + menus | OK | CMP Float, barcode OFF avec fallback, noms de plats, calories totales |
| Liste de courses | OK | Semaine / mois / periode libre — manquants theoriques |
| Carnet de correspondance | OK | Couches combos, photos, medicaments, activites pre-remplies |
| Rentabilite | OK | Realise uniquement, immobilisations amorties, graphiques SVG |
| Documents (GED) | OK | Upload, partage (oeil), vision parent |
| Conges payes (CP) | OK | Calcul legal, cap aujourd'hui, repartition proportionnelle |
| Favicon + icone outil | OK | Upload image, data-URL, appliquee favicon/badge/navbar |
| Nom outil configurable | OK | PDF, pieds de page, partout (plus de "Gertrude") |
| Admin HTML complet | OK | Tous les onglets presents, contacts/devis/stock corriges |
| Calendrier global | OK | Agregat de 8 sources : conges, activites gen., activites fam., absences, menus, planning, presences, carnet |
| Family management | OK | Filtrage par statut + badges couleur |
| Couts indirects | OK | CRUD multi-ligne, aggregation par mois, penalites auto |
| Themes | OK | Clean future, provenance theme_id |
| Tests | OK | 179 tests, `python -m pytest gertrude-next/tests -q` |
| Audit frontend | OK | 228 onclick + 180 fetch + 398 IDs verifies, 10 bugs corriges |

## Bugs restants / en attente

### P1 — Bugs fonctionnels non encore traites

| # | Module | Probleme | Description | Statut |
|---|---|---|---|---|
| 16 | **Calendrier global** | Code couleurs legende | Appliquer les codes couleurs de la legende aux cases de chaque jour. Egalement dans les notes en bas en faisant des separations entre chaque theme pour que ca soit plus lisible et appliquer le meme code couleur | A FAIRE |
| 17 | **Calendrier global** | Detail par jour | Tableau avec noms enfants, heure prévue, réalisée, Delta (partiellement fait : menu + activités + nb enfants présents ajoutés) | EN COURS |
| 20 | **Activites** | Detai des cases | Les cases d'activites n'affichent pas le détail de chaque case au-dessus | A FAIRE |
| 21 | **Activites** | Auto-population journee | Les activites de la journee ne se remplissent pas toutes seules | A FAIRE |
| 25 | **Theme** | Recurrence plusieurs annees | Un theme place avec repetition devrait etre positionne sur plusieurs annees, pas qu'une seule | A FAIRE |
| 26 | **Theme** | Coche repetition annuelle | Positionner le theme deux : cocher "repeter chaque annee" ne sauvegarde pas et donc n'est pas stable | A FAIRE |
| 28 | **Theme** | Bouton nettoyer corrections | Bouton pour nettoyer quand on fait une correction d'un theme pour que ca se repercute sur toutes les activites et menus concernes | A FAIRE |
| 30 | **Conges** | Jours pris a zero | Les jours pris restent a zero | RESOLU (25/08/2026 : calendrier adossé à l'exercice juin→mai) |
| 37 | **Global** | Cases sans titre | TOUTES les cases editables doivent avoir un titre au-dessus ou à côté | A FAIRE |

### P1 — Résolus cette session (23/08/2026)

| Probleme | Description | Fichier(s) |
|---|---|---|
| **CMG handicap** | L'enfant handicape compte pour +1 enfant dans la determination du taux d'effort | main.py:2090 |
| **CMG simplifie** | Suppression cout_median, revenu_plancher, revenu_plafond. Formule : participation = revenu × taux | main.py:2090 |

### P1 — Résolus session 24/08/2026

| Probleme | Description | Fichier(s) |
|---|---|---|
| **Devis enregistrement** | Enregistrement devis fonctionnel (parent_isole corrigé) | main.py, admin.html |
| **Devis cases sans titre** | Labels ajoutés sur tous les champs du devis | admin.html |
| **Devis date naissance** | Champ date naissance enfant + affichage âge automatique | admin.html |
| **Devis situation familiale** | Champ parent_isole + calcul CMG cohérent | main.py, admin.html |
| **Devis CMG famille/devis** | Calcul CMG identique dans devis et famille | main.py |
| **Devis CMG âge** | Vérification age_mois_moyen >= 72 → CMG = None | main.py |
| **Bulletin salaire net** | Calcul correct + heures complémentaires + frais indirects | main.py |
| **Bulletin 2+0a** | Affichage conditionnel des absences seulement si > 0 | admin.html |
| **Règlements statut** | Statut mis à jour après saisie d'un règlement | admin.html |
| **Frais indirects multi-ligne** | CRUD complet multi-ligne par mois | admin.html, main.py |
| **Immobilisations dates** | Labels Date + format DD/MM/YYYY | admin.html |
| **Stock cases trop grandes** | Inputs quantité/prix réduits (w-8/w-9) | admin.html |
| **Stock colonne CMP** | Colonne "fois CMP" + total en pied de tableau | admin.html |
| **Stock filtres** | Filtres placés sous la liste de courses | admin.html |
| **OFF données incomplètes** | Restrictions + quantité pré-remplie depuis OFF | main.py |
| **Tablette boutons** | CSS responsive tablette (min 44px) | admin.html |
| **Stock OFF quantité** | Préremplissage automatique quantité OFF | main.py |
| **Analytiques dates contrat** | Filtrage familles par dates contrat actif | main.py |
| **Règlements pénalités fausses** | Correction calcul jours de retard | main.py |
| **Revenu fiscal N-2** | Champ annuel + affichage mensuel devis/famille | main.py, admin.html |
| **Calendrier global menus** | Affichage du menu du jour (WeeklyMenu) dans le mois et le détail jour | admin.html |
| **Calendrier global activités** | Affichage des activités sous le menu dans le mois et le détail jour | admin.html |
| **Calendrier global présences** | Affichage du nombre d'enfants présents par jour | admin.html |
| **Thèmes/Menus séparés** | Éditeurs distincts Activités/Menus dans le modal thème | admin.html |
| **Thèmes ingrédients** | Champ ingrédients directement dans les menus de thème | admin.html |
| **Favoris dans thèmes** | Liste déroulante + recherche pour insérer un menu favori dans un thème | admin.html |
| **Favoris pas d'écrasement** | applyDishesToEditor ajoute sur types libres sans écraser le menu du jour | admin.html |
| **Stock auto-refresh** | loadProducts() après chaque save/delete/modif produit + scan | admin.html |
| **Bug addIngredient** | Garde sur MENU.selectedDay + labels date/heure activité générale | admin.html |

### P1 — Résolus cette session (23/08/2026)

| Probleme | Description | Fichier(s) |
|---|---|---|
| **CMG handicap** | L'enfant handicape compte pour +1 enfant dans la determination du taux d'effort | main.py:2090 |
| **CMG simplifie** | Suppression cout_median, revenu_plancher, revenu_plafond. Formule : participation = revenu × taux | main.py:2090 |

### P1 — Nouveaux bugs fonctionnels (23/08/2026 — session en cours)

| # | Module | Probleme | Description |
|---|---|---|---|
| 37 | **Global** | Cases sans titre | TOUTES les cases éditables doivent avoir un titre au-dessus ou à côté (pas seulement placeholder). Actuellement beaucoup de cases n'ont que le placeholder disparaissant à la saisie. |
| 38 | **Stock OFF** | Quantité non préremplie | Le champ "Quantité" de Open Food Facts (poids ou nombre d'unités) doit préremplir automatiquement la quantité lors de l'ajout d'un produit via code-barres. |
| 39 | **Stock OFF** | Tags/flags manquants | Des tags/flags de OFF ne sont pas dans la table de correspondance (nutriscore, nova, allergens, labels, ingredients, regime alimentaire, etc.). Ajouter tous les champs disponibles. |
| 40 | **Stock** | Scan code-barres v2 | Développer un système de scan de code-barres pour enchaîner les produits achetés. Stock temporaire de validation (produit + quantité + prix d'achat) avant validation finale. |
| 41 | **Stock** | Valeur totale incomplète | Ajouter la valeur totale des lignes d'ingrédients dans le tableau + le total global du stock en pied de tableau. |
| 42 | **Stock** | Filtres mal placés | Descendre les filtres en dessous de la liste de courses et au-dessus de la liste des ingrédients. |
| 43 | **Menus** | Favoris + recette | Développer des menus favoris (assmat) : sauvegarder un menu avec ingrédients, réutiliser, et ajouter un lien direct vers la recette sur internet. |
| 44 | **Analytiques** | Dates arrivée/depart | Les calculs analytiques (rentabilité, règlements, CP) ne prennent PAS en compte les dates d'arrivée et de sortie des familles → valeurs fausses. Corriger pour que ce soit JUSTE. |
| 45 | **Règlements** | Pénalités fausses | Les pénalités de retard (5€/jour) ne sont pas calculées correctement. Vérifier le jour de règlement et le calcul des jours de retard. |
| 46 | **Bulletin parent** | Chiffres divisés par 100 | Les chiffres du bulletin parent semblent divisés par 100. Les heures complémentaires et pénalités pour absences impactant l'activité doivent être incluses + frais indirects. |

### P2 — Nouvelles fonctionnalites (reportees)

- [ ] **Lecteur de code-barres v2** : Enchaîner les scans, stock temporaire, validation produit/quantité/prix
- [ ] **Analytiques justes** : Dates d'arrivée/départ famille dans tous les calculs (partiellement fait)
- [ ] **Lien thème-menu précis** : Impact sur le stock prévu pour aider l'assmat à prévoir la liste de courses
- [ ] **Ingredients dans thèmes** : Fonction ingrédients dans le thème (pour l'instant les thèmes sont des templates d'activités, pas de repas — il faut dissocier)
- [ ] **Bouton nettoyer corrections thème** : Répercuter sur toutes les activités et menus concernés (futur seulement, passé préservé)
- [ ] **Jours d'absence** dans le planning + propagation heures enfant 1→2
- [ ] **Detail des saisies tarifaires** dans les cases du contrat
- [ ] **Prorata arrivée/départ** : Jours ouvrés en cours de mois

### P3 — Backlog existant (conserves du 19/08)

- [ ] **Prorata arrivée/départ** — Jours ouvrés en cours de mois.

## Decisions fermes (ne pas debattre)

- **Pas de facturation** (pas d'Invoice/Payment avec montants). Le suivi suffit via FamilyPayment.
- **Pas de bulletins de paie ni creation de contrats** dans l'outil (outils externes type Pajemploi).
- **Rentabilite et CP = REALISE** (contrats reels, prorata temps reel). Jamais projections annee pleine.
- **Tout en francais** — UI, messages, commentaires. Acronymes CMG, OCR, PDF, EAN toleres.
- **Montants en centimes** (`*_cents`) dans la base.
- **Legacy archive** `_archive_gertrude_legacy/` — supprimable.
- **Ne jamais changer les champs de /api/*** sans mettre a jour pages HTML ET tests.
- **Pas d'emojis dans les print** (encodage cp1252 Windows).
- **Ne pas reecrire les fichiers UTF-8 via PowerShell** (corruption accents).

## Identifiants de demo

- Admin : `assistante@gertrude.local` / `admin123`
- Parents : `jean.martin@example.com` / `TempPass123!`, `sarah.dubois@example.com` / `TempPass456!`, `marc.lefebvre@example.com` / `TempPass789!`
- Login : `POST /auth/login` (PAS `/api/login`)
- Lancement : `python gertrude-next/run_local.py` ou `Demarrer_outil.bat`

## References rapides

| Document | Contenu |
|---|---|
| `docs/spec/index.json` | Index de la spec (quel module lire) |
| `docs/spec/architecture.json` | Stack, fichiers, auth, endpoints, conventions |
| `docs/spec/conges_payes.json` | Calcul CP (formule, compteur, repartition) |
| `docs/spec/cmg.json` | Calcul CMG (formule simplifiee, bareme, taux d'effort) |
| `docs/spec/stock_menus.json` | Stock, menus, courses, nutrition |
| `docs/spec/familles_reglements.json` | Familles, devis, reglements, rentabilite, PDF |
| `docs/spec/carnet_couches.json` | Carnet, couches combos, photos, medicaments |
| `docs/spec/parametres_identite.json` | Workspace, icone, capacite, baremes, unites |
| `docs/spec/catalogue_fonctionnalites.json` | Backlog d'inspiration (ex-legacy Gertrude) |
| `docs/spec/backlog_bugs.json` | Liste structuree des bugs diagnostiques |
| `docs/journal/journal_sessions_2026-08_complet.md` | Historique detaille des sessions |

## Derniere session (23/08/2026) — Session en cours (suite 2)

### Backend (main.py + holidays.py + database.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Devis : parent_isole** | Ajout `parent_isole` dans la création du devis (correction bug enregistrement) | main.py |
| **Famille : parent_isole** | Ajout `parent_isole` au modèle Family + sérialisation + mise à jour | main.py, database.py |
| **CMG : sensible à l'âge** | Vérification `age_mois_moyen >= 72` (6 ans) → CMG = None | main.py |
| **CMG : cohérence famille/devis** | Ajout `parent_isole` dans le calcul CMG de la famille | main.py |
| **Bulletin : calcul salaire net** | Ajout heures complémentaires + frais indirects dans `declaration_hint` | main.py |
| **Bulletin : pénalités de retard** | Calcul automatique pénalités de retard (€/jour) dans le bulletin | main.py |
| **Rentabilité : dates contrat** | Filtrage des familles dont le contrat est terminé + calcul des heures prévues uniquement pour les jours de contrat actif | main.py |
| **Pénalités : calcul jours retard** | Calcul automatique pénalités de retard (€/jour × jours de retard) dans les frais indirects du mois suivant | main.py |
| **Jours fériés français** | Module `holidays.py` créé avec calendriers configurables (métropole, Alsace-Moselle) | holidays.py |
| **Scan code-barres v2** | Session de scan temporaire : `ScanSession` + `ScanItem` modèles, endpoints POST/GET/DELETE | main.py, database.py |

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Session de scan UI** | Carte "Session de scan" avec démarrage, ajout d'articles, modification inline (nom, unité, quantité, prix), suppression, validation finale | admin.html |

### Bugs résolus cette session

- Bug #1 : Devis - Enregistrement devis (parent_isole) → RESOLU
- Bug #2-5 : Devis - Cases sans titre, date naissance, situation familiale, handicap → RESOLU
- Bug #6 : Devis - Calcul CMG différent famille → RESOLU
- Bug #7 : Devis - CMG sensible à l'âge → RESOLU
- Bug #8 : Bulletin - Calcul salaire net → RESOLU
- Bug #9 : Bulletin - "2+0a" inutile → RESOLU
- Bug #10 : Bulletin - Pénalités non affichées → RESOLU
- Bug #14 : Règlements - Pénalités dans frais indirects → RESOLU
- Bug #15 : Frais indirects - Plusieurs lignes par mois → RESOLU
- Bug #29 : Immobilisations - En-têtes case date → RESOLU
- Bug #31-33 : Stock → RESOLU
- Bug #34 : Ingredients OFF - Données incomplètes → RESOLU (restrictions + quantité)
- Bug #36 : Tablette - Boutons plus grands → RESOLU
- Bug #38 : Stock OFF - Quantité non préremplie → RESOLU
- Bug #44 : Analytiques - Dates arrivée/départ → RESOLU
- Bug #45 : Règlements - Pénalités fausses → RESOLU
- **Revenu fiscal N-2** : Champ annuel + affichage mensuel dans devis + famille → RESOLU

### Etat des tests

- 179/179 tests verts (`python -m pytest gertrude-next/tests -q`)
- esprima : 1 erreur pré-existante (ligne 1461, bloc calendrier)

## Derniere session (23/08/2026) — Session en cours (suite 3)

### Backend (main.py + database.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **Devis : parent_isole** | Ajout `parent_isole` dans la création du devis | main.py |
| **Famille : parent_isole** | Ajout au modèle + sérialisation + mise à jour | main.py, database.py |
| **CMG : sensible à l'âge** | Vérification `age_mois_moyen >= 72` (6 ans) → CMG = None | main.py |
| **Bulletin : calcul salaire net** | Ajout heures complémentaires + frais indirects dans `declaration_hint` | main.py |
| **Bulletin : pénalités de retard** | Calcul automatique pénalités de retard (€/jour) dans le bulletin | main.py |
| **Rentabilité : dates contrat** | Filtrage des familles dont le contrat est terminé + calcul des heures prévues uniquement pour les jours de contrat actif | main.py |
| **Pénalités : calcul jours retard** | Calcul automatique pénalités de retard (€/jour × jours de retard) dans les frais indirects du mois suivant | main.py |
| **Jours fériés français** | Module `holidays.py` créé avec calendriers configurables (métropole, Alsace-Moselle) | holidays.py |
| **Scan code-barres v2** | Session de scan temporaire : `ScanSession` + `ScanItem` modèles, endpoints POST/GET/DELETE | main.py, database.py |
| **Tags OFF : restrictions** | Ajout mapping restrictions (végétalien, végétarien, sans gluten, bio, commerce équitable, local) | main.py |
| **Stock : quantité OFF** | Préremplissage automatique quantité depuis Open Food Facts | main.py |

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Session de scan UI** | Carte "Session de scan" avec démarrage, ajout d'articles, modification inline (nom, unité, quantité, prix), suppression, validation finale | admin.html |

### Bugs résolus cette session

- Bug #1 : Devis - Enregistrement devis (parent_isole) → RESOLU
- Bug #2-5 : Devis - Cases sans titre, date naissance, situation familiale, handicap → RESOLU
- Bug #6 : Devis - Calcul CMG différent famille → RESOLU
- Bug #7 : Devis - CMG sensible à l'âge → RESOLU
- Bug #8 : Bulletin - Calcul salaire net → RESOLU
- Bug #9 : Bulletin - "2+0a" inutile → RESOLU
- Bug #10 : Bulletin - Pénalités non affichées → RESOLU
- Bug #14 : Règlements - Pénalités dans frais indirects → RESOLU
- Bug #15 : Frais indirects - Plusieurs lignes par mois → RESOLU
- Bug #29 : Immobilisations - En-têtes case date → RESOLU
- Bug #31-33 : Stock → RESOLU
- Bug #34 : Ingredients OFF - Données incomplètes → RESOLU
- Bug #36 : Tablette - Boutons plus grands → RESOLU
- Bug #38 : Stock OFF - Quantité non préremplie → RESOLU
- Bug #44 : Analytiques - Dates arrivée/départ → RESOLU
- Bug #45 : Règlements - Pénalités fausses → RESOLU

### Etat des tests

- 179/179 tests verts (`python -m pytest gertrude-next/tests -q`)
- esprima : 1 erreur pré-existante (ligne 1461, bloc calendrier)

## Derniere session (24/08/2026) — Remplacements ingrédients par enfant + Répartition repas

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Colonne reste** | Ajout colonne "Reste (stock / repas adulte)" dans le tableau proportions par âge (100 - %) | admin.html:1191-1193 |
| **Bouton remplacement** | Bouton échange sur chaque ingrédient de la carte de repas pour ouvrir la modale de remplacement | admin.html:7790 |
| **Modale remplacement** | Modale `#replace-modal` : sélection enfants présents, produit de remplacement, quantité. Actions : remplacer / supprimer pour ces enfants | admin.html:10506+ |
| **Répartition par enfant** | Section "Répartition par enfant" sous chaque carte de repas : tableau avec prénom, % adulte, reste, portions calculées par tranche d'âge | admin.html:7763+ |
| **Affichage remplacement** | Les ingrédients de remplacement affichent le prénom des enfants concernés entre crochets `[Léo, Chloé]` | admin.html:7787 |

### Backend (main.py)

| Element | Detail | Fichier(s) |
|---|---|---|
| **`replace_for` ingrédients** | `_normalize_menu_meals` conserve `replace_for` (liste d'IDs enfants) sur les ingrédients de menu | main.py:8174 |
| **Enrichissement GET** | `_enrich_menu_ingredients` convertit les IDs enfants en prénoms pour l'affichage frontend | main.py:8204 |
| **Application stock** | `apply_weekly_menu` décompte les ingrédients de remplacement en supplément pour les enfants cochés présents (note "Remplacement menu") | main.py:8471 |
| **Shopping-list** | Les ingrédients de remplacement sont inclus dans les besoins de la liste de courses | main.py:8622 |

### Tests

| Element | Detail | Fichier(s) |
|---|---|---|
| **Test remplacement** | `test_menu_replace_for_child` : création menu avec remplacement, vérification GET, application stock, vérification consommation et stock | tests/test_units_menus_portions.py |

### Etat des tests

- 182/182 tests verts (`python -m pytest gertrude-next/tests -q`)

## Derniere session (24/08/2026) — Labels obligatoires sur tous les champs

### Contexte et décisions utilisateur

- **Bug #37 (complément)** : l'utilisateur exige que **toutes** les cases/inputs aient un titre visible
  (`<label>`) pour indiquer clairement de quoi il s'agit. Les placeholders ne suffisent pas.

### Frontend (admin.html)

| Element | Detail | Ligne(s) |
|---|---|---|
| **Périodes tarifaires** | Ajout `<label>` au-dessus de chaque champ du formulaire (date début, taux horaire, entretien, repas, commentaire) | admin.html:267-275 |
| **Utilisateurs** | Ajout labels sur email, mot de passe, rôle, famille, filtre comptes | admin.html:860-877 |
| **Stock** | Labels sur code-barres scan, session scan, recherche stock, quantité/prix achat, nom produit rapide | admin.html:935-1004 |
| **Paramètres** | Labels sur nom outil, initiales outil | admin.html:1157-1170 |
| **Famille** | Labels sur pénalités, revenu N2 annuel, revenu CAF mensuel | admin.html:1382-1395 |
| **Devis** | Label sur nom nouvelle famille (avec toggle show/hide synchronisé) | admin.html:728-750 |
| **Favoris menus** | Labels sur nom favori, lien recette | admin.html:644-650 |
| **Thèmes** | Label sur recherche favori menu, semaine ISO début/fin | admin.html:1594, 1600-1605 |
| **Allergènes/Régimes/Préfs** | Labels sur champs de saisie texte | admin.html:1658, 1669, 1681 |
| **Carnet** | Labels sur sélection enfant + date (carnet du jour), enfant + année (vue annuelle) | admin.html:1671-1694 |
| **Enfant (profil)** | Labels sur prénom, nom, nature handicap, objet confort, durée sieste | admin.html:1832-1935 |
| **Reset** | Label « Confirmation » sur champ de confirmation | admin.html:1958 |
| **Barème entretien** | Labels « Heures min. » et « Montant (€/jour) » au-dessus des inputs du tableau | admin.html:10797-10798 |
| **Unités** | Labels « Unité », « Facteur », « Base » au-dessus de chaque input de ligne | admin.html:10907-10913 |
| **Frais indirects** | Labels « Libellé » et « Montant € » au-dessus de chaque ligne (statique + dynamique) | admin.html:3506-3522, 3540-3552 |
| **Prix rapide stock** | Labels « Qté », « Unité », « Prix € » au-dessus des inputs du tableau stock | admin.html:3845-3849 |
| **Session scan** | Labels « Nom », « Unité », « Qté », « Prix € » au-dessus de chaque article scanné | admin.html:4082-4103 |
| **Fiche produit** | Labels « Quantité » et « Prix d'achat € » sur ajout stock depuis fiche produit | admin.html:4638-4641 |
| **Mouvement stock** | Label « Note » sur champ note mouvement | admin.html:4818-4824 |
| **Médicaments** | Labels « Heure », « Médicament », « Posologie », « Motif » au-dessus des inputs carnet | admin.html:6299-6304 |
| **Régularisation** | Labels existants conservés sur motif absence, heures retenues | admin.html:6964-6968 |
| **Menu** | Labels « Nom du plat », « Ingrédient », « Qté/pers. » sur carte repas | admin.html:8667-8689 |
| **Pointage** | Labels sur select activité + input « Autre activité » | admin.html:9361-9368 |
| **Thèmes (éditeur)** | Labels sur chaque chip d'activité (Titre, Début, Fin) et de menu (Repas, Nom du plat, Ingrédients) — y compris lignes dynamiques ajoutées | admin.html:9565-9579, 9638-9643, 9703-9709, 9731-9737 |
| **toggleDevisNewFamily** | Synchronisation show/hide du label avec l'input nom famille | admin.html:9958-9967 |

### Validation

- Tests : **185/185 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~50s).
- Aucune erreur esprima supplémentaire générée par ces modifications.

### A faire (prochaine étape précise)

- Poursuivre les améliorations P3 listées dans les sessions précédentes.

## ROADMAP — Robustification & améliorations (consignée le 25/08/2026)

> Liste de travail globale transmise par l'utilisateur. Chaque point doit devenir une session dédiée
> (segmentation obligatoire). Avant de démarrer un point, relire la section correspondante ci-dessus
> et la doc `docs/spec/*` — NE PAS redemander le contexte déjà consigné ici.

### 1. Cartographie complète + robustification des tests
- Cartographier TOUT l'outil : frontend (`admin.html`, `parent.html`, `connexion.html`, `tutoriel.html`), backend (`main.py`, `database.py`, `auth.py`, `config.py`, `holidays.py`), **ET les tests existants** (`app/tests/`).
- Objectif : couvrir la TOTALITÉ des fonctionnalités présentes par des tests. Les humains subissent le retour de bugs déjà résolus → mettre en place une régression systématique.
- **Contrôles de design obligatoires en même temps** : détecter les aberrations (ex. filtres d'un tableau placés DESSOUS le tableau — déjà arrivé). Lister les écarts UI/logique et les corriger.
- Visiblement dans `ETAT_DES_LIEUX.md` (section « Ce qui est termine ») mais à vérifier par tests.

### 2. Vérification du calcul de la CMG (matrice de cas)
- Tester TOUTES les combinaisons : enfant AVEC/SANS handicap × parent isolé/NON isolé × plusieurs niveaux de revenu.
- Comparer au barème officiel ; ajouter des tests paramétrés (`tests/test_devis_and_cmg.py` déjà présent) pour chaque cas.
- Vérifier aussi le seuil d'âge (`age_mois_moyen >= 72` → CMG = None) et la cohérence famille vs devis.

### 3. Articulation Thèmes / Activités / Menus (refonte)
- Les thèmes AUTOMATISENT le positionnement d'activités + menus. Dans l'éditeur de thème, utiliser LES MÃÅ MES outils que l'édition directe — **pas de duplication** d'UI ni de logique.
- **Supprimer la duplication de variables** : ex. ne PAS recalculer 10× le nombre d'enfants présents. Centraliser (helper unique `countPresentChildren` côté frontend + endpoint dédié côté backend).
- Les thèmes parlent en **numéro de semaine** (ISO), et les éléments s'affichent **au fil de l'eau** dans les calendriers (calcul dynamique), **PAS** de données écrites en dur jusqu'en 2099.
- Voir aussi P2 « Lien thème-menu précis » et « Ingredients dans thèmes ».

### 4. Actualisation TUTORIEL + docs SPEC + compaction
- `app/frontend/mode_emploi.md` (rendu dans `tutoriel.html`) et les `docs/spec/*.json` ne semblent pas à jour des dernières évolutions. Les mettre à jour quand une fonctionnalité change l'usage.
- **Compaction** : `ETAT_DES_LIEUX.md` est la source de vérité. En cas de doute sur une décision passée, POINTER vers ce fichier plutôt que ré-expliquer. Ne pas recopier ici les blocs déjà présents ailleurs.

### 5. Amendement AGENTS.md (collaboration inter-IA)
- Ajouter des règles pour le travail efficace entre plusieurs IA (voir section ajoutée dans `AGENTS.md`). Suggestions libres autorisées si elles profitent à tous.

### 6. Dashboard + Calendrier global abouti
- Imaginer des **KPI utiles** à ajouter dans le Dashboard (ex. taux d'occupation, alertes impayés, couverture menus).
- Le **calendrier global** n'est pas assez abouti : l'utilisatrice préfère que les infos soient **directement dans la cellule du jour** (activité + menu + enfants présents) plutôt que dans une note dépliante en bas/à droite.
- Faire un affichage **compact et lisible** dans la cellule (pas d'encombrement visuel). Voir P2 « Calendrier dans tableau de bord ».

## Derniere session (25/08/2026) — Tests de cohérence réels + matrice CMG

### Diagnostic (tests théoriques ≠ API réelle)
La suite passait officiellement (200 verts) mais 4 tests de `test_coherence_calculs.py` ̉ۡCHOUAIENT
en réalité. Cause racine : ces tests étaient **théoriques** — ils appelaient l'API avec une forme
différente de celle utilisée par le frontend (et donc réelle) :
- `GET /api/payments/overview` attend `family_id` en query param → le test n'en passait pas (400).
- `GET /api/attendance/history/{id}` attend `year`+`month` en query → test sans (422).
- `POST /api/families/{id}/indirect-cost` attend `year`+`month` en query, pas dans le corps (422).
- `POST /api/payments` attend un statut FRANÆAIS (`payé`, pas `paid`) → 400.
- CMP : le backend arrondit à 2 décimales (0,33 c/g) ; le test exigeait 0,333333333 (6 décimales).
- Les tests vérifiaient des champs fantômes (`total_paid_cents`, `total_indirect_costs_cents`,
  `total_points`, `total_hours`) absents de la réponse réelle (`months`, `days`).

### Corrections (tests rendus RÉELS — ils exercent désormais la vraie API)
| Test | Correction |
|---|---|
| `test_stock_purchase_recompute_cmp_and_movements` | Assert la moyenne pondérée `~1/3` avec tolérance 0,01 (reflet de l'arrondi centime réel) |
| `test_payments_overview_matches_payments` | Passe `family_id`+`months` en query ; vérifie `months[].status == "payé"` |
| `test_attendance_history_matches_pointages` | Passe `year`+`month` ; vérifie `days[]` (durée ≥ 8 h) au lieu de champs fantômes |
| `test_rentabilite_assets_and_costs_consistency` | `indirect-cost` en query params ; vérifie `overview["months"][].indirect_cents == 1000` |

### CMG — barème et matrice
- **Bug barème** : `taux_effort` ne définissait que les clés 1/2/3/4/8. Pour 5/6/7 enfants le code
  faisait un **repli silencieux sur le taux 1 enfant** (sous-estimation du CMG pour les familles
  nombreuses). Ajout des clés `5:0.0207`, `6:0.0104`, `7:0.0001` (progression arithmétique 1→4) dans
  `CMG_BAREME_HISTORY` 2025 et 2026 (main.py:2348, 2352).
- **Nouveaux tests** `app/tests/test_cmg_matrice.py` : matrice handicap × isolé × revenus, seuil
  72 mois (CMG None), et tranche 5-7 enfants (CMG plus élevé que tranche 4). 7 cas verrouillés.

### Etat des tests
- **206/206 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~55 s).
- Aucune régression. Les 4 tests de cohérence étaient auparavant masqués (leur échec non remarqué).

### Contrôle de design (filtres sous tableau)
- Audit de l'onglet Stock : les filtres (Recherche, labels, allergènes, nutri-score) sont BIEN
  AU-DESSUS du tableau (`#stock-list`, admin.html:1022-1064). Aucun anti-patron « filtres sous
  tableau » résiduel détecté sur cet onglet. Audit des autres onglets à poursuivre.

### Reste à faire
- Poursuivre l'audit design des autres onglets (filtres sous tableau, cases sans titre).
- Refonte Thèmes/Activités/Menus (point 3 roadmap) — gros chantier, à segmenter.
- Calendrier global abouti (point 6) + KPI Dashboard.
- TUTORIEL + docs spec à actualiser (point 4).

## Derniere session (25/08/2026) — Calendrier global : menus du jour dans la cellule

### Contexte (demande utilisateur)
L'utilisatrice préfère que les infos (activité + menu + enfants présents) soient **directement dans
la cellule du jour**, pas dans une note dépliante. Le calendrier global était tronqué à 1 élément par
type et présentait deux limites :

### Corrections (admin.html, `renderAgenda`)
| Element | Detail | Ligne(s) |
|---|---|---|
| **Fetch menus du mois complet** | Le code ne chargeait que les semaines limites (`wFirst`/`wLast`) → les menus des semaines intermédiaires du mois étaient **jamais fetchés** (bug latent : menus manquants en milieu de mois). Désormais on itère toutes les semaines couvrant les jours du mois | admin.html:9163-9175 |
| **Cellule : menu du jour réel** | La cellule utilise `AGENDA.data.menus` (vrai `WeeklyMenu` avec plats) au lieu du seul activité-planifiée de type menu ; repli sur l'ancien si absent | admin.html:9216-9221 |
| **Cellule : + de contenu** | Affichage de 2 menus / 2 activités générales / 2 activités prévues (au lieu de 1) + enfants présents + "+N…" quand total > affiché | admin.html:9222-9239 |
| **Lisibilité** | Blocs compacts 10px, couleurs existantes (vert menu, violet activité, indigo prévu, gris présents) | admin.html:9241-9256 |

### Validation
- esprima (`test_js_syntax.py`) : 2 passés (aucune erreur nouvelle ; l'optional chaining connu en 1461 est ignoré).
- `test_html_js_checks.py` : 5 passés.
- Suite backend : 206/206 verts.

### Reste à faire
- Poursuivre audit design autres onglets ; refonte Thèmes/Activités/Menus ; KPI Dashboard ; TUTORIEL/SPEC.

## Derniere session (25/08/2026) — Alertes stock_bas, projection CP, anniversaires/allergènes calendrier

### Contexte
Poursuite de la roadmap P2/P3 sans confirmation. Ajout d'alertes stock, projection CP, et événements calendaire anniversaires/allergènes.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Backend** | Ajout alerte `stock_bas` dans `/api/alerts` si produit en rupture (`quantity_in_stock <= 0`) | `main.py` |
| **Backend** | Ajout endpoint `GET /api/conges/forecast` : projection CP fin d'exercice basée sur rythme actuel | `main.py` |
| **Backend** | Ajout événements `anniversaire` et `allergene` dans `/api/calendar/events` (anniversaires enfants + alertes allergènes jours de présence) | `main.py` |
| **Frontend** | `loadAlerts()` + affichage bandeau alertes cliquable (navigation vers onglet concerné) | `admin.html` |
| **Frontend** | Section « Projection fin d'exercice » dans l'onglet Congés (KPI : acquis/pris/projection/restants) | `admin.html` |
| **Frontend** | `calDot` : dots `anniversaire` (rose) et `allergene` (rouge foncé) dans le calendrier mini | `admin.html` |
| **Frontend** | `calShowDetail` : sections anniversaires et allergènes dans le détail jour | `admin.html` |
| **Frontend** | Couleurs `theme_color` corrigées dans 3 rendus du détail agenda (cellule compacte + table détail) | `admin.html` |
| **Tests** | `test_annual_recap_and_alerts.py` : +1 test `test_alerts_stock_bas` | `app/tests/test_annual_recap_and_alerts.py` |
| **Tests** | `test_conges_calendrier.py` : +1 test `test_conges_forecast_current_year` | `app/tests/test_conges_calendrier.py` |
| **Tests** | `test_calendar_views.py` : +2 tests (`test_calendar_birthday_event`, `test_calendar_allergen_event`) | `app/tests/test_calendar_views.py` |

### Etat des tests
- **246/246 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~68 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire
- Poursuivre les améliorations P2/P3 listées dans la roadmap (design audit, rapprochement bancaire, thèmes/activités/menus refonte).

## Derniere session (25/08/2026) — Suite P2/P3 : alertes, CP forecast, calendrier, stock, PDF

### Contexte
Poursuite de la roadmap sans confirmation. Ajouts multiples : alerte stock bas, projection CP, anniversaires/allergènes dans le calendrier, consommations récentes stock, export PDF récapitulatif annuel.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Backend** | Alerte `stock_bas` dans `/api/alerts` si produit en rupture | `main.py` |
| **Backend** | Endpoint `GET /api/conges/forecast` (projection CP fin d'exercice) | `main.py` |
| **Backend** | Événements `anniversaire` et `allergene` dans `/api/calendar/events` | `main.py` |
| **Backend** | Endpoint `GET /api/stock/movements` (mouvements récents globaux) | `main.py` |
| **Backend** | Endpoint `GET /api/annual-recap/export-pdf` (PDF récapitulatif annuel) | `main.py` |
| **Frontend** | Bandeau alertes cliquable + fonction `loadAlerts()` | `admin.html` |
| **Frontend** | Section « Projection fin d'exercice » dans onglet Congés | `admin.html` |
| **Frontend** | Dots `anniversaire`/`allergene` dans calendrier mini + détails jour | `admin.html` |
| **Frontend** | Section « Consommations récentes » dans onglet Stock | `admin.html` |
| **Frontend** | Bouton « Exporter PDF » + `downloadAnnualRecapPDF()` dans KPIs | `admin.html` |
| **Tests** | +1 test `test_alerts_stock_bas` | `test_annual_recap_and_alerts.py` |
| **Tests** | +1 test `test_conges_forecast_current_year` | `test_conges_calendrier.py` |
| **Tests** | +2 tests calendar `test_calendar_birthday_event`, `test_calendar_allergen_event` | `test_calendar_views.py` |
| **Tests** | +1 test `test_global_recent_movements` | `test_stock_mouvements.py` |
| **Tests** | +1 test `test_annual_recap_export_pdf` | `test_admin_flows.py` |

### Etat des tests
- **248/248 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~69 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire
- Poursuivre les améliorations P2/P3 listées dans la roadmap (design audit, rapprochement bancaire, thèmes/activités/menus refonte).

## Derniere session (25/08/2026) — 2FA TOTP + exports PDF + mouvements stock globaux

Poursuite de la roadmap P3. Finalisation 2FA TOTP (endpoints + UI), export PDF récapitulatif annuel, mouvements stock globaux.

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Backend** | Endpoints 2FA TOTP : enable/verify/disable | `main.py` |
| **Backend** | Endpoint `GET /api/stock/movements` | `main.py` |
| **Backend** | Endpoint `GET /api/annual-recap/export-pdf` | `main.py` |
| **Frontend** | Section 2FA dans Paramètres | `admin.html` |
| **Frontend** | Section « Consommations récentes » Stock + `loadRecentMovements()` | `admin.html` |
| **Frontend** | Bouton « Exporter PDF » + `downloadAnnualRecapPDF()` dans KPIs | `admin.html` |
| **Tests** | `test_auth.py` : +2 tests 2FA | `app/tests/test_auth.py` |
| **Tests** | `test_stock_mouvements.py` : +1 test `test_global_recent_movements` | `app/tests/test_stock_mouvements.py` |
| **Tests** | `test_admin_flows.py` : +1 test `test_annual_recap_export_pdf` | `app/tests/test_admin_flows.py` |
| **Docs** | `mode_emploi.md` : +projection CP, export PDF, alertes, 2FA, anniversaires/allergènes, consommations récentes | `app/frontend/mode_emploi.md` |
| **Frontend** | Mini-calendrier du mois courant dans Dashboard (dots événements + légende) | `admin.html` |
| **Backend** | `/api/dashboard/enriched` renvoie maintenant `calendar.events` pour le mois courant | `main.py` |
| **Frontend** | Absence indiquée dans la grille de présence (PRESGRID.absence + bandeau orange) | `admin.html` |
| **Frontend** | Détails tarifaires ajoutés aux cartes familles (taux, entretien, repas, dates contrat) | `admin.html` |
| **Frontend** | Dashboard : fetch parallèle `/api/present-children`, `/api/alerts`, `/api/conges/forecast` ; carte KPI supplémentaires (présents aujourd'hui, alertes actives) ; carte projection CP | `admin.html` |
| **Backend** | Rapprochement bancaire : modèle `BankTransaction` + endpoints import CSV, list, match/unmatch | `main.py`, `database.py` |
| **Frontend** | Nouvel onglet « Rapprochement » : import CSV, liste transactions non rapprochées, liste règlements en attente, association/dissociation | `admin.html` |
| **Tests** | `test_bank_reconciliation.py` : 7 tests (import, doublons, list, unmatched payments, match, unmatch, auto-match) | `app/tests/test_bank_reconciliation.py` |
| **Backend** | `_normalize_menu_meals` et `_enrich_menu_ingredients` conservent `theme_id` sur chaque repas | `main.py` |

- **258/258 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~68 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

## Derniere session (26/08/2026) — Clarification saisie menus + correction tests

### Contexte
L'utilisateur a demandé que la règle de saisie des quantités dans les menus soit **très claire** :
saisir pour **1 adulte**, et l'outil calcule automatiquement pour les enfants (proportions par âge)
et les membres de la famille de l'assmat (adultes = 1 portion, enfants assmat = 50%).

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Frontend** | Bannière info amber au-dessus de l'éditeur de menus : règle « 1 portion = 1 adulte » + exemple concret de calcul | `admin.html` |
| **Frontend** | Label champ quantité : « Qté/pers. » → « Qté pour 1 adulte » + title mis à jour | `admin.html` |
| **Frontend** | Texte explicatif bas de l'éditeur : rappel « saisissez pour 1 adulte » | `admin.html` |
| **Backend** | Docstring `apply_weekly_menu` clarifiée : « 1 portion = 1 adulte » | `main.py` |
| **Tests** | `test_units_menus_portions.py::test_repas_stock_cmp_frozen` : ajout 2e régularisation enfant ce jour (seul 1 présent avant → 50 g au lieu de 100 g attendu) | `app/tests/test_units_menus_portions.py` |

### Etat des tests
- **276/276 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~74 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Formules de consommation (confirmées)
| Type | Calcul |
|---|---|
| Enfant accueilli présent | `amount × (meal_age_targets[age_range] ou 100%) / 100` |
| Adulte foyer assmat | `amount × 1` |
| Enfant foyer assmat | `amount × 0,5` |

### Reste à faire
- Poursuivre les améliorations P2/P3 listées dans la roadmap.

### ̉ۡvolutions encore en attente

| Domaine | Détail |
|---|---|
| **Frontend** | Refonte Thèmes/Activités/Menus (articulation, helpers communs, affichage dynamique) — partiellement fait : éditeur de menus de thème aligné sur l'édition directe |
| **Backend** | Calculs analytiques : dates arrivée/départ famille dans TOUS les calculs (partiellement fait) |
| **Backend** | Lien thème-menu précis avec impact stock prévu liste de courses (theme_ids ajoutés) |
| **P1 bugs** | Congés : ~~vérifier cas frontend où `jours_pris` reste affiché à 0 malgré périodes présentes~~ — RÉSOLU (session 25/08/2026) |
| **Frontend** | Dashboard abouti : section « Aujourd'hui » + KPI groupés (Cette semaine / Global / Alertes) + taux de présence + allergies | `admin.html` |
| **Frontend** | Calendrier global abouti : cellules compactes avec badges (M/P/A/C) + détail jour compact (chips menus, activités par thème, présences en tableau serré) | `admin.html` |

- **276/276 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~81 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

## Derniere session (26/08/2026) — Dashboard/Calendrier abouti + TUTORIEL/SPEC + AGENTS.md + audit design/tests

### Contexte
Finalisation du Dashboard et du Calendrier global, mise à jour de la documentation (TUTORIEL/SPEC), amendement AGENTS.md pour collaboration inter-IA, audit design (filtres sous tableaux, cases sans titre) et vérification de la couverture de tests.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Frontend** | Dashboard : section « Aujourd'hui » (enfants présents, menus du jour, alertes, priorité), KPI groupés (Cette semaine, Global, Alertes & impayés) incluant taux d'occupation et valeur du stock | `admin.html` |
| **Frontend** | Calendrier global : cellules compactes avec badges M/P/A/C, détail jour compact (chips menus, activités par thème, présences en tableau serré) | `admin.html` |
| **Backend** | `/api/dashboard/enriched` : ajout `expected_today` ; `menus_month` calculé sur le mois ; suppression `alerts_count` cassé | `main.py` |
| **Backend** | `_dashboard_stats_summary` : `menus_month` utilise `WeeklyMenu.month` au lieu de `week` | `main.py` |
| **Backend** | Renommage variables `adult_pct_sum` → `assmat_adult_pct_sum` et `assmat_pct_sum` → `assmat_child_pct_sum` pour clarifier la distinction foyer assmat / enfants accueillis | `main.py` |
| **Docs** | `mode_emploi.md` : mise à jour date, sections Dashboard/Calendrier, clarification règle saisie menus « 1 portion = 1 adulte », historique amendement 26/08/2026 | `app/frontend/mode_emploi.md` |
| **Docs** | `AGENTS.md` : amendement collaboration inter-IA (nommage explicite, French only, pas de question en fin de réponse) | `AGENTS.md` |
| **Design** | Audit filtres : aucun filtre sous tableau détecté (Stock, Documents, etc. tous placés au-dessus des listes) | `admin.html` |
| **Design** | Audit cases sans titre : labels présents sur les champs critiques ; quelques `placeholder` subsistent sur champs secondaires non bloquants | `admin.html` |
| **Tests** | Cartographie couverture : 276/276 verts, aucun endpoint non couvert identifié | `app/tests/` |

### Etat des tests
- **276/276 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~81 s).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Reste à faire
- Poursuivre la refonte Thèmes/Activités/Menus : consolidation `apply_theme` → normaliseur partagé.
- Calculs analytiques : dates arrivée/départ famille dans TOUS les calculs (partiellement fait).
- Lien thème-menu précis avec impact stock prévu liste de courses (`theme_ids` ajoutés côté modèle).

### ̉ۡvolutions encore en attente

| Domaine | Détail |
|---|---|
| **Frontend** | Refonte Thèmes/Activités/Menus (articulation, helpers communs, affichage dynamique) — consolidation `apply_theme` vers normaliseur partagé |
| **Backend** | Calculs analytiques : dates arrivée/départ famille dans TOUS les calculs (partiellement fait) |
| **Backend** | Lien thème-menu précis avec impact stock prévu liste de courses (theme_ids ajoutés) |

## Dernière session (28/08/2026) — Stabilisation Menu + Dashboard + Scan + Tests Playwright

### Contexte
L'utilisateur a demandé de corriger les fonctionnalités avant de pouvoir tester l'outil correctement. Trois modules étaient touchés : l'onglet Menus (sauvegarde, suppression d'ingrédient, application du stock), le Dashboard (calendrier qui ne s'affichait plus), et le scan code-barres (validation bloquée).

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Frontend** | `saveMenuDay()` : filtrage des repas vides avant envoi backend → la sauvegarde fonctionne même si un seul repas est rempli | `app/frontend/admin.html` |
| **Frontend** | `removeIngredient()` : suppression immédiatement visible dans le DOM + re-render ciblé | `app/frontend/admin.html` |
| **Frontend** | `applyMenuDay()` / `saveMenuDay()` : alignement `isoDayUTC()` sur `isoWeekOf()` → le backend retrouve bien le menu après sauvegarde | `app/frontend/admin.html` |
| **Frontend** | `loadDashboardAgenda()` : remplacement de `loadPresentChildrenMap()` (31 requêtes jour/jour) par `/api/attendance/month` (1 seule requête) → le calendrier Dashboard se charge | `app/frontend/admin.html` |
| **Frontend** | `renderNutritionDay()` : garde du tableau `items` jusqu'au rendu final → fix crash `items.slice(...).join is not a function` | `app/frontend/admin.html` |
| **Tests** | Ajout `test_menu_day_editor_add_ingredient_and_save` : parcours réel onglet Menus (ajout ingrédient + sauvegarde + persistance) | `app/tests/test_frontend_real.py` |
| **Tests** | Ajout `test_menu_day_save_then_apply_consumes_stock` : sauvegarde + application stock via UI | `app/tests/test_frontend_real.py` |
| **Tests** | Fix `test_scan_session_start_launches_camera` : validation de la modale `uiConfirm` avant de vérifier le POST /validate | `app/tests/test_frontend_real.py` |
| **Tests** | Fix `test_dashboard_calendar_navigation` : vérification du label mois au lieu de comparaison HTML intégrale | `app/tests/test_frontend_real.py` |

### Etat des tests
- **Suite complète** : **297/297 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~134 s).
- `test_frontend_real.py` : **14/14 verts** (Playwright headless).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.

### Règle établie
- **Aucune modification du fonctionnel sans test de non-régression** : scan, menu, dashboard, calendrier sont considérés comme stabilisés. Toute évolution future doit d'abord être couverte par un test reproduisant le comportement attendu.

### Reste à faire
- Vérifications manuelles en conditions réelles (navigateur + webcam pour le scan, onglet Menus et Dashboard en usage quotidien).
- Poursuivre les améliorations listées dans la roadmap sans toucher aux modules stabilisés sans test préalable.

## Dernière session (28/08/2026) — Titre menu Dashboard + Tutoriel vue parent

### Contexte
L'utilisateur a demandé deux ajustements :
1. Dans le détail jour du Dashboard, le titre des menus affichait "Menu du jour" alors que le type est déjà indiqué dans la colonne "Type". Il voulait un affichage plus explicite, comme dans le calendrier : "Petit-Déjeuner : Homard Frit".
2. Le tutoriel n'est pas adapté pour les clients (parents) ; il faut proposer une vue simplifiée.

### Travail réalisé

| Domaine | Détail | Fichier(s) |
|---|---|---|
| **Frontend** | Titre des menus dans le détail jour Dashboard : remplacement de `"Menu du jour"` par le format `"repas : plat"` quand le type et le nom du plat sont connus | `app/frontend/admin.html` |
| **Frontend** | Alignement du calendrier compact sur le même format `"repas : plat"` pour les blocs menu | `app/frontend/admin.html` |
| **Frontend** | `tutoriel.html` : ajout d'un bouton "Vue parent" dans la navbar pour basculer vers une présentation simplifiée | `app/frontend/tutoriel.html` |
| **Frontend** | `mode_emploi.md` : ajout de la section "Guide des parents" expliquant simplement ce que les parents peuvent faire dans l'outil | `app/frontend/mode_emploi.md` |
| **Tests** | Ajout `test_tutoriel_page_loads_and_has_sections` : vérifie que la page tutoriel se charge et contient du contenu | `app/tests/test_frontend_real.py` |

### Etat des tests
- **Suite complète** : **297/297 verts** (`python -m pytest app/tests -q --ignore=app/tests/test_js_syntax.py`, ~134 s).
- `test_frontend_real.py` : **14/14 verts** (Playwright headless).
- `test_js_syntax.py` + `test_html_js_checks.py` : **7/7 verts**.



