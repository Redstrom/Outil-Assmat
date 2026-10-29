# Changelog

> Historique des versions de l'outil. Mis a jour a chaque release (gros lot de modifications).

Format inspire de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).

## 2026-09

### 03/09/2026, suite 39 - Reset sélectif avec cases à cocher

L'utilisatrice demande de **réinitialiser l'outil sans effacer certaines données comme les paramètres**. Le bouton "Réinitialiser tout" actuel (`paramResetAll`) ne fait QUE remettre à zéro les unités/tags/natures dans Paramètres — pas les données métier. Et le `POST /api/admin/reset` effaçait tout (

### 03/09/2026, suite 38 - Aligner specs/tutoriel + bugfix liste de courses (foyer 100%)

Suite au backlog DOC.1 (15 specs + 20 écarts tutoriel vs code) déclaré en suite 37, et aux retours utilisateur du 03/09/2026 15h sur la liste de courses ("Enfants = 0", "Foyer énorme", "Stock ne bouge pas"). Finalisation + 3 règles métier validées oralement par l'utilisatrice.

### 03/09/2026, suite 37 - Docstrings 2 lignes + colonne "Comment le rejouer" plan de tests

Suite de la suite 36 (toute la backlog liste de courses A.7bis/A.8/A.9/A.9bis résolue) : - Chantier 2 (plan de tests complet, suite 32) : 50% des docstrings étaient à 1 ligne   (manquait la 2e ligne "comment le rejouer"). Demande utilisatrice : exposer comment   rejouer chaque test dans le xlsx. - 7

### 03/09/2026, suite 36 - Liste de courses : TODO éphémère (cases) + seuil de sécurité par produit

L'utilisatrice clarifie 2 points sur la liste de courses (suite 35 règle métier appliquée) : - **TODO = la liste de courses elle-même** (pas une section à part). Les cases à cocher   **sont** la TODO. Cocher → ligne **barrée** mais **visible** (jamais masquée — pour qu'on   voie ce qui a été fait). 

### 03/09/2026, suite 35 - Liste de courses : alignement final règle métier

L'utilisatrice clarifie définitivement le comportement souhaité pour la liste de courses : - **La liste de courses** sert pour les courses **pro ET perso** (l'assmat fait UN seul panier   courses, pas deux). Donc `to_buy = max(0, total_needed - in_stock)`. - **"Appliquer le menu"** ne déduit QUE le 

### 03/09/2026, suite 34 - Backlog liste de courses : refacto + 8 tests + UX

Poursuite du backlog 03/09/2026 (suite 33) : - **A.1 + A.2** : refacto `_compute_shopping_needs` partagé + 8 tests dédiés - **A.3** : diagnostic UX "colonne enfants à 0" - **A.7** : diagnostic "consommations récentes" vide - **B.8** : exception table de correspondance dans `paramResetAll`

### 03/09/2026, suite 33 - Audit + fix 3 tests parent_showcase + backlog liste de courses

Suite à l'audit demandé : (1) vérif couverture tests liste de courses, (2) détection doublon logique shopping-list, (3) fixation 3 tests `test_parent_showcase.py` en échec, (4) ajout backlog explicite pour ne PAS oublier.

### 02/09/2026, suite 32 - Refonte parent.html (vitrine/landing) + endpoint showcase

L'utilisatrice veut que `parent.html` devienne **une page qui vend les services de l'assmat** : - Hero : photo, slogan, plages horaires, grandes missions, services proposés, "pourquoi moi", projet d'accueil en visualiseur PDF - Visuel calendrier global (semaines à venir, menus, activités, thèmes) en

### 02/09/2026, suite 31 - Audit sécurité + couverture code 85% + colonne METIER/TECHNIQUE

L'utilisatrice a demandé (1) un audit de sécurité (photos enfants, isolation parents, SMTP, accès fichiers), (2) une couverture de code à 85%, (3) une colonne "Type" dans le plan de tests pour distinguer METIER (validable par assmat) vs TECHNIQUE (dev/DSI).

### 02/09/2026, suite 30 - Couverture 100% : 4 derniers endpoints testés

Suite 29 terminée à 97.5% (5 endpoints non testés). L'utilisatrice demande "faut tout les endpoints déjà". Il reste : - `GET/POST /api/uploads/regulatory[/*]` (upload/servir fichier) - `POST /api/admin/import` (restore ZIP) - `POST /api/simulate-cout-employeur` (API externe URSSAF)

### 02/09/2026, suite 29 - Couverture endpoints : 93.9% → 97.5% + branchement UI version

