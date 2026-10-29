"""
Tests critiques de la séparation Admin / Parent (cahier des charges).
Objectif : un parent ne doit JAMAIS voir les données d'une autre famille,
même en manipulant les URLs (AUTH-02), et ne voit jamais les coûts internes,
le stock ou les recettes (COST-04, FOOD-04). Le parent est en lecture seule
(sauf changement de son propre mot de passe).
"""
import datetime

from conftest import login


def test_parent_children_limited_to_own_family(client, parent1_headers):
    """Parent children limited to own family.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/children", headers=parent1_headers)
    assert response.status_code == 200
    children = response.json()
    assert len(children) == 1
    assert children[0]["first_name"] == "Léo"
    assert children[0]["family_name"] == "Famille Martin"

def test_parent2_sees_only_his_family(client, parent2_headers):
    """Parent2 sees only his family.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/children", headers=parent2_headers)
    assert response.status_code == 200
    children = response.json()
    assert len(children) == 1
    assert children[0]["first_name"] == "Chloé"

def test_parent_families_limited_to_own(client, parent1_headers):
    """Parent families limited to own.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/families", headers=parent1_headers)
    assert response.status_code == 200
    families = response.json()
    assert len(families) == 1
    assert families[0]["name"] == "Famille Martin"

def test_parent_dashboard_scoped_to_own_family(client, parent1_headers):
    """Parent dashboard scoped to own family.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/dashboard", headers=parent1_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total_families"] == 1
    assert data["total_children"] == 1

