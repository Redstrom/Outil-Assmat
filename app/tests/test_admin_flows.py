"""
Tests de non-régression du parcours admin.
Vérifie que les fonctionnalités existantes continuent de fonctionner
après la fusion des backends.
"""
import datetime

from conftest import login


def test_dashboard_admin(client, admin_headers):
    """Dashboard admin.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_dashboard_admin -v"""

    response = client.get("/api/dashboard", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["total_families"] == 3
    assert data["total_children"] == 4
    today = datetime.date.today()
    if today.isoweekday() <= 5:
        assert data["expected_today"] > 0
    else:
        assert data["expected_today"] == 0
    assert "date" in data

def test_children_list_admin(client, admin_headers):
    """Children list admin.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_children_list_admin -v"""

    response = client.get("/api/children", headers=admin_headers)
    assert response.status_code == 200
    children = response.json()
    assert len(children) == 4
    child = children[0]
    # Champs attendus par les pages frontend (compatibilité non régression)
    for field in ("id", "family_id", "family_name", "first_name", "last_name",
                  "birth_date", "allergies", "preferences", "planned_hours",
                  "contract_start_date", "contract_end_date"):
        assert field in child

def test_families_list_admin(client, admin_headers):
    """Families list admin.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_families_list_admin -v"""

    response = client.get("/api/families", headers=admin_headers)
    assert response.status_code == 200
    families = response.json()
    assert len(families) == 3
    assert {f["name"] for f in families} == {"Famille Martin", "Famille Dubois", "Famille Lefebvre"}

def test_users_list_admin(client, admin_headers):
    """Users list admin.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_users_list_admin -v"""

    response = client.get("/api/users", headers=admin_headers)
    assert response.status_code == 200
    users = response.json()
    # admin + 3 parents
    assert len(users) == 4
    roles = {u["role"] for u in users}
    assert roles == {"admin", "parent"}

def test_products_admin(client, admin_headers):
    """Products admin.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_products_admin -v"""

    response = client.get("/api/products", headers=admin_headers)
    assert response.status_code == 200
    products = response.json()
    assert len(products) == 4
    # Le champ CMP (coûts internes) est bien renvoyé à l'admin
    assert "cmp_cents" in products[0]

def test_purchase_product_recomputes_cmp(client, admin_headers):
    """Purchase product recomputes cmp.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_purchase_product_recomputes_cmp -v"""

    before = client.get("/api/products", headers=admin_headers).json()
    lait = next(p for p in before if p["name"] == "Lait infantile")

    response = client.post(
        "/api/products/purchase",
        json={"name": "Lait infantile", "unit": "g", "quantity": 500, "purchase_price_cents": 10000,
              "labels": [], "allergens": []},
        headers=admin_headers,
    )
    assert response.status_code == 200
    data = response.json()
    # (200*15 + 10000) / 700 = 18.57
    assert data["new_stock"] == 700
    assert data["new_cmp_cents"] == 18.57

def test_purchase_product_recomputes_cmp(client, admin_headers):
    """Purchase product recomputes cmp.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_purchase_product_recomputes_cmp -v"""

    before = client.get("/api/products", headers=admin_headers).json()
    lait = next(p for p in before if p["name"] == "Lait infantile")

    response = client.post(
        "/api/products/purchase",
        json={"name": "Lait infantile", "unit": "g", "quantity": 500, "purchase_price_cents": 10000,
              "labels": [], "allergens": []},
        headers=admin_headers,
    )
    assert response.status_code == 200
    data = response.json()
    # (200*15 + 10000) / 700 = 18.57
    assert data["new_stock"] == 700
    assert data["new_cmp_cents"] == 18.57

def test_create_product_manual(client, admin_headers, parent1_headers):
    """Create product manual.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_create_product_manual -v"""

    r = client.post("/api/products", headers=admin_headers, json={
        "name": "Pommes Golden", "unit": "g", "labels": ["fruits"], "allergens": [],
    })
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "success"
    assert data["name"] == "Pommes Golden"
    assert data["unit"] == "g"
    assert data["quantity_in_stock"] == 0

    # Duplicata de nom refusé
    r2 = client.post("/api/products", headers=admin_headers, json={"name": "Pommes Golden", "unit": "g"})
    assert r2.status_code == 400

    # Nom vide / Nutri-Score invalide refusés ; unité inconnue ramenée à « unit » (comme l'achat)
    assert client.post("/api/products", headers=admin_headers, json={"name": "  ", "unit": "g"}).status_code == 400
    assert client.post("/api/products", headers=admin_headers, json={"name": "Test", "unit": "g", "nutriscore": "z"}).status_code == 400
    r_unit = client.post("/api/products", headers=admin_headers, json={"name": "Oeufs fermiers", "unit": "bidule"})
    assert r_unit.status_code == 200
    assert r_unit.json()["unit"] == "unit"

    # Un parent ne peut pas créer un produit
    r403 = client.post("/api/products", json={"name": "Interdit", "unit": "g"}, headers=parent1_headers)
    assert r403.status_code == 403

def test_recipes_admin(client, admin_headers):
    """Recipes admin.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_recipes_admin -v"""

    response = client.get("/api/recipes", headers=admin_headers)
    assert response.status_code == 200
    recipes = response.json()
    assert len(recipes) == 2
    assert "base_cost_cents" in recipes[0]

def test_kpis_admin(client, admin_headers):
    """Kpis admin.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_kpis_admin -v"""

    response = client.get("/api/kpis", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    for field in ("total_hours", "stock_value_euros", "estimated_revenue_euros",
                  "average_meal_cost_euros", "coverage_gap_status"):
        assert field in data

def test_config_admin(client, admin_headers):
    """Config admin.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_config_admin -v"""

    response = client.get("/api/config", headers=admin_headers)
    assert response.status_code == 200
    assert response.json()["app_version"] == "2.1"

def test_attendance_check_in_out_flow(client, admin_headers):
    """Attendance check in out flow.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_attendance_check_in_out_flow -v"""

    children = client.get("/api/children", headers=admin_headers).json()
    child_id = children[0]["id"]

    r = client.post("/api/attendance/check-in", json={"child_id": child_id, "check_in": "08:15"},
                    headers=admin_headers)
    assert r.status_code == 200

    r = client.post("/api/attendance/check-out", json={"child_id": child_id, "check_out": "17:20"},
                    headers=admin_headers)
    assert r.status_code == 200

    r = client.post("/api/attendance/regularize", json={"child_id": child_id, "check_out": "17:25"},
                    headers=admin_headers)
    assert r.status_code == 200

def test_absence_flow(client, admin_headers):
    """Absence flow.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_absence_flow -v"""

    children = client.get("/api/children", headers=admin_headers).json()
    child_id = children[1]["id"]
    r = client.post("/api/attendance/absence", json={"child_id": child_id, "absence_reason": "maladie"},
                    headers=admin_headers)
    assert r.status_code == 200

def test_create_child_admin(client, admin_headers):
    """Create child admin.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_create_child_admin -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    fam_id = families[0]["id"]
    response = client.post(
        "/api/children",
        json={"family_id": fam_id, "first_name": "Nina", "last_name": "Martin",
              "birth_date": "2025-11-03", "allergies": [], "preferences": []},
        headers=admin_headers,
    )
    assert response.status_code == 200
    children = client.get("/api/children", headers=admin_headers).json()
    assert len(children) == 5
    assert any(c["first_name"] == "Nina" for c in children)

def test_block_and_unblock_parent(client, admin_headers):
    """Block and unblock parent.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_block_and_unblock_parent -v"""

    users = client.get("/api/users", headers=admin_headers).json()
    parent = next(u for u in users if u["email"] == "jean.martin@example.com")

    r = client.post(f"/api/users/{parent['id']}/block", headers=admin_headers)
    assert r.status_code == 200

    # Le parent bloqué ne peut plus se connecter
    r = client.post("/auth/login", json={"email": "jean.martin@example.com", "password": "TempPass123!"})
    assert r.status_code == 403

    r = client.post(f"/api/users/{parent['id']}/unblock", headers=admin_headers)
    assert r.status_code == 200

    r = client.post("/auth/login", json={"email": "jean.martin@example.com", "password": "TempPass123!"})
    assert r.status_code == 200

def test_admin_cannot_block_self(client, admin_headers):
    """Admin cannot block self.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_admin_cannot_block_self -v"""

    users = client.get("/api/users", headers=admin_headers).json()
    admin = next(u for u in users if u["role"] == "admin")
    r = client.post(f"/api/users/{admin['id']}/block", headers=admin_headers)
    assert r.status_code == 400

def test_monthly_report_admin(client, admin_headers):
    """Monthly report admin.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_monthly_report_admin -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]
    today = datetime.date.today()
    response = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{fam['id']}", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["family_name"] == fam["name"]
    assert data["children"]
    for child in data["children"]:
        assert child["total_hours"] > 0
        assert child["days"]

def test_pages_and_redirects(client):
    """Pages and redirects.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_pages_and_redirects -v"""

    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert r.headers["location"] == "/connexion.html"

    # /connexion.html servi par le mount statique
    r = client.get("/connexion.html")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]

    # /admin et /parent servis statiquement (sécurité côté API)
    r = client.get("/admin")
    assert r.status_code == 200
    r = client.get("/parent")
    assert r.status_code == 200

