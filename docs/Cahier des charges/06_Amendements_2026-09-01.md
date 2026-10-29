# 06 ‚‚‚Äö¨‚‚Ç¨ù Amendements doc ‚‚‚Ç¨†‚‚Ç¨ù code (mise √† jour du 01/09/2026)

> Ce document liste les √©carts entre les documents fig√©s de ce dossier (00‚‚‚Ç¨†‚‚Ç¨‚Ñ¢05, dat√©s du 13/08/2026) et le code
> actuel **v1.22.39**. Les `.docx` sont des binaires fig√©s ; plut√¥t que de les r√©√©diter (source d'accents cass√©s),
> les √©carts r√©solus et les r√©f√©rences exactes sont consign√©s ici ET dans les **specs vivantes** `docs/spec/*.json`
> (source de v√©rit√©, examin√©es √† chaque session).
>
> R√®gle AGENTS.md : tout en fran√ßais, √©carts balis√©s, aucune r√©√©criture de fichiers UTF-8 via PowerShell.

---

## √‚‚Ç¨∞carts DOC ‚‚‚Ç¨†‚‚Ç¨ù CODE r√©solus (code corrig√© + test)

| # | Domaine | Doc (fig√©e) disait | Code actuel | R√©f√©rence |
|---|---|---|---|---|
| 1 | Attestation de paiement | Lecture `p.amount_cents` (inexistant) ‚‚‚Ç¨†‚‚Ç¨‚Ñ¢ plantait | Helper `_family_month_montant` : revenue + entretien + repas (m√™mes r√®gles que le bulletin) | `main.py:_family_month_montant` (avant L6839) ; test `test_admin_flows.py::test_payment_certificate_pdf_avec_reglement_paye` |
| 2 | Cong√©s pay√©s | Override `cp_pris_days` jamais appliqu√© | Appliqu√© dans `_conges_legal` si `ws.cp_pris_days is not None` | `main.py:_conges_legal` ; test `test_conges_calendrier.py::test_conges_override_manuel_cp_pris_days` |
| 3 | Relev√© PDF mensuel | ¬´ A4 paysage ¬ª, aucun montant total | R√©ellement **A4 portrait**, montant factur√© ajout√© | `main.py` relev√© PDF (~L6820) ; test `test_payments_and_reports.py::test_monthly_report_pdf_admin_inclut_montant_facture` |
| 4 | Login (r√®gle ¬´ tout en fran√ßais ¬ª) | 6 messages en anglais | 6 messages en FRAN√‚‚Ç¨†AIS (rate-limit, email/mdp invalides, verrouill√©/inactif, mdp expir√©) | `main.py` auth login ; tests `test_auth.py::test_login_wrong_password` / `test_login_unknown_email` |
| 5 | Spec stock_menus | Bloc OCR/import ticket promis (5 routes `/api/imports/*`) | **FICTIF** ‚‚‚Äö¨‚‚Ç¨ù routes inexistantes, marqu√© `NON_IMPLEMENTE` | `docs/spec/stock_menus.json` (`endpoints_ocr`) |

## √‚‚Ç¨∞carts DOC ‚‚‚Ç¨†‚‚Ç¨ù CODE balis√©s (choix / p√©rim√©, NON corrig√©s ‚‚‚Äö¨‚‚Ç¨ù stabilisation)

- **cmg.json** : `POST /api/cmg-bareme/refresh` + auto-fetch URSSAF + cache 24h **inexistants** (`_CMG_BAREME_CACHE` mort) ‚‚‚Ç¨†‚‚Ç¨‚Ñ¢ marqu√©s `NON IMPL√‚‚Ç¨∞MENT√‚‚Ç¨∞` dans `docs/spec/cmg.json`.
- **familles_reglements.json** : `Guardian.role` absent du mod√®le ; `_monthly_family_finance` n'a **jamais exist√© (fant√¥me)** ‚‚‚Ç¨†‚‚Ç¨‚Ñ¢ remplac√© par le bulletin r√©el ; `FamilyIndirectCost` sans contrainte d'unicit√©.
- **conges_payes.json** : 3 √©carts document√©s dans `ecarts_connus` (crit√®re ¬´ ‚‚‚Ç¨∞•1 enfant avec planning ¬ª non impl√©ment√© √† la lettre, `/api/annual-recap` inclut `pending`, fallback `work_weeks` partiel). Vue ‚‚‚Ç¨†‚‚Ç¨‚Ñ¢ `docs/spec/conges_payes.json`.
- **architecture.json** : `bugs_transverses`, tailles de fichiers et refs de lignes actualis√©s ; note sur la traduction FR du login.

## Tests

- **314 passed** : `python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py` (01/09/2026).
- esprima : `test_js_syntax.py` **2/2**.
- (Playwright `test_frontend_real.py` : non ex√©cutable dans cet environnement.)

## Lanceur ‚‚‚Äö¨‚‚Ç¨ù cl√¥ture auto des instances pr√©c√©dentes (signal√© ¬´ chargement infini ¬ª au lancement)

- **Sympt√¥me** : apr√®s lancement, page bloqu√©e sur ¬´ Chargement... ¬ª.
- **Cause** : deux instances `run_local_https.py` en parall√®le ; l'ancienne (process doublon) continuait de servir
  d'anciennes pages/state sans jamais √™tre ferm√©e.
- **Correction `app/run_local_https.py`** : fonction `close_previous_instances()` (netstat ‚‚‚Ç¨†‚‚Ç¨‚Ñ¢ PID du port ‚‚‚Ç¨†‚‚Ç¨‚Ñ¢
  `taskkill /T /F`, sauf soi-m√™me) appel√©e avant le `probe.bind` ; `reload=True` ‚‚‚Ç¨†‚‚Ç¨‚Ñ¢ `reload=False` (le reloader
  spawn √©chouait selon le contexte de fen√™tre ; un utilisateur final n'en a pas besoin). M√™me correction appliqu√©e
  √† `app/run_tunnel_http.py` (port 8090).
- **V√©rifi√©** : relancer le lanceur avec une instance active ferme l'ancienne puis d√©marre la nouvelle sur 8443.

## Responsive mobile (correctifs applicatifs concrets)

- `admin.html` : cartes **familles** et **utilisateurs** ‚‚‚Äö¨‚‚Ç¨ù rang√©es `flex justify-between` avec 3 boutons non wrapp√©s ‚‚‚Ç¨†‚‚Ç¨‚Ñ¢ `flex-col sm:flex-row` + groupe boutons `flex-wrap`.
- `admin.html` : media query tablette portrait (641‚‚‚Äö¨‚‚Ç¨≈ì1024px) ‚‚‚Äö¨‚‚Ç¨ù suppression du `button { min-width:44px }` global et r√©duction des boutons color√©s 48px‚‚‚Ç¨†‚‚Ç¨‚Ñ¢44px (fini l'effet ¬´ cases √©normes qui passent sous les boutons ¬ª).
- `parent.html` : ne contenait que la r√®gle mobile `font-size:16px` ‚‚‚Äö¨‚‚Ç¨ù non touch√©.
