"""
Tests du dossier famille élargi :
- Périodes tarifaires (historique des taux avec applicabilité)
- Vue d'ensemble des règlements (mois avec événements)
- Documents du dossier (GED) avec contrôle d'accès
- Carnet de correspondance (5 parties)
- Activités prévues (préremplissage du carnet)
- Menus de la semaine (consommation du stock)
"""
import io
import datetime

from conftest import login
from database import get_session, WeeklyMenu


def _family_id(client, headers, name="Famille Martin"):
    families = client.get("/api/families", headers=headers).json()
    return next(f["id"] for f in families if f["name"] == name)


def _child_of(client, headers, family_id):
    children = client.get("/api/children", headers=headers).json()
    return next(c for c in children if c["family_id"] == family_id)


def test_tariff_periods_lifecycle(client, admin_headers):
    """Tariff periods lifecycle.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    fam_id = _family_id(client, admin_headers)
    fam = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == fam_id)
    assert fam["has_tariffs"] is False

    r = client.post(f"/api/families/{fam_id}/tariffs",
                    json={"start_date": "2024-01-01", "hourly_rate": 450, "maintenance_fee": 5000},
                    headers=admin_headers)
    assert r.status_code == 200

    r = client.post(f"/api/families/{fam_id}/tariffs",
                    json={"start_date": "2026-01-01", "hourly_rate": 480, "maintenance_fee": 5500},
                    headers=admin_headers)
    assert r.status_code == 200

    data = client.get(f"/api/families/{fam_id}/tariffs", headers=admin_headers).json()
    assert len(data["periods"]) == 2
    assert data["current"]["hourly_rate"] == 480
    assert data["current"]["maintenance_fee"] == 5500

    # /api/families reflète la période applicable aujourd'hui
    fam = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == fam_id)
    assert fam["hourly_rate"] == 480
    assert fam["maintenance_fee"] == 5500
    assert fam["has_tariffs"] is True

    # Validations
    r = client.post(f"/api/families/{fam_id}/tariffs",
                    json={"start_date": "pas-une-date", "hourly_rate": 450, "maintenance_fee": 5000},
                    headers=admin_headers)
    assert r.status_code == 400
    r = client.post(f"/api/families/{fam_id}/tariffs",
                    json={"start_date": "2026-02-01", "hourly_rate": -1, "maintenance_fee": 5000},
                    headers=admin_headers)
    assert r.status_code == 400


def test_tariffs_parent_own_family_only(client, admin_headers, parent1_headers):
    """Tariffs parent own family only.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    martin = _family_id(client, admin_headers)
    dubois = _family_id(client, admin_headers, "Famille Dubois")

    r = client.get(f"/api/families/{martin}/tariffs", headers=parent1_headers)
    assert r.status_code == 200
    r = client.get(f"/api/families/{dubois}/tariffs", headers=parent1_headers)
    assert r.status_code == 403
    r = client.post(f"/api/families/{martin}/tariffs",
                    json={"start_date": "2026-01-01", "hourly_rate": 480, "maintenance_fee": 5500},
                    headers=parent1_headers)
    assert r.status_code == 403


