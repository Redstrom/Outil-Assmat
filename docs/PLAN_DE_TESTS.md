# Plan de tests âââ€š¬ââ‚¬ Matrice tuto / specs / couverture

> Document vivant qui relie **chaque fonctionnalitÃ© documentÃ©e** (tutoriel `mode_emploi.md` +
> specs `docs/spec/*.json`) Ã  sa **couverture de tests** (fichiers dans `app/tests/`).
> Il sert de **plan de tests de rÃ©fÃ©rence** : quand on ajoute/modifie une fonctionnalitÃ©,
> on vÃ©rifie ici la colonne Â« Couvert par Â» et on y ajoute le test correspondant.
>
> L'index dÃ©taillÃ© de chaque test (ce qu'il vÃ©rifie) est dans `app/tests/INDEX.md`.
> La liste exhaustive des endpoints est dans `app/backend/main.py` (annotations `@app.*`).

## Livrable opÃ©rationnel : `docs/PLAN_DE_TESTS.xlsx`

La **matrice de couverture par version** prÃªte Ã  colorier est le classeur **`docs/PLAN_DE_TESTS.xlsx`** :
- **1 ligne PAR test** (310 âââ€š¬ââ‚¬ exactement le run complet) : `Flux mÃ©tier | Fichier | Nom du test | Ce que Ã§a vÃ©rifie`.
- **Colonnes versions** : `V1.22.39 (actuelle)` prÃ©-remplie VERTE (tous OK), `V2 / V3 / V4` Ã  colorier aprÃ¨s chaque run.
- **Ordre = flux mÃ©tier** (17 Ã©tapes, cf. feuille Â« Ordre mÃ©tier Â») et non alphabÃ©tique :
  Connexion âââ‚¬ ââ‚¬â„¢ ParamÃ©trage âââ‚¬ ââ‚¬â„¢ Devis/CMG âââ‚¬ ââ‚¬â„¢ Familles/enfants âââ‚¬ ââ‚¬â„¢ PrÃ©sences âââ‚¬ ââ‚¬â„¢ Calendrier/activitÃ©s âââ‚¬ ââ‚¬â„¢ Menus/stock âââ‚¬ ââ‚¬â„¢
  Carnet âââ‚¬ ââ‚¬â„¢ CongÃ©s âââ‚¬ ââ‚¬â„¢ RÃ¨glements/rÃ©cap âââ‚¬ ââ‚¬â„¢ RentabilitÃ© âââ‚¬ ââ‚¬â„¢ Parents âââ‚¬ ââ‚¬â„¢ RÃ©glementaire âââ‚¬ ââ‚¬â„¢ CohÃ©rence âââ‚¬ ââ‚¬â„¢ DÃ©bogage âââ‚¬ ââ‚¬â„¢ Migrations âââ‚¬ ââ‚¬â„¢ QualitÃ©.
- **Code couleurs** : Vert = OK, Rouge = KO (rÃ©gression), Orange = peu de rÃ©gression (feuille Â« Statuts et lÃ©gende Â»).

> âÅ¡ ï¸ Un **ancien** plan de test manuel (217 scÃ©narios, `PLAN_DE_TEST.xlsx` Ã  la racine, 30/08/2026) a Ã©tÃ© dÃ©placÃ©
> dans `docs/_archives/PLAN_DE_TEST_manuel_30-08-2026.xlsx` : il prÃªtait Ã  confusion (le Â« 215 Â»). Le rÃ©fÃ©rentiel Ã 
> jour est `PLAN_DE_TESTS.xlsx` (310 tests).

## Lecture

- **Couvert** : au moins un test automatique vÃ©rifie le comportement.
- **Ãââ‚¬°cart identifiÃ©** : comportement documentÃ© mais sans test âââ‚¬ ââ‚¬â„¢ Ã  crÃ©er (voir Â§ Â« Ãââ‚¬°carts dÃ©tectÃ©s Â»).
- **Non implÃ©mentÃ©** : dÃ©crit dans le tutoriel mais absent du code âââ‚¬ ââ‚¬â„¢ documenter, ne pas tester.

---

## Matrice de couverture par domaine

