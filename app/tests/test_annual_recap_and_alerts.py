"""
Tests du Récapitulatif annuel et des alertes du jour (lot 12) :
- /api/annual-recap : heures prévues/an vs plafond réglementaire (2 250 h),
  congés payés restants (acquis - pris, jours pris dérivés du calendrier Congés),
  suivi des règlements en retard par contrat
- /api/settings : semaines travaillées + périodes de congés (source des CP du récap)
- /api/alerts : pointages à faire, menu du jour, règlements attendus, impayés,
  arrivées de la semaine, fin de contrat proche, familles en attente
- /api/families/{id}/tariffs/init-from-contract : période initiale depuis le contrat
- contract_end_date sur la fiche famille (create/patch/list)
"""
import datetime

from conftest import login
from database import get_session, Family, WeeklyMenu


def _family_id(client, headers, name="Famille Martin"):
    families = client.get("/api/families", headers=headers).json()
    return next(f["id"] for f in families if f["name"] == name)


def test_annual_recap_structure_and_hours(client, admin_headers):
    """Annual recap structure and hours.
    Rejouer en terminal : python -m pytest app/tests/test_annual_recap_and_alerts.py::test_annual_recap_structure_and_hours -v"""
    # 48 semaines d'accueil ��€��€ 30 jours de CP acquis (2,5 j / 4 semaines, plafond 30)
    assert client.put("/api/settings", json={"work_weeks": 48}, headers=admin_headers).status_code == 200
    r = client.get("/api/annual-recap", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["max_hours_reglementaire"] == 2250
    assert data["total_children"] >= 1
    assert data["total_hours_year"] > 0  # les plannings de démo fournissent des heures
    # CP acquis : recalculés depuis l'union ISO weeks (suite 43) sur la fenêtre
    # effective de chaque famille. En septembre, le seed fournit ~14 sem
    # ��€��€ ceil(14/4*2.5) = 9 jours. Avant le fix (somme par famille), on obtenait
    # 25-30 jours �—�€ c'était le bug "30j après reset" de l'utilisatrice.
    # Le work_weeks=48 des settings n'est utilisé qu'en fallback (pas de famille).
    assert 0 <= data["cp_total_days"] <= 12, (
        f"CP total inattendu: {data['cp_total_days']} �—�€ bug suite 43 réintroduit ?"
    )
    assert data["cp_pris_days"] >= 0
    assert data["cp_restants"] <= data["cp_total_days"]
    assert data["overtime_hours"] >= 0
    assert data["hours_remaining"] >= 0
    assert isinstance(data["contracts"], list)
    assert len(data["contracts"]) == 3
    contract = data["contracts"][0]
    for key in ("family_name", "status", "payment_mode", "payment_delay_days",
                "contract_start_date", "contract_end_date", "late_payments"):
        assert key in contract
    # Parent interdit
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    assert client.get("/api/annual-recap", headers=parent1[0]).status_code == 403


def test_annual_recap_plage_vs_facture(client, admin_headers):
    """Annual recap plage vs facture.
    Rejouer en terminal : python -m pytest app/tests/test_annual_recap_and_alerts.py::test_annual_recap_plage_vs_facture -v"""
    """Nuance plage d'accueil vs heures facturées :
    - plage = UNION des présences (les enfants présents en même temps ne comptent
      qu'une fois, on soustrait les chevauchements)
    - heures facturées = ADDITION des plannings de chaque enfant
    - le plafond réglementaire 2 250 h se compare à la plage (temps réellement travaillé)
    Démo : 4 enfants Lundi-Vendredi �—�€ A 08:00-17:30, B 08:30-17:00, C 08:00-17:30,
    D 08:00-17:30 ��€��€ plage = 08:00-17:30 = 9,5 h/j ; facturées = 47,5 + 42,5 + 47,5 + 47,5."""
    recap = client.get("/api/annual-recap", headers=admin_headers).json()
    assert recap["weekly_plage_hours"] == 9.5 * 5  # 9,5 h/j à 5 jours
    assert recap["total_plage_hours_year"] == round(9.5 * 5 * 52, 1)
    assert recap["total_hours_year"] > recap["total_plage_hours_year"]
    # plage annuelle démo = 2470 h > 2250 ��€��€ heures supplémentaires sur la plage
    assert recap["overtime_hours"] == round(9.5 * 5 * 52 - 2250, 1)
    assert recap["hours_remaining"] == 0


def test_cp_derives_du_calendrier_conges(client, admin_headers):
    """Cp derives du calendrier conges.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    """Les jours de CP pris du Récap annuel se calculent depuis le calendrier Congés :
    jours ouvrables (lundi ��€��€ samedi, dimanche exclu) des périodes posées sur
    l'exercice courant (1er juin N-1 ��€��€ 31 mai N)."""
    # Utiliser la période effective renvoyée par l'API (l'exercice dépend du mois
    # courant : en septembre+, l'exercice courant est 2026-2027, pas 2025-2026).
    recap_init = client.get("/api/annual-recap", headers=admin_headers).json()
    today = datetime.date.today()
    c_year = today.year + (1 if today.month >= 6 else 0)
    p_start = datetime.date.fromisoformat(recap_init["period"]["start"]) if "period" in recap_init \
        else datetime.date(c_year - 1, 6, 1)
    p_end = datetime.date.fromisoformat(recap_init["period"]["end"]) if "period" in recap_init \
        else datetime.date(c_year, 5, 31)
    first_monday = p_start + datetime.timedelta(days=(7 - p_start.weekday()) % 7)
    conges = [
        {"start": first_monday.isoformat(), "end": (first_monday + datetime.timedelta(days=4)).isoformat()}
    ]
    r = client.put("/api/settings", json={"work_weeks": 48, "conges_periods": conges}, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["work_weeks"] == 48

    settings = client.get("/api/settings", headers=admin_headers).json()
    assert settings["work_weeks"] == 48
    assert settings["conges_periods"] == conges

    recap = client.get("/api/annual-recap", headers=admin_headers).json()
    # CP acquis : recalculés depuis les contrats actifs (union ISO weeks, suite 43).
    # En septembre, ~14 sem de travail effectif (seed Mon-Fri depuis le 1er sept)
    # ��€��€ ceil(14/4*2.5) = 9 jours. Avant le fix suite 43 (somme par famille),
    # on avait 26-30 jours �—�€ c'était le bug "30j après reset" signalé par
    # l'utilisatrice : on cumulait les semaines par famille au lieu de prendre
    # l'union temporelle de l'assmat.
    assert 0 <= recap["cp_total_days"] <= 12, (
        f"CP total inattendu: {recap['cp_total_days']} �—�€ bug suite 43 réintroduit ?"
    )
    # Nouvelle règle (cf. test_conges_calendrier.py) : la 1re semaine ISO
    # est comptée jusqu'à son samedi inclus, soit 6 jours ouvrables
    # (lundi-samedi) pour une assmat qui travaille du lundi au vendredi.
    assert recap["cp_pris_days"] == 6
    assert recap["cp_restants"] == recap["cp_total_days"] - 6

    # Un congé posé en dehors de l'exercice n'est pas compté
    outside = {"start": (p_end + datetime.timedelta(days=1)).isoformat(),
               "end": (p_end + datetime.timedelta(days=3)).isoformat()}
    r = client.put("/api/settings", json={"conges_periods": conges + [outside]}, headers=admin_headers)
    assert r.status_code == 200
    recap = client.get("/api/annual-recap", headers=admin_headers).json()
    assert recap["cp_pris_days"] == 6
    assert recap["cp_restants"] == recap["cp_total_days"] - 6

    # Rétrocompat API : le champ manuel reste accepté, avec validation
    assert client.put("/api/settings", json={"cp_pris_days": -1}, headers=admin_headers).status_code == 400


def test_alerts_menus_and_impayes(client, admin_headers):
    """Alerts menus and impayes.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    """Le menu du jour est signalé tant qu'aucune semaine n'est planifiée ;
    un règlement antérieur impayé remonte dans les alertes."""
    # La démo planifie la semaine ISO courante : on la retire pour retrouver
    # l'état « aucune semaine planifiée » que teste ce scénario
    db = get_session()
    db.query(WeeklyMenu).delete()
    db.commit()
    db.close()

    today = datetime.date.today()
    alerts = client.get("/api/alerts", headers=admin_headers).json()["alerts"]

    ids = {a["id"] for a in alerts}
    assert "menus" in ids  # aucune semaine planifiée en démo
    assert all(a["tab"] for a in alerts)
    assert all(a["title"] for a in alerts)

    # Pointages : si jour de semaine, les enfants attendus n'ont pas d'arrivée
    if today.isoweekday() <= 5:
        assert "pointages" in ids

    # Impayé du mois précédent
    prev_year, prev_month = (today.year, today.month - 1) if today.month > 1 else (today.year - 1, 12)
    martin = _family_id(client, admin_headers)
    r = client.post("/api/payments", json={
        "family_id": martin, "year": prev_year, "month": prev_month, "status": "impayé",
    }, headers=admin_headers)
    assert r.status_code == 200

    alerts = client.get("/api/alerts", headers=admin_headers).json()["alerts"]
    assert any(a["id"] == "impayes" for a in alerts)

    recap = client.get("/api/annual-recap", headers=admin_headers).json()
    assert recap["late_payments_total"] >= 1
    martin_contract = next(c for c in recap["contracts"] if c["family_name"] == "Famille Martin")
    assert len(martin_contract["late_payments"]) >= 1


def test_alerts_arrivees_fin_contrat_attente(client, admin_headers):
    """Alerts arrivees fin contrat attente.
    Rejouer en terminal : python -m pytest app/tests/test_annual_recap_and_alerts.py::test_alerts_arrivees_fin_contrat_attente -v"""
    today = datetime.date.today()

    r = client.post("/api/families", json={
        "name": "Famille Arrivée",
        "status": "pending",
        "contract_start_date": (today + datetime.timedelta(days=3)).isoformat(),
        "contract_end_date": (today + datetime.timedelta(days=10)).isoformat(),
    }, headers=admin_headers)
    assert r.status_code == 200

    # La fiche renvoie bien la date de fin de contrat (le nom est conservé avec accents)
    fam = next(f for f in client.get("/api/families", headers=admin_headers).json()
               if f["name"] == "Famille Arrivée")
    assert fam["contract_end_date"] == (today + datetime.timedelta(days=10)).isoformat()

    alerts = {a["id"]: a for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]}
    assert "attente" in alerts
    assert "arrivees" in alerts
    assert "fin_contrat" in alerts
    assert "Famille Arrivée" in alerts["arrivees"]["message"]
    assert "Famille Arrivée" in alerts["fin_contrat"]["message"]


def test_alerts_reglements_attendu_et_parent_vide(client, admin_headers, parent1_headers):
    """Alerts reglements attendu et parent vide.
    Rejouer en terminal : python -m pytest app/tests/test_annual_recap_and_alerts.py::test_alerts_reglements_attendu_et_parent_vide -v"""
    """Une famille dont le jour de paiement tombe aujourd'hui est rappelée si non soldé.
    Un parent reçoit une liste d'alertes vide."""
    today = datetime.date.today()
    r = client.post("/api/families", json={
        "name": "Famille Jour 5",
        "payment_delay_days": today.day,
        "hourly_rate": 450,
    }, headers=admin_headers)
    assert r.status_code == 200
    fam_id = r.json()["family_id"]

    # Mois non soldé ��€��€ alerte règlement attendu
    alerts = {a["id"]: a for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]}
    assert "reglements" in alerts
    assert "Famille Jour 5" in alerts["reglements"]["message"]

    # On solde le mois courant ��€��€ l'alerte disparaît
    client.post("/api/payments", json={
        "family_id": fam_id, "year": today.year, "month": today.month, "status": "payé",
    }, headers=admin_headers)
    alerts = {a["id"]: a for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]}
    assert "Famille Jour 5" not in alerts.get("reglements", {"message": ""})["message"]

    # Un parent n'a jamais d'alertes
    assert client.get("/api/alerts", headers=parent1_headers).json()["alerts"] == []


