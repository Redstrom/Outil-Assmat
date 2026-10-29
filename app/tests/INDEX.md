# Index des tests

> Ce document recense **chaque test** du dépôt et ce qu'il vérifie, pour retrouver
> rapidement un comportement sans chercher dans le code.
>
> **Régénérable** : `python tools/gen_test_index.py` (lit les docstrings des tests).
> À mettre à jour à chaque ajout/modif/suppression de test.

**Total : 559 tests** (run complet, hors JS/Playwright).

## Sommaire

- [Auth & TOTP (38)](#auth-&-totp)
- [Autres (132)](#autres)
- [Banque & rapprochement (7)](#banque-&-rapprochement)
- [Calendrier & activites (50)](#calendrier-&-activites)
- [Carnet & medicaments (11)](#carnet-&-medicaments)
- [Conges & CP (26)](#conges-&-cp)
- [Devis & CMG (25)](#devis-&-cmg)
- [Enfants & planning (43)](#enfants-&-planning)
- [Familles & contrats (58)](#familles-&-contrats)
- [Frontend (Playwright) (1)](#frontend-(playwright))
- [Immobilisations (3)](#immobilisations)
- [JS / HTML (1)](#js-/-html)
- [KPI / dashboard (16)](#kpi-/-dashboard)
- [Menus & nutrition (44)](#menus-&-nutrition)
- [Migrations & schema (2)](#migrations-&-schema)
- [Paiements & rentabilite (31)](#paiements-&-rentabilite)
- [Parents / portail (14)](#parents-/-portail)
- [Reglementaire (13)](#reglementaire)
- [Smoke / debug (2)](#smoke-/-debug)
- [Stock & OFF (42)](#stock-&-off)

---

## Auth & TOTP

| Fichier | Test | Description |
|---|---|---|
| `test_admin_flows.py` | `test_admin_cannot_block_self` | Admin cannot block self. |
| `test_admin_flows.py` | `test_authorized_contacts_crud` | Authorized contacts crud. |
| `test_admin_flows.py` | `test_block_and_unblock_parent` | Block and unblock parent. |
| `test_auth.py` | `test_account_locked_after_5_failures` | Account locked after 5 failures. |
| `test_auth.py` | `test_bad_auth_scheme_rejected` | Bad auth scheme rejected. |
| `test_auth.py` | `test_change_password_flow` | Change password flow. |
| `test_auth.py` | `test_login_admin_success` | Login admin success. |
| `test_auth.py` | `test_login_invalid_body` | Login invalid body. |
| `test_auth.py` | `test_login_parent_success` | Login parent success. |
| `test_auth.py` | `test_login_unknown_email` | Login unknown email. |
| `test_auth.py` | `test_login_wrong_password` | Login wrong password. |
| `test_auth.py` | `test_rate_limiting_blocks_repeated_attempts` | Rate limiting blocks repeated attempts. |
| `test_auth.py` | `test_reset_password_admin_only` | Reset password admin only. |
| `test_auth.py` | `test_totp_enable_flow` | Totp enable flow. |
| `test_auth.py` | `test_totp_enable_reuses_secret_on_reclick` | Totp enable reuses secret on reclick. |
| `test_auth.py` | `test_totp_login_blocked_without_code` | Totp login blocked without code. |
| `test_auth.py` | `test_totp_login_tolerates_small_clock_skew` | Totp login tolerates small clock skew. |
| `test_auth.py` | `test_totp_login_with_code_succeeds_and_wrong_code_rejected` | Totp login with code succeeds and wrong code rejected. |
| `test_frontend_real.py` | `test_login_and_auth_state` | (sans description) |
| `test_frontend_real.py` | `test_responsive_login_page_mobile` | Page de connexion : pas de scroll horizontal sur mobile 375px. |
| `test_html_js_checks.py` | `test_admin_auth_hides_loader` | verifyAuth doit masquer le loader initial une fois la page prête. |
| `test_migrations.py` | `test_startup_and_login_work_on_migrated_old_db` | Startup and login work on migrated old db. |
| `test_notifications.py` | `test_returns_false_on_auth_error` | Si l'authentification échoue, retourne False. |
| `test_p2_endpoint_coverage.py` | `test_auth_logout` | Auth logout. |
| `test_parent_isolation.py` | `test_parent_can_change_own_password` | Parent can change own password. |
| `test_parent_isolation.py` | `test_parent_cannot_reset_password` | Parent cannot reset password. |
| `test_parent_showcase.py` | `test_parent_agenda_month_requires_auth` | Parent agenda month requires auth. |
| `test_parent_showcase.py` | `test_parent_agenda_requires_auth` | Parent agenda requires auth. |
| `test_parent_showcase.py` | `test_parent_themes_requires_auth` | Parent themes requires auth. |
| `test_parent_showcase.py` | `test_showcase_projet_accueil_requires_auth` | Showcase projet accueil requires auth. |
| `test_parent_showcase.py` | `test_showcase_requires_auth` | Showcase requires auth. |
| `test_payments_and_reports.py` | `test_payments_requires_auth` | Payments requires auth. |
| `test_public_version.py` | `test_public_version_no_auth_required` | Public version no auth required. |
| `test_rate_limiter.py` | `test_login_blocks_after_5_wrong_attempts` | 6ème tentative doit être bloquée par le rate limiter. |
| `test_rate_limiter.py` | `test_login_succeeds_with_correct_password` | Une bonne tentative doit réussir même après quelques échecs. |
| `test_shopping_list.py` | `test_shopping_list_real_presence_unlocks_replace_for` | Le planning est désormais le fallback (03/09/2026). Le pointage réel |
| `test_stock_mouvements.py` | `test_menu_apply_future_date_is_blocked` | Menu apply future date is blocked. |
| `test_zone_ombre.py` | `test_totp_disable_flow` | Totp disable flow. |

## Autres

| Fichier | Test | Description |
|---|---|---|
| `test_admin_flows.py` | `test_absence_flow` | Absence flow. |
| `test_admin_flows.py` | `test_admin_export_csv` | Admin export csv. |
| `test_admin_flows.py` | `test_admin_export_zip` | Admin export zip. |
| `test_admin_flows.py` | `test_config_admin` | Config admin. |
| `test_admin_flows.py` | `test_create_user_admin_only` | Create user admin only. |
| `test_admin_flows.py` | `test_create_user_validations` | Create user validations. |
| `test_admin_flows.py` | `test_create_user_validations` | Create user validations. |
| `test_admin_flows.py` | `test_meal_proportions_zero_persistent` | Meal proportions zero persistent. |
| `test_admin_flows.py` | `test_monthly_report_admin` | Monthly report admin. |
| `test_admin_flows.py` | `test_pages_and_redirects` | Pages and redirects. |
| `test_admin_flows.py` | `test_pages_and_redirects` | Pages and redirects. |
| `test_admin_flows.py` | `test_recipes_admin` | Recipes admin. |
| `test_admin_flows.py` | `test_send_document_email` | Send document email. |
| `test_admin_flows.py` | `test_test_smtp_email_missing_config` | Smtp email missing config. |
| `test_admin_flows.py` | `test_test_smtp_email_with_config` | Smtp email with config. |
| `test_admin_flows.py` | `test_users_list_admin` | Users list admin. |
| `test_admin_import.py` | `test_admin_import_bad_file` | Admin import bad file. |
| `test_admin_import.py` | `test_admin_import_empty_zip` | Admin import empty zip. |
| `test_admin_import.py` | `test_admin_import_roundtrip_minimal` | Admin import roundtrip minimal. |
| `test_admin_import.py` | `test_admin_import_wrong_extension` | Admin import wrong extension. |
| `test_admin_import.py` | `test_admin_import_zip_without_json` | Admin import zip without json. |
| `test_admin_reset_selective.py` | `test_reset_clears_orphan_tables` | Verifie que les 5 modeles qui etaient oublies dans la v1 du reset |
| `test_admin_reset_selective.py` | `test_reset_default_keeps_admin_workspace_settings_and_off` | (sans description) |
| `test_admin_reset_selective.py` | `test_reset_drop_settings` | (sans description) |
| `test_admin_reset_selective.py` | `test_reset_requires_confirmation` | (sans description) |
| `test_admin_reset_selective.py` | `test_reset_requires_uppercase_confirmation` | (sans description) |
| `test_admin_reset_selective.py` | `test_reset_workspaces_always_preserved` | (sans description) |
| `test_auth.py` | `test_account_me_returns_user_info` | Account me returns user info. |
| `test_auth.py` | `test_invalid_token_rejected` | Invalid token rejected. |
| `test_auth.py` | `test_protected_endpoint_requires_token` | Protected endpoint requires token. |
| `test_bareme_entretien.py` | `test_entretien_bareme_applies_per_day` | Entretien bareme applies per day. |
| `test_bareme_entretien.py` | `test_entretien_bareme_defaults_and_settings` | Entretien bareme defaults and settings. |
| `test_business_rules_centralized.py` | `test_april` | (sans description) |
| `test_business_rules_centralized.py` | `test_contract_ends_before_period` | (sans description) |
| `test_business_rules_centralized.py` | `test_contract_ends_during_period` | (sans description) |
| `test_business_rules_centralized.py` | `test_contract_starts_after_period` | (sans description) |
| `test_business_rules_centralized.py` | `test_contract_starts_before_period` | (sans description) |
| `test_business_rules_centralized.py` | `test_contract_starts_during_period` | (sans description) |
| `test_business_rules_centralized.py` | `test_dead_code_removed` | _compute_shopping_needs est VIVANT et utilisé par /api/menus/shopping-list — |
| `test_business_rules_centralized.py` | `test_december` | (sans description) |
| `test_business_rules_centralized.py` | `test_december_to_january` | (sans description) |
| `test_business_rules_centralized.py` | `test_december_to_january_transition` | (sans description) |
| `test_business_rules_centralized.py` | `test_february_leap` | (sans description) |
| `test_business_rules_centralized.py` | `test_february_non_leap` | (sans description) |
| `test_business_rules_centralized.py` | `test_january` | (sans description) |
| `test_business_rules_centralized.py` | `test_january_to_february` | (sans description) |
| `test_business_rules_centralized.py` | `test_mid_year` | (sans description) |
| `test_business_rules_centralized.py` | `test_no_contract_dates_always_in_scope` | Sans dates de contrat, on suppose la famille toujours active (cas legacy). |
| `test_business_rules_centralized.py` | `test_no_overtime_at_threshold` | (sans description) |
| `test_business_rules_centralized.py` | `test_no_overtime_below_threshold` | (sans description) |
| `test_business_rules_centralized.py` | `test_overlap_one_day_at_boundary` | Le contrat finit pile le dernier jour de la période → in scope. |
| `test_business_rules_centralized.py` | `test_overtime_above_threshold` | (sans description) |
| `test_business_rules_centralized.py` | `test_overtime_with_decimal` | (sans description) |
| `test_business_rules_centralized.py` | `test_threshold_constant` | Le seuil doit être 45.0 (Code du travail, 45h/sem). |
| `test_carnet_avance.py` | `test_daily_photos_upload_list_serve_delete` | Daily photos upload list serve delete. |
| `test_carnet_avance.py` | `test_multi_category_mapping` | Multi category mapping. |
| `test_cmg_et_regimes.py` | `test_enfant_restrictions_et_produit_incompatible` | Enfant restrictions et produit incompatible. |
| `test_dossier_and_carnet.py` | `test_activities_plan_and_read` | Activities plan and read. |
| `test_dossier_and_carnet.py` | `test_documents_upload_list_download` | Documents upload list download. |
| `test_dossier_and_carnet.py` | `test_meal_fee_and_workspace_default` | Meal fee and workspace default. |
| `test_dossier_and_carnet.py` | `test_regularize_past_date` | Regularize past date. |
| `test_families_and_presence_grid.py` | `test_presence_ranges_envelope_and_day_endpoint` | Presence ranges envelope and day endpoint. |
| `test_family_status_lifecycle.py` | `test_auto_cloture_when_contract_end_reached` | Auto cloture when contract end reached. |
| `test_family_status_lifecycle.py` | `test_auto_update_idempotent` | Auto update idempotent. |
| `test_frontend_real.py` | `test_familles_subtabs_switch` | Suite 40 : l'onglet Familles est converti en groupe de sous-onglets |
| `test_frontend_real.py` | `test_main_tabs_switch` | (sans description) |
| `test_frontend_real.py` | `test_responsive_inputs_font_size_16px_mobile` | Sur mobile, les inputs doivent avoir font-size >= 16px (evite zoom auto iOS). |
| `test_frontend_real.py` | `test_responsive_no_horizontal_scroll` | Aucun scroll horizontal de page sur les viewports cles. |
| `test_frontend_real.py` | `test_responsive_no_offscreen_elements` | Aucun element interactif >50px hors viewport (debordement). |
| `test_frontend_real.py` | `test_settings_sections_in_one_compact_row` | Suite 47d : les 3 sections (Barème d'entretien, Correspondance des unités, |
| `test_frontend_real.py` | `test_tutoriel_page_loads_and_has_sections` | Non-régression tutoriel : la page doit se charger, afficher le sommaire et au moins |
| `test_html_js_checks.py` | `test_admin_all_inputs_have_labels` | Tout input éditable doit avoir un label visible au-dessus ou à côté. |
| `test_html_js_checks.py` | `test_admin_js_no_unescaped_apostrophes_in_single_quotes` | Aucune apostrophe ASCII non échappée dans une chaîne JS entre simple quotes. |
| `test_html_js_checks.py` | `test_admin_no_x_frame_options_meta` | X-Frame-Options doit être envoyé par le backend, pas par une balise <meta>. |
| `test_html_js_checks.py` | `test_admin_smtp_send_email_uses_workspace_config` | L'envoi d'emails doit utiliser la config SMTP de l'espace de travail. |
| `test_html_js_checks.py` | `test_admin_stable_launcher_kills_previous_instances` | Le lanceur HTTPS doit activer le rechargement automatique des .py |
| `test_notifications.py` | `test_attachments_loaded_from_disk` | Si attachments est fourni, le fichier doit être lu et ajouté au message. |
| `test_notifications.py` | `test_is_demo_false_when_smtp_configured` | _is_demo() doit retourner False si SMTP_HOST est défini. |
| `test_notifications.py` | `test_is_demo_true_when_no_config` | _is_demo() doit retourner True sans config. |
| `test_notifications.py` | `test_mask_empty` | (sans description) |
| `test_notifications.py` | `test_mask_long` | (sans description) |
| `test_notifications.py` | `test_mask_short` | (sans description) |
| `test_notifications.py` | `test_missing_attachment_ignored` | Si une pièce jointe n'existe pas, on continue (warning) sans planter. |
| `test_notifications.py` | `test_returns_false_on_smtp_exception` | Si smtplib.SMTP lève une exception, retourne False. |
| `test_notifications.py` | `test_returns_false_when_smtp_not_configured` | Si host/user/password sont vides, retourne False sans tenter de connexion. |
| `test_notifications.py` | `test_sends_email_via_smtp` | Avec config, smtplib.SMTP doit être appelé et retourner True. |
| `test_notifications.py` | `test_sms_demo_mode` | En mode démo, send_sms retourne False. |
| `test_notifications.py` | `test_sms_unsupported_provider` | Si SMS_PROVIDER n'est pas dans la whitelist, retourne False. |
| `test_notifications.py` | `test_with_explicit_smtp_params` | Les paramètres explicites smtp_host etc. doivent surcharger les env. |
| `test_p2_endpoint_coverage.py` | `test_health` | Health. |
| `test_p2_endpoint_coverage.py` | `test_holidays_alsace_blood_christmas` | Holidays alsace blood christmas. |
| `test_p2_endpoint_coverage.py` | `test_holidays_metropole` | Holidays metropole. |
| `test_p2_user_schedule_pdf.py` | `test_patch_user_update_email_and_role` | Patch user update email and role. |
| `test_parent_isolation.py` | `test_pages_served_but_security_by_api` | Pages served but security by api. |
| `test_parent_isolation.py` | `test_pages_served_but_security_by_api` | Pages served but security by api. |
| `test_parent_showcase.py` | `test_showcase_admin_can_set_and_get` | Showcase admin can set and get. |
| `test_parent_showcase.py` | `test_showcase_hero_image_size_limit` | Showcase hero image size limit. |
| `test_parent_showcase.py` | `test_showcase_missions_services_validated` | Showcase missions services validated. |
| `test_parent_showcase.py` | `test_showcase_projet_accueil_from_file` | Showcase projet accueil from file. |
| `test_parent_showcase.py` | `test_showcase_projet_accueil_from_inline_data` | Showcase projet accueil from inline data. |
| `test_parent_showcase.py` | `test_showcase_projet_accueil_not_configured` | Showcase projet accueil not configured. |
| `test_parent_showcase.py` | `test_showcase_returns_vitrine_data` | Showcase returns vitrine data. |
| `test_payments_and_reports.py` | `test_monthly_report_pdf_admin` | Monthly report pdf admin. |
| `test_payments_and_reports.py` | `test_monthly_report_pdf_admin_inclut_montant_facture` | Monthly report pdf admin inclut montant facture. |
| `test_public_version.py` | `test_public_version_format_semver` | Public version format semver. |
| `test_public_version.py` | `test_public_version_matches_version_file` | Public version matches version file. |
| `test_rate_limiter.py` | `test_rate_limiter_isolates_keys` | Les clés différentes ne partagent pas le compteur. |
| `test_rate_limiter.py` | `test_rate_limiter_per_ip` | Le rate limiter fonctionne par clé (par IP/user ici). |
| `test_rate_limiter.py` | `test_rate_limiter_resets_after_window` | Après la fenêtre, le compteur est réinitialisé. |
| `test_scan_session.py` | `test_nature_map_unmapped_mechanic` | Nature map unmapped mechanic. |
| `test_scan_session.py` | `test_validate_uses_manual_values_without_enrich` | Validate uses manual values without enrich. |
| `test_schema.py` | `test_2fa_not_active_by_default` | 2fa not active by default. |
| `test_schema.py` | `test_2fa_not_active_by_default` | 2fa not active by default. |
| `test_simulate_cout_employeur.py` | `test_simulate_cout_employeur_api_failure` | Simulate cout employeur api failure. |
| `test_simulate_cout_employeur.py` | `test_simulate_cout_employeur_default_values` | Simulate cout employeur default values. |
| `test_simulate_cout_employeur.py` | `test_simulate_cout_employeur_success` | Simulate cout employeur success. |
| `test_stock_mouvements.py` | `test_adjust_inventaire` | Adjust inventaire. |
| `test_stock_mouvements.py` | `test_global_recent_movements` | Global recent movements. |
| `test_stock_mouvements.py` | `test_manual_movement_sortie_and_entree` | Manual movement sortie and entree. |
| `test_stock_mouvements.py` | `test_purchase_creates_movement` | Purchase creates movement. |
| `test_units_menus_portions.py` | `test_purchase_invalid_conversion` | Purchase invalid conversion. |
| `test_units_menus_portions.py` | `test_purchase_kg_to_grams` | Purchase kg to grams. |
| `test_units_menus_portions.py` | `test_purchase_recompute_cmp_with_conversion` | Purchase recompute cmp with conversion. |
| `test_units_menus_portions.py` | `test_unit_conversions_endpoint` | Unit conversions endpoint. |
| `test_uploads_security.py` | `test_download_nonexistent_returns_404` | Un fichier qui n'existe pas doit retourner 404 (pas 500). |
| `test_uploads_security.py` | `test_download_rejects_path_traversal` | Le download doit refuser les chemins contenant '..' (handler-level check). |
| `test_uploads_security.py` | `test_download_requires_admin` | Le download sans auth doit être rejeté. |
| `test_uploads_security.py` | `test_upload_oversize_accepted` | L'upload regulatory n'a PAS de limite stricte (a la difference des photos). |
| `test_uploads_security.py` | `test_upload_requires_admin` | L'upload sans auth doit être rejeté. |
| `test_uploads_security.py` | `test_upload_then_download_ok` | Nominal : upload puis download d'un document réglementaire. |
| `test_zone_ombre.py` | `test_admin_send_credentials_validation` | Admin send credentials validation. |
| `test_zone_ombre.py` | `test_public_config_public_identity` | Public config public identity. |

## Banque & rapprochement

| Fichier | Test | Description |
|---|---|---|
| `test_bank_reconciliation.py` | `test_bank_auto_match` | Bank auto match. |
| `test_bank_reconciliation.py` | `test_bank_clear_unmatched_keeps_matched` | Bank clear unmatched keeps matched. |
| `test_bank_reconciliation.py` | `test_bank_import_csv` | Bank import csv. |
| `test_bank_reconciliation.py` | `test_bank_import_duplicates` | Bank import duplicates. |
| `test_bank_reconciliation.py` | `test_bank_list_transactions` | Bank list transactions. |
| `test_bank_reconciliation.py` | `test_bank_match_transaction` | Bank match transaction. |
| `test_bank_reconciliation.py` | `test_bank_unmatch_transaction` | Bank unmatch transaction. |

## Calendrier & activites

| Fichier | Test | Description |
|---|---|---|
| `test_calendar_views.py` | `test_agenda_month_view_uses_theme_color` | Agenda month view uses theme color. |
| `test_calendar_views.py` | `test_agenda_week_view_renders_7_days` | Agenda week view renders 7 days. |
| `test_calendar_views.py` | `test_calendar_allergen_event` | Calendar allergen event. |
| `test_calendar_views.py` | `test_calendar_birthday_event` | Calendar birthday event. |
| `test_calendar_views.py` | `test_parent_sees_theme_color` | Parent sees theme color. |
| `test_coherence_calculs.py` | `test_theme_apply_creates_calendar_events` | Theme apply creates calendar events. |
| `test_conges_calendrier.py` | `test_calendar_events_aggregation` | Calendar events aggregation. |
| `test_conges_calendrier.py` | `test_calendar_events_invalid_dates` | Calendar events invalid dates. |
| `test_dossier_and_carnet.py` | `test_general_activities_and_agenda` | General activities and agenda. |
| `test_frontend_real.py` | `test_calendar_right_click_opens_menu_and_modal` | (sans description) |
| `test_frontend_real.py` | `test_dashboard_calendar_day_click_does_not_break` | (sans description) |
| `test_frontend_real.py` | `test_dashboard_calendar_debug` | (sans description) |
| `test_frontend_real.py` | `test_dashboard_calendar_detail_shows_conges` | (sans description) |
| `test_frontend_real.py` | `test_dashboard_calendar_navigation` | (sans description) |
| `test_frontend_real.py` | `test_dashboard_renders_and_calendar_loads` | (sans description) |
| `test_frontend_real.py` | `test_theme_modal_unified_editor_per_day` | Suite 45 : la modale Thème affiche désormais 1 ligne par jour avec |
| `test_frontend_real.py` | `test_week_picker_selects_iso_week_in_theme_apply_modal` | Suite 46 : le bouton calendrier à côté des inputs "Semaine ISO début/fin" |
| `test_parent_showcase.py` | `test_parent_agenda_contains_menus_and_activities` | Parent agenda contains menus and activities. |
| `test_parent_showcase.py` | `test_parent_agenda_custom_weeks` | Parent agenda custom weeks. |
| `test_parent_showcase.py` | `test_parent_agenda_default_six_weeks` | Parent agenda default six weeks. |
| `test_parent_showcase.py` | `test_parent_agenda_is_readonly` | Parent agenda is readonly. |
| `test_parent_showcase.py` | `test_parent_agenda_month_readonly` | Parent agenda month readonly. |
| `test_parent_showcase.py` | `test_parent_agenda_month_shows_menu_of_day` | Parent agenda month shows menu of day. |
| `test_parent_showcase.py` | `test_parent_agenda_month_shows_theme_with_description` | Parent agenda month shows theme with description. |
| `test_parent_showcase.py` | `test_parent_agenda_month_structure` | Parent agenda month structure. |
| `test_parent_showcase.py` | `test_parent_themes_is_a_subset_of_admin` | Parent themes is a subset of admin. |
| `test_parent_showcase.py` | `test_parent_themes_only_active_or_upcoming` | Parent themes only active or upcoming. |
| `test_themes_activites.py` | `test_theme_apply_creates_general_activities` | Theme apply creates general activities. |
| `test_themes_activites.py` | `test_theme_crud` | Theme crud. |
| `test_themes_activites.py` | `test_theme_crud` | Theme crud. |
| `test_themes_activites.py` | `test_theme_delete_does_not_touch_calendar` | Theme delete does not touch calendar. |
| `test_themes_activites.py` | `test_theme_duplicate` | Theme duplicate. |
| `test_themes_activites.py` | `test_theme_repeat_yearly` | Theme repeat yearly. |
| `test_themes_activites.py` | `test_theme_validation` | Theme validation. |
| `test_themes_apply.py` | `test_theme_apply_activities_only` | Theme apply activities only. |
| `test_themes_apply.py` | `test_theme_apply_is_idempotent` | Theme apply is idempotent. |
| `test_themes_apply.py` | `test_theme_apply_menus_only` | Theme apply menus only. |
| `test_themes_apply.py` | `test_theme_apply_mixed_activities_and_menus` | Theme apply mixed activities and menus. |
| `test_themes_apply.py` | `test_theme_apply_rejects_empty_theme` | Theme apply rejects empty theme. |
| `test_themes_apply.py` | `test_theme_apply_rejects_invalid_weeks` | Theme apply rejects invalid weeks. |
| `test_themes_apply.py` | `test_theme_apply_surfaces_in_calendar_events` | Theme apply surfaces in calendar events. |
| `test_themes_apply.py` | `test_theme_apply_updates_existing_activities` | Theme apply updates existing activities. |
| `test_themes_apply.py` | `test_theme_clean_future_deletes_activities` | Theme clean future deletes activities. |
| `test_themes_apply.py` | `test_theme_repeat_yearly_applies_to_multiple_years` | Theme repeat yearly applies to multiple years. |
| `test_themes_apply.py` | `test_theme_repeat_yearly_can_be_disabled` | Theme repeat yearly can be disabled. |
| `test_themes_apply.py` | `test_theme_repeat_yearly_persists` | Theme repeat yearly persists. |
| `test_themes_subresources.py` | `test_theme_activity_delete` | Theme activity delete. |
| `test_themes_subresources.py` | `test_theme_delete_future` | Theme delete future. |
| `test_themes_subresources.py` | `test_theme_menu_crud` | Theme menu crud. |
| `test_themes_subresources.py` | `test_theme_menu_not_found` | Theme menu not found. |

## Carnet & medicaments

| Fichier | Test | Description |
|---|---|---|
| `test_admin_flows.py` | `test_annual_recap_export_pdf` | Annual recap export pdf. |
| `test_annual_recap_and_alerts.py` | `test_annual_recap_dashboard_contracts_shape` | Contrat de la réponse /api/annual-recap (utilisée par le Dashboard fusionné). |
| `test_annual_recap_and_alerts.py` | `test_annual_recap_pdf_export_still_works` | Verrou : le bouton PDF dans la barre d'actions du Dashboard (déplacé en suite 40) |
| `test_annual_recap_and_alerts.py` | `test_annual_recap_plage_vs_facture` | Annual recap plage vs facture. |
| `test_annual_recap_and_alerts.py` | `test_annual_recap_structure_and_hours` | Annual recap structure and hours. |
| `test_carnet_avance.py` | `test_daily_log_diapers_crud` | Daily log diapers crud. |
| `test_carnet_avance.py` | `test_medications_crud_and_parent_validation` | Medications crud and parent validation. |
| `test_dashboard_500_safety.py` | `test_annual_recap_returns_structure_even_with_empty_db` | GET /api/annual-recap ne doit jamais retourner 500. |
| `test_dossier_and_carnet.py` | `test_daily_log_upsert_and_read` | Daily log upsert and read. |
| `test_frontend_real.py` | `test_dashboard_shows_annual_recap_section` | Suite 40 : le Récap annuel est fusionné dans le Dashboard. |
| `test_zone_ombre.py` | `test_carnet_annual_aggregation` | Carnet annual aggregation. |

## Conges & CP

| Fichier | Test | Description |
|---|---|---|
| `test_admin_reset_selective.py` | `test_reset_drop_settings_clears_conges_periods` | Si 'Parametres' est decoche, conges_periods est remis a None. |
| `test_admin_reset_selective.py` | `test_reset_keep_settings_preserves_conges_periods` | Si 'Parametres' est coche (defaut), conges_periods est preserve (design). |
| `test_annual_recap_and_alerts.py` | `test_cp_derives_du_calendrier_conges` | Cp derives du calendrier conges. |
| `test_coherence_calculs.py` | `test_conges_affect_rentabilite_and_cp` | Conges affect rentabilite and cp. |
| `test_conges_calendrier.py` | `test_conges_admin_only` | Conges admin only. |
| `test_conges_calendrier.py` | `test_conges_arrondi_superieur_toujours` | Arrondi à l'entier SUPÉRIEUR systématique, même en cours d'exercice. |
| `test_conges_calendrier.py` | `test_conges_bonus_enfants_forfait_2_jours` | Bonus enfants à charge = +2 jours forfaitaires dès qu'ON EN A AU MOINS UN. |
| `test_conges_calendrier.py` | `test_conges_contrat_avec_planning_4_semaines_3_jours_acquis` | Verrou légal (contre-exemple) : si l'assmat a un contrat ET un planning |
| `test_conges_calendrier.py` | `test_conges_contrat_sans_travail_effectif_zero_acquis` | Verrou légal : si l'assmat a un contrat actif mais n'a EFFECTIVEMENT travaillé |
| `test_conges_calendrier.py` | `test_conges_fallback_manuel_sans_famille` | Calcul CP avec settings manuels (work_weeks) + seed de familles actives. |
| `test_conges_calendrier.py` | `test_conges_famille_pas_encore_demarrée` | Conges famille pas encore demarrée. |
| `test_conges_calendrier.py` | `test_conges_forecast_current_year` | Conges forecast current year. |
| `test_conges_calendrier.py` | `test_conges_override_manuel_cp_pris_days` | Conges override manuel cp pris days. |
| `test_conges_calendrier.py` | `test_conges_pool_commun_basé_contrats` | Conges pool commun basé contrats. |
| `test_conges_calendrier.py` | `test_conges_pose_1_semaine_5j_sem_6_ouvrables` | Verrou : la 1re semaine va TOUJOURS du 1er jour travaillé au samedi INCLUS, |
| `test_conges_calendrier.py` | `test_conges_pose_1jour_par_semaine_1_semaine_absence` | Décompte officiel par semaine calendrier. |
| `test_conges_calendrier.py` | `test_conges_pose_3_semaines_5j_sem_12_ouvrables` | Verrou : 3 semaines d'absence (lun → ven de la 3e semaine = 14 jours) : |
| `test_conges_calendrier.py` | `test_conges_pose_3_semaines_atteint_sam_3e_semaine` | Verrou : 3 semaines d'absence qui ATTEIGNENT le samedi de la 3e semaine. |
| `test_conges_calendrier.py` | `test_conges_pris_hors_periode_exercice_non_compte` | Conges pris hors periode exercice non compte. |
| `test_conges_calendrier.py` | `test_conges_pris_proportionnels` | Conges pris proportionnels. |
| `test_conges_calendrier.py` | `test_conges_repartition_proportionnelle` | Conges repartition proportionnelle. |
| `test_conges_calendrier.py` | `test_conges_zero_famille_zero_jour_acquis` | Verrou signalement utilisatrice 04/09/2026 : avec 0 famille active ET |
| `test_conges_calendrier.py` | `test_settings_conges_invalid` | Settings conges invalid. |
| `test_dashboard_500_safety.py` | `test_conges_calc_returns_structure_even_with_empty_db` | GET /api/conges/calc doit toujours retourner une structure JSON, jamais 500. |
| `test_dashboard_500_safety.py` | `test_conges_calc_with_explicit_period_year` | GET /api/conges/calc?period_year=2027 doit fonctionner même pour une année future. |
| `test_dashboard_500_safety.py` | `test_conges_forecast_returns_structure_even_with_empty_db` | GET /api/conges/forecast doit toujours retourner une structure JSON, jamais 500. |

## Devis & CMG

| Fichier | Test | Description |
|---|---|---|
| `test_cmg_et_regimes.py` | `test_cmg_estimation_revenu_edit_et_tranche` | Cmg estimation revenu edit et tranche. |
| `test_cmg_matrice.py` | `test_cmg_coherence_famille_vs_devis` | Cmg coherence famille vs devis. |
| `test_cmg_matrice.py` | `test_cmg_matrice_cas` | Cmg matrice cas. |
| `test_cmg_matrice.py` | `test_cmg_matrice_combinaisons_handicap_isole` | Cmg matrice combinaisons handicap isole. |
| `test_cmg_matrice.py` | `test_cmg_matrice_monotonie_revenu` | Cmg matrice monotonie revenu. |
| `test_cmg_matrice.py` | `test_cmg_tranche_enfants_5_7` | Cmg tranche enfants 5 7. |
| `test_coherence_calculs.py` | `test_devis_calculation_consistency` | Devis calculation consistency. |
| `test_devis_and_cmg.py` | `test_cmg_cas_parent_isole_conforme_caf` | Cmg cas parent isole conforme caf. |
| `test_devis_and_cmg.py` | `test_cmg_estimation_dossier` | Cmg estimation dossier. |
| `test_devis_and_cmg.py` | `test_devis_calcule_formule_cmg` | Devis calcule formule cmg. |
| `test_devis_and_cmg.py` | `test_devis_calcule_plafond_horaire` | Devis calcule plafond horaire. |
| `test_devis_and_cmg.py` | `test_devis_conversion_synchronise_famille` | Devis conversion synchronise famille. |
| `test_devis_and_cmg.py` | `test_devis_crud_and_statuts` | Devis crud and statuts. |
| `test_devis_and_cmg.py` | `test_devis_edit_reload_restores_all_fields` | Devis edit reload restores all fields. |
| `test_devis_and_cmg.py` | `test_devis_parent_forbidden` | Devis parent forbidden. |
| `test_devis_and_cmg.py` | `test_devis_settings_cmg_bareme` | Devis settings cmg bareme. |
| `test_devis_and_cmg.py` | `test_devis_settings_cmg_bareme` | Devis settings cmg bareme. |
| `test_devis_and_cmg.py` | `test_devis_un_devis_par_enfant_meme_famille` | Devis un devis par enfant meme famille. |
| `test_devis_and_cmg.py` | `test_garde_alternee_divise_credit_impot` | Garde alternee divise credit impot. |
| `test_family_status_lifecycle.py` | `test_devis_accord_laisse_famille_pending` | Devis accord laisse famille pending. |
| `test_family_status_lifecycle.py` | `test_devis_accord_pending_avec_date_future_reste_pending` | Devis accord pending avec date future reste pending. |
| `test_frontend_real.py` | `test_devis_deux_enfants_meme_famille_persistent` | Point 6 : créer un devis pour un 2e enfant de la même famille ne doit PAS |
| `test_p2_endpoint_coverage.py` | `test_cmg_bareme` | Cmg bareme. |
| `test_p2_endpoint_coverage.py` | `test_cmg_bareme_history` | Cmg bareme history. |
| `test_p2_user_schedule_pdf.py` | `test_devis_pdf_endpoint` | Devis pdf endpoint. |

## Enfants & planning

| Fichier | Test | Description |
|---|---|---|
| `test_admin_flows.py` | `test_attendance_check_in_out_flow` | Attendance check in out flow. |
| `test_admin_flows.py` | `test_children_list_admin` | Children list admin. |
| `test_admin_flows.py` | `test_create_child_admin` | Create child admin. |
| `test_admin_reset_selective.py` | `test_reset_keep_planning_preserves_attendance_and_themes` | (sans description) |
| `test_attendance_month_api.py` | `test_attendance_month_admin` | Attendance month admin. |
| `test_attendance_month_api.py` | `test_attendance_month_aggregate_counts` | Attendance month aggregate counts. |
| `test_attendance_month_api.py` | `test_attendance_month_full_month_days` | Attendance month full month days. |
| `test_attendance_month_api.py` | `test_attendance_month_parent_forbidden` | Attendance month parent forbidden. |
| `test_bulletin_api.py` | `test_bulletin_child_detail` | Bulletin child detail. |
| `test_bulletin_api.py` | `test_bulletin_declaration_hint_present` | Bulletin declaration hint present. |
| `test_bulletin_api.py` | `test_bulletin_declaration_per_child` | Une déclaration Pajemploi par enfant gardé : chaque enfant porte son propre bloc de rubriques. |
| `test_bulletin_api.py` | `test_bulletin_summary_matches_children_sum` | Bulletin summary matches children sum. |
| `test_carnet_avance.py` | `test_pai_document_per_child` | Pai document per child. |
| `test_coherence_calculs.py` | `test_attendance_history_matches_pointages` | Attendance history matches pointages. |
| `test_coherence_calculs.py` | `test_menu_apply_respects_attendance_not_manual_count` | Menu apply respects attendance not manual count. |
| `test_dashboard_families_stats.py` | `test_manual_pointage_creates_attendance` | Le pointage manuel crée/met à jour les Attendance pour un jour donné. |
| `test_dashboard_families_stats.py` | `test_manual_pointage_marks_absence` | Le pointage manuel permet de marquer une absence. |
| `test_dashboard_families_stats.py` | `test_manual_pointage_requires_date` | L'endpoint exige une date. |
| `test_dashboard_families_stats.py` | `test_manual_pointage_updates_existing_attendance` | Si une Attendance existe déjà, elle est mise à jour (pas doublée). |
| `test_dashboard_families_stats.py` | `test_manual_pointage_validates_action` | L'endpoint valide l'action (present/absent). |
| `test_debug_endpoints.py` | `test_debug_attendance` | Debug attendance. |
| `test_families_and_presence_grid.py` | `test_schedule_upsert_via_grid` | Schedule upsert via grid. |
| `test_frontend_real.py` | `test_calendar_right_click_pointage_regularize_modal` | (sans description) |
| `test_frontend_real.py` | `test_pointage_subtab_daily_mini_calendrier` | Suite 40 : l'onglet Pointage a un 3e sous-onglet 'Vue mensuelle pointages' |
| `test_html_js_checks.py` | `test_admin_calendar_context_menu_elements_present` | Le menu contextuel et la modale de création rapide doivent être présents. |
| `test_html_js_checks.py` | `test_admin_critical_elements_present` | Vérifie la présence des IDs critiques de l'interface. |
| `test_menu_behavior_api.py` | `test_menu_child_breakdown_calculation` | Menu child breakdown calculation. |
| `test_p2_endpoint_coverage.py` | `test_present_children_empty` | Present children empty. |
| `test_p2_endpoint_coverage.py` | `test_present_children_invalid_date` | Present children invalid date. |
| `test_p2_user_schedule_pdf.py` | `test_delete_schedule` | Delete schedule. |
| `test_parent_isolation.py` | `test_parent_can_read_own_child_schedule` | Parent can read own child schedule. |
| `test_parent_isolation.py` | `test_parent_cannot_create_child` | Parent cannot create child. |
| `test_parent_isolation.py` | `test_parent_cannot_update_schedule` | Parent cannot update schedule. |
| `test_parent_isolation.py` | `test_parent_cannot_write_attendance` | Parent cannot write attendance. |
| `test_payments_and_reports.py` | `test_attendance_history_admin` | Attendance history admin. |
| `test_payments_and_reports.py` | `test_attendance_history_parent_forbidden_other_child` | Attendance history parent forbidden other child. |
| `test_payments_and_reports.py` | `test_attendance_history_parent_own_child` | Attendance history parent own child. |
| `test_shopping_list.py` | `test_shopping_list_absent_child_not_in_fallback` | Un enfant planifié le jour J mais noté ABSENT (Attendance.absence_reason) |
| `test_shopping_list.py` | `test_shopping_list_fallback_planning_when_no_attendance` | Règle 03/09/2026 : quand un jour n'a aucun pointage (passé oublié ou futur), |
| `test_shopping_list.py` | `test_shopping_list_foyer_100pct_when_no_child` | Règle 03/09/2026 16h46 (utilisatrice) : si AUCUN enfant éligible ce jour |
| `test_themes_activites.py` | `test_pointage_planifies_et_realises` | Pointage planifies et realises. |
| `test_themes_activites.py` | `test_pointage_planifies_et_realises` | Pointage planifies et realises. |
| `test_units_menus_portions.py` | `test_menu_replace_for_child` | Menu replace for child. |

## Familles & contrats

| Fichier | Test | Description |
|---|---|---|
| `test_admin_flows.py` | `test_families_list_admin` | Families list admin. |
| `test_admin_reset_selective.py` | `test_reset_keep_contacts_preserves_parent_accounts` | (sans description) |
| `test_admin_reset_selective.py` | `test_reset_keep_families_preserves_family_data` | (sans description) |
| `test_annual_recap_and_alerts.py` | `test_family_contract_end_date_create_patch` | Family contract end date create patch. |
| `test_annual_recap_and_alerts.py` | `test_init_tariff_from_contract` | Init tariff from contract. |
| `test_bareme_entretien.py` | `test_indirect_cost_prefill_and_rentability` | Indirect cost prefill and rentability. |
| `test_bulletin_api.py` | `test_bulletin_parent_forbidden_other_family` | Bulletin parent forbidden other family. |
| `test_bulletin_api.py` | `test_bulletin_parent_own_family` | Bulletin parent own family. |
| `test_business_rules_centralized.py` | `test_dashboard_families_stats_uses_family_in_scope` | Le Dashboard familles doit utiliser _family_in_scope. |
| `test_business_rules_centralized.py` | `test_null_family_not_in_scope` | (sans description) |
| `test_business_rules_centralized.py` | `test_payments_expected_uses_family_in_scope` | L'endpoint payments/expected doit utiliser _family_in_scope. |
| `test_business_rules_centralized.py` | `test_rentabilite_uses_family_in_scope` | L'endpoint rentabilité doit utiliser _family_in_scope (inclut familles pending |
| `test_dashboard_families_stats.py` | `test_dashboard_families_stats_handles_empty_db` | L'endpoint ne doit jamais retourner 500, même si la base est dans un état inattendu. |
| `test_dashboard_families_stats.py` | `test_dashboard_families_stats_includes_active_families` | Les familles actives sont incluses avec leurs enfants. |
| `test_dashboard_families_stats.py` | `test_dashboard_families_stats_returns_structure` | L'endpoint /api/dashboard/families-stats doit renvoyer une structure valide. |
| `test_dashboard_families_stats.py` | `test_dashboard_families_stats_with_year_month` | L'endpoint accepte year/month en query params. |
| `test_debug_endpoints.py` | `test_debug_indirect_cost` | Debug indirect cost. |
| `test_delete_family.py` | `test_delete_family_cascade` | Delete family cascade. |
| `test_delete_family.py` | `test_delete_family_cascade` | Delete family cascade. |
| `test_delete_family.py` | `test_delete_family_not_found` | Delete family not found. |
| `test_devis_and_cmg.py` | `test_devis_nouveau_nom_famille_cree_family` | Devis nouveau nom famille cree family. |
| `test_dossier_and_carnet.py` | `test_tariff_auto_initial_period_and_avenant` | Tariff auto initial period and avenant. |
| `test_dossier_and_carnet.py` | `test_tariff_periods_lifecycle` | Tariff periods lifecycle. |
| `test_dossier_and_carnet.py` | `test_tariffs_parent_own_family_only` | Tariffs parent own family only. |
| `test_families_and_presence_grid.py` | `test_family_create_patch_contract` | Family create patch contract. |
| `test_frontend_real.py` | `test_family_create_with_special_chars_displays_correctly` | Parcours métier réel : créer une famille dont le nom contient des accents, |
| `test_frontend_real.py` | `test_family_name_injection_is_escaped` | Non-régression sécurité : un nom contenant balises ne doit pas être interprété |
| `test_frontend_real.py` | `test_parent_contacts_autorises_multi_enfants` | Point 7 : la vue parent « Contacts autorisés » affiche les contacts pour TOUS |
| `test_indirect_costs_crud.py` | `test_indirect_cost_bulk_delete` | Indirect cost bulk delete. |
| `test_indirect_costs_crud.py` | `test_indirect_cost_create_and_list` | Indirect cost create and list. |
| `test_indirect_costs_crud.py` | `test_indirect_cost_delete_by_id` | Indirect cost delete by id. |
| `test_indirect_costs_crud.py` | `test_indirect_cost_parent_forbidden` | Indirect cost parent forbidden. |
| `test_indirect_costs_crud.py` | `test_indirect_cost_patch_by_id` | Indirect cost patch by id. |
| `test_p2_endpoint_coverage.py` | `test_guardian_not_found` | Guardian not found. |
| `test_p2_endpoint_coverage.py` | `test_guardians_crud` | Guardians crud. |
| `test_p2_user_schedule_pdf.py` | `test_put_indirect_cost_legacy` | Put indirect cost legacy. |
| `test_parent_isolation.py` | `test_parent2_sees_only_his_family` | Parent2 sees only his family. |
| `test_parent_isolation.py` | `test_parent_can_read_own_family_monthly_report` | Parent can read own family monthly report. |
| `test_parent_isolation.py` | `test_parent_cannot_read_other_family_monthly_report` | Parent cannot read other family monthly report. |
| `test_parent_isolation.py` | `test_parent_cannot_read_other_family_monthly_report` | Parent cannot read other family monthly report. |
| `test_parent_isolation.py` | `test_parent_cannot_read_other_family_schedule` | Parent cannot read other family schedule. |
| `test_parent_isolation.py` | `test_parent_cannot_read_other_family_schedule` | Parent cannot read other family schedule. |
| `test_parent_isolation.py` | `test_parent_children_limited_to_own_family` | Parent children limited to own family. |
| `test_parent_isolation.py` | `test_parent_dashboard_scoped_to_own_family` | Parent dashboard scoped to own family. |
| `test_parent_isolation.py` | `test_parent_families_limited_to_own` | Parent families limited to own. |
| `test_parent_showcase.py` | `test_parent_agenda_isolation_across_families` | Parent agenda isolation across families. |
| `test_parent_showcase.py` | `test_parent_agenda_month_admin_can_specify_family` | Parent agenda month admin can specify family. |
| `test_payments_and_reports.py` | `test_monthly_report_pdf_parent_forbidden_other_family` | Monthly report pdf parent forbidden other family. |
| `test_payments_and_reports.py` | `test_monthly_report_pdf_parent_own_family` | Monthly report pdf parent own family. |
| `test_preview_mode.py` | `test_preview_token_scopes_to_family` | Preview token scopes to family. |
| `test_preview_mode.py` | `test_preview_token_unknown_family` | Preview token unknown family. |
| `test_security_isolation.py` | `test_admin_can_see_all_families` | Admin can see all families. |
| `test_security_isolation.py` | `test_get_menu_breakdown_filters_by_family` | Get menu breakdown filters by family. |
| `test_security_isolation.py` | `test_get_present_children_filters_by_family_for_parent` | Get present children filters by family for parent. |
| `test_security_isolation.py` | `test_parent_cannot_access_other_family_attendance_day` | Parent cannot access other family attendance day. |
| `test_security_isolation.py` | `test_parent_cannot_access_other_family_history` | Parent cannot access other family history. |
| `test_security_isolation.py` | `test_parent_cannot_access_other_family_photo` | Parent cannot access other family photo. |
| `test_security_isolation.py` | `test_parent_cannot_access_other_family_schedule` | Parent cannot access other family schedule. |

## Frontend (Playwright)

| Fichier | Test | Description |
|---|---|---|
| `test_zone_ombre.py` | `test_activities_global_and_realise` | Activities global and realise. |

## Immobilisations

| Fichier | Test | Description |
|---|---|---|
| `test_dashboard_kpi_renta_late.py` | `test_dashboard_renta_kpi_with_asset_immobilisation` | Vérifie la structure renta_kpi : taux_marge, couverture_immo, profit sont des entiers. |
| `test_dashboard_stats_stock_assets.py` | `test_dashboard_stats_assets_amortization` | L'amortissement mensuel d'un actif = coût / durée (en mois). |
| `test_dossier_and_carnet.py` | `test_assets_monthly_and_daily_details` | Assets monthly and daily details. |

## JS / HTML

| Fichier | Test | Description |
|---|---|---|
| `test_js_syntax.py` | `test_admin_html_js_syntax` | Valide que le JavaScript de admin.html est syntaxiquement correct. |

## KPI / dashboard

| Fichier | Test | Description |
|---|---|---|
| `test_admin_flows.py` | `test_admin_stats_summary` | Admin stats summary. |
| `test_admin_flows.py` | `test_dashboard_admin` | Dashboard admin. |
| `test_admin_flows.py` | `test_kpis_admin` | Kpis admin. |
| `test_annual_recap_and_alerts.py` | `test_alerts_arrivees_fin_contrat_attente` | Alerts arrivees fin contrat attente. |
| `test_annual_recap_and_alerts.py` | `test_alerts_overtime_weekly` | Alerts overtime weekly. |
| `test_annual_recap_and_alerts.py` | `test_dashboard_enriched_accepts_year_month` | Suite 40 : le Dashboard 'Rentabilité du mois' permet de naviguer entre les |
| `test_annual_recap_and_alerts.py` | `test_dashboard_enriched_invalid_month_returns_500_or_empty` | Verrou : un mois invalide (m=13) ne plante pas le serveur, on récupère |
| `test_carnet_avance.py` | `test_dashboard_occupancy_rate_realized_over_planned` | Dashboard occupancy rate realized over planned. |
| `test_dashboard_500_safety.py` | `test_dashboard_enriched_handles_missing_gracefully` | GET /api/dashboard/enriched ne doit jamais retourner 500 — structure vide tolérée. |
| `test_dashboard_kpi_renta_late.py` | `test_dashboard_enriched_exposes_renta_kpi_and_late_kpi` | L'endpoint /api/dashboard/enriched expose renta_kpi et late_kpi (̉ۡtape 3). |
| `test_dashboard_stats_stock_assets.py` | `test_dashboard_stats_low_count` | Un produit à quantité < 2 est compté en stock bas. |
| `test_dashboard_stats_stock_assets.py` | `test_dashboard_stats_zero_state` | État zéro : pas de produits, pas d'actifs → valeurs nulles propres. |
| `test_frontend_real.py` | `test_dashboard_finances_group_visible` | Suite 41 - ̉ۡtape 3 : le Dashboard affiche le nouveau groupe 'Finances du mois' |
| `test_html_js_checks.py` | `test_admin_dashboard_loading_guard` | loadDashboard doit avoir un garde-fou anti-boucle. |
| `test_parent_isolation.py` | `test_parent_never_sees_kpis_costs` | Parent never sees kpis costs. |
| `test_parent_isolation.py` | `test_parent_never_sees_kpis_costs` | Parent never sees kpis costs. |

## Menus & nutrition

| Fichier | Test | Description |
|---|---|---|
| `test_annual_recap_and_alerts.py` | `test_alerts_menus_and_impayes` | Alerts menus and impayes. |
| `test_annual_recap_and_alerts.py` | `test_alerts_menus_manquants` | Alerts menus manquants. |
| `test_carnet_avance.py` | `test_dashboard_nutrition_global_gauge` | Dashboard nutrition global gauge. |
| `test_carnet_avance.py` | `test_dashboard_nutrition_proportion_atmat` | Dashboard nutrition proportion atmat. |
| `test_carnet_avance.py` | `test_dashboard_nutrition_real_presence_vs_planning` | Dashboard nutrition real presence vs planning. |
| `test_carnet_avance.py` | `test_delete_single_menu_meal_keeps_others` | Delete single menu meal keeps others. |
| `test_carnet_avance.py` | `test_menu_nutrition_atmat_3_repas_55pct` | Menu nutrition atmat 3 repas 55pct. |
| `test_carnet_avance.py` | `test_menu_nutrition_gauges` | Menu nutrition gauges. |
| `test_carnet_avance.py` | `test_product_nutrition_patch` | Product nutrition patch. |
| `test_coherence_calculs.py` | `test_menu_apply_frozen_cmp_does_not_change_on_price_update` | Menu apply frozen cmp does not change on price update. |
| `test_coherence_calculs.py` | `test_menu_ingredients_vs_apply_consumption` | Menu ingredients vs apply consumption. |
| `test_coherence_calculs.py` | `test_menu_shopping_list_matches_ingredients` | Menu shopping list matches ingredients. |
| `test_dossier_and_carnet.py` | `test_weekly_menu_and_apply_consumes_stock` | Weekly menu and apply consumes stock. |
| `test_frontend_real.py` | `test_bareme_units_nutrition_uses_table_layout_in_settings` | Suite 47c : la Table de conversion des unités (compacte multi-colonnes) |
| `test_frontend_real.py` | `test_dashboard_day_detail_shows_menu_name` | Non-régression dashboard : le détail jour doit afficher le nom du plat |
| `test_frontend_real.py` | `test_menu_day_editor_add_ingredient_and_save` | Non-régression menu : cliquer sur un jour, ajouter un ingrédient, vérifier l'affichage |
| `test_frontend_real.py` | `test_menu_day_save_then_apply_consumes_stock` | Non-régression menu : sauvegarder un jour puis appliquer doit consommer le stock |
| `test_frontend_real.py` | `test_shopping_list_todo_checkbox_persists_by_week` | A.9bis (suite 36) : la liste de courses sert de TODO. Cocher une ligne |
| `test_menu_behavior_api.py` | `test_menu_apply_consumes_stock` | Menu apply consumes stock. |
| `test_menu_behavior_api.py` | `test_menu_remove_ingredient` | Menu remove ingredient. |
| `test_menu_behavior_api.py` | `test_menu_select_day_and_add_ingredient` | Menu select day and add ingredient. |
| `test_menus_bug.py` | `test_menu_historique_lecture` | Menu historique lecture. |
| `test_menus_bug.py` | `test_menu_per_day_persists_across_saves` | Menu per day persists across saves. |
| `test_menus_bug.py` | `test_menu_sauvegarde_ecrase_correctement` | Menu sauvegarde ecrase correctement. |
| `test_p2_endpoint_coverage.py` | `test_menus_favorites_accepts_plat_sans_ingredients` | Menus favorites accepts plat sans ingredients. |
| `test_p2_endpoint_coverage.py` | `test_menus_favorites_crud` | Menus favorites crud. |
| `test_p2_endpoint_coverage.py` | `test_menus_favorites_image_upload_and_serve` | Menus favorites image upload and serve. |
| `test_p2_endpoint_coverage.py` | `test_menus_favorites_missing_name` | Menus favorites missing name. |
| `test_shopping_list.py` | `test_shopping_list_already_consumed_reduces_to_buy` | Quand des jours passés ont déjà été 'Appliqués' (StockConsumption créés), |
| `test_shopping_list.py` | `test_shopping_list_apply_consume_only_pro_from_stock` | Verrou de la règle "on ne puise pas dans le stock pour le foyer" |
| `test_shopping_list.py` | `test_shopping_list_ingredient_with_deleted_product_is_skipped` | Un ingrédient dont le produit a été supprimé est ignoré (pas de crash, |
| `test_shopping_list.py` | `test_shopping_list_price_per_kg` | La liste de courses expose le prix au kg (endpoints semaine ISO + période). |
| `test_shopping_list.py` | `test_shopping_list_replace_for_only_targeted` | Un ingrédient avec ``replace_for=[A]`` n'est décompté que si A est dans |
| `test_shopping_list.py` | `test_shopping_list_to_buy_based_on_stock_pro_only` | Cas explicite de la règle "on ne puise pas dans le stock pour le foyer" : |
| `test_shopping_list.py` | `test_shopping_list_to_buy_reduces_with_stock` | Si le stock couvre le besoin professionnel, ``to_buy`` doit être à 0 |
| `test_shopping_list.py` | `test_shopping_list_week_and_period_match` | Pour une période qui couvre exactement la semaine ISO demandée, la vue |
| `test_shopping_list.py` | `test_shopping_list_week_empty` | Une semaine sans menu retourne une liste vide (cohérence endpoint semaine ISO). |
| `test_shopping_list.py` | `test_shopping_list_week_one_product` | Un menu avec 1 produit retourne 1 item, avec stock_pro et famille_assmat > 0 |
| `test_stock_mouvements.py` | `test_menu_consume_creates_movement_with_frozen_cmp` | Menu consume creates movement with frozen cmp. |
| `test_units_menus_portions.py` | `test_menu_apply_consume_at_least_unit_with_low_age_pct` | Menu apply consume at least unit with low age pct. |
| `test_units_menus_portions.py` | `test_menu_apply_portion_scaling` | Menu apply portion scaling. |
| `test_units_menus_portions.py` | `test_menu_ingredient_kg_conversion` | Menu ingredient kg conversion. |
| `test_units_menus_portions.py` | `test_menu_shopping_list` | Menu shopping list. |
| `test_zone_ombre.py` | `test_shopping_list_period` | Shopping list period. |

## Migrations & schema

| Fichier | Test | Description |
|---|---|---|
| `test_migrations.py` | `test_old_schema_is_migrated_without_data_loss` | Old schema is migrated without data loss. |
| `test_schema.py` | `test_user_has_2fa_columns` | User has 2fa columns. |

## Paiements & rentabilite

| Fichier | Test | Description |
|---|---|---|
| `test_admin_flows.py` | `test_payment_certificate_pdf` | Payment certificate pdf. |
| `test_admin_flows.py` | `test_payment_certificate_pdf_avec_reglement_paye` | Payment certificate pdf avec reglement paye. |
| `test_annual_recap_and_alerts.py` | `test_alerts_reglements_attendu_et_parent_vide` | Alerts reglements attendu et parent vide. |
| `test_bank_reconciliation.py` | `test_bank_unmatched_payments` | Bank unmatched payments. |
| `test_bareme_entretien.py` | `test_rentabilite_uses_real_meal_fee_not_workspace_default` | Rentabilite uses real meal fee not workspace default. |
| `test_bulletin_api.py` | `test_bulletin_invalid_month` | Bulletin invalid month. |
| `test_bulletin_api.py` | `test_bulletin_structure` | Bulletin structure. |
| `test_coherence_calculs.py` | `test_payments_overview_matches_payments` | Payments overview matches payments. |
| `test_coherence_calculs.py` | `test_rentabilite_assets_and_costs_consistency` | Rentabilite assets and costs consistency. |
| `test_dashboard_kpi_renta_late.py` | `test_payments_expected_overdue_silently_counted` | Une famille sans FamilyPayment pour un mois terminé est comptée impayée + en retard. |
| `test_dashboard_kpi_renta_late.py` | `test_payments_expected_paid_late_records_days` | Un règlement 'payé' avec paid_late=True calcule correctement les jours de retard. |
| `test_dashboard_kpi_renta_late.py` | `test_payments_expected_returns_enhanced_structure` | L'endpoint /api/payments/expected renvoie la structure enrichie (paiements + late_kpi). |
| `test_debug_endpoints.py` | `test_debug_payments` | Debug payments. |
| `test_dossier_and_carnet.py` | `test_payments_overview` | Payments overview. |
| `test_dossier_and_carnet.py` | `test_rentabilite_and_maintenance_override` | Rentabilite and maintenance override. |
| `test_dossier_and_carnet.py` | `test_rentabilite_year_and_assets` | Rentabilite year and assets. |
| `test_frontend_real.py` | `test_suivi_reglements_explanation_only_in_suivi_tab` | Suite 45 : l'explication 'Plage d'accueil = union des présences… plafond |
| `test_frontend_real.py` | `test_suivi_reglements_modal_validation` | Suite 41 - Étape 2 : l'onglet Suivi des règlements affiche la liste enrichie |
| `test_payments_and_reports.py` | `test_payments_create_and_update` | Payments create and update. |
| `test_payments_and_reports.py` | `test_payments_create_is_upsert` | Payments create is upsert. |
| `test_payments_and_reports.py` | `test_payments_invalid_month_rejected` | Payments invalid month rejected. |
| `test_payments_and_reports.py` | `test_payments_invalid_status_rejected` | Payments invalid status rejected. |
| `test_payments_and_reports.py` | `test_payments_list_defaults_to_unpaid` | Payments list defaults to unpaid. |
| `test_payments_and_reports.py` | `test_payments_overview_reports_late` | Payments overview reports late. |
| `test_payments_and_reports.py` | `test_payments_paid_late_and_date` | Payments paid late and date. |
| `test_payments_and_reports.py` | `test_payments_parent_read_only` | Payments parent read only. |
| `test_payments_and_reports.py` | `test_payments_parent_read_only` | Payments parent read only. |
| `test_reglementaire.py` | `test_reglementaire_export_pdf` | Reglementaire export pdf. |
| `test_reglementaire.py` | `test_reglementaire_separation_parent` | Reglementaire separation parent. |
| `test_rentabilite_ecarts.py` | `test_rentabilite_absence_billed_hours` | Rentabilite absence billed hours. |
| `test_rentabilite_ecarts.py` | `test_rentabilite_entretien_net` | Rentabilite entretien net. |

## Parents / portail

| Fichier | Test | Description |
|---|---|---|
| `test_admin_flows.py` | `test_create_parent_account_admin` | Create parent account admin. |
| `test_frontend_real.py` | `test_tutoriel_parent_view_isolates_section_17b` | Suite 44 (vue parent tutoriel) : un parent qui ouvre /tutoriel.html |
| `test_html_js_checks.py` | `test_parent_html_served_static` | La page parent.html doit être servie statiquement et accessible. |
| `test_js_syntax.py` | `test_parent_html_js_syntax` | Valide que le JavaScript de parent.html est syntaxiquement correct. |
| `test_parent_isolation.py` | `test_parent_never_lists_users` | Parent never lists users. |
| `test_parent_isolation.py` | `test_parent_never_sees_internal_config` | Parent never sees internal config. |
| `test_parent_isolation.py` | `test_parent_never_sees_internal_config` | Parent never sees internal config. |
| `test_parent_isolation.py` | `test_parent_never_sees_recipes_costs` | Parent never sees recipes costs. |
| `test_parent_showcase.py` | `test_showcase_parent_cannot_modify_via_settings` | Showcase parent cannot modify via settings. |
| `test_parent_showcase.py` | `test_showcase_parent_sees_same_data` | Showcase parent sees same data. |
| `test_stock_mouvements.py` | `test_parent_forbidden` | Parent forbidden. |
| `test_uploads_security.py` | `test_upload_invalid_parent_type` | Un parent_type invalide doit être rejeté en 400. |
| `test_uploads_security.py` | `test_upload_unknown_parent_id` | Un parent_id inexistant doit être rejeté en 404. |
| `test_zone_ombre.py` | `test_parent_weekly_news_structure_and_scope` | Parent weekly news structure and scope. |

## Reglementaire

| Fichier | Test | Description |
|---|---|---|
| `test_admin_reset_selective.py` | `test_reset_keep_documents_preserves_assets_and_agrements` | (sans description) |
| `test_reglementaire.py` | `test_agrement_alerte_expire` | Agrement alerte expire. |
| `test_reglementaire.py` | `test_agrement_alertes_3_derniers_mois` | Agrement alertes 3 derniers mois. |
| `test_reglementaire.py` | `test_agrement_alertes_3_derniers_mois` | Agrement alertes 3 derniers mois. |
| `test_reglementaire.py` | `test_agrement_validation` | Agrement validation. |
| `test_reglementaire.py` | `test_agrements_crud` | Agrements crud. |
| `test_reglementaire.py` | `test_agrements_crud` | Agrements crud. |
| `test_reglementaire.py` | `test_agrements_statuts` | Agrements statuts. |
| `test_reglementaire.py` | `test_controle_validation` | Controle validation. |
| `test_reglementaire.py` | `test_controles_crud` | Controles crud. |
| `test_reglementaire.py` | `test_controles_crud` | Controles crud. |
| `test_uploads_regulatory.py` | `test_upload_regulatory_to_agrement` | Upload regulatory to agrement. |
| `test_uploads_regulatory.py` | `test_upload_regulatory_to_controle` | Upload regulatory to controle. |

## Smoke / debug

| Fichier | Test | Description |
|---|---|---|
| `test_preview_mode.py` | `test_preview_token_admin_only` | Preview token admin only. |
| `test_preview_mode.py` | `test_preview_token_expiry_payload` | Preview token expiry payload. |

## Stock & OFF

| Fichier | Test | Description |
|---|---|---|
| `test_admin_flows.py` | `test_create_product_manual` | Create product manual. |
| `test_admin_flows.py` | `test_products_admin` | Products admin. |
| `test_admin_flows.py` | `test_purchase_product_recomputes_cmp` | Purchase product recomputes cmp. |
| `test_admin_flows.py` | `test_purchase_product_recomputes_cmp` | Purchase product recomputes cmp. |
| `test_admin_flows.py` | `test_remap_product_tags` | Remap product tags. |
| `test_admin_reset_selective.py` | `test_reset_drop_off_mapping` | (sans description) |
| `test_admin_reset_selective.py` | `test_reset_keep_stock_preserves_products_and_recipes` | (sans description) |
| `test_annual_recap_and_alerts.py` | `test_alerts_stock_bas` | Alerts stock bas. |
| `test_carnet_avance.py` | `test_product_from_barcode_creates_and_enriches` | Product from barcode creates and enriches. |
| `test_carnet_avance.py` | `test_product_lookup_barcode_openfoodfacts` | Product lookup barcode openfoodfacts. |
| `test_carnet_avance.py` | `test_product_nature_change_to_empty_and_reopen` | Product nature change to empty and reopen. |
| `test_carnet_avance.py` | `test_product_nature_change_to_other_value` | Product nature change to other value. |
| `test_cmg_et_regimes.py` | `test_product_restrictions_create_update_list` | Product restrictions create update list. |
| `test_coherence_calculs.py` | `test_stock_purchase_recompute_cmp_and_movements` | Stock purchase recompute cmp and movements. |
| `test_dashboard_stats_stock_assets.py` | `test_dashboard_stats_includes_stock_and_assets` | Le résumé stats expose stock (value_cents, out_count) et assets (count, residual_cents, monthly_amortization_cents). |
| `test_dashboard_stats_stock_assets.py` | `test_dashboard_stats_stock_out_count` | Un produit à quantité 0 (ou négative) est compté en rupture. |
| `test_dashboard_stats_stock_assets.py` | `test_dashboard_stats_stock_value_uses_cmp` | La valeur du stock = somme (quantité × CMP) en centimes. |
| `test_frontend_real.py` | `test_product_barcode_lookup_then_save` | Non-régression stock : recherche code-barres dans la fiche produit puis sauvegarde. |
| `test_frontend_real.py` | `test_product_movements_modal_has_scroll_and_filters` | A.8 (suite 36) : la modale dédiée "Tous les mouvements" doit avoir |
| `test_frontend_real.py` | `test_scan_session_start_launches_camera` | Non-régression scan : cliquer sur « Démarrer » (session de scan) doit créer la |
| `test_html_js_checks.py` | `test_stock_filter_above_table_in_dom` | Le bloc de filtres du stock doit précéder #stock-list (tableau) dans le DOM : |
| `test_parent_isolation.py` | `test_parent_never_sees_products_stock` | Parent never sees products stock. |
| `test_parent_isolation.py` | `test_parent_never_sees_products_stock` | Parent never sees products stock. |
| `test_rentabilite_ecarts.py` | `test_rentabilite_repas_stock_couverture` | Rentabilite repas stock couverture. |
| `test_safety_stock.py` | `test_safety_stock_default_is_null` | (sans description) |
| `test_safety_stock.py` | `test_safety_stock_does_not_reduce_to_buy` | Si to_buy est déjà plus grand que safety_stock, on garde to_buy |
| `test_safety_stock.py` | `test_safety_stock_forces_minimum_to_buy` | Si la quantité calculée (to_buy) est plus petite que le seuil de |
| `test_safety_stock.py` | `test_safety_stock_via_patch` | PATCH /api/products/{id} accepte et stocke safety_stock. |
| `test_scan_session.py` | `test_nature_map_propagates_to_product` | Nature map propagates to product. |
| `test_scan_session.py` | `test_off_tags_new_labels_default` | Off tags new labels default. |
| `test_scan_session.py` | `test_parse_off_quantity` | Parse off quantity. |
| `test_scan_session.py` | `test_scan_item_manual_nature_persists_and_wins` | La nature choisie manuellement dans la session de scan est conservée par le PATCH, |
| `test_scan_session.py` | `test_scan_session_enrich_and_validate` | Scan session enrich and validate. |
| `test_scan_session.py` | `test_scan_session_enrich_unknown_session` | Scan session enrich unknown session. |
| `test_scan_session.py` | `test_scan_session_remove_item` | Scan session remove item. |
| `test_stock_mouvements.py` | `test_consume_over_stock_refused` | Consume over stock refused. |
| `test_stock_mouvements.py` | `test_delete_movement_restores_stock` | Delete movement restores stock. |
| `test_stock_mouvements.py` | `test_delete_product_removes_references` | Delete product removes references. |
| `test_stock_mouvements.py` | `test_edit_consume_movement_updates_stock` | Edit consume movement updates stock. |
| `test_stock_mouvements.py` | `test_edit_movement_recomputes_stock` | Edit movement recomputes stock. |
| `test_stock_mouvements.py` | `test_migration_baseline_for_legacy_products` | Migration baseline for legacy products. |
| `test_units_menus_portions.py` | `test_repas_stock_cmp_frozen` | Repas stock cmp frozen. |
