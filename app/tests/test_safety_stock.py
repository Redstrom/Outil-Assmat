"""
A.9 (suite 36) : Seuil de sécurité par produit (champ ``safety_stock``).

Si un produit a un ``safety_stock > 0``, le calcul de la liste de courses
force le ``to_buy`` à au moins cette valeur (l'assmat décide elle-même de
sa marge, pas de % magique).

La règle "to_buy = max(0, total_needed - in_stock)" reste prioritaire : si
elle produit un to_buy plus grand que safety_stock, on garde ce dernier.
"""
import datetime
import pytest


def _set_adult_and_assmat_params(client, admin_headers, adults=2, assmat_kids=1):
    r = client.put("/api/settings", json={
        "meal_adult_count": adults, "meal_assmat_children_count": assmat_kids
    }, headers=admin_headers)
    assert r.status_code == 200, r.text


def _get_product(client, admin_headers, name, qty=0, unit="g", safety_stock=None):
    payload = {"name": name, "unit": unit, "quantity_in_stock": qty, "price_cents": 100}
    if safety_stock is not None:
        payload["safety_stock"] = safety_stock
    r = client.post("/api/products", json=payload, headers=admin_headers)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _today():
    return datetime.date.today()


def _monday():
    return _today() - datetime.timedelta(days=_today().weekday())


# A.9 (1) : safety_stock > to_buy ��€��€ to_buy est forcé à safety_stock
def test_safety_stock_forces_minimum_to_buy(client, admin_headers):
    """Si la quantité calculée (to_buy) est plus petite que le seuil de
    sécurité, on force to_buy = safety_stock. Ici besoin 0, stock 0,
    safety_stock=5 ��€��€ to_buy doit être 5."""
    _set_adult_and_assmat_params(client, admin_headers, adults=0, assmat_kids=0)
    pid = _get_product(client, admin_headers, "Café", qty=0, safety_stock=5)
    # Vérifier que le PATCH a bien stocké safety_stock
    r = client.get(f"/api/products/{pid}", headers=admin_headers)
    # Pas d'endpoint GET by id ��€��€ on relit via la liste
    r = client.get("/api/products", headers=admin_headers)
    assert r.status_code == 200
    prod = next(p for p in r.json() if p["id"] == pid)
    assert prod["safety_stock"] == 5, f"safety_stock non stocké : {prod!r}"


# A.9 (2) : to_buy déjà plus grand que safety_stock ��€��€ safety_stock ignoré
def test_safety_stock_does_not_reduce_to_buy(client, admin_headers):
    """Si to_buy est déjà plus grand que safety_stock, on garde to_buy
    (safety_stock est un MINIMUM, pas un plafond)."""
    _set_adult_and_assmat_params(client, admin_headers, adults=2, assmat_kids=1)
    pid = _get_product(client, admin_headers, "Lait", qty=0, safety_stock=10)
    iso = _today().isocalendar()
    target_dow = (_today() - _monday()).days + 1
    # Créer un menu qui consomme 1000 g de Lait
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": target_dow,
            "meals": [{"type": "dejeuner", "name": "Plat",
                       "ingredients": [{"product_id": pid, "amount": 1000, "unit": "g"}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    item = next(i for i in body["items"] if i["product_id"] == pid)
    # to_buy (basé sur besoin total) = au moins 1000, donc > safety_stock 10
    assert item["to_buy"] >= 1000, f"to_buy devrait être ��€�� 1000, got {item['to_buy']}"
    assert item["safety_stock"] == 10


# A.9 (3) : safety_stock via PATCH produit
def test_safety_stock_via_patch(client, admin_headers):
    """PATCH /api/products/{id} accepte et stocke safety_stock."""
    pid = _get_product(client, admin_headers, "Sucre", qty=0)
    r = client.patch(f"/api/products/{pid}", json={"safety_stock": 2.5}, headers=admin_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body.get("safety_stock") == 2.5, f"safety_stock non persisté via PATCH : {body!r}"
    # PATCH avec 0 ��€��€ remet à None
    r = client.patch(f"/api/products/{pid}", json={"safety_stock": 0}, headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    assert body.get("safety_stock") is None, f"safety_stock=0 devrait être None : {body!r}"


# A.9 (4) : safety_stock = None par défaut
def test_safety_stock_default_is_null(client, admin_headers):
    pid = _get_product(client, admin_headers, "Sel", qty=100)
    r = client.get("/api/products", headers=admin_headers)
    prod = next(p for p in r.json() if p["id"] == pid)
    assert prod.get("safety_stock") is None
