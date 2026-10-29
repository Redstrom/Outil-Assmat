"""Tests de la session de scan (import masse code-barres ��€��€ stock).
L'appel OpenFoodFacts est simulé par monkeypatch (aucun réseau en test)."""
import main as main_module
from conftest import login


def _off_fake(names_by_barcode):
    def _lookup(barcode):
        info = names_by_barcode.get(str(barcode))
        if not info:
            return None
        return {
            "barcode": str(barcode),
            "product_name": info.get("name"),
            "quantity": info.get("quantity"),
            "serving_size": None,
            "nutrition": {},
            "nutriscore": None,
            "nova_group": None,
            "ecoscore": None,
            "labels": [],
            "allergens": [],
            "additives": [],
            "ingredients": [],
            "ingredients_text": None,
            "brands": [],
            "origins": [],
            "manufacturing": [],
            "packaging": [],
            "product_type": None,
            "categories_tags": [],
        }
    return _lookup


def test_parse_off_quantity():
    """Parse off quantity.
    Aller sur l'onglet Stock > Session de scan, demarrer la session, scanner un code-barres."""
    assert main_module._parse_off_quantity("500 g") == (500.0, "g")
    assert main_module._parse_off_quantity("1 kg") == (1000.0, "g")
    assert main_module._parse_off_quantity("1,5 kg") == (1500.0, "g")
    assert main_module._parse_off_quantity("75 cL") == (750.0, "ml")
    assert main_module._parse_off_quantity("2 L") == (2000.0, "ml")
    assert main_module._parse_off_quantity("6 unités") == (6.0, "unit")
    assert main_module._parse_off_quantity("") == (None, None)
    assert main_module._parse_off_quantity("sans indication") == (None, None)


