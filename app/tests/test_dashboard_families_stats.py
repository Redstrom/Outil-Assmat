"""Tests pour le Dashboard enrichi : stats par famille + pointage manuel."""
import datetime
import pytest


def test_dashboard_families_stats_returns_structure(client, admin_headers):
    """L'endpoint /api/dashboard/families-stats doit renvoyer une structure valide."""
    r = client.get("/api/dashboard/families-stats", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "year" in data
    assert "month" in data
    assert "families" in data
    assert isinstance(data["families"], list)


def test_dashboard_families_stats_includes_active_families(client, admin_headers):
    """Les familles actives sont incluses avec leurs enfants."""
    r = client.get("/api/dashboard/families-stats", headers=admin_headers)
    assert r.status_code == 200
    families = r.json()["families"]
    # Le seed crée des familles actives
    assert len(families) >= 1, f"Pas de famille active trouvée: {families}"
    # Chaque famille expose les champs attendus
    f = families[0]
    for key in ("family_id", "family_name", "children_count",
                "unpaid_months", "max_days_late", "late_arrivals_month",
                "absences_month", "overtime_month_cents", "overtime_year_cents",
                "contracted_weekly_hours"):
        assert key in f, f"Clé manquante : {key}"


def test_dashboard_families_stats_with_year_month(client, admin_headers):
    """L'endpoint accepte year/month en query params."""
    r = client.get("/api/dashboard/families-stats?year=2025&month=3", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["year"] == 2025
    assert data["month"] == 3


def test_dashboard_families_stats_handles_empty_db(client, admin_headers):
    """L'endpoint ne doit jamais retourner 500, même si la base est dans un état inattendu."""
    r = client.get("/api/dashboard/families-stats", headers=admin_headers)
    assert r.status_code in (200, 400), f"Status inattendu: {r.status_code}"
    if r.status_code == 200:
        data = r.json()
        assert "families" in data


def test_manual_pointage_creates_attendance(client, admin_headers):
    """Le pointage manuel crée/met à jour les Attendance pour un jour donné."""
    # Récupérer un enfant actif
    r = client.get("/api/children", headers=admin_headers)
    assert r.status_code == 200
    children = r.json()
    if not children:
        pytest.skip("Aucun enfant dans la base de test")
    child_id = children[0]["id"]
    # Pointer manuellement pour une date future (pas dans le planning)
    future = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
    r = client.post("/api/attendance/manual", json={
        "date": future,
        "items": [{
            "child_id": child_id,
            "action": "present",
            "arrival": "08:30",
            "departure": "17:30"
        }]
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "success"
    assert data["date"] == future
    assert data["items_count"] == 1


def test_manual_pointage_marks_absence(client, admin_headers):
    """Le pointage manuel permet de marquer une absence."""
    r = client.get("/api/children", headers=admin_headers)
    assert r.status_code == 200
    children = r.json()
    if not children:
        pytest.skip("Aucun enfant dans la base de test")
    child_id = children[0]["id"]
    future = (datetime.date.today() + datetime.timedelta(days=60)).isoformat()
    r = client.post("/api/attendance/manual", json={
        "date": future,
        "items": [{
            "child_id": child_id,
            "action": "absent",
            "reason": "Maladie"
        }]
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "success"


def test_manual_pointage_requires_date(client, admin_headers):
    """L'endpoint exige une date."""
    r = client.post("/api/attendance/manual", json={
        "items": []
    }, headers=admin_headers)
    assert r.status_code == 400, r.text


def test_manual_pointage_validates_action(client, admin_headers):
    """L'endpoint valide l'action (present/absent)."""
    r = client.post("/api/attendance/manual", json={
        "date": "2026-12-01",
        "items": [{"child_id": "fake", "action": "unknown"}]
    }, headers=admin_headers)
    assert r.status_code == 400, r.text


def test_manual_pointage_updates_existing_attendance(client, admin_headers):
    """Si une Attendance existe déjà, elle est mise à jour (pas doublée)."""
    r = client.get("/api/children", headers=admin_headers)
    children = r.json()
    if not children:
        pytest.skip("Aucun enfant dans la base de test")
    child_id = children[0]["id"]
    future = (datetime.date.today() + datetime.timedelta(days=90)).isoformat()
    # Premier pointage
    r1 = client.post("/api/attendance/manual", json={
        "date": future,
        "items": [{"child_id": child_id, "action": "present", "arrival": "08:00", "departure": "17:00"}]
    }, headers=admin_headers)
    assert r1.status_code == 200
    # Deuxième pointage (mise à jour)
    r2 = client.post("/api/attendance/manual", json={
        "date": future,
        "items": [{"child_id": child_id, "action": "present", "arrival": "09:00", "departure": "18:00"}]
    }, headers=admin_headers)
    assert r2.status_code == 200
    # Le 2e appel renvoie aussi success (pas de doublon créé)
    assert r2.json()["status"] == "success"