def test_pages_and_redirects(client):
    """Pages and redirects.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_pages_and_redirects -v"""

    r = client.get("/", follow_redirects=False)
    assert r.status_code in (302, 307)
    assert r.headers["location"] == "/connexion.html"

    # /connexion.html servi par le mount statique
    r = client.get("/connexion.html")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]

    # /admin et /parent servis statiquement (sécurité côté API)
    r = client.get("/admin")
    assert r.status_code == 200
    r = client.get("/parent")
    assert r.status_code == 200

def test_create_parent_account_admin(client, admin_headers):
    """Create parent account admin.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_create_parent_account_admin -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]

    r = client.post("/api/users", json={
        "email": "nouveau.parent@example.com",
        "password": "MotDePasse123!",
        "role": "parent",
        "family_id": fam["id"]
    }, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["role"] == "parent"

    # Le nouveau parent peut se connecter et est bien rattaché à sa famille
    r = client.post("/auth/login", json={"email": "nouveau.parent@example.com", "password": "MotDePasse123!"})
    assert r.status_code == 200
    payload = r.json()
    assert payload["family_id"] == fam["id"]

    # Il ne voit que sa famille
    h = {"Authorization": f"Bearer {payload['access_token']}"}
    fams = client.get("/api/families", headers=h).json()
    assert len(fams) == 1
    assert fams[0]["id"] == fam["id"]

def test_create_user_validations(client, admin_headers):
    """Create user validations.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_create_user_validations -v"""

    r = client.post("/api/users", json={"email": "pas-un-email", "password": "MotDePasse123!", "role": "parent", "family_id": "x"}, headers=admin_headers)
    assert r.status_code == 400
    # Mot de passe trop court
    r = client.post("/api/users", json={"email": "test@example.com", "password": "court", "role": "parent", "family_id": "x"}, headers=admin_headers)
    assert r.status_code == 400
    # Rôle invalide
    r = client.post("/api/users", json={"email": "test@example.com", "password": "MotDePasse123!", "role": "superuser", "family_id": "x"}, headers=admin_headers)
    assert r.status_code == 400
    # Parent sans famille
    r = client.post("/api/users", json={"email": "test@example.com", "password": "MotDePasse123!", "role": "parent"}, headers=admin_headers)
    assert r.status_code == 400
    # Famille inexistante
    r = client.post("/api/users", json={"email": "test@example.com", "password": "MotDePasse123!", "role": "parent", "family_id": "famille-inexistante"}, headers=admin_headers)
    assert r.status_code == 404
    # Doublon d'email
    families = client.get("/api/families", headers=admin_headers).json()
    r = client.post("/api/users", json={"email": "jean.martin@example.com", "password": "MotDePasse123!", "role": "parent", "family_id": families[0]["id"]}, headers=admin_headers)
    assert r.status_code == 400

def test_create_user_validations(client, admin_headers):
    """Create user validations.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_create_user_validations -v"""

    r = client.post("/api/users", json={"email": "pas-un-email", "password": "MotDePasse123!", "role": "parent", "family_id": "x"}, headers=admin_headers)
    assert r.status_code == 400
    # Mot de passe trop court
    r = client.post("/api/users", json={"email": "test@example.com", "password": "court", "role": "parent", "family_id": "x"}, headers=admin_headers)
    assert r.status_code == 400
    # Rôle invalide
    r = client.post("/api/users", json={"email": "test@example.com", "password": "MotDePasse123!", "role": "superuser", "family_id": "x"}, headers=admin_headers)
    assert r.status_code == 400
    # Parent sans famille
    r = client.post("/api/users", json={"email": "test@example.com", "password": "MotDePasse123!", "role": "parent"}, headers=admin_headers)
    assert r.status_code == 400
    # Famille inexistante
    r = client.post("/api/users", json={"email": "test@example.com", "password": "MotDePasse123!", "role": "parent", "family_id": "famille-inexistante"}, headers=admin_headers)
    assert r.status_code == 404
    # Doublon d'email
    families = client.get("/api/families", headers=admin_headers).json()
    r = client.post("/api/users", json={"email": "jean.martin@example.com", "password": "MotDePasse123!", "role": "parent", "family_id": families[0]["id"]}, headers=admin_headers)
    assert r.status_code == 400

def test_create_user_admin_only(client, parent1_headers):
    """Create user admin only.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_create_user_admin_only -v"""

    families = client.get("/api/families", headers=parent1_headers).json()
    r = client.post("/api/users", json={
        "email": "x@example.com",
        "password": "MotDePasse123!",
        "role": "parent",
        "family_id": families[0]["id"]
    }, headers=parent1_headers)
    assert r.status_code == 403

def test_remap_product_tags(client, admin_headers):
    """Remap product tags.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_remap_product_tags -v"""

    products = client.get("/api/products", headers=admin_headers).json()
    lait = next(p for p in products if p["name"] == "Lait infantile")
    assert len(lait["allergens"]) >= 1
    r = client.post("/api/products/remap-tags", json={}, headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "updated" in data
    assert "total" in data
    assert data["total"] >= 4

def test_admin_export_zip(client, admin_headers):
    """Admin export zip.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_admin_export_zip -v"""

    r = client.get("/api/admin/export", headers=admin_headers)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/zip"
    assert r.content[:4] == b"PK\x03\x04"

def test_payment_certificate_pdf(client, admin_headers):
    """Payment certificate pdf.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_payment_certificate_pdf -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    fam = next(f for f in families if f["name"] == "Famille Martin")
    r = client.get(f"/api/families/{fam['id']}/payment-certificate/2025", headers=admin_headers)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content[:4] == b"%PDF"