def test_tariff_auto_initial_period_and_avenant(client, admin_headers):
    """Tariff auto initial period and avenant.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    """La création de famille crée la ligne « Période initiale (contrat) » par défaut ;
    un avenant (modification du taux) crée automatiquement une nouvelle période."""
    r = client.post("/api/families", json={
        "name": "Famille Avenant",
        "contract_start_date": "2025-09-01",
        "hourly_rate": 520,
        "maintenance_fee": 5800,
    }, headers=admin_headers)
    assert r.status_code == 200
    fam_id = r.json()["family_id"]

    fam = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == fam_id)
    assert fam["has_tariffs"] is True

    data = client.get(f"/api/families/{fam_id}/tariffs", headers=admin_headers).json()
    assert len(data["periods"]) == 1
    assert data["periods"][0]["comment"] == "Période initiale (contrat)"

    # Avenant : modification du taux horaire ��€��€ nouvelle période automatique
    r = client.patch(f"/api/families/{fam_id}", json={"hourly_rate": 560}, headers=admin_headers)
    assert r.status_code == 200
    data = client.get(f"/api/families/{fam_id}/tariffs", headers=admin_headers).json()
    assert len(data["periods"]) == 2
    assert data["periods"][0]["hourly_rate"] == 560  # la plus récente en premier
    assert data["periods"][0]["comment"] == "Avenant (modification du contrat)"

    # PATCH sans changement de taux ��€��€ pas de nouvelle période
    r = client.patch(f"/api/families/{fam_id}", json={"hourly_rate": 560}, headers=admin_headers)
    data = client.get(f"/api/families/{fam_id}/tariffs", headers=admin_headers).json()
    assert len(data["periods"]) == 2

    # La période initiale ne peut pas être supprimée ; l'avenant oui
    initial = data["periods"][-1]
    avenant = data["periods"][0]
    r = client.delete(f"/api/families/{fam_id}/tariffs/{initial['id']}", headers=admin_headers)
    assert r.status_code == 400
    r = client.delete(f"/api/families/{fam_id}/tariffs/{avenant['id']}", headers=admin_headers)
    assert r.status_code == 200
    data = client.get(f"/api/families/{fam_id}/tariffs", headers=admin_headers).json()
    assert len(data["periods"]) == 1
    assert data["periods"][0]["comment"] == "Période initiale (contrat)"


def test_rentabilite_and_maintenance_override(client, admin_headers):
    """Rentabilite and maintenance override.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    martin = _family_id(client, admin_headers)
    today = datetime.date.today()

    # Créer un enfant de test propre (sans données de démo)
    r = client.post("/api/children", json={
        "family_id": martin, "first_name": "Test", "last_name": "Override",
        "birth_date": "2023-01-01"
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    child_id = r.json().get("child_id") or r.json().get("id")

    # Période tarifaire : 4,50 ��€š�/h, entretien 5,00 ��€š�/jour, repas 3,50 ��€š�/jour
    client.post(f"/api/families/{martin}/tariffs",
                json={"start_date": "2026-01-01", "hourly_rate": 450, "maintenance_fee": 500, "meal_fee": 350},
                headers=admin_headers)
    client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": today.isoformat(), "check_in": "08:00", "check_out": "12:00"
    }, headers=admin_headers)

    data = client.get(f"/api/rentabilite?year={today.year}&month={today.month}", headers=admin_headers).json()
    row = next(r for r in data["rows"] if r["child_id"] == child_id)
    assert row["days_present"] >= 1
    assert row["real_hours"] >= 4.0
    # revenue = heures réelles à 450
    assert row["revenue_cents"] == round(row["real_hours"] * 450)
    assert row["profit_cents"] == row["revenue_cents"] - row["consumption_cents"] - row.get("amortization_cents", 0)
    before = row["consumption_cents"]

    # Frais d'entretien particuliers sur une journée (override)
    r = client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": today.isoformat(),
        "check_in": "08:00", "check_out": "12:00", "maintenance_fee_cents": 900
    }, headers=admin_headers)
    assert r.status_code == 200
    day = client.get(f"/api/attendance/day?child_id={child_id}&date={today.isoformat()}",
                     headers=admin_headers).json()
    assert day["maintenance_fee_cents"] == 900
    hist = client.get(f"/api/attendance/history/{child_id}?year={today.year}&month={today.month}",
                      headers=admin_headers).json()
    hday = next(d for d in hist["days"] if d["date"] == today.isoformat())
    assert hday["maintenance_fee_cents"] == 900

    # La rentabilité prend en compte l'override (900 remplace l'entretien barème 300 ��€��€ +600)
    data = client.get(f"/api/rentabilite?year={today.year}&month={today.month}", headers=admin_headers).json()
    row = next(r for r in data["rows"] if r["child_id"] == child_id)
    assert row["maintenance_override_days"] >= 1
    assert row["consumption_cents"] - before == 600  # écart override (900 vs 300)

    # Parent : pas accès à la rentabilité
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    assert client.get(f"/api/rentabilite?year={today.year}&month={today.month}", headers=parent1[0]).status_code == 403

    # Supprimer l'enfant de test
    client.delete(f"/api/children/{child_id}", headers=admin_headers)


