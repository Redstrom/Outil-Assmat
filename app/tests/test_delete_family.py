"""Test : DELETE /api/families/{id} supprime la famille et tout ce qui s'y rattache (cascade)."""
import sys
from pathlib import Path
from conftest import login


def test_delete_family_cascade(client):
    """Delete family cascade.
    Rejouer en terminal : python -m pytest app/tests/test_delete_family.py::test_delete_family_cascade -v"""

    h, _ = login(client, "assistante@outil.local", "admin123")
    # Créer une famille via le PATCH classique : passer par l'endpoint devis
    # pour créer une famille "libre" (family_name), puis en extraire l'id.
    r = client.post("/api/devis", headers=h, json={"enfant_prenom": "Test", "family_name": "Famille Test"})
    assert r.status_code == 200, r.text
    # Le devis créé contient family_id (ou pas, selon les cas)
    fid = r.json().get("family_id")
    if not fid:
        # Sinon on récupère via la liste
        r = client.get("/api/families", headers=h)
        fams = r.json()
        match = [f for f in fams if f["name"] == "Famille Test"]
        assert match, "Famille Test non créée"
        fid = match[0]["id"]
    # Ajouter un enfant
    r = client.post("/api/children", headers=h, json={
        "first_name": "Léo", "last_name": "Test", "birth_date": "2022-01-01", "family_id": fid
    })
    assert r.status_code in (200, 201), r.text
    # Supprimer
    r = client.delete(f"/api/families/{fid}", headers=h)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "deleted"
    assert data["family_name"] == "Famille Test"
    assert data["deleted"]["children"] >= 1
    # Vérifier la disparition
    r = client.get("/api/families", headers=h)
    assert not any(f["id"] == fid for f in r.json())

def test_delete_family_cascade(client):
    """Delete family cascade.
    Rejouer en terminal : python -m pytest app/tests/test_delete_family.py::test_delete_family_cascade -v"""

    h, _ = login(client, "assistante@outil.local", "admin123")
    # Créer une famille via le PATCH classique : passer par l'endpoint devis
    # pour créer une famille "libre" (family_name), puis en extraire l'id.
    r = client.post("/api/devis", headers=h, json={"enfant_prenom": "Test", "family_name": "Famille Test"})
    assert r.status_code == 200, r.text
    # Le devis créé contient family_id (ou pas, selon les cas)
    fid = r.json().get("family_id")
    if not fid:
        # Sinon on récupère via la liste
        r = client.get("/api/families", headers=h)
        fams = r.json()
        match = [f for f in fams if f["name"] == "Famille Test"]
        assert match, "Famille Test non créée"
        fid = match[0]["id"]
    # Ajouter un enfant
    r = client.post("/api/children", headers=h, json={
        "first_name": "Léo", "last_name": "Test", "birth_date": "2022-01-01", "family_id": fid
    })
    assert r.status_code in (200, 201), r.text
    # Supprimer
    r = client.delete(f"/api/families/{fid}", headers=h)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "deleted"
    assert data["family_name"] == "Famille Test"
    assert data["deleted"]["children"] >= 1
    # Vérifier la disparition
    r = client.get("/api/families", headers=h)
    assert not any(f["id"] == fid for f in r.json())

def test_delete_family_not_found(client):
    """Delete family not found.
    Rejouer en terminal : python -m pytest app/tests/test_delete_family.py::test_delete_family_not_found -v"""

    h, _ = login(client, "assistante@outil.local", "admin123")
    r = client.delete("/api/families/inexistant", headers=h)
    assert r.status_code == 404
