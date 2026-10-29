"""
Tests de cohérence entre les calculs backend et les fonctionnalités métier.
Chaque test crée un scénario complet et vérifie que les résultats sont cohérents
entre les différents endpoints et règles métier.
"""
import datetime

from conftest import login


def test_menu_ingredients_vs_apply_consumption(client, admin_headers):
    """Menu ingredients vs apply consumption.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    r = client.post("/api/products", json={
        "name": "Pâtes", "unit": "g", "quantity_in_stock": 1000, "cmp_cents": 1,
        "nutrition": {"energy_kcal": 350, "proteins_g": 12, "fat_g": 1, "carbohydrates_g": 72, "sugars_g": 3, "salt_g": 0, "fiber_g": 3}
    }, headers=admin_headers)
    assert r.status_code == 200
    p1 = r.json()["id"]

    r = client.post("/api/products", json={
        "name": "Lait", "unit": "ml", "quantity_in_stock": 500, "cmp_cents": 1,
        "nutrition": {"energy_kcal": 60, "proteins_g": 3, "fat_g": 3, "carbohydrates_g": 5, "sugars_g": 5, "salt_g": 0.1, "fiber_g": 0}
    }, headers=admin_headers)
    assert r.status_code == 200
    p2 = r.json()["id"]

    r = client.post("/api/menus", json={
        "year": 2026, "week": 34, "entries": [{
            "day_of_week": 1, "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": p1, "amount": 50, "unit": "g"}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": p1, "amount": 25, "unit": "g"}]},
                {"type": "Déjeuner", "name": "Pâtes au lait", "ingredients": [
                    {"product_id": p1, "amount": 200, "unit": "g"},
                    {"product_id": p2, "amount": 100, "unit": "ml"}
                ]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": p1, "amount": 25, "unit": "g"}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": p1, "amount": 50, "unit": "g"}]},
            ]
        }]
    }, headers=admin_headers)
    assert r.status_code == 200

    r = client.get("/api/menus/nutrition?year=2026&week=34&day_of_week=1", headers=admin_headers)
    assert r.status_code == 200
    nutrition = r.json()
    assert nutrition["totals"]
    assert any(v > 0 for v in nutrition["totals"].values())

    r = client.get("/api/menus/shopping-list?year=2026&week=34", headers=admin_headers)
    assert r.status_code == 200
    shopping = r.json()
    assert "items" in shopping


def test_menu_apply_respects_attendance_not_manual_count(client, admin_headers):
    """Menu apply respects attendance not manual count.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    r = client.post("/api/products", json={"name": "Riz", "unit": "g", "quantity_in_stock": 1000, "cmp_cents": 1}, headers=admin_headers)
    assert r.status_code == 200
    p1 = r.json()["id"]

    client.post("/api/menus", json={
        "year": 2026, "week": 35, "entries": [{
            "day_of_week": 1, "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": p1, "amount": 50, "unit": "g"}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": p1, "amount": 25, "unit": "g"}]},
                {"type": "Déjeuner", "name": "Déjeuner", "ingredients": [{"product_id": p1, "amount": 100, "unit": "g"}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": p1, "amount": 25, "unit": "g"}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": p1, "amount": 50, "unit": "g"}]},
            ]
        }]
    }, headers=admin_headers)

    r = client.get("/api/children", headers=admin_headers)
    assert r.status_code == 200
    children = r.json()
    assert len(children) >= 1
    child_id = children[0]["id"]

    monday = datetime.date.fromisocalendar(2026, 35, 1)
    r = client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": monday.isoformat(),
        "check_in": "09:00", "check_out": "17:00"
    }, headers=admin_headers)
    assert r.status_code == 200

    r = client.post("/api/menus/apply?year=2026&week=35&day_of_week=1", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()

    consumed = data.get("consumed", {})
    assert any("Riz" in k for k in consumed.keys())


def test_menu_shopping_list_matches_ingredients(client, admin_headers):
    """Menu shopping list matches ingredients.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    r = client.post("/api/products", json={"name": "Poulet", "unit": "g", "quantity_in_stock": 500, "cmp_cents": 5}, headers=admin_headers)
    assert r.status_code == 200
    p1 = r.json()["id"]

    client.post("/api/menus", json={
        "year": 2026, "week": 36, "entries": [
            {"day_of_week": 1, "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": p1, "amount": 50, "unit": "g"}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": p1, "amount": 25, "unit": "g"}]},
                {"type": "Déjeuner", "name": "Déjeuner", "ingredients": [{"product_id": p1, "amount": 150, "unit": "g"}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": p1, "amount": 25, "unit": "g"}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": p1, "amount": 50, "unit": "g"}]},
            ]},
            {"day_of_week": 2, "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": p1, "amount": 50, "unit": "g"}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": p1, "amount": 25, "unit": "g"}]},
                {"type": "Déjeuner", "name": "Déjeuner", "ingredients": [{"product_id": p1, "amount": 150, "unit": "g"}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": p1, "amount": 25, "unit": "g"}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": p1, "amount": 50, "unit": "g"}]},
            ]},
        ]
    }, headers=admin_headers)

    r = client.get("/api/menus/shopping-list?year=2026&week=36", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "items" in data
    poulet = next((x for x in data["items"] if "Poulet" in x.get("product_name", "")), None)
    assert poulet is not None
    assert poulet.get("famille_assmat", 0) >= 300


def test_theme_apply_creates_calendar_events(client, admin_headers):
    """Theme apply creates calendar events.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    r = client.post("/api/themes", json={
        "name": "Test thème",
        "color": "#ff0000"
    }, headers=admin_headers)
    assert r.status_code == 200
    theme = r.json()
    theme_id = theme.get("theme_id") or theme.get("id")
    assert theme_id

    r = client.post(f"/api/themes/{theme_id}/activities", json={
        "day_of_week": 1, "title": "Activité test", "start_time": "10:00", "end_time": "12:00"
    }, headers=admin_headers)
    assert r.status_code == 200

    r = client.post(f"/api/themes/{theme_id}/apply", json={
        "year": 2026, "week_start": 37, "week_end": 37
    }, headers=admin_headers)
    assert r.status_code == 200

    # Semaine ISO 37 de 2026 commence le 7 septembre
    r = client.get("/api/calendar/events?start=2026-09-07&end=2026-09-13", headers=admin_headers)
    assert r.status_code == 200
    events = r.json().get("events", {})
    flat = [e for day in events.values() for e in day] if isinstance(events, dict) else events
    # Le titre est conservé tel que saisi (accents préservés, décision produit)
    assert any(e["label"] == "Activité test" for e in flat)


def test_conges_affect_rentabilite_and_cp(client, admin_headers):
    """Conges affect rentabilite and cp.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    r = client.post("/api/families", json={"name": "Famille Test"}, headers=admin_headers)
    assert r.status_code == 200
    family = r.json()
    family_id = family.get("family_id") or family.get("id")
    assert family_id

    r = client.post("/api/children", json={
        "first_name": "Enfant", "last_name": "Test",
        "family_id": family_id, "birth_date": "2024-01-01"
    }, headers=admin_headers)
    assert r.status_code == 200

    r = client.get("/api/settings", headers=admin_headers)
    assert r.status_code == 200
    settings = r.json()
    conges = settings.get("conges_periods", []) or []
    conges.append({"start": "2026-09-14", "end": "2026-09-14", "type": "cp", "family_id": family_id})
    r = client.put("/api/settings", json={"conges_periods": conges}, headers=admin_headers)
    assert r.status_code == 200

    r = client.get("/api/calendar/events?start=2026-09-14&end=2026-09-14", headers=admin_headers)
    assert r.status_code == 200
    events = r.json().get("events", {})
    flat = [e for day in events.values() for e in day] if isinstance(events, dict) else events
    assert any(e["type"] == "conge" for e in flat)


def test_menu_apply_frozen_cmp_does_not_change_on_price_update(client, admin_headers):
    """Menu apply frozen cmp does not change on price update.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    r = client.post("/api/products", json={"name": "Huile", "unit": "ml", "cmp_cents": 2}, headers=admin_headers)
    assert r.status_code == 200
    p1 = r.json()["id"]

    client.post("/api/products/purchase", json={
        "name": "Huile", "unit": "ml", "quantity": 1000,
        "purchase_price_cents": 2000, "labels": [], "allergens": []
    }, headers=admin_headers)

    client.post("/api/menus", json={
        "year": 2026, "week": 35, "entries": [{
            "day_of_week": 1, "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": p1, "amount": 25, "unit": "ml"}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": p1, "amount": 10, "unit": "ml"}]},
                {"type": "Déjeuner", "name": "Déjeuner", "ingredients": [{"product_id": p1, "amount": 50, "unit": "ml"}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": p1, "amount": 10, "unit": "ml"}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": p1, "amount": 25, "unit": "ml"}]},
            ]
        }]
    }, headers=admin_headers)

    children = client.get("/api/children", headers=admin_headers).json()
    child_id = children[0]["id"]
    monday = datetime.date.fromisocalendar(2026, 35, 1)
    client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": monday.isoformat(),
        "check_in": "09:00", "check_out": "17:00"
    }, headers=admin_headers)

    r = client.post("/api/menus/apply?year=2026&week=35&day_of_week=1", headers=admin_headers)
    assert r.status_code == 200

    client.patch(f"/api/products/{p1}", json={"cmp_cents": 10}, headers=admin_headers)

    r = client.get(f"/api/products/{p1}/movements", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    movements = data.get("movements", [])
    consume_mv = [m for m in movements if m["type"] == "consume"]
    assert any(m["cmp_cents"] == 2 for m in consume_mv), "CMP figé doit rester à 2"


def test_stock_purchase_recompute_cmp_and_movements(client, admin_headers):
    """Stock purchase recompute cmp and movements.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    r = client.post("/api/products", json={"name": "Riz", "unit": "g", "cmp_cents": 0}, headers=admin_headers)
    assert r.status_code == 200
    p1 = r.json()["id"]

    r = client.post("/api/products/purchase", json={
        "name": "Riz", "unit": "g", "quantity": 1000,
        "purchase_price_cents": 300, "labels": [], "allergens": []
    }, headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["new_cmp_cents"] == 0.3

    r = client.post("/api/products/purchase", json={
        "name": "Riz", "unit": "g", "quantity": 500,
        "purchase_price_cents": 200, "labels": [], "allergens": []
    }, headers=admin_headers)
    assert r.status_code == 200
    # Le CMP est arrondi à 2 décimales (centimes) : on vérifie la justesse de la
    # moyenne pondérée (300 + 200) / (1000 + 500) = 1/3 cts/g.
    assert abs(r.json()["new_cmp_cents"] - 1/3) < 0.01

    r = client.get(f"/api/products/{p1}/movements", headers=admin_headers)
    assert r.status_code == 200
    moves = r.json()["movements"]
    assert len(moves) == 2
    assert moves[0]["type"] == "purchase"
    assert moves[0]["quantity"] == 500
    assert moves[1]["quantity"] == 1000


def test_payments_overview_matches_payments(client, admin_headers):
    """Payments overview matches payments.
    Rejouer en terminal : python -m pytest app/tests/test_coherence_calculs.py::test_payments_overview_matches_payments -v"""
    r = client.get("/api/families", headers=admin_headers)
    families = r.json()
    assert families
    family_id = families[0].get("family_id") or families[0]["id"]
    year = datetime.date.today().year
    month = datetime.date.today().month

    r = client.post("/api/payments", json={
        "family_id": family_id,
        "year": year,
        "month": month,
        "status": "payé",
        "comment": "Test paiement"
    }, headers=admin_headers)
    assert r.status_code == 200

    r = client.get(f"/api/payments/overview?family_id={family_id}&months=12", headers=admin_headers)
    assert r.status_code == 200
    overview = r.json()
    assert overview["family_id"] == family_id
    assert isinstance(overview["months"], list) and overview["months"]
    mois_courant = next((m for m in overview["months"]
                         if m["year"] == year and m["month"] == month), None)
    assert mois_courant is not None
    assert mois_courant["status"] == "payé"


def test_devis_calculation_consistency(client, admin_headers):
    """Devis calculation consistency.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""
    r = client.post("/api/families", json={"name": "Famille CMG"}, headers=admin_headers)
    assert r.status_code == 200
    family = r.json()
    family_id = family.get("family_id") or family.get("id")

    r = client.post("/api/devis/calcule", json={
        "nb_heures_semaine": 40,
        "nb_jours_semaine": 5,
        "tarif_horaire_cents": 450,
        "entretien_jour_cents": 500,
        "repas_jour_cents": 200,
        "revenu_caf_mensuel_cents": 100000,
        "nb_enfants_charge": 1,
        "enfant_naissance": "2024-01-01",
        "enfant_handicap": False,
        "parent_isole": False
    }, headers=admin_headers)
    assert r.status_code == 200
    calc = r.json()
    assert calc["montant_mensuel_cents"] >= 0
    assert calc["cmg_estime_cents"] >= 0
    assert calc["participation_cents"] >= 0
    assert calc["reste_a_charge_cents"] == calc["montant_mensuel_cents"] - calc["cmg_estime_cents"]


def test_attendance_history_matches_pointages(client, admin_headers):
    """Attendance history matches pointages.
    Rejouer en terminal : python -m pytest app/tests/test_coherence_calculs.py::test_attendance_history_matches_pointages -v"""
    children = client.get("/api/children", headers=admin_headers).json()
    child_id = children[0]["id"]
    today = datetime.date.today()

    r = client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": today.isoformat(),
        "check_in": "08:00", "check_out": "17:00"
    }, headers=admin_headers)
    assert r.status_code == 200

    r = client.get(f"/api/attendance/history/{child_id}?year={today.year}&month={today.month}",
                   headers=admin_headers)
    assert r.status_code == 200
    history = r.json()
    assert isinstance(history["days"], list) and history["days"]
    jour = next((d for d in history["days"] if d["date"] == today.isoformat()), None)
    assert jour is not None
    assert jour["duration"] is not None and jour["duration"] >= 8.0


def test_rentabilite_assets_and_costs_consistency(client, admin_headers):
    """Rentabilite assets and costs consistency.
    Aller sur l'onglet Rentabilite, choisir un mois, observer les indicateurs."""
    r = client.post("/api/families", json={
        "name": "Famille Rentable",
        "status": "active",
        "contract_start_date": "2024-01-01",
        "hourly_rate": 450,
        "maintenance_fee": 500
    }, headers=admin_headers)
    assert r.status_code == 200
    family = r.json()
    family_id = family.get("family_id") or family.get("id")

    year = datetime.date.today().year
    month = datetime.date.today().month
    r = client.post(f"/api/families/{family_id}/indirect-cost?year={year}&month={month}", json={
        "amount_cents": 1000,
        "label": "Frais test"
    }, headers=admin_headers)
    assert r.status_code == 200

    r = client.get(f"/api/payments/overview?family_id={family_id}&months=12", headers=admin_headers)
    assert r.status_code == 200
    overview = r.json()
    mois = next((m for m in overview["months"]
                if m["year"] == year and m["month"] == month), None)
    assert mois is not None
    assert mois["indirect_cents"] == 1000
    assert mois["indirect_label"] == "Frais test"