def test_rentabilite_year_and_assets(client, admin_headers):
    """Rentabilite year and assets.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    martin = _family_id(client, admin_headers)
    child = _child_of(client, admin_headers, martin)
    today = datetime.date.today()

    # Une immobilisation : lit-bébé 1200 ��€š� sur 5 ans (amorti 240 ��€š�/an, ~4,62 ��€š�/semaine)
    r = client.post("/api/assets", json={
        "name": "Lit bébé", "cost_cents": 120000,
        "acquisition_date": f"{today.year}-01-01", "useful_life_years": 5, "notes": "chambre 2"
    }, headers=admin_headers)
    assert r.status_code == 200
    asset_id = r.json()["asset_id"]

    assets = client.get("/api/assets", headers=admin_headers).json()
    a = next(x for x in assets["assets"] if x["id"] == asset_id)
    assert a["annual_cents"] == 24000
    assert abs(a["weekly_cents"] - 461) <= 1  # 24000/52 ��€��œ 461,54

    # Année complète : série mensuelle par enfant
    data = client.get(f"/api/rentabilite?year={today.year}&month=1&mode=year", headers=admin_headers).json()
    assert data["mode"] == "year"
    assert len(data["series"]) >= 1
    series = next(s for s in data["series"] if s["child_id"] == child["id"])
    assert len(series["points"]) == 12
    row = next(r for r in data["rows"] if r["child_id"] == child["id"])
    assert row["amortization_cents"] >= 0
    assert row["profit_cents"] == row["revenue_cents"] - row["consumption_cents"] - row["amortization_cents"]
    # La somme des profits mensuels ��€��œ le profit annuel (parts amorti incluses)
    assert abs(sum(p["profit_cents"] for p in series["points"]) - row["profit_cents"]) <= 2
    # L'entretien de la période couvre l'amortissement hebdo (lit bébé + actifs de démo)
    weekly_total = sum(x["weekly_cents"] for x in assets["assets"] if not x.get("archived"))
    assert abs(data["amortization"]["total_weekly_cents"] - weekly_total) <= 1

    # Suppression de l'immobilisation
    assert client.delete(f"/api/assets/{asset_id}", headers=admin_headers).status_code == 200
    assets = client.get("/api/assets", headers=admin_headers).json()
    assert not any(x["id"] == asset_id for x in assets["assets"])


def test_assets_monthly_and_daily_details(client, admin_headers):
    """Assets monthly and daily details.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    martin = _family_id(client, admin_headers)
    child = _child_of(client, admin_headers, martin)
    today = datetime.date.today()

    client.post(f"/api/families/{martin}/tariffs",
                json={"start_date": "2026-01-01", "hourly_rate": 450, "maintenance_fee": 500, "meal_fee": 350},
                headers=admin_headers)

    # Immobilisation en mois : 1200 ��€š� amortis sur le coût total, durée 10 mois
    r = client.post("/api/assets", json={
        "name": "Table", "cost_cents": 120000,
        "acquisition_date": "2026-01-01", "useful_life_months": 10
    }, headers=admin_headers)
    assert r.status_code == 200
    asset_id = r.json()["asset_id"]
    assets = client.get("/api/assets", headers=admin_headers).json()
    a = next(x for x in assets["assets"] if x["id"] == asset_id)
    assert a["useful_life_months"] == 10
    assert a["useful_life_years"] == 1
    assert a["annual_cents"] == 144000           # 1200/10 mois à 12 = 1440 ��€š�/an
    assert a["fully_amortized"] is False

    # PATCH durée
    assert client.patch(f"/api/assets/{asset_id}", json={"useful_life_months": 20}, headers=admin_headers).status_code == 200
    a = next(x for x in client.get("/api/assets", headers=admin_headers).json()["assets"] if x["id"] == asset_id)
    assert a["useful_life_months"] == 20

    # Archivage manuel (visible en défaut, caché avec include_archived=false)
    assert client.patch(f"/api/assets/{asset_id}", json={"archived": True}, headers=admin_headers).status_code == 200
    a = next(x for x in client.get("/api/assets", headers=admin_headers).json()["assets"] if x["id"] == asset_id)
    assert a["archived"] is True and a["archived_manually"] is True
    hidden = client.get("/api/assets?include_archived=false", headers=admin_headers).json()
    assert not any(x["id"] == asset_id for x in hidden["assets"])

    # Détail journalier du mois courant
    workday = today
    if workday.isoweekday() > 5:
        workday = workday - datetime.timedelta(days=workday.isoweekday() - 5)
        if workday.month != today.month:
            workday = today.replace(day=1)
            while workday.isoweekday() > 5:
                workday += datetime.timedelta(days=1)
    client.post("/api/attendance/regularize", json={
        "child_id": child["id"], "date": workday.isoformat(), "check_in": "08:00", "check_out": "12:00"
    }, headers=admin_headers)
    r = client.get(f"/api/rentabilite/daily?year={today.year}&month={today.month}", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    c = next(x for x in data["children"] if x["child_id"] == child["id"])
    d = next(x for x in c["days"] if x["date"] == workday.isoformat())
    assert d["status"] == "present"
    assert d["real_hours"] == 4.0
    assert d["check_in"] == "08:00" and d["check_out"] == "12:00"
    assert d["meal_fee_cents"] == 350 and d["entretien_cents"] == 300
    assert d["consumption_cents"] == 650
    assert d["revenue_cents"] == round(d["real_hours"] * c["hourly_rate_cents"])
    assert d["amortization_cents"] >= 0
    for x in c["days"]:
        if x["status"] == "weekend":
            assert x["real_hours"] == 0

    # Parent : pas d'accès au détail journalier
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    assert client.get(f"/api/rentabilite/daily?year={today.year}&month={today.month}", headers=parent1[0]).status_code == 403

    assert client.delete(f"/api/assets/{asset_id}", headers=admin_headers).status_code == 200


def test_general_activities_and_agenda(client, admin_headers):
    """General activities and agenda.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    # Quotidienne sur 3 jours
    r = client.post("/api/general-activities", json={
        "title": "Stage musique", "start_date": "2026-02-02", "end_date": "2026-02-04",
        "recurrence": "daily", "start_time": "09:00", "end_time": "11:00", "color": "#f59e0b"
    }, headers=admin_headers)
    assert r.status_code == 200
    stage_id = r.json()["activity_id"]

    # Hebdomadaire : les lundis entre le 05 et le 19 janvier 2026
    r = client.post("/api/general-activities", json={
        "title": "Piscine", "start_date": "2026-01-05", "end_date": "2026-01-19",
        "recurrence": "weekly"
    }, headers=admin_headers)
    assert r.status_code == 200
    piscine_id = r.json()["activity_id"]

    # Ponctuelle
    r = client.post("/api/general-activities", json={
        "title": "Spectacle", "start_date": "2026-03-10", "end_date": "2026-03-10",
        "recurrence": "once"
    }, headers=admin_headers)
    assert r.status_code == 200

    # Validation : fin avant début, récurrence inconnue
    assert client.post("/api/general-activities", json={
        "title": "X", "start_date": "2026-04-10", "end_date": "2026-04-01"
    }, headers=admin_headers).status_code == 400
    assert client.post("/api/general-activities", json={
        "title": "X", "start_date": "2026-04-10", "end_date": "2026-04-10",
        "recurrence": "mensuel"
    }, headers=admin_headers).status_code == 400

    # Agenda janvier : la piscine revient chaque lundi (5, 12, 19), pas le stage (février)
    ev = client.get("/api/general-activities/events?start=2026-01-01&end=2026-01-31", headers=admin_headers).json()
    piscine_days = [e["date"] for e in ev["events"] if e["activity_id"] == piscine_id]
    assert piscine_days == ["2026-01-05", "2026-01-12", "2026-01-19"]

    # Agenda février : le stage couvre les 3 jours ; semaine du 9 ��€��€ le stage seulement
    ev = client.get("/api/general-activities/events?start=2026-02-01&end=2026-02-28", headers=admin_headers).json()
    stage_days = [e["date"] for e in ev["events"] if e["activity_id"] == stage_id]
    assert stage_days == ["2026-02-02", "2026-02-03", "2026-02-04"]
    assert ev["events"][0]["start_time"] == "09:00"
    assert ev["events"][0]["color"] == "#f59e0b"
    ev = client.get("/api/general-activities/events?start=2026-02-02&end=2026-02-06", headers=admin_headers).json()
    assert [e["activity_id"] for e in ev["events"]] == [stage_id, stage_id, stage_id]

    # Liste + PATCH + suppression
    lst = client.get("/api/general-activities", headers=admin_headers).json()
    assert len(lst["activities"]) == 3
    assert client.patch(f"/api/general-activities/{stage_id}", json={"title": "Stage musique renforcé"}, headers=admin_headers).status_code == 200
    lst = client.get("/api/general-activities", headers=admin_headers).json()
    assert next(a for a in lst["activities"] if a["id"] == stage_id)["title"] == "Stage musique renforcé"
    assert client.delete(f"/api/general-activities/{stage_id}", headers=admin_headers).status_code == 200
    lst = client.get("/api/general-activities", headers=admin_headers).json()
    assert not any(a["id"] == stage_id for a in lst["activities"])

    # Parent : accès refusé (CRUD + agenda)
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    assert client.get("/api/general-activities/events?start=2026-01-01&end=2026-01-31", headers=parent1[0]).status_code == 403
    assert client.post("/api/general-activities", json={
        "title": "X", "start_date": "2026-01-01", "end_date": "2026-01-01"
    }, headers=parent1[0]).status_code == 403

    assert client.delete(f"/api/general-activities/{piscine_id}", headers=admin_headers).status_code == 200


def test_payments_overview(client, admin_headers):
    """Payments overview.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    fam_id = _family_id(client, admin_headers)
    r = client.get(f"/api/payments/overview?family_id={fam_id}&months=6", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert len(data["months"]) == 6
    assert all(m["status"] in ("impayé", "partiel", "payé") for m in data["months"])

    today = datetime.date.today()
    r = client.post("/api/payments",
                    json={"family_id": fam_id, "year": today.year, "month": today.month,
                          "status": "payé", "comment": "virement reçu"},
                    headers=admin_headers)
    assert r.status_code == 200

    data = client.get(f"/api/payments/overview?family_id={fam_id}&months=3", headers=admin_headers).json()
    assert data["months"][-1]["status"] == "payé"
    assert data["months"][-2]["status"] == "impayé"

    # Règlements : le parent lit sa famille (lecture seule), pas les autres
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get(f"/api/payments/overview?family_id={fam_id}&months=3", headers=parent1[0])
    assert r.status_code == 200
    assert r.json()["family_name"] == "Famille Martin"
    assert r.json()["months"][-1]["status"] == "payé"
    dubois = _family_id(client, admin_headers, "Famille Dubois")
    r = client.get(f"/api/payments/overview?family_id={dubois}&months=3", headers=parent1[0])
    assert r.status_code == 403


def test_documents_upload_list_download(client, admin_headers, parent1_headers, parent2_headers):
    """Documents upload list download.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    martin = _family_id(client, admin_headers)
    dubois = _family_id(client, admin_headers, "Famille Dubois")

    content = b"%PDF-1.4 fake contract"
    r = client.post(
        "/api/documents",
        data={"family_id": martin, "description": "Contrat signe"},
        files={"file": ("contrat.pdf", io.BytesIO(content), "application/pdf")},
        headers=admin_headers,
    )
    assert r.status_code == 200
    doc_id = r.json()["document_id"]

    docs = client.get(f"/api/documents?family_id={martin}", headers=admin_headers).json()
    assert len(docs) == 1
    assert docs[0]["filename"] == "contrat.pdf"
    assert docs[0]["description"] == "Contrat signe"
    assert docs[0]["shared"] is False

    # Non partagé (œil fermé) : le parent ne voit rien, ni ne peut télécharger
    r = client.get(f"/api/documents?family_id={martin}", headers=parent1_headers)
    assert r.status_code == 200
    assert r.json() == []
    r = client.get(f"/api/documents/{doc_id}/download", headers=parent1_headers)
    assert r.status_code == 403

    # L'admin ouvre l'œil (PATCH shared=true) ��€��€ le parent voit et télécharge
    r = client.patch(f"/api/documents/{doc_id}", json={"shared": True}, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["shared"] is True

    docs = client.get(f"/api/documents?family_id={martin}", headers=parent1_headers).json()
    assert len(docs) == 1
    assert docs[0]["shared"] is True
    r = client.get(f"/api/documents/{doc_id}/download", headers=parent1_headers)
    assert r.status_code == 200
    assert r.content == content

    # Un parent ne bascule pas l'œil
    r = client.patch(f"/api/documents/{doc_id}", json={"shared": False}, headers=parent1_headers)
    assert r.status_code == 403

    # Un autre parent n'a pas accès au document ni à la liste
    r = client.get(f"/api/documents/{doc_id}/download", headers=parent2_headers)
    assert r.status_code == 403
    r = client.get(f"/api/documents?family_id={martin}", headers=parent2_headers)
    assert r.status_code == 403


def test_daily_log_upsert_and_read(client, admin_headers, parent1_headers, parent2_headers):
    """Daily log upsert and read.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    martin = _family_id(client, admin_headers)
    child = _child_of(client, admin_headers, martin)
    other = _child_of(client, admin_headers, _family_id(client, admin_headers, "Famille Dubois"))
    today = datetime.date.today().isoformat()

    r = client.post("/api/daily-logs", json={
        "child_id": child["id"], "date": today,
        "sleep": "Sieste 13h-15h", "activity": "Peinture", "meals": "Puree epinards",
        "hygiene": "Change ok", "behavior": "Calme", "note": "Bonne journee"
    }, headers=admin_headers)
    assert r.status_code == 200

    r = client.get(f"/api/daily-logs?child_id={child['id']}&date={today}", headers=parent1_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["sleep"] == "Sieste 13h-15h"
    assert data["meals"] == "Puree epinards"

    # Un parent ne lit pas les carnets d'une autre famille
    r = client.get(f"/api/daily-logs?child_id={other['id']}&date={today}", headers=parent1_headers)
    assert r.status_code == 403

    # Un parent ne peut pas écrire
    r = client.post("/api/daily-logs", json={"child_id": child["id"], "date": today, "sleep": "x"},
                    headers=parent1_headers)
    assert r.status_code == 403

    # Calendrier carnet : GET month renvoie les jours du mois
    ym = today[:7]
    data = client.get(f"/api/daily-logs?child_id={child['id']}&month={ym}", headers=parent1_headers).json()
    assert data["month"] == ym
    assert any(d["date"] == today for d in data["days"])
    day = next(d for d in data["days"] if d["date"] == today)
    assert day["meals"] == "Puree epinards"
    # Mois invalide refusé
    r = client.get(f"/api/daily-logs?child_id={child['id']}&month=2026-13", headers=parent1_headers)
    assert r.status_code == 400


def test_activities_plan_and_read(client, admin_headers, parent1_headers):
    """Activities plan and read.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    martin = _family_id(client, admin_headers)
    today = datetime.date.today().isoformat()
    r = client.post("/api/activities",
                    json={"family_id": martin, "date": today, "description": "Sortie parc"},
                    headers=admin_headers)
    assert r.status_code == 200

    plans = client.get(f"/api/activities?family_id={martin}&date={today}", headers=admin_headers).json()
    assert len(plans) == 1
    assert plans[0]["description"] == "Sortie parc"

    plans = client.get(f"/api/activities?family_id={martin}&date={today}", headers=parent1_headers).json()
    assert len(plans) == 1


def test_regularize_past_date(client, admin_headers):
    """Regularize past date.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    martin = _family_id(client, admin_headers)
    child = _child_of(client, admin_headers, martin)
    past = (datetime.date.today() - datetime.timedelta(days=3)).isoformat()
    r = client.post("/api/attendance/regularize", json={
        "child_id": child["id"], "date": past, "check_in": "08:30", "check_out": "16:45"
    }, headers=admin_headers)
    assert r.status_code == 200

    year, month = past.split("-")[:2]
    hist = client.get(f"/api/attendance/history/{child['id']}?year={int(year)}&month={int(month)}",
                      headers=admin_headers).json()
    day = next(d for d in hist["days"] if d["date"] == past)
    assert day["check_in"] == "08:30"
    assert day["check_out"] == "16:45"

    r = client.post("/api/attendance/regularize",
                    json={"child_id": child["id"], "date": "pas-une-date", "check_in": "08:00"},
                    headers=admin_headers)
    assert r.status_code == 400


def test_meal_fee_and_workspace_default(client, admin_headers):
    """Meal fee and workspace default.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    fam_id = _family_id(client, admin_headers)

    # Défaut workspace vide au départ
    settings = client.get("/api/settings", headers=admin_headers).json()
    assert settings["default_meal_fee_cents"] is None

    # Parent : pas accès aux paramétrages hors famille
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    assert client.get("/api/settings", headers=parent1[0]).status_code == 403
    assert client.put("/api/settings", json={"default_meal_fee_cents": 350}, headers=parent1[0]).status_code == 403

    # Définir le défaut repas 3,50 ��€š�
    r = client.put("/api/settings", json={"default_meal_fee_cents": 350}, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["default_meal_fee_cents"] == 350

    # Période SANS repas renseigné ��€��€ effective = défaut workspace
    r = client.post(f"/api/families/{fam_id}/tariffs",
                    json={"start_date": "2026-01-01", "hourly_rate": 480, "maintenance_fee": 5500},
                    headers=admin_headers)
    assert r.status_code == 200
    data = client.get(f"/api/families/{fam_id}/tariffs", headers=admin_headers).json()
    assert data["default_meal_fee"] == 350
    assert data["current"]["meal_fee"] is None
    assert data["current"]["meal_fee_effective"] == 350

    # Période AVEC repas renseigné (4,00 ��€š�) ��€��€ prime sur le défaut
    r = client.post(f"/api/families/{fam_id}/tariffs",
                    json={"start_date": "2026-03-01", "hourly_rate": 490, "maintenance_fee": 5600, "meal_fee": 400},
                    headers=admin_headers)
    assert r.status_code == 200
    data = client.get(f"/api/families/{fam_id}/tariffs", headers=admin_headers).json()
    assert data["current"]["meal_fee"] == 400
    assert data["current"]["meal_fee_effective"] == 400

    # /api/families expose le repas applicable
    fam = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == fam_id)
    assert fam["meal_fee"] == 400

    # Montant négatif refusé
    r = client.put("/api/settings", json={"default_meal_fee_cents": -1}, headers=admin_headers)
    assert r.status_code == 400


def test_weekly_menu_and_apply_consumes_stock(client, admin_headers):
    """Weekly menu and apply consumes stock.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    today = datetime.date.today()
    iso = today.isocalendar()
    year, week = iso[0], iso[1]

    products = client.get("/api/products", headers=admin_headers).json()
    lait = next(p for p in products if p["name"] == "Lait infantile")
    cacao = next(p for p in products if p["id"] != lait["id"])

    # La démo planifie la semaine ISO courante : on repart d'une semaine vide
    db = get_session()
    db.query(WeeklyMenu).delete()
    db.commit()
    db.close()

    r = client.post("/api/menus", json={
        "year": year, "week": week,
        "entries": [
            {"day_of_week": 1, "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": cacao["id"], "amount": 30}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": cacao["id"], "amount": 10}]},
                {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": lait["id"], "amount": 50}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": cacao["id"], "amount": 10}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": lait["id"], "amount": 30}]},
            ]},
            {"day_of_week": 2, "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": cacao["id"], "amount": 10}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": cacao["id"], "amount": 10}]},
                {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": cacao["id"], "amount": 10}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": cacao["id"], "amount": 10}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": cacao["id"], "amount": 10}]},
            ]},
        ]
    }, headers=admin_headers)
    assert r.status_code == 200

    menu = client.get(f"/api/menus?year={year}&week={week}", headers=admin_headers).json()
    assert len(menu["entries"]) == 2
    # Les 5 repas sont normalisés (petit déjeuner, collation, déjeuner, goûter, dîner)
    assert [m["type"] for m in menu["entries"][0]["meals"]] == ["petit_dejeuner", "collation", "dejeuner", "gouter", "diner"]
    dejeuner = next(m for m in menu["entries"][0]["meals"] if m["type"] == "dejeuner")
    assert dejeuner["ingredients"][0]["product_name"] == "Lait infantile"

    # Pointage explicite de 2 enfants le lundi (le seed varie selon la date : on ne s'y fie pas)
    children = client.get("/api/children", headers=admin_headers).json()
    monday = datetime.date.fromisocalendar(year, week, 1)
    for c in children[:2]:
        client.post("/api/attendance/regularize", headers=admin_headers, json={
            "child_id": c["id"], "date": monday.isoformat(), "check_in": "08:00", "check_out": "17:00"
        })

    # Application du jour 1 uniquement (le jour 2 ne consomme rien)
    r = client.post(f"/api/menus/apply?year={year}&week={week}&day_of_week=1", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    print("APPLY_DATA", data)
    assert data["status"] == "success"

    consumed = data["consumed"]
    assert consumed.get("Lait infantile") == 160  # 2 enfants présents à (50+30)g = 160g

    # Parent : lecture seule
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get(f"/api/menus?year={year}&week={week}", headers=parent1[0])
    assert r.status_code == 200
    r = client.post("/api/menus", json={"year": year, "week": week, "entries": []}, headers=parent1[0])
    assert r.status_code == 403
    r = client.post(f"/api/menus/apply?year={year}&week={week}", headers=parent1[0])
    assert r.status_code == 403