| # | Domaine / Section tuto | Spec | Endpoints clÃ©s | Couvert par | Statut |
|---|---|---|---|---|---|
| 1 | Connexion, comptes, verrouillage, TOTP (Â§3) | architecture.json | `/auth/login`, `/auth/logout`, TOTP | `test_auth.py` | âÅâ€œââ‚¬¦ |
| 2 | DÃ©sactivation 2FA (Â§3, Â§16) | architecture.json | `POST /api/account/totp/disable` | **`test_zone_ombre.py`** (nouveau) | âÅâ€œââ‚¬¦ |
| 3 | Config publique page de connexion (Â§16) | parametres_identite.json | `GET /api/public/config` | **`test_zone_ombre.py`** (nouveau) | âÅâ€œââ‚¬¦ |
| 4 | CrÃ©ation comptes, envoi identifiants (Â§3) | architecture.json | `POST /api/users`, `POST /api/admin/send-credentials` | `test_admin_flows.py` + **`test_zone_ombre.py`** | âÅâ€œââ‚¬¦ |
| 5 | CapacitÃ© d'accueil + alertes dashboard (Â§5, Â§16) | parametres_identite.json | `/api/attendance/month`, `/api/alerts` | `test_attendance_month_api.py`, `test_conges_calendrier.py` | âÅâ€œââ‚¬¦ |
| 6 | Familles, dossiers, enfants, contrats (Â§6) | familles_reglements.json | `/api/families`, `/api/children` | `test_admin_flows.py`, `test_families_and_presence_grid.py` | âÅâ€œââ‚¬¦ |
| 7 | PÃ©riodes tarifaires, frais indirects (Â§6) | familles_reglements.json | `/api/families/{id}/tariffs`, `indirect-cost` | `test_dossier_and_carnet.py`, `test_indirect_costs_crud.py`, `test_bareme_entretien.py` | âÅâ€œââ‚¬¦ |
| 8 | RÃ¨glements, relevÃ©s, impayÃ©s, rapprochement (Â§6, Â§12.5) | familles_reglements.json | `/api/payments`, `/api/bank/*` | `test_payments_and_reports.py`, `test_bank_reconciliation.py` | âÅâ€œââ‚¬¦ |
| 9 | Devis + CMG + crÃ©dit d'impÃ´t + garde alternÃ©e (Â§9) | cmg.json, familles_reglements.json | `/api/devis/*`, `/api/cmg-bareme` | `test_devis_and_cmg.py`, `test_cmg_matrice.py`, `test_cmg_et_regimes.py` | âÅâ€œââ‚¬¦ |
| 10 | CongÃ©s payÃ©s, compteur temps rÃ©el, projection (Â§10) | conges_payes.json | `/api/conges/calc`, `/api/conges/forecast` | `test_conges_calendrier.py`, `test_annual_recap_and_alerts.py` | âÅâ€œââ‚¬¦ |
| 11 | Menus, portions, remplacements (Â§7.4) | stock_menus.json | `/api/menus/*` | `test_units_menus_portions.py`, `test_menu_behavior_api.py`, `test_carnet_avance.py` | âÅâ€œââ‚¬¦ |
| 12 | Listes de courses semaine **et pÃ©riode** (Â§7.5) | stock_menus.json | `/api/menus/shopping-list`, `/api/menus/shopping-list-period` | `test_units_menus_portions.py`, **`test_zone_ombre.py`** (pÃ©riode) | âÅâ€œââ‚¬¦ |
| 13 | Stock : CMP, mouvements, inventaire, conversions (Â§7.1) | stock_menus.json | `/api/products/*`, `/api/stock/movements` | `test_stock_mouvements.py`, `test_units_menus_portions.py` | âÅâ€œââ‚¬¦ |
| 14 | Enrichissement OpenFoodFacts, table tags/natures (Â§7.2, Â§4.7-8) | stock_menus.json | `/api/products/lookup-barcode`, `from-barcode`, `remap-tags` | `test_carnet_avance.py`, `test_scan_session.py`, `test_admin_flows.py` | âÅâ€œââ‚¬¦ |
| 15 | Session de scan (Â§8) | stock_menus.json | `/api/scan-sessions/*` | `test_scan_session.py` | âÅâ€œââ‚¬¦ |
| 16 | **Import de ticket de caisse / OCR (Â§7.3)** | âââ€š¬ââ‚¬ | (aucun endpoint) | âââ€š¬ââ‚¬ | âÅ¡ ï¸ **Non implÃ©mentÃ©** |
| 17 | Carnet : couches, photos, mÃ©dicaments, PAI, **annuel** (Â§6) | carnet_couches.json | `/api/daily-logs`, `/api/medications`, `/api/carnet/annual` | `test_carnet_avance.py` + **`test_zone_ombre.py`** (annuel) | âÅâ€œââ‚¬¦ |
| 18 | Calendrier global : activitÃ©s prÃ©vues/rÃ©alisÃ©es (Â§11) | âââ€š¬ââ‚¬ | `/api/activities/global`, `/api/activities/realise`, `/api/calendar/events` | `test_calendar_views.py`, `test_themes_activites.py` + **`test_zone_ombre.py`** (global/rÃ©alisÃ©e) | âÅâ€œââ‚¬¦ |
| 19 | ThÃ¨mes, activitÃ©s gÃ©nÃ©rales, pointage (Â§11) | âââ€š¬ââ‚¬ | `/api/themes/*`, `/api/general-activities/*`, `/api/activities/pointage` | `test_themes_activites.py`, `test_themes_apply.py` | âÅâ€œââ‚¬¦ |
| 20 | Nutrition / jauges (menus + dashboard) (Â§7.6) | parametres_identite.json | `/api/menus/nutrition` | `test_carnet_avance.py` | âÅâ€œââ‚¬¦ |
| 21 | Suivi rÃ©glementaire : agrÃ©ments, contrÃ´les (Â§12) | âââ€š¬ââ‚¬ | `/api/agrements`, `/api/controles`, `/api/uploads/regulatory` | `test_reglementaire.py`, `test_p2_endpoint_coverage.py` | âÅâ€œââ‚¬¦ |
| 22 | Immobilisations, amortissements (Â§13) | familles_reglements.json | `/api/assets` | `test_dossier_and_carnet.py` | âÅâ€œââ‚¬¦ |
| 23 | RentabilitÃ© mensuelle/annuelle, Ã©carts (Â§14) | familles_reglements.json | `/api/rentabilite`, `/api/rentabilite/daily` | `test_rentabilite_ecarts.py`, `test_bareme_entretien.py`, `test_dossier_and_carnet.py` | âÅâ€œââ‚¬¦ |
| 24 | RÃ©cap annuel, plafond 2250 h, attestation (Â§15) | familles_reglements.json | `/api/annual-recap` (+ export pdf) | `test_annual_recap_and_alerts.py`, `test_admin_flows.py` | âÅâ€œââ‚¬¦ |
| 25 | Espace parents : isolation, validation, weekly-news (Â§17) | âââ€š¬ââ‚¬ | `/api/parent/weekly-news` | `test_parent_isolation.py`, **`test_zone_ombre.py`** (weekly-news) | âÅâ€œââ‚¬¦ |
| 26 | ParamÃ¨tres, barÃ¨mes, SMTP, identitÃ© (Â§16) | parametres_identite.json | `/api/settings`, `/api/settings/test-email` | `test_bareme_entretien.py`, `test_admin_flows.py`, `test_html_js_checks.py` | âÅâ€œââ‚¬¦ |
| 27 | Sauvegarde/sÃ©curitÃ©/dÃ©pannage (Â§19) | architecture.json | migrations, verrouillage | `test_migrations.py`, `test_auth.py`, `test_html_js_checks.py` | âÅâ€œââ‚¬¦ |