def test_parent_cannot_read_other_family_schedule(client, parent1_headers):
    """Parent cannot read other family schedule.
    Test technique : verifier l'isolation par workspace/famille."""

    admin, _ = login(client, "assistante@outil.local", "admin123")
    children = client.get("/api/children", headers=admin).json()
    other_child = next(c for c in children if c["first_name"] == "Chloé")

    response = client.get(f"/api/schedules/{other_child['id']}", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_cannot_read_other_family_schedule(client, parent1_headers):
    """Parent cannot read other family schedule.
    Test technique : verifier l'isolation par workspace/famille."""

    admin, _ = login(client, "assistante@outil.local", "admin123")
    children = client.get("/api/children", headers=admin).json()
    other_child = next(c for c in children if c["first_name"] == "Chloé")

    response = client.get(f"/api/schedules/{other_child['id']}", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_can_read_own_child_schedule(client, parent1_headers):
    """Parent can read own child schedule.
    Test technique : verifier l'isolation par workspace/famille."""

    admin, _ = login(client, "assistante@outil.local", "admin123")
    children = client.get("/api/children", headers=admin).json()
    own_child = next(c for c in children if c["first_name"] == "Léo")

    response = client.get(f"/api/schedules/{own_child['id']}", headers=parent1_headers)
    assert response.status_code == 200
    assert response.json()

def test_parent_cannot_read_other_family_monthly_report(client, parent1_headers):
    """Parent cannot read other family monthly report.
    Test technique : verifier l'isolation par workspace/famille."""

    admin, _ = login(client, "assistante@outil.local", "admin123")
    families = client.get("/api/families", headers=admin).json()
    other_family = next(f for f in families if f["name"] == "Famille Dubois")

    response = client.get(f"/api/reports/monthly/2026/7/{other_family['id']}", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_cannot_read_other_family_monthly_report(client, parent1_headers):
    """Parent cannot read other family monthly report.
    Test technique : verifier l'isolation par workspace/famille."""

    admin, _ = login(client, "assistante@outil.local", "admin123")
    families = client.get("/api/families", headers=admin).json()
    other_family = next(f for f in families if f["name"] == "Famille Dubois")

    response = client.get(f"/api/reports/monthly/2026/7/{other_family['id']}", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_can_read_own_family_monthly_report(client, parent1_headers):
    """Parent can read own family monthly report.
    Test technique : verifier l'isolation par workspace/famille."""

    _, data = login(client, "jean.martin@example.com", "TempPass123!")
    today = datetime.date.today()
    response = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{data['family_id']}", headers=parent1_headers)
    assert response.status_code == 200
    report = response.json()
    assert report["children"]
    assert report["children"][0]["total_hours"] > 0

def test_parent_never_sees_products_stock(client, parent1_headers):
    """Parent never sees products stock.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/products", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_never_sees_products_stock(client, parent1_headers):
    """Parent never sees products stock.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/products", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_never_sees_recipes_costs(client, parent1_headers):
    """Parent never sees recipes costs.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/recipes", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_never_sees_kpis_costs(client, parent1_headers):
    """Parent never sees kpis costs.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/kpis", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_never_sees_kpis_costs(client, parent1_headers):
    """Parent never sees kpis costs.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/kpis", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_never_sees_internal_config(client, parent1_headers):
    """Parent never sees internal config.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/config", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_never_sees_internal_config(client, parent1_headers):
    """Parent never sees internal config.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/config", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_never_lists_users(client, parent1_headers):
    """Parent never lists users.
    Test technique : verifier l'isolation par workspace/famille."""

    response = client.get("/api/users", headers=parent1_headers)
    assert response.status_code == 403

def test_parent_cannot_write_attendance(client, parent1_headers):
    """Parent cannot write attendance.
    Test technique : verifier l'isolation par workspace/famille."""

    admin, _ = login(client, "assistante@outil.local", "admin123")
    children = client.get("/api/children", headers=admin).json()
    child = next(c for c in children if c["first_name"] == "Léo")

    r = client.post("/api/attendance/check-in", json={"child_id": child["id"], "check_in": "08:00"},
                    headers=parent1_headers)
    assert r.status_code == 403

    r = client.post("/api/attendance/check-out", json={"child_id": child["id"], "check_out": "17:00"},
                    headers=parent1_headers)
    assert r.status_code == 403

    r = client.post("/api/attendance/absence", json={"child_id": child["id"], "absence_reason": "maladie"},
                    headers=parent1_headers)
    assert r.status_code == 403

def test_parent_cannot_create_child(client, parent1_headers):
    """Parent cannot create child.
    Test technique : verifier l'isolation par workspace/famille."""

    _, data = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.post(
        "/api/children",
        json={"family_id": data["family_id"], "first_name": "Test", "last_name": "Test",
              "birth_date": "2025-01-01", "allergies": [], "preferences": []},
        headers=parent1_headers,
    )
    assert r.status_code == 403

def test_parent_cannot_update_schedule(client, parent1_headers):
    """Parent cannot update schedule.
    Test technique : verifier l'isolation par workspace/famille."""

    admin, _ = login(client, "assistante@outil.local", "admin123")
    children = client.get("/api/children", headers=admin).json()
    child = next(c for c in children if c["first_name"] == "Léo")

    r = client.post(
        "/api/schedules",
        json={"child_id": child["id"], "day_of_week": 1, "planned_arrival": "09:00", "planned_departure": "18:00"},
        headers=parent1_headers,
    )
    assert r.status_code == 403

def test_parent_cannot_reset_password(client, parent1_headers):
    """Parent cannot reset password.
    Test technique : verifier l'isolation par workspace/famille."""

    r = client.post("/api/account/reset-password?email=sarah.dubois@example.com", headers=parent1_headers)
    assert r.status_code == 403

def test_pages_served_but_security_by_api(client, parent1_headers, admin_headers):
    """Pages served but security by api.
    Test technique : verifier l'isolation par workspace/famille."""

    r = client.get("/admin", headers=parent1_headers)
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]

    r = client.get("/parent", headers=admin_headers)
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]

    # Le parent ne peut pas lire les données admin même depuis la page admin
    r = client.get("/api/users", headers=parent1_headers)
    assert r.status_code == 403

def test_pages_served_but_security_by_api(client, parent1_headers, admin_headers):
    """Pages served but security by api.
    Test technique : verifier l'isolation par workspace/famille."""

    r = client.get("/admin", headers=parent1_headers)
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]

    r = client.get("/parent", headers=admin_headers)
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]

    # Le parent ne peut pas lire les données admin même depuis la page admin
    r = client.get("/api/users", headers=parent1_headers)
    assert r.status_code == 403

def test_parent_can_change_own_password(client, parent1_headers):
    """Parent can change own password.
    Test technique : verifier l'isolation par workspace/famille."""

    r = client.post(
        "/api/account/change-password",
        json={"old_password": "TempPass123!", "new_password": "MonNouveauMdp123!"},
        headers=parent1_headers,
    )
    assert r.status_code == 200

    # Ancien mot de passe invalide, nouveau valide
    r = client.post("/auth/login", json={"email": "jean.martin@example.com", "password": "TempPass123!"})
    assert r.status_code == 401
    r = client.post("/auth/login", json={"email": "jean.martin@example.com", "password": "MonNouveauMdp123!"})
    assert r.status_code == 200
