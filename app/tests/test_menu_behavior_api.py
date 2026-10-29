"""
Tests comportementaux du flux Menu via API (substitut E2E JS sans navigateur).

Couverture :
- Sélection d'un jour dans le calendrier (fetchMenus + selectMenuDay)
- Ajout d'ingrédient (renderMealCard + addIngredient)
- Suppression d'ingrédient (removeIngredient)
- Sauvegarde du jour (saveMenuDay)
- Application du menu (applyMenuDay consomme le stock)
- Répartition par enfant (renderMealChildBreakdown)
"""
import datetime

from conftest import login


def _buy(client, headers, name, qty, unit, price_cents):
    r = client.post("/api/products/purchase", json={
        "name": name, "unit": unit, "quantity": qty,
        "purchase_price_cents": price_cents, "labels": [], "allergens": [],
    }, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()["product_id"]


def test_menu_select_day_and_add_ingredient(client, admin_headers):
    """Menu select day and add ingredient.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    iso = datetime.date.today().isocalendar()
    year, week = iso[0], iso[1]
    dow = iso[2]

    pid = _buy(client, admin_headers, "Riz", 1000, "g", 300)

    r = client.post("/api/menus", json={
        "year": year, "week": week,
        "entries": [{"day_of_week": dow, "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100}]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
        ]}]
    }, headers=admin_headers)
    assert r.status_code == 200, r.text

    menu = client.get(f"/api/menus?year={year}&week={week}", headers=admin_headers).json()
    day_entry = next(e for e in menu["entries"] if e["day_of_week"] == dow)
    dej = next(m for m in day_entry["meals"] if m["type"] == "dejeuner")
    assert len(dej["ingredients"]) == 1
    assert dej["ingredients"][0]["amount"] == 100

    r2 = client.post("/api/menus", json={
        "year": year, "week": week,
        "entries": [{"day_of_week": dow, "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 200}]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
        ]}]
    }, headers=admin_headers)
    assert r2.status_code == 200, r2.text

    menu2 = client.get(f"/api/menus?year={year}&week={week}", headers=admin_headers).json()
    day2 = next(e for e in menu2["entries"] if e["day_of_week"] == dow)
    dej2 = next(m for m in day2["meals"] if m["type"] == "dejeuner")
    assert len(dej2["ingredients"]) == 1
    assert dej2["ingredients"][0]["product_id"] == pid
    assert dej2["ingredients"][0]["amount"] == 200


def test_menu_remove_ingredient(client, admin_headers):
    """Menu remove ingredient.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    iso = datetime.date.today().isocalendar()
    year, week = iso[0], iso[1]
    dow = iso[2]

    pid = _buy(client, admin_headers, "Pâtes", 500, "g", 200)

    client.post("/api/menus", json={
        "year": year, "week": week,
        "entries": [{"day_of_week": dow, "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [
                {"product_id": pid, "amount": 100},
                {"product_id": pid, "amount": 50}
            ]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
        ]}]
    }, headers=admin_headers)

    menu = client.get(f"/api/menus?year={year}&week={week}", headers=admin_headers).json()
    day = next(e for e in menu["entries"] if e["day_of_week"] == dow)
    dej = next(m for m in day["meals"] if m["type"] == "dejeuner")
    assert len(dej["ingredients"]) == 2

    client.post("/api/menus", json={
        "year": year, "week": week,
        "entries": [{"day_of_week": dow, "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [
                {"product_id": pid, "amount": 100}
            ]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
        ]}]
    }, headers=admin_headers)

    menu2 = client.get(f"/api/menus?year={year}&week={week}", headers=admin_headers).json()
    day2 = next(e for e in menu2["entries"] if e["day_of_week"] == dow)
    dej2 = next(m for m in day2["meals"] if m["type"] == "dejeuner")
    assert len(dej2["ingredients"]) == 1


def test_menu_apply_consumes_stock(client, admin_headers):
    """Menu apply consumes stock.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    iso = datetime.date.today().isocalendar()
    year, week = iso[0], iso[1]
    dow = iso[2]

    pid = _buy(client, admin_headers, "Lait", 1000, "ml", 150)

    children = client.get("/api/children", headers=admin_headers).json()
    child_id = children[0]["id"]

    client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": datetime.date.fromisocalendar(year, week, dow).isoformat(),
        "check_in": "09:00", "check_out": "12:00"
    }, headers=admin_headers)

    client.post("/api/menus", json={
        "year": year, "week": week,
        "entries": [{"day_of_week": dow, "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [
                {"product_id": pid, "amount": 200}
            ]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
        ]}]
    }, headers=admin_headers)

    r = client.post(f"/api/menus/apply?year={year}&week={week}&day_of_week={dow}", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["status"] == "success"
    assert any(e["day_of_week"] == dow for e in data.get("entries", []))

    products = {p["name"]: p for p in client.get("/api/products", headers=admin_headers).json()}
    present_count = data["entries"][0]["present_children"]
    assert products["Lait"]["quantity_in_stock"] == 1000 - 350 * present_count


def test_menu_child_breakdown_calculation(client, admin_headers):
    """Menu child breakdown calculation.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    iso = datetime.date.today().isocalendar()
    year, week = iso[0], iso[1]
    dow = iso[2]

    children = client.get("/api/children", headers=admin_headers).json()
    child = next(c for c in children if c.get("birth_date"))

    client.post("/api/attendance/regularize", json={
        "child_id": child["id"], "date": datetime.date.fromisocalendar(year, week, dow).isoformat(),
        "check_in": "09:00", "check_out": "12:00"
    }, headers=admin_headers)

    product = _buy(client, admin_headers, "Purée", 1000, "g", 100)
    pid = product

    client.post("/api/menus", json={
        "year": year, "week": week,
        "entries": [{"day_of_week": dow, "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [
                {"product_id": pid, "amount": 100}
            ]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
        ]}]
    }, headers=admin_headers)

    r = client.post(f"/api/menus/apply?year={year}&week={week}&day_of_week={dow}", headers=admin_headers)
    assert r.status_code == 200, r.text

    breakdown = client.get(f"/api/menus/breakdown?year={year}&week={week}&day_of_week={dow}", headers=admin_headers).json()
    assert breakdown["day_of_week"] == dow
    assert "children" in breakdown
    assert any(c["child_id"] == child["id"] for c in breakdown["children"])
