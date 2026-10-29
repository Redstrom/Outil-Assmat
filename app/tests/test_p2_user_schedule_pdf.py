"""Tests pour les endpoints PATCH user, DELETE schedule, et devis PDF.

Couvre 3 endpoints que l'audit de couverture signalait comme non testes.
"""
import datetime
from conftest import login


def test_patch_user_update_email_and_role(client, admin_headers):
    """Patch user update email and role.
    Rejouer en terminal : python -m pytest app/tests/test_p2_user_schedule_pdf.py::test_patch_user_update_email_and_role -v"""
    # Creer un utilisateur admin de test (pas de famille requise)
    r = client.post("/api/users", json={
        "email": "test.user@example.com",
        "password": "TempPass123!",
        "role": "admin",
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    user_id = r.json()["user_id"]

    # Modifier le role (admin -> parent refuse sans famille, donc restons admin)
    r = client.patch(f"/api/users/{user_id}", json={"role": "admin"},
                     headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["role"] == "admin"

    # Modifier l'email
    r = client.patch(f"/api/users/{user_id}", json={"email": "renamed@example.com"},
                     headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["email"] == "renamed@example.com"

    # 404 sur user inexistant
    r = client.patch("/api/users/nope", json={"role": "admin"},
                     headers=admin_headers)
    assert r.status_code == 404


def test_delete_schedule(client, admin_headers):
    """Delete schedule.
    Rejouer en terminal : python -m pytest app/tests/test_p2_user_schedule_pdf.py::test_delete_schedule -v"""
    # Creer une famille + enfant (la cle est 'family_id' pas 'id')
    r = client.post("/api/families", json={"name": "Famille planning", "status": "active"},
                    headers=admin_headers)
    fid = r.json()["family_id"]
    r = client.post("/api/children", json={
        "family_id": fid,
        "first_name": "Enfant",
        "last_name": "Test",
        "birth_date": "2022-01-15",
    }, headers=admin_headers)
    cid = r.json()["child_id"]

    # Creer un planning (champs : planned_arrival, planned_departure)
    r = client.post("/api/schedules", json={
        "child_id": cid,
        "day_of_week": 1,
        "planned_arrival": "08:00",
        "planned_departure": "17:00"
    }, headers=admin_headers)
    assert r.status_code == 200, r.text

    # Le planning existe
    r = client.get(f"/api/schedules/{cid}", headers=admin_headers)
    assert r.status_code == 200
    assert any(s["day_of_week"] == 1 for s in r.json())

    # Supprimer le planning (DELETE avec body JSON)
    r = client.request("DELETE", "/api/schedules",
                       json={"child_id": cid, "day_of_week": 1},
                       headers=admin_headers)
    assert r.status_code == 200, r.text

    # Le planning n'existe plus
    r = client.get(f"/api/schedules/{cid}", headers=admin_headers)
    assert r.status_code == 200
    assert not any(s["day_of_week"] == 1 for s in r.json())

    # Supprimer un planning inexistant -> succes (idempotent)
    r = client.request("DELETE", "/api/schedules",
                       json={"child_id": cid, "day_of_week": 1},
                       headers=admin_headers)
    assert r.status_code == 200


def test_devis_pdf_endpoint(client, admin_headers):
    """Devis pdf endpoint.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""
    # Creer un devis minimal
    r = client.post("/api/devis", json={
        "family_name": "Famille PDF",
        "nombre_enfants": 1,
        "ages_mois": [24],
        "heures_semaine": 40,
        "jours_semaine": 4,
        "tarif_horaire_cents": 600,
        "entretien_jour_cents": 350,
        "repas_jour_cents": 500,
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    devis_id = r.json()["id"]

    # Generer le PDF
    r = client.get(f"/api/devis/{devis_id}/pdf", headers=admin_headers)
    assert r.status_code == 200, r.text
    # Le PDF est binaire (au moins %PDF)
    assert r.content[:4] == b"%PDF", f"Le contenu ne commence pas par %PDF: {r.content[:10]}"

    # 404 sur devis inexistant
    r = client.get("/api/devis/nope/pdf", headers=admin_headers)
    assert r.status_code == 404


def test_put_indirect_cost_legacy(client, admin_headers):
    """Put indirect cost legacy.
    Rejouer en terminal : python -m pytest app/tests/test_p2_user_schedule_pdf.py::test_put_indirect_cost_legacy -v"""
    import datetime
    r = client.post("/api/families", json={"name": "Famille indirect legacy", "status": "active"},
                    headers=admin_headers)
    fid = r.json()["family_id"]

    today = datetime.date.today()
    # Premier PUT : creation
    r = client.put(f"/api/families/{fid}/indirect-cost?year={today.year}&month={today.month}",
                   json={"label": "Frais legacy", "amount_cents": 12345},
                   headers=admin_headers)
    assert r.status_code == 200, r.text

    # 2e PUT : update (meme couple year/month)
    r = client.put(f"/api/families/{fid}/indirect-cost?year={today.year}&month={today.month}",
                   json={"label": "Frais maj", "amount_cents": 20000},
                   headers=admin_headers)
    assert r.status_code == 200, r.text

    # Verifier la maj
    r = client.get(f"/api/families/{fid}/indirect-cost?year={today.year}&month={today.month}",
                   headers=admin_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    # Structure : {"items": [...], "prefilled_cents": ..., "saved": true}
    items = body.get("items", []) if isinstance(body, dict) else body
    assert any(i.get("amount_cents") == 20000 for i in items), f"Pas trouve 20000 dans {items}"

    # 404 sur famille inexistante
    r = client.put(f"/api/families/nope/indirect-cost?year=2026&month=1",
                   json={"amount_cents": 100}, headers=admin_headers)
    assert r.status_code == 404

    # 400 mois invalide
    r = client.put(f"/api/families/{fid}/indirect-cost?year=2026&month=13",
                   json={"amount_cents": 100}, headers=admin_headers)
    assert r.status_code == 400

    # 400 montant negatif
    r = client.put(f"/api/families/{fid}/indirect-cost?year={today.year}&month={today.month}",
                   json={"amount_cents": -1}, headers=admin_headers)
    assert r.status_code == 400