---

## Ãââ‚¬°carts dÃ©tectÃ©s et traitÃ©s (revue 31/08/2026)

Les endpoints suivants Ã©taient **documentÃ©s mais sans AUCUNE couverture de test** :

| Endpoint / comportement | Tuto / spec | Ãââ‚¬°tait absent de | Test crÃ©Ã© |
|---|---|---|---|
| Idempotence/dÃ©sactivation 2FA | Â§3, Â§16 | `test_auth.py` (seule l'activation) | `test_totp_disable_flow` |
| IdentitÃ© publique de l'outil (page de connexion) | Â§16 | aucun | `test_public_config_public_identity` |
| Envoi des identifiants (chemins sans SMTP : 404/403/400) | Â§3 | aucun | `test_admin_send_credentials_validation` |
| NouveautÃ©s de la semaine du parent | Â§17 | aucun | `test_parent_weekly_news_structure_and_scope` |
| ActivitÃ©s prÃ©vues (toutes familles) et rÃ©alisÃ©es | Â§11 | aucun | `test_activities_global_and_realise` |
| Vue annuelle du carnet (agrÃ©gation couches) | Â§6 | aucun | `test_carnet_annual_aggregation` |
| Liste de courses sur une **pÃ©riode** arbitraire | Â§7.5 | `test_units_menus_portions.py` (semaine seule) | `test_shopping_list_period` |

Tous sont dans **`app/tests/test_zone_ombre.py`** (7 tests).

### Ãââ€š¬ vÃ©rifier au prochain besoin âââ€š¬ââ‚¬ anomalies probables Ã  creuser

1. **Â§7.3 Â« Import de ticket de caisse / OCR Â»** : dÃ©crit dans le tutoriel mais **aucun endpoint ni UI**
   dans le code (seul un champ `import_profiles_json` en base et une icÃ´ne `fa-receipt`). DÃ©cision Ã  prendre :
   le **retirer du tutoriel** (annoncer une fonctionnalitÃ© inexistante crÃ©e la confusion / un sentiment d'anomalie)
   ou l'**implÃ©menter** (gros chantier). Voir Â§ ci-dessous.
2. Lors de la revue, **`/api/menus/nutrition`, `/api/rentabilite` Ã©taient couverts par des tests joignant**
   plusieurs comportements ; les nouveaux endpoints Â« frontiÃ¨re Â» (dates invalides, rÃ´les) sont dÃ©sormais
   vÃ©rifiÃ©s pour global/rÃ©alise/pÃ©riode/annuel.

---

## Â§7.3 âââ€š¬ââ‚¬ Ãââ‚¬°cart doc âââ‚¬ ââ‚¬ implÃ©mentation identifiÃ©

Le tutoriel (`mode_emploi.md`) Â§ 7.3 Â« Saisie d'un ticket de caisse Â» dÃ©crit une fonctionnalitÃ©
**non implÃ©mentÃ©e** :

> Â« Stock âââ‚¬ ââ‚¬â„¢ Import de ticket : analyse du ticket (photo/OCR ou PDF). Les lignes produits sont extraitesâââ€š¬¦ Â»

En rÃ©alitÃ© :
- **Aucun endpoint** OCR/ticket dans `app/backend/main.py` (la seule mention est un commentaire de la
  table de conversion, main.py:56).
- **Aucune interface** dÃ©diÃ©e dans `app/frontend/admin.html` (seule l'icÃ´ne `fa-receipt`).
- La base ne contient qu'un champ `import_profiles_json` (spec `parametres_identite.json:15`) jamais utilisÃ©.

**Action recommandÃ©e** : trancher entre (a) documenter que cette fonctionnalitÃ© est reportÃ©e / hors pÃ©rimÃ¨tre
(la retirer des Â§ concernÃ©s du tutoriel) ou (b) la planifier comme Ã©volution. En attendant, **ne pas Ã©crire
de test** pour un comportement absent.

---

## Comment mettre Ã  jour ce document

1. Ajouter/modifier une ligne du tableau Â« Matrice de couverture Â» pour la fonctionnalitÃ© touchÃ©e.
2. Si un test est crÃ©Ã©, le rÃ©fÃ©rencer dans la colonne Â« Couvert par Â» et ajouter une ligne Ã 
   Â« Ãââ‚¬°carts dÃ©tectÃ©s Â» si c'Ã©tait un Ã©cart.
3. Mettre Ã  jour `app/tests/INDEX.md` (nouveau fichier / nouveau test / total) et `ETAT_DES_LIEUX.md`.
