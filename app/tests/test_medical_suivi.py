"""
Tests du suivi médical global (onglet Suivi médical — tableau agrégé traitements).
Couvre : GET /api/medical/suivi (auth, mois, age_mois, poids_kg, champ given/donne).
Comment rejouer : python -m pytest app/tests/test_medical_suivi.py -v
"""
import datetime as dt


def _login_admin(client):
    r = client.post("/auth/login", json={"email": "assistante@outil.local", "password": "admin123"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _add_medical(client, admin_headers):
    """Crée un traitement aujourd'hui sur le 1er enfant du seed demo."""
    import uuid as _uuid
    from database import get_session, Family, Child, Medication, Workspace
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        fam = db.query(Family).first()
        child = fam.children[0] if fam and fam.children else None
        assert child is not None, "Seed demo n'a pas d'enfant"
        child_name = f"{child.first_name} {child.last_name}"
        child.weight_kg = 14.5
        today = dt.date.today()
        med = Medication(workspace_id=ws.id, child_id=child.id, date=today,
                         time="09:30", name="Dolipanne", dosage="1 comprimé",
                         reason="Douleur", given=True, parent_validated=True)
        db.add(med)
        db.commit()
        return child, child_name, today
    finally:
        db.close()


def test_medical_suivi_requires_auth(client):
    r = client.get("/api/medical/suivi?month=2026-09")
    assert r.status_code == 401


def test_medical_suivi_admin_returns_rows(client):
    headers = _login_admin(client)
    child, child_name, today = _add_medical(client, headers)
    r = client.get("/api/medical/suivi", headers=headers,
                   params={"month": today.strftime("%Y-%m")})
    assert r.status_code == 200
    rows = r.json()["rows"]
    assert any(row["enfant"] == child_name for row in rows)
    row = next(r for r in rows if r["enfant"] == child_name)
    assert row["medicament"] == "Dolipanne"
    assert row["posologie"] == "1 comprimé"
    assert row["donne"] is True
    assert row["parent_valide"] is True
    assert row["poids_kg"] == 14.5
    assert row["age_mois"] is not None and row["age_mois"] >= 0


def test_medical_suivi_invalid_month(client):
    headers = _login_admin(client)
    r = client.get("/api/medical/suivi", headers=headers, params={"month": "bad"})
    assert r.status_code == 400


def test_medical_suivi_month_filter(client):
    headers = _login_admin(client)
    _add_medical(client, headers)
    # mois futur → aucune ligne
    future = (dt.date.today().replace(day=1) + dt.timedelta(days=32)).strftime("%Y-%m")
    r = client.get("/api/medical/suivi", headers=headers, params={"month": future})
    assert r.status_code == 200
    assert r.json()["rows"] == []