def test_scan_session_enrich_and_validate(client, admin_headers, monkeypatch):
    """Scan session enrich and validate.
    Aller sur l'onglet Stock > Session de scan, demarrer la session, scanner un code-barres."""
    monkeypatch.setattr(main_module, "_lookup_openfoodfacts", _off_fake({
        "3017620422003": {"name": "Pâte à tartiner", "quantity": "750 g"},
        "5449000000996": {"name": "Soda cola", "quantity": "2 L"},
        # "0000000000000" volontairement absent : produit inconnu
    }))

    # Création de la session
    res = client.post("/api/scan-sessions", headers=admin_headers)
    assert res.status_code == 200
    session_id = res.json()["id"]

    # Ajout de trois articles (deux connus, un inconnu)
    for bc in ("3017620422003", "5449000000996", "0000000000000"):
        r = client.post(f"/api/scan-sessions/{session_id}/items", headers=admin_headers,
                        json={"barcode": bc, "unit": "g", "quantity": 1, "price_cents": 0})
        assert r.status_code == 200

    # Enrichissement : les deux produits connus reçoivent nom + quantité + unité
    res = client.post(f"/api/scan-sessions/{session_id}/enrich", headers=admin_headers)
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert data["enriched"] == 2
    by_bc = {i["barcode"]: i for i in data["items"]}
    assert by_bc["3017620422003"]["name"] == "Pâte à tartiner"
    assert by_bc["3017620422003"]["quantity"] == 750.0
    assert by_bc["3017620422003"]["unit"] == "g"
    assert by_bc["5449000000996"]["quantity"] == 2000.0
    assert by_bc["5449000000996"]["unit"] == "ml"
    assert by_bc["0000000000000"]["name"] is None

    # Modification manuelle d'un article inconnu (nom, quantité, prix)
    unknown_item_id = by_bc["0000000000000"]["id"]
    patch = client.patch(f"/api/scan-sessions/{session_id}/items/{unknown_item_id}",
                         headers=admin_headers,
                         json={"name": "Produit X", "quantity": 2.5, "price_cents": 150, "unit": "ml"})
    assert patch.status_code == 200
    patched = patch.json()
    assert patched["name"] == "Produit X"
    assert patched["quantity"] == 2.5
    assert patched["price_cents"] == 150
    assert patched["unit"] == "ml"

    # Validation : vérifie la création réelle en stock
    res = client.post(f"/api/scan-sessions/{session_id}/validate", headers=admin_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["items_total"] == 3
    assert body["items_created"] == 3

    # Les produits existent bien en stock avec les bonnes valeurs
    db = main_module.get_session()
    try:
        p1 = db.query(main_module.Product).filter(main_module.Product.barcode == "3017620422003").first()
        assert p1 is not None
        assert p1.quantity_in_stock == 750.0
        assert p1.unit == "g"

        p2 = db.query(main_module.Product).filter(main_module.Product.barcode == "5449000000996").first()
        assert p2 is not None
        assert p2.quantity_in_stock == 2000.0
        assert p2.unit == "ml"

        p3 = db.query(main_module.Product).filter(main_module.Product.barcode == "0000000000000").first()
        assert p3 is not None
        assert p3.name == "Produit X"
        assert p3.quantity_in_stock == 2.5
        assert p3.unit == "ml"
        assert p3.cmp == 60.0

        # Mouvements de stock enregistrés
        moves = db.query(main_module.StockMovement).filter(main_module.StockMovement.product_id == p3.id).all()
        assert len(moves) == 1
        assert moves[0].quantity == 2.5
        assert moves[0].price_cents == 150
    finally:
        db.close()

    # La session validée refuse un nouvel enrichissement
    assert client.post(f"/api/scan-sessions/{session_id}/enrich", headers=admin_headers).status_code == 400


def test_scan_session_enrich_unknown_session(client, admin_headers):
    """Scan session enrich unknown session.
    Aller sur l'onglet Stock > Session de scan, demarrer la session, scanner un code-barres."""
    assert client.post("/api/scan-sessions/session-inexistante/enrich",
                       headers=admin_headers).status_code == 404


def test_scan_session_remove_item(client, admin_headers):
    """Scan session remove item.
    Aller sur l'onglet Stock > Session de scan, demarrer la session, scanner un code-barres."""
    res = client.post("/api/scan-sessions", headers=admin_headers)
    session_id = res.json()["id"]
    r = client.post(f"/api/scan-sessions/{session_id}/items", headers=admin_headers,
                    json={"barcode": "1234567890123", "unit": "g", "quantity": 1, "price_cents": 0})
    item_id = r.json()["id"]
    assert client.delete(f"/api/scan-sessions/{session_id}/items/{item_id}",
                         headers=admin_headers).status_code == 200
    detail = client.get(f"/api/scan-sessions/{session_id}", headers=admin_headers).json()
    assert detail["items"] == []


def test_validate_uses_manual_values_without_enrich(client, admin_headers):
    """Validate uses manual values without enrich.
    Aller sur l'onglet Stock > Session de scan, demarrer la session, scanner un code-barres."""
    session_id = client.post("/api/scan-sessions", headers=admin_headers).json()["id"]
    r = client.post(f"/api/scan-sessions/{session_id}/items", headers=admin_headers,
                    json={"barcode": "1234567890123", "unit": "g", "quantity": 1, "price_cents": 0})
    assert r.status_code == 200
    item_id = r.json()["id"]

    client.patch(f"/api/scan-sessions/{session_id}/items/{item_id}", headers=admin_headers,
                 json={"name": "Produit X", "unit": "ml", "quantity": 2.5, "price_cents": 150})

    res = client.post(f"/api/scan-sessions/{session_id}/validate", headers=admin_headers)
    assert res.status_code == 200
    body = res.json()
    assert body["items_total"] == 1
    assert body["items_created"] == 1

    db = main_module.get_session()
    try:
        product = db.query(main_module.Product).filter(main_module.Product.barcode == "1234567890123").first()
        assert product is not None
        assert product.name == "Produit X"
        assert product.quantity_in_stock == 2.5
        assert product.unit == "ml"
        assert product.cmp == 60.0
    finally:
        db.close()


def test_nature_map_unmapped_mechanic(client, admin_headers):
    """Nature map unmapped mechanic.
    Aller sur l'onglet Stock > Session de scan, demarrer la session, scanner un code-barres."""
    """La table de correspondance natures fonctionne comme celle des labels :
    une catégorie OFF non mappée (ex. kiwifruits) apparaît « non mappée » (target vide).
    La table par défaut est vide : c'est l'admin qui mappe les catégories."""
    off = {
        "product_type": None,
        "categories_tags": ["produce", "fruits", "kiwifruits", "fresh-kiwifruits"],
        "labels": [],
        "allergens": [],
        "restrictions": [],
    }
    # Table par défaut vide : aucune catégorie n'est mappée
    translated = main_module._translate_off_tags(dict(off), None)
    assert translated["nature"] is None
    assert "kiwifruits" in translated["unmapped_categories"]
    assert "fruits" in translated["unmapped_categories"]

    # L'admin mappe "fruits" ��€��€ "Fruits" (category: nature)
    db = main_module.get_session()
    try:
        ws = db.query(main_module.Workspace).first()
        ws.off_tag_map = [{"off_tag": "fruits", "target": "Fruits", "category": "nature"}]
        translated2 = main_module._translate_off_tags(dict(off), ws)
        assert translated2["nature"] == "Fruits"
        assert "fruits" not in translated2["unmapped_categories"]
        # kiwifruits toujours non mappé
        assert "kiwifruits" in translated2["unmapped_categories"]
    finally:
        db.close()

    # _apply_off_mapping ajoute les tags non mappés à la table
    db = main_module.get_session()
    try:
        ws = db.query(main_module.Workspace).first()
        ws.off_tag_map = [{"off_tag": "fruits", "target": "Fruits", "category": "nature"}]
        main_module._apply_off_mapping(dict(off), ws)
        after = {e["off_tag"]: e.get("target", "") for e in (ws.off_tag_map or [])}
        assert "kiwifruits" in after
        assert after["kiwifruits"] == ""
    finally:
        db.close()


def test_nature_map_propagates_to_product(client, admin_headers, monkeypatch):
    """Nature map propagates to product.
    Aller sur l'onglet Stock > Session de scan, demarrer la session, scanner un code-barres."""
    """La nature se propage comme les labels : un produit importé depuis OFF avec une
    catégorie non mappée reçoit sa nature après modification de product_nature_map
    (sans ré-import manuel), et la notification est purgée pour les éléments modifiés.

    Règles métier : _lookup_openfoodfacts(barcode) + _apply_off_mapping renseignent
    product.nature ; PUT /api/settings (product_nature_map) déclenche la propagation."""
    off_for_barcode = {
        "3017620422003": {
            "product_name": "Kiwis", "quantity": "500 g", "product_type": None,
            "categories_tags": ["produce", "kiwifruits"],
            "labels": [], "allergens": [], "restrictions": [],
        }
    }

    def _off_fake_with_categories(barcode):
        info = off_for_barcode.get(str(barcode))
        if not info:
            return None
        return {
            "barcode": str(barcode),
            "product_name": info.get("product_name"),
            "quantity": info.get("quantity"),
            "serving_size": None,
            "nutrition": {},
            "nutriscore": None,
            "nova_group": None,
            "ecoscore": None,
            "labels": info.get("labels") or [],
            "allergens": info.get("allergens") or [],
            "additives": [],
            "ingredients": [],
            "ingredients_text": None,
            "brands": [],
            "origins": [],
            "manufacturing": [],
            "packaging": [],
            "product_type": info.get("product_type"),
            "categories_tags": info.get("categories_tags") or [],
        }

    monkeypatch.setattr(main_module, "_lookup_openfoodfacts", _off_fake_with_categories)

    # 1. Import depuis OFF : validation d'une session avec la catégorie kiwifruits non mappée
    session_id = client.post("/api/scan-sessions", headers=admin_headers).json()["id"]
    r = client.post(f"/api/scan-sessions/{session_id}/items", headers=admin_headers,
                    json={"barcode": "3017620422003", "unit": "g", "quantity": 1, "price_cents": 0})
    assert r.status_code == 200
    res = client.post(f"/api/scan-sessions/{session_id}/validate", headers=admin_headers)
    assert res.status_code == 200

    db = main_module.get_session()
    try:
        ws = db.query(main_module.Workspace).first()
        product = db.query(main_module.Product).filter(main_module.Product.barcode == "3017620422003").first()
        assert product is not None
        # kiwifruits non mappée ��€��€ nature None + notification « tag non mappé »
        assert product.nature is None
        pairs = {p.get("tag") for p in (ws.product_with_unmapped_off_tags or [])
                 if p.get("barcode") == "3017620422003"}
        assert "kiwifruits" in pairs
    finally:
        db.close()

    # 2. L'assmat mappe la catégorie : la nature doit être renseignée et la notification purgée
    settings = client.get("/api/settings", headers=admin_headers).json()
    current_map = [dict(e) for e in settings["off_tag_map"]]
    for e in current_map:
        if e.get("off_tag") == "kiwifruits":
            e["target"] = "Fruits"
            e["category"] = "nature"
    if not any(e.get("off_tag") == "kiwifruits" for e in current_map):
        current_map.append({"off_tag": "kiwifruits", "target": "Fruits", "category": "nature"})
    r = client.put("/api/settings", headers=admin_headers, json={"off_tag_map": current_map})
    assert r.status_code == 200

    db = main_module.get_session()
    try:
        product = db.query(main_module.Product).filter(main_module.Product.barcode == "3017620422003").first()
        assert product.nature == "Fruits"
        ws = db.query(main_module.Workspace).first()
        remaining = [p for p in (ws.product_with_unmapped_off_tags or [])
                     if p.get("barcode") == "3017620422003" and p.get("tag") == "kiwifruits"]
        assert remaining == []
    finally:
        db.close()


def test_off_tags_new_labels_default(client):
    """Off tags new labels default.
    Aller sur l'onglet Stock > Session de scan, demarrer la session, scanner un code-barres."""
    assert main_module.DEFAULT_OFF_TAG_MAP == []

    off = {
        "product_type": None, "categories_tags": [], "restrictions": [],
        "labels": ["en:no-preservatives", "en:no-nitrites-or-nitrates"],
        "allergens": [],
    }
    translated = main_module._translate_off_tags(dict(off), None)
    # Sans mapping configuré, les labels restent non mappés (target vide)
    assert "Sans conservateur" not in translated["labels"]
    assert "en:no-preservatives" in translated["unmapped_labels"]


def test_scan_item_manual_nature_persists_and_wins(client, admin_headers, monkeypatch):
    """La nature choisie manuellement dans la session de scan est conservée par le PATCH,
    renvoyée par le enrich (le select garde sa valeur) et appliquée au produit à la
    validation, même si OpenFoodFacts propose une autre nature."""
    monkeypatch.setattr(main_module, "_lookup_openfoodfacts", _off_fake({
        "3017620422003": {"name": "Compote pomme", "quantity": "720 g"},
    }))

    session_id = client.post("/api/scan-sessions", headers=admin_headers).json()["id"]
    r = client.post(f"/api/scan-sessions/{session_id}/items", headers=admin_headers,
                    json={"barcode": "3017620422003", "unit": "g", "quantity": 1, "price_cents": 0})
    assert r.status_code == 200
    item_id = r.json()["id"]

    r = client.patch(f"/api/scan-sessions/{session_id}/items/{item_id}", headers=admin_headers,
                     json={"nature": "Compote"})
    assert r.status_code == 200
    assert r.json()["nature"] == "Compote"

    res = client.post(f"/api/scan-sessions/{session_id}/enrich", headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["items"][0]["nature"] == "Compote"

    res = client.post(f"/api/scan-sessions/{session_id}/validate", headers=admin_headers)
    assert res.status_code == 200
    assert res.json()["items_created"] == 1

    db = main_module.get_session()
    try:
        product = db.query(main_module.Product).filter(main_module.Product.barcode == "3017620422003").first()
        assert product is not None
        assert product.nature == "Compote"
    finally:
        db.close()


def test_lookup_off_nutriscore_unknown_treated_as_none(monkeypatch):
    """Nutri-Score "unknown" de OFF → None au lieu de "UNKNOWN".
    Certains produits OFF renvoient nutriscore_grade="unknown" (valeur non évaluée). Le backend doit
    traiter ceci comme un nutri-score absent, pas comme la note "UNKNOWN"."""
    import io
    import json
    from unittest.mock import MagicMock

    off_response = {
        "status": 1,
        "product": {
            "code": "3664346353557",
            "product_name": "Test unknown nutri",
            "nutriscore_grade": "unknown",
            "nova_group": 4,
        },
    }
    mock_resp = MagicMock()
    mock_resp.read.return_value = io.BytesIO(json.dumps(off_response).encode()).getvalue()
    mock_resp.__enter__ = MagicMock(return_value=mock_resp)
    mock_resp.__exit__ = MagicMock(return_value=False)

    monkeypatch.setattr(main_module.urllib.request, "Request", lambda *a, **kw: MagicMock())
    monkeypatch.setattr(main_module.urllib.request, "urlopen", lambda *a, **kw: mock_resp)

    result = main_module._lookup_openfoodfacts("3664346353557")
    assert result["nutriscore"] is None