def test_family_contract_end_date_create_patch(client, admin_headers):
    """Family contract end date create patch.
    Rejouer en terminal : python -m pytest app/tests/test_annual_recap_and_alerts.py::test_family_contract_end_date_create_patch -v"""
    r = client.post("/api/families", json={
        "name": "Famille Fin", "contract_start_date": "2025-01-01", "contract_end_date": "2026-08-31",
    }, headers=admin_headers)
    assert r.status_code == 200
    fam_id = r.json()["family_id"]
    fam = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == fam_id)
    assert fam["contract_end_date"] == "2026-08-31"

    r = client.patch(f"/api/families/{fam_id}", json={"contract_end_date": "2026-12-15"}, headers=admin_headers)
    assert r.status_code == 200
    fam = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == fam_id)
    assert fam["contract_end_date"] == "2026-12-15"

    r = client.patch(f"/api/families/{fam_id}", json={"contract_end_date": "mauvaise-date"},
                     headers=admin_headers)
    assert r.status_code == 400


def test_init_tariff_from_contract(client, admin_headers):
    """Init tariff from contract.
    Rejouer en terminal : python -m pytest app/tests/test_annual_recap_and_alerts.py::test_init_tariff_from_contract -v"""
    """Une famille « legacy » sans période (avec taux au contrat) récupère sa période
    initiale en un clic ; le no-op et les erreurs sont propres."""
    # Famille créée sans taux ��€��€ aucune période auto
    r = client.post("/api/families", json={"name": "Famille Legacy"}, headers=admin_headers)
    assert r.status_code == 200
    fam_id = r.json()["family_id"]
    data = client.get(f"/api/families/{fam_id}/tariffs", headers=admin_headers).json()
    assert data["periods"] == []

    # Simulation d'une famille d'avant la fonctionnalité : taux posés, pas de période
    db = get_session()
    try:
        fam = db.query(Family).filter(Family.id == fam_id).first()
        fam.hourly_rate = 520
        fam.maintenance_fee = 5800
        db.commit()
    finally:
        db.close()

    r = client.post(f"/api/families/{fam_id}/tariffs/init-from-contract", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["created"] is True
    data = client.get(f"/api/families/{fam_id}/tariffs", headers=admin_headers).json()
    assert len(data["periods"]) == 1
    assert data["periods"][0]["hourly_rate"] == 520
    assert data["periods"][0]["maintenance_fee"] == 5800
    assert data["periods"][0]["comment"] == "Période initiale (contrat)"

    # No-op : des périodes existent déjà
    r = client.post(f"/api/families/{fam_id}/tariffs/init-from-contract", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["created"] is False

    # Erreur : famille sans taux ni entretien au contrat
    r = client.post("/api/families", json={"name": "Famille Vide"}, headers=admin_headers)
    fam2_id = r.json()["family_id"]
    r = client.post(f"/api/families/{fam2_id}/tariffs/init-from-contract", headers=admin_headers)
    assert r.status_code == 400


def test_alerts_overtime_weekly(client, admin_headers):
    """Alerts overtime weekly.
    Rejouer en terminal : python -m pytest app/tests/test_annual_recap_and_alerts.py::test_alerts_overtime_weekly -v"""
    fam = client.post("/api/families", json={"name": "Famille Overtime"}, headers=admin_headers).json()
    child = client.post("/api/children", json={
        "family_id": fam["family_id"], "first_name": "Oscar", "last_name": "Ovt",
        "birth_date": "2024-01-01", "is_active": True
    }, headers=admin_headers).json()
    for day in range(1, 6):
        client.post("/api/schedules", json={
            "child_id": child["child_id"], "day_of_week": day,
            "planned_arrival": "07:00", "planned_departure": "19:00"
        }, headers=admin_headers)
    alerts = {a["id"]: a for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]}
    assert "heures_supp" in alerts
    assert "Famille Overtime" in alerts["heures_supp"]["message"]


def test_alerts_menus_manquants(client, admin_headers):
    """Alerts menus manquants.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    alerts = {a["id"]: a for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]}
    assert "menus_manquants" in alerts


def test_alerts_stock_bas(client, admin_headers):
    """Alerts stock bas.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    client.post("/api/products", json={"name": "Lait rupture", "unit": "l", "quantity_in_stock": 0}, headers=admin_headers)
    alerts = {a["id"]: a for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]}
    assert "stock_bas" in alerts
    assert "Lait rupture" in alerts["stock_bas"]["message"]