Suite immédiate : la couverture des endpoints à 93.9% cachait 12 endpoints sans tests. Objectif : les couvrir un par un, brancher la version dans l'UI, et s'assurer que les outils d'audit restent valides.

### 02/09/2026, suite 28 - Audit qualité docs + couverture tests + version unique

L'utilisatrice a remonté que (1) le **plan de tests n'est pas à jour** ("il n'a pas été renseigné pendant tous les changements de version") et (2) **impossible de savoir la version de l'outil** (3 versions incohérentes : nom de dossier `gertrude-1.22.39`, FastAPI `2.1`, connexion.html `2.0`). Elle a

### 02/09/2026, suite 27 - Pipeline devis corrigé + bug syntaxe admin.html + devis→famille tarifs

- L'utilisatrice a signalé 3 anomalies sur le pipeline devis/famille :   1. **Au passage à `accord`**, la famille passait directement à `active` (alors qu'elle devrait rester en attente jusqu'à sa date de début de contrat).   2. **Aucune auto-clôture** des familles actives dont la date de fin de con

### 02/09/2026, suite 26 - Suppression famille + filtre actives + devis en modale + doc pipeline

- L'utilisatrice voulait : (1) pouvoir supprimer une famille depuis l'onglet Familles ; (2) que par défaut l'onglet Familles n'affiche que les familles Actives ; (3) que la modification d'un devis ouvre une modale au lieu de remplacer le formulaire en place. - Pas de documentation des automatismes p

### 02/09/2026, suite 25 - Reload auto + sécurité SMTP + colonne nature alignée

- L'utilisatrice signalait : (1) "Enregistrer tout" ne sauvegarde pas la table des règles de propagation ; (2) trop de natures vides à supprimer ; (3) les credentials SMTP (`smtp_password`, `smtp_user`, `smtp_from`) apparaissent en clair dans la réponse GET /api/settings. - Le redémarrage du serveur

### 02/09/2026, suite 24 - Répartition par enfant (présence réelle + Foyer), liste de courses avec Total

### 02/09/2026, suite 24 - Répartition par enfant (présence réelle + Foyer), liste de courses avec Total

Dans l'onglet **Menus**, au niveau de la « Répartition par enfant » et de la « Liste de courses » : 1. La liste d'enfants doit refléter **les enfants présents ce jour** (pointages), sinon **les enfants prévus** (schedules). 2. La ligne « Adultes » doit s'appeler **« Foyer »** (le foyer de l'assmat) 

### 02/09/2026, suite 23 - Responsive mobile, corrections erreurs console, export auth, backup/restore, calendrier

L'utilisateur a signalé plusieurs problèmes : 1. **Vue téléphone horrible** : noms d'ingrédients retournés dans le stock, superposition dans les paramètres nutritionnels et la table de correspondance 2. **Erreurs console** : favicon.ico 404, /api/alerts 401 3. **Export cassé** : "Missing authorizati

### 01/09/2026, suite 22 - Frontend : éditeur table OFF unique avec filtres/recherche/tri

Suite de la fusion table OFF unique : adapter l'éditeur frontend dans l'onglet Paramètres pour utiliser la nouvelle structure `{off_tag, target, category}` avec filtres, recherche et tri alphabétique.

### 01/09/2026, suite 21 - Fusion table OFF unique + corrections

L'utilisateur a signalé plusieurs problèmes et demandé une refonte de la table de correspondance OFF : 1. Table OFF unique au lieu de 2 (allergen_tag_map + product_nature_map) 2. Table par défaut vide (l'admin choisit ce qu'il met) 3. Champ nom produit OFF bloqué (readonly) 4. Erreur JS `adultCount`

### 01/09/2026, suite 20 - Correction bugs frontend (chargement infini, calendrier, rentabilité, menus)

L'utilisateur a signalé plusieurs problèmes après les évolutions : 1. **Chargement infini** à la connexion admin (page reste sur "Chargement...") 2. **Calendrier global** : type de menu affiché en brut (`petit_déjeuner`) au lieu du label humain (`Petit-déjeuner`) 3. **Rentabilité** : affichage de fa

### 01/09/2026, suite 19 - Suite de l'audit + corrective responsive mobile + test montant relevé

Enchaînement de la suite 18 (session précédente interrompue) : terminer les correctifs validés, ajouter le test du montant facturé au relevé PDF, et traiter le responsive signalé (cases/listes déroulantes énormes qui passent sous les boutons en vue tablette/portrait).


## 2026-08

