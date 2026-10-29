"""
Tests : « Vision parent » �—�€ token d'aperçu émis par l'admin, scoping famille strict.

Comment rejouer : `python -m pytest app/tests/test_preview_mode.py -v`
"""
from conftest import login


def test_preview_token_admin_only(client, parent1_headers):
    """Preview token admin only.
    Rejouer en terminal : python -m pytest app/tests/test_preview_mode.py::test_preview_token_admin_only -v"""
    r = client.post("/api/preview/token", json={"family_id": "x"}, headers=parent1_headers)
    assert r.status_code == 403
    assert client.post("/api/preview/token", json={"family_id": "x"}).status_code == 401


def test_preview_token_unknown_family(client, admin_headers):
    """Preview token unknown family.
    Rejouer en terminal : python -m pytest app/tests/test_preview_mode.py::test_preview_token_unknown_family -v"""
    r = client.post("/api/preview/token", json={"family_id": "inexistante"}, headers=admin_headers)
    assert r.status_code == 404


def test_preview_token_scopes_to_family(client, admin_headers):
    """Preview token scopes to family.
    Rejouer en terminal : python -m pytest app/tests/test_preview_mode.py::test_preview_token_scopes_to_family -v"""
    families = client.get("/api/families", headers=admin_headers).json()
    martin = next(f for f in families if f["name"] == "Famille Martin")
    dubois = next(f for f in families if f["name"] == "Famille Dubois")

    r = client.post("/api/preview/token", json={"family_id": martin["id"]}, headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["role"] == "parent"
    assert data["family_id"] == martin["id"]
    assert data["family_name"] == "Famille Martin"

    preview_headers = {"Authorization": f"Bearer {data['access_token']}"}

    # Le token d'aperçu voit les enfants de la famille Martin uniquement
    children = client.get("/api/children", headers=preview_headers).json()
    names = {c["first_name"] for c in children}
    assert "Léo" in names
    assert "Chloé" not in names  # Dubois

    # 403 sur le relevé d'une autre famille
    r = client.get(f"/api/reports/monthly/2026/8/{dubois['id']}", headers=preview_headers)
    assert r.status_code == 403

    # Suivi des règlements : lecture de sa famille OK, écriture refusée
    rows = client.get("/api/payments", params={"year": 2026, "month": 8}, headers=preview_headers).json()
    assert len(rows) == 1 and rows[0]["family_id"] == martin["id"]
    assert client.post("/api/payments", json={"family_id": martin["id"], "year": 2026, "month": 8, "status": "payé"},
                       headers=preview_headers).status_code == 403
    assert client.get("/api/families", headers=preview_headers).json()[0]["id"] == martin["id"]


def test_preview_token_expiry_payload(client, admin_headers):
    """Preview token expiry payload.
    Rejouer en terminal : python -m pytest app/tests/test_preview_mode.py::test_preview_token_expiry_payload -v"""
    families = client.get("/api/families", headers=admin_headers).json()
    r = client.post("/api/preview/token", json={"family_id": families[0]["id"]}, headers=admin_headers)
    assert r.status_code == 200
    # Le token contient bien la revendication family_id (utilisée par get_current_user)
    import jwt
    from auth import JWT_ALGORITHM, JWT_SECRET_KEY
    payload = jwt.decode(r.json()["access_token"], JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    assert payload["role"] == "parent"
    assert payload["family_id"] == families[0]["id"]
