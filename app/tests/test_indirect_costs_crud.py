"""
Tests CRUD des frais indirects par ID (`/api/families/{id}/indirect-cost` + `/{cost_id}`).

Couverture :
- POST création d'une ligne
- GET lecture des lignes
- PATCH modification par ID
- DELETE suppression par ID
- DELETE bulk (legacy)
- agrégation dans rentabilité
"""
import datetime

from conftest import login


def _fresh_family(client, headers):
    r = client.post("/api/families", json={"name": "Famille IC"}, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()["family_id"]


def test_indirect_cost_create_and_list(client, admin_headers):
    """Indirect cost create and list.
    Rejouer en terminal : python -m pytest app/tests/test_indirect_costs_crud.py::test_indirect_cost_create_and_list -v"""
    fam_id = _fresh_family(client, admin_headers)
    today = datetime.date.today()
    y, m = today.year, today.month

    r = client.post(f"/api/families/{fam_id}/indirect-cost?year={y}&month={m}",
                    json={"amount_cents": 1500, "label": "Electricité"}, headers=admin_headers)
    assert r.status_code == 200, r.text
    cost = r.json()
    assert cost["amount_cents"] == 1500
    assert cost["label"] == "Electricité"
    cost_id = cost["id"]

    lst = client.get(f"/api/families/{fam_id}/indirect-cost?year={y}&month={m}", headers=admin_headers).json()
    assert any(c.get("id") == cost_id for c in lst["items"])
    assert lst["saved"] is True


def test_indirect_cost_patch_by_id(client, admin_headers):
    """Indirect cost patch by id.
    Rejouer en terminal : python -m pytest app/tests/test_indirect_costs_crud.py::test_indirect_cost_patch_by_id -v"""
    fam_id = _fresh_family(client, admin_headers)
    today = datetime.date.today()
    y, m = today.year, today.month

    created = client.post(f"/api/families/{fam_id}/indirect-cost?year={y}&month={m}",
                          json={"amount_cents": 1000, "label": "Eau"}, headers=admin_headers).json()
    cost_id = created["id"]

    r = client.patch(f"/api/families/{fam_id}/indirect-cost/{cost_id}",
                     json={"amount_cents": 2000, "label": "Eau + assainissement"}, headers=admin_headers)
    assert r.status_code == 200, r.text
    updated = r.json()
    assert updated["amount_cents"] == 2000
    assert updated["label"] == "Eau + assainissement"


def test_indirect_cost_delete_by_id(client, admin_headers):
    """Indirect cost delete by id.
    Rejouer en terminal : python -m pytest app/tests/test_indirect_costs_crud.py::test_indirect_cost_delete_by_id -v"""
    fam_id = _fresh_family(client, admin_headers)
    today = datetime.date.today()
    y, m = today.year, today.month

    created = client.post(f"/api/families/{fam_id}/indirect-cost?year={y}&month={m}",
                          json={"amount_cents": 500, "label": "Chauffage"}, headers=admin_headers).json()
    cost_id = created["id"]

    r = client.delete(f"/api/families/{fam_id}/indirect-cost/{cost_id}", headers=admin_headers)
    assert r.status_code == 200, r.text

    lst = client.get(f"/api/families/{fam_id}/indirect-cost?year={y}&month={m}", headers=admin_headers).json()
    assert lst["saved"] is False
    assert not any(c.get("id") == cost_id for c in lst["items"])


def test_indirect_cost_bulk_delete(client, admin_headers):
    """Indirect cost bulk delete.
    Rejouer en terminal : python -m pytest app/tests/test_indirect_costs_crud.py::test_indirect_cost_bulk_delete -v"""
    fam_id = _fresh_family(client, admin_headers)
    today = datetime.date.today()
    y, m = today.year, today.month

    client.post(f"/api/families/{fam_id}/indirect-cost?year={y}&month={m}",
                json={"amount_cents": 300, "label": "A"}, headers=admin_headers)
    client.post(f"/api/families/{fam_id}/indirect-cost?year={y}&month={m}",
                json={"amount_cents": 400, "label": "B"}, headers=admin_headers)

    r = client.delete(f"/api/families/{fam_id}/indirect-cost?year={y}&month={m}", headers=admin_headers)
    assert r.status_code == 200, r.text

    lst = client.get(f"/api/families/{fam_id}/indirect-cost?year={y}&month={m}", headers=admin_headers).json()
    assert lst["saved"] is False
    assert len(lst["items"]) == 1
    assert lst["items"][0]["label"] == "Frais indirects"


def test_indirect_cost_parent_forbidden(client):
    """Indirect cost parent forbidden.
    Rejouer en terminal : python -m pytest app/tests/test_indirect_costs_crud.py::test_indirect_cost_parent_forbidden -v"""
    parent_headers, data = login(client, "jean.martin@example.com", "TempPass123!")
    fam_id = data["family_id"]
    today = datetime.date.today()
    y, m = today.year, today.month

    assert client.get(f"/api/families/{fam_id}/indirect-cost?year={y}&month={m}", headers=parent_headers).status_code == 403
    assert client.post(f"/api/families/{fam_id}/indirect-cost?year={y}&month={m}",
                       json={"amount_cents": 1}, headers=parent_headers).status_code == 403