def test_payment_certificate_pdf_avec_reglement_paye(client, admin_headers):
    """Payment certificate pdf avec reglement paye.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_payment_certificate_pdf_avec_reglement_paye -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    fam = next(f for f in families if f["name"] == "Famille Martin")
    today = datetime.date.today()
    year = today.year
    month = max(1, today.month - 1)
    r = client.post("/api/payments", json={
        "family_id": fam["id"],
        "year": year,
        "month": month,
        "status": "payé",
        "comment": "Règlement par virement"
    }, headers=admin_headers)
    assert r.status_code == 200

    r = client.get(f"/api/families/{fam['id']}/payment-certificate/{year}", headers=admin_headers)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content[:4] == b"%PDF"

def test_authorized_contacts_crud(client, admin_headers):
    """Authorized contacts crud.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""

    children = client.get("/api/children", headers=admin_headers).json()
    child = children[0]
    cid = child["id"]

    r = client.get(f"/api/children/{cid}/contacts", headers=admin_headers)
    assert r.status_code == 200
    assert r.json() == []

    r = client.post(f"/api/children/{cid}/contacts", json={
        "first_name": "Mamie", "last_name": "Dupont", "phone": "06 12 34 56 78",
        "relationship": "grand-parent", "notes": "Autorisée"
    }, headers=admin_headers)
    assert r.status_code == 200
    contact_id = r.json()["id"]

    r = client.patch(f"/api/contacts/{contact_id}", json={"phone": "06 99 88 77 66"}, headers=admin_headers)
    assert r.status_code == 200

    r = client.get(f"/api/children/{cid}/contacts", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert len(data) == 1
    assert data[0]["phone"] == "06 99 88 77 66"

    r = client.delete(f"/api/contacts/{contact_id}", headers=admin_headers)
    assert r.status_code == 200

    r = client.get(f"/api/children/{cid}/contacts", headers=admin_headers)
    assert r.json() == []

def test_admin_export_csv(client, admin_headers):
    """Admin export csv.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_admin_export_csv -v"""

    r = client.get("/api/admin/export/csv", headers=admin_headers)
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert b"Famille;Enfant" in r.content

def test_admin_stats_summary(client, admin_headers):
    """Admin stats summary.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_admin_stats_summary -v"""

    r = client.get("/api/admin/stats/summary", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "families" in data
    assert "children" in data
    assert "attendance_month" in data
    assert "menus_month" in data
    assert "unpaid_count" in data
    assert data["families"] >= 3

def test_send_document_email(client, admin_headers):
    """Send document email.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_send_document_email -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]
    r = client.post("/api/documents", data={
        "family_id": fam["id"],
        "description": "Test",
        "shared": "true",
        "document_type": "doc",
    }, files={"file": ("test.txt", b"hello", "text/plain")}, headers=admin_headers)
    assert r.status_code == 200
    doc_id = r.json()["document_id"]
    r = client.post(f"/api/documents/{doc_id}/send-email", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["status"] == "sent"

def test_test_smtp_email_missing_config(client, admin_headers):
    """Smtp email missing config.
    Configurer SMTP dans Parametres, cliquer 'Tester la connexion', observer le resultat."""

    r = client.post("/api/settings/test-email", headers=admin_headers)
    assert r.status_code == 400

def test_test_smtp_email_with_config(client, admin_headers, monkeypatch):
    """Smtp email with config.
    Configurer SMTP dans Parametres, cliquer 'Tester la connexion', observer le resultat."""

    """Le test d'envoi doit utiliser la config SMTP de l'espace de travail et
    remonter un échec réel (pas un « sent » mensonger si l'envoi échoue)."""
    import notifications
    client.put("/api/settings", json={
        "smtp_host": "smtp.example.com",
        "smtp_port": 587,
        "smtp_user": "test@example.com",
        "smtp_password": "secret",
        "smtp_from": "test@example.com",
        "smtp_use_tls": True
    }, headers=admin_headers)

    # Succès : l'envoi renvoie True => 200 "sent"
    monkeypatch.setattr(notifications, "send_email", lambda *a, **k: True)
    r = client.post("/api/settings/test-email", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["status"] == "sent"

    # àchec réel de l'envoi => 502, plus de faux « sent »
    monkeypatch.setattr(notifications, "send_email", lambda *a, **k: False)
    r = client.post("/api/settings/test-email", headers=admin_headers)
    assert r.status_code == 502
    assert "échoué" in r.json()["detail"]

def test_annual_recap_export_pdf(client, admin_headers):
    """Annual recap export pdf.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_annual_recap_export_pdf -v"""

    r = client.get("/api/annual-recap/export-pdf", headers=admin_headers)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content[:4] == b"%PDF"

def test_meal_proportions_zero_persistent(client, admin_headers):
    """Meal proportions zero persistent.
    Rejouer en terminal : python -m pytest app/tests/test_admin_flows.py::test_meal_proportions_zero_persistent -v"""

    """Les proportions repas du foyer assmat acceptent 0 enfant (et 0 adulte)
    et la valeur 0 n'est pas écrasée par une sauvegarde partielle d'autres réglages.
    (régression : le modèle Pydantic imposait par défaut 1 enfant / 2 adultes)."""
    r = client.put("/api/settings", json={
        "meal_adult_count": 0,
        "meal_assmat_children_count": 0,
    }, headers=admin_headers)
    assert r.status_code == 200
    st = r.json()
    assert st["meal_adult_count"] == 0
    assert st["meal_assmat_children_count"] == 0
    # Une sauvegarde partielle (autre réglage) ne doit pas ramener les valeurs par défaut
    r2 = client.put("/api/settings", json={"tool_name": "Sauvegarde partielle"}, headers=admin_headers)
    assert r2.status_code == 200
    st2 = r2.json()
    assert st2["meal_adult_count"] == 0
    assert st2["meal_assmat_children_count"] == 0
