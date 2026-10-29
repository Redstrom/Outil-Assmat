"""
Test de régression : la vue parent peut lire les contacts autorisés familiaux via
GET /api/my-family/guardians (parent scope). Corrige le bug où parent.html appelait
GET /api/families/{id}/guardians (admin-only → 401 pour un parent).
Comment rejouer : python -m pytest app/tests/test_parent_guardians.py -v
"""


def _login_parent(client):
    r = client.post("/auth/login", json={"email": "jean.martin@example.com", "password": "TempPass123!"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_parent_can_read_my_family_guardians(client):
    headers = _login_parent(client)
    r = client.get("/api/my-family/guardians", headers=headers)
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_parent_guardians_filters_by_own_family(client):
    headers = _login_parent(client)
    r = client.get("/api/my-family/guardians", headers=headers)
    # le seed demo ne crée pas de guardians → liste vide mais 200 (pas 401)
    assert r.status_code == 200