### 31/08/2026, suite 18 - Audit indépendant doc/spec ↔ code + responsive (anomalies réelles trouvées)

### 31/08/2026, suite 17 - Plan de tests complet + clôture des zones d'ombre (7 nouveaux tests)

### 31/08/2026, suite 16 - Clôture des ultimes écarts du lot « point par point » (items 12 & 13)

### 31/08/2026, suite 15 - Lot propre terminé : demandes 1-5, 4, 10, 13, 14-18, 19, 20, 21 + Clean label

### 30/08/2026, suite 9 - Correction formule CMG « emploi direct » (conformité CAF post-réforme)

### 30/08/2026, suite 14 - Menus favoris : pièce jointe (recette + image), édition de carte, ingrédients facultatifs

### 30/08/2026, suite 13 - Menus favoris (ingrédients objets) + synchronisation famille depuis devis + fix contract_start_date

### 30/08/2026, suite 12 - Responsive téléphone/tablette : suppression des scrolls horizontaux de page

### 30/08/2026, suite 11 - Devis : erreur "invalid keyword argument for Family" + auto-remplissage revenu CAF

### 30/08/2026, suite 10 - Correction 4 bugs remontés par l'utilisateur

### 29/08/2026, suite 8 - 2FA : « TOTP invalide » au login (verrouillage) + plan de test Excel

### 29/08/2026, suite 7 - Tutoriel : mermaid en local + mode parent restreint

### 28/08/2026, suite 5 - Migration du calendrier global du Dashboard vers l'onglet « Calendrier global » restauré

### 28/08/2026, suite 4 - Suppression de l'onglet Calendrier + Dashboard = calendrier global unique, seule la progression nutritionnelle hebdo reste

### 28/08/2026, suite 3 - Jauges nutritionnelles : « réalisé » converti à l'assiette des enfants

### 28/08/2026, suite 2 - Jauges nutritionnelles : cibles proportionnées à la part de journée chez l'atmat

### 28/08/2026, suite - Nettoyage code mort backend + doublon renderFavoriteMenus

L'utilisateur a demandé de traiter les incohérences de code (variables inutiles/doublons) signalées par l'analyse statique, en vérifiant manuellement chaque cas pour ne rien casser.

### 28/08/2026 - Correction nutrition Dashboard + menu détail jour + tests

L'utilisateur a demandé de corriger le calcul des cibles nutritionnelles dans le Dashboard et l'affichage du titre des menus dans le détail jour, et d'ajouter un test Playwright de non-régression.

### 28/08/2026 - Stabilisation Menu + Dashboard + Scan + Tests Playwright

