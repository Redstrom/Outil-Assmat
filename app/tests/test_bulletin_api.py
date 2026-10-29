"""
Tests de l'endpoint bulletin (`/api/reports/monthly/{year}/{month}/{family_id}/bulletin`).

Vérifie :
- structure du bulletin (champs obligatoires)
- heures facturées, heures complémentaires, pénalités, frais indirects
- dates et période cohérentes
- accès admin vs parent
"""
import datetime

from conftest import login


def _family_id(client, headers):
    return client.get("/api/families", headers=headers).json()[0]["id"]


def test_bulletin_structure(client, admin_headers):
    """Bulletin structure.
    Rejouer en terminal : python -m pytest app/tests/test_bulletin_api.py::test_bulletin_structure -v"""
    fam_id = _family_id(client, admin_headers)
    today = datetime.date.today()
    r = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{fam_id}/bulletin", headers=admin_headers)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["family_id"] == fam_id
    assert b["period"] == f"{today.month:02d}/{today.year}"
    assert b["year"] == today.year
    assert b["month"] == today.month
    assert "children" in b
    assert "summary" in b
    assert b["summary"]["total_billed_hours"] >= 0
    assert b["summary"]["revenue_cents"] >= 0


def test_bulletin_parent_own_family(client):
    """Bulletin parent own family.
    Rejouer en terminal : python -m pytest app/tests/test_bulletin_api.py::test_bulletin_parent_own_family -v"""
    parent_headers, data = login(client, "jean.martin@example.com", "TempPass123!")
    fam_id = data["family_id"]
    today = datetime.date.today()
    r = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{fam_id}/bulletin", headers=parent_headers)
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["family_id"] == fam_id


def test_bulletin_parent_forbidden_other_family(client, admin_headers):
    """Bulletin parent forbidden other family.
    Rejouer en terminal : python -m pytest app/tests/test_bulletin_api.py::test_bulletin_parent_forbidden_other_family -v"""
    parent_headers, data = login(client, "jean.martin@example.com", "TempPass123!")
    fam_id = data["family_id"]
    all_families = client.get("/api/families", headers=admin_headers).json()
    other = next(f for f in all_families if f["id"] != fam_id)
    today = datetime.date.today()
    r = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{other['id']}/bulletin", headers=parent_headers)
    assert r.status_code == 403


def test_bulletin_invalid_month(client, admin_headers):
    """Bulletin invalid month.
    Rejouer en terminal : python -m pytest app/tests/test_bulletin_api.py::test_bulletin_invalid_month -v"""
    fam_id = _family_id(client, admin_headers)
    assert client.get(f"/api/reports/monthly/2026/13/{fam_id}/bulletin", headers=admin_headers).status_code == 400


def test_bulletin_child_detail(client, admin_headers):
    """Bulletin child detail.
    Rejouer en terminal : python -m pytest app/tests/test_bulletin_api.py::test_bulletin_child_detail -v"""
    fam_id = _family_id(client, admin_headers)
    today = datetime.date.today()
    b = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{fam_id}/bulletin", headers=admin_headers).json()
    for child in b.get("children", []):
        assert "child_id" in child
        assert "child_name" in child
        assert "days" in child
        assert "billed_hours" in child
        assert "revenue_cents" in child
        for day in child["days"]:
            assert "date" in day
            assert "billed_hours" in day


def test_bulletin_summary_matches_children_sum(client, admin_headers):
    """Bulletin summary matches children sum.
    Rejouer en terminal : python -m pytest app/tests/test_bulletin_api.py::test_bulletin_summary_matches_children_sum -v"""
    fam_id = _family_id(client, admin_headers)
    today = datetime.date.today()
    b = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{fam_id}/bulletin", headers=admin_headers).json()
    sum_billed = sum(c.get("billed_hours", 0) for c in b["children"])
    sum_revenue = sum(c.get("revenue_cents", 0) for c in b["children"])
    assert abs(b["summary"]["total_billed_hours"] - sum_billed) < 0.01
    assert b["summary"]["revenue_cents"] == sum_revenue
    s = b["summary"]
    assert "credit_impot_cents" in s
    if s.get("with_cmg_cents") is not None:
        assert s["credit_impot_cents"] == round(s["with_cmg_cents"] * 0.5)


def test_bulletin_declaration_hint_present(client, admin_headers):
    """Bulletin declaration hint present.
    Rejouer en terminal : python -m pytest app/tests/test_bulletin_api.py::test_bulletin_declaration_hint_present -v"""
    fam_id = _family_id(client, admin_headers)
    today = datetime.date.today()
    b = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{fam_id}/bulletin", headers=admin_headers).json()
    hint = b.get("declaration_hint", {})
    assert "salaire_net" in hint
    assert "heures_travaillees" in hint
    assert "indemnites_entretien" in hint
    assert "frais_repas" in hint
    assert "frais_indirects" in hint


def test_bulletin_declaration_per_child(client, admin_headers):
    """Une déclaration Pajemploi par enfant gardé : chaque enfant porte son propre bloc de rubriques.
    Rejouer en terminal : python -m pytest app/tests/test_bulletin_api.py::test_bulletin_declaration_per_child -v"""
    fam_id = _family_id(client, admin_headers)
    today = datetime.date.today()
    b = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{fam_id}/bulletin", headers=admin_headers).json()
    assert b["children"], "le bulletin doit contenir au moins un enfant actif"
    for child in b["children"]:
        cd = child.get("declaration", {})
        assert "heures_travaillees" in cd
        assert "salaire_net" in cd
        assert "indemnites_entretien" in cd
        assert "frais_repas" in cd
        assert "montant_total" in cd
        # montant_total = salaire + entretien + repas (+ pénalités)
        expected = round((child["revenue_cents"] + child["entretien_cents"] + child["meals_cents"] + child.get("surtaxe_cents", 0)) / 100, 2)
        assert abs(cd["montant_total"] - expected) < 0.01
        # salaire_net = salaire + pénalités
        assert abs(cd["salaire_net"] - (child["revenue_cents"] + child.get("surtaxe_cents", 0)) / 100) < 0.01
    # La somme des montants par enfant = montant global (en centimes, hors frais indirects)
    sum_child_cents = sum(c["revenue_cents"] + c["entretien_cents"] + c["meals_cents"] + c.get("surtaxe_cents", 0) for c in b["children"])
    global_cents = b["declaration_hint"]["montant_total"] * 100 - b["summary"]["indirect_cents"]
    assert abs(sum_child_cents - global_cents) < 1