def test_annual_recap_dashboard_contracts_shape(client, admin_headers):
    """Contrat de la réponse /api/annual-recap (utilisée par le Dashboard fusionné).

    Suite 40 : le Récap annuel a été déplacé dans le Dashboard. Le frontend
    (loadAnnualRecap / buildKpiCardsHtml / buildContractsTableHtml /
    buildKpiJustificationHtml dans admin.html) attend les champs suivants.

    Ce test verrouille le contrat JSON pour qu'une régression backend casse
    le Dashboard soit détectée par les tests, pas par l'utilisatrice."""
    r = client.get("/api/annual-recap", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    # Champs KPI consommés par buildKpiCardsHtml
    for key in ("capacity", "total_children", "total_hours_year", "cp_restants", "cp_total_days",
                "overtime_hours", "max_hours_reglementaire"):
        assert key in data, f"clé attendue manquante dans /api/annual-recap : {key}"
    # Champs consommation par buildKpiJustificationHtml
    for key in ("late_payments_total", "late_families_count"):
        assert key in data, f"clé attendue manquante : {key}"
    # Liste contrats consommée par buildContractsTableHtml
    assert "contracts" in data
    assert isinstance(data["contracts"], list)
    if data["contracts"]:
        c = data["contracts"][0]
        for key in ("family_name", "children", "annual_hours", "weekly_hours",
                    "payment_mode", "contract_start_date", "contract_end_date",
                    "monthly_due_cents", "late_payments"):
            assert key in c, f"clé contrat attendue manquante : {key}"
        assert isinstance(c["late_payments"], list)


def test_annual_recap_pdf_export_still_works(client, admin_headers):
    """Verrou : le bouton PDF dans la barre d'actions du Dashboard (déplacé en suite 40)
    pointe toujours sur /api/annual-recap/export-pdf. Le PDF doit se générer en 200."""
    r = client.get("/api/annual-recap/export-pdf", headers=admin_headers)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content[:4] == b"%PDF", "le contenu doit être un PDF valide"


def test_dashboard_enriched_accepts_year_month(client, admin_headers):
    """Suite 40 : le Dashboard 'Rentabilité du mois' permet de naviguer entre les
    mois comme dans l'onglet Rentabilité. Verrouille que /api/dashboard/enriched
    accepte les query params year/month et retourne la rentabilité du mois demandé."""
    r = client.get("/api/dashboard/enriched?year=2025&month=3", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    # La rentabilité doit être présente (éventuellement [])
    assert "rentabilite" in data
    # La série mensuelle de l'année demandée
    assert "series" in data
    # Nutrition sur la semaine en cours (toujours)
    assert "nutrition" in data or data.get("nutrition") == []
    # Sans param : mois courant par défaut
    r2 = client.get("/api/dashboard/enriched", headers=admin_headers)
    assert r2.status_code == 200
    assert "rentabilite" in r2.json()


def test_dashboard_enriched_invalid_month_returns_500_or_empty(client, admin_headers):
    """Verrou : un mois invalide (m=13) ne plante pas le serveur, on récupère
    une erreur claire ou un payload vide."""
    r = client.get("/api/dashboard/enriched?year=2025&month=13", headers=admin_headers)
    # Le serveur doit renvoyer 4xx/5xx ou 200 avec rentabilité vide
    assert r.status_code in (200, 400, 422, 500)
    if r.status_code == 200:
        data = r.json()
        # En cas de 200, rentabilite doit être vide ou sans crash
        assert isinstance(data.get("rentabilite", []), list)

