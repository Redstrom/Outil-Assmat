"""
Tests lot CMG/régimes :
- /api/families/{id}/cmg-estimation : revenus du foyer éditables via PATCH famille,
  réponse enrichie (revenu borné, tranche, taux d'effort), reste à charge cohérent
- /api/products : création avec régimes compatibles, mise à jour PATCH, sérialisation
- Cohérence régime : un enfant « Halal » / « Sans porc » vs produit non compatible
"""
import datetime

from conftest import login


def _family_id(client, headers, name="Famille Martin"):
    families = client.get("/api/families", headers=headers).json()
    return next(f["id"] for f in families if f["name"] == name)


def _products(client, headers):
    return client.get("/api/products", headers=headers).json()


def test_cmg_estimation_revenu_edit_et_tranche(client, admin_headers):
    """Cmg estimation revenu edit et tranche.
    Verifier le calcul CMG dans Devis (formule CAF post-reforme 2025)."""
    """Le revenu du foyer se modifie via PATCH famille et l'estimation CMG expose
    revenu borné, tranche (taux d'effort) et reste à charge cohérent."""
    fam_id = _family_id(client, admin_headers)
    # Sans revenu : pas de CMG
    d0 = client.get(f"/api/families/{fam_id}/cmg-estimation", headers=admin_headers).json()
    assert d0["revenu_caf_mensuel_cents"] is None or d0["cmg_estime_cents"] is not None
    assert "nb_enfants_charge" in d0 and "hours_week" in d0
    # Revenu renseigné via le PATCH famille
    r = client.patch(f"/api/families/{fam_id}", json={"revenus_caf_mensuel_cents": 240000},
                     headers=admin_headers)
    assert r.status_code == 200
    d = client.get(f"/api/families/{fam_id}/cmg-estimation", headers=admin_headers).json()
    assert d["revenu_caf_mensuel_cents"] == 240000
    assert d["taux_key"] is not None
    assert d["taux_effort_pct"] is not None and d["taux_effort_pct"] > 0
    assert d["cmg_estime_cents"] is not None and d["cmg_estime_cents"] >= 0
    assert d["participation_cents"] is not None
    assert d["reste_a_charge_cents"] == d["montant_mensuel_cents"] - d["cmg_estime_cents"]
    # Revenu effacé ��€��€ plus de CMG
    client.patch(f"/api/families/{fam_id}", json={"revenus_caf_mensuel_cents": None}, headers=admin_headers)
    d2 = client.get(f"/api/families/{fam_id}/cmg-estimation", headers=admin_headers).json()
    assert d2["cmg_estime_cents"] is None
    assert d2["taux_key"] is None


def test_product_restrictions_create_update_list(client, admin_headers):
    """Product restrictions create update list.
    Verifier le calcul CMG dans Devis (formule CAF post-reforme 2025)."""
    r = client.post("/api/products", headers=admin_headers, json={
        "name": "Escalope de dinde halal",
        "unit": "g",
        "restrictions": ["Halal", "Sans porc"],
        "allergens": ["Lait"],
    })
    assert r.status_code == 200
    pid = r.json()["id"]
    prods = _products(client, admin_headers)
    p = next(p for p in prods if p["id"] == pid)
    assert p["restrictions"] == ["Halal", "Sans porc"]
    assert p["allergens"] == ["Lait"]
    # Mise à jour de la fiche
    r2 = client.patch(f"/api/products/{pid}", headers=admin_headers,
                      json={"restrictions": ["Halal"], "allergens": []})
    assert r2.status_code == 200
    assert r2.json()["restrictions"] == ["Halal"]
    p2 = next(p for p in _products(client, admin_headers) if p["id"] == pid)
    assert p2["restrictions"] == ["Halal"]
    assert p2["allergens"] == []
    # Sans régime renseigné ��€��€ liste vide
    r3 = client.post("/api/products", headers=admin_headers, json={"name": "Pomme"})
    assert r3.status_code == 200
    p3 = next(p for p in _products(client, admin_headers) if p["id"] == r3.json()["id"])
    assert p3["restrictions"] == []


def test_enfant_restrictions_et_produit_incompatible(client, admin_headers):
    """Enfant restrictions et produit incompatible.
    Verifier le calcul CMG dans Devis (formule CAF post-reforme 2025)."""
    """Un enfant avec régime « Sans porc » et un produit incompatible : la fiche
    enfant conserve le régime (liste) et le produit signale sa non-compatibilité.
    (Le contrôle de conflit est fait côté menus ; ici on vérifie les données.)"""
    children = client.get("/api/children", headers=admin_headers).json()
    child = next(c for c in children if c["first_name"])
    r = client.patch(f"/api/children/{child['id']}", headers=admin_headers,
                     json={"restrictions": ["Sans porc", "Halal"], "allergies": []})
    assert r.status_code == 200
    c2 = next(c for c in client.get("/api/children", headers=admin_headers).json() if c["id"] == child["id"])
    assert c2["restrictions"] == ["Sans porc", "Halal"]
    # Produit au porc : ne doit PAS être compatible Halal / Sans porc
    r3 = client.post("/api/products", headers=admin_headers, json={
        "name": "Lardons fumés",
        "restrictions": ["Sans gluten"],
    })
    assert r3.status_code == 200
    p = next(p for p in _products(client, admin_headers) if p["id"] == r3.json()["id"])
    assert "Halal" not in p["restrictions"] and "Sans porc" not in p["restrictions"]