L'utilisateur a demandé de corriger les fonctionnalités avant de pouvoir tester l'outil correctement. Trois modules étaient touchés : l'onglet Menus (sauvegarde, suppression d'ingrédient, application du stock), le Dashboard (calendrier qui ne s'affichait plus), et le scan code-barres (validation blo

### 28/08/2026 - Titre menu Dashboard + Tutoriel vue parent

L'utilisateur a demandé deux ajustements : 1. Dans le détail jour du Dashboard, le titre des menus affichait "Menu du jour" alors que le type est déjà indiqué dans la colonne "Type". Il voulait un affichage plus explicite, comme dans le calendrier : "Petit-Déjeuner : Homard Frit". 2. Le tutoriel n'e

### 27/08/2026 - Scan caméra : « Démarrer » lance la caméra + html5-qrcode en local

### 27/08/2026 - Couverture Playwright métier + cause racine « caractères spéciaux » résolue

L'utilisateur a déploré le manque de tests de non-régression, notamment Playwright, à cause d'évolutions qui cassent ailleurs (ex. caractères spéciaux). Priorités : parcours métier réels en Playwright + vérification de l'affichage des caractères spéciaux dans le DOM.

### 27/08/2026 - Fix proportions repas (0 enfant) + label scan

Deux points en cours : consolidation du test HTML du champ de scan manuel (ajout d'un `label`), et correction du bug utilisateur « Proportions repas (courses perso) » : impossible de positionner 0 enfant du foyer assmat.

### 27/08/2026 - Fix proportions repas (0 enfant) + label scan

### 27/08/2026 - Robustification caractères spéciaux + scan + dashboard calendrier

Poursuite des corrections utilisateur : caractères spéciaux pouvant casser l'UI, validation de session de scan code-barres bloquée, et calendrier Dashboard qui rebug lors des clics sur les jours.

### 27/08/2026 - P1 : fix thèmes + tutoriel client + schémas Mermaid + suppression pénalités

L'utilisateur a constaté que les boutons "Activité" du modal thème ne faisaient rien, que le tutoriel était trop technique et qu'il fallait ajouter des schémas visuels. Il a également demandé la suppression complète des pénalités de retard.

### 26/08/2026 - P1 : fix chargement infini admin + test frontend réel Playwright

L'utilisateur a constaté que la page admin restait bloquée sur le loader après connexion. Les tests existants ne couvraient pas ce scénario frontend réel. Installation de Playwright pour des tests navigateur fiables.

### 26/08/2026 - P1 : fix chargement infini admin + test frontend réel Playwright

L'utilisateur a constaté que la page admin restait bloquée sur le loader après connexion. Les tests existants ne couvraient pas ce scénario frontend réel. Installation de Playwright pour des tests navigateur fiables.

### 26/08/2026 - Clarification saisie menus + correction tests

L'utilisateur a demandé que la règle de saisie des quantités dans les menus soit **très claire** : saisir pour **1 adulte**, et l'outil calcule automatiquement pour les enfants (proportions par âge) et les membres de la famille de l'assmat (adultes = 1 portion, enfants assmat = 50%).

### 26/08/2026 - Dashboard/Calendrier abouti + TUTORIEL/SPEC + AGENTS.md + audit design/tests

Finalisation du Dashboard et du Calendrier global, mise à jour de la documentation (TUTORIEL/SPEC), amendement AGENTS.md pour collaboration inter-IA, audit design (filtres sous tableaux, cases sans titre) et vérification de la couverture de tests.

### 25/08/2026 - P2 : vérification matrice CMG exhaustive

### 25/08/2026 - P2 : refonte Thèmes/Activités/Menus (segment 1 : filet de sécurité articulation)

### 25/08/2026 - P2 : contrôle de design Thèmes / Activités / Menus

### 25/08/2026 - P2 : cartographie + robustification des tests

### 25/08/2026 - FIX P1 congés : `jours_pris` à 0 malgré périodes présentes

### 25/08/2026 - Poursuite P2/P3 : thèmes-menu, calendrier couleurs, labels

### 25/08/2026 - Configuration SMTP + envoi documents par email

### 25/08/2026 - Contacts autorisés, garde alternée, crédit d'impôt

### 25/08/2026 - Tests de cohérence réels + matrice CMG

### 25/08/2026 - Calendrier global : menus du jour dans la cellule

### 25/08/2026 - Alertes stock_bas, projection CP, anniversaires/allergènes calendrier

Poursuite de la roadmap P2/P3 sans confirmation. Ajout d'alertes stock, projection CP, et événements calendaire anniversaires/allergènes.

### 25/08/2026 - Suite P2/P3 : alertes, CP forecast, calendrier, stock, PDF

Poursuite de la roadmap sans confirmation. Ajouts multiples : alerte stock bas, projection CP, anniversaires/allergènes dans le calendrier, consommations récentes stock, export PDF récapitulatif annuel.

### 25/08/2026 - 2FA TOTP + exports PDF + mouvements stock globaux

### 24/08/2026 - Purge nomenclature « gertrude » + Tutoriel intégré

### 24/08/2026 - Simplification calcul menus (quantités par personne)

### 24/08/2026 - Calendrier global, thèmes/menus séparés, favoris dans thèmes, stock auto-refresh

### 24/08/2026 - Ajustements UI Paramètres + 50% enfant assmat

### 24/08/2026 - FIX tableaux parametres vides + Proportions repas

### 24/08/2026 - Session de scan : enrich OpenFoodFacts + robustesse + 7 tests repares

### 24/08/2026 - Mode d'emploi complet

### 24/08/2026 - Tags free + Filtre tags non mappes + Reset global

### 24/08/2026 - Remplacements ingrédients par enfant + Répartition repas

### 24/08/2026 - Labels obligatoires sur tous les champs

### 23/08/2026 - Interface rentabilite + Dashboard alertes + Menus favoris

### 23/08/2026 - Revenu fiscal N-2 annuel + affichage mensuel

### 23/08/2026 - Stabilisation et corrections P1 (suite)

### 23/08/2026 - Stabilisation et corrections P1 (debut)

### 23/08/2026 - Bugs P1 : 14 realises, en/restants

### 23/08/2026 - Simplification calcul CMG

### 23/08/2026 - Session en cours

### 23/08/2026 - Session en cours (suite)

### 23/08/2026 - Session en cours (suite 2)

### 23/08/2026 - Session en cours (suite 3)

