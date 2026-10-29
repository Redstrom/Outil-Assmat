"""
Tests de la table de conversion d'unités et des portions de repas (lot 12.5) :
- Achat stock : « 1 kg de riz » ��€��€ 1000 g en base, « 25 cl » ��€��€ 250 ml, CMP recalculé
- Endpoint /api/unit-conversions (options g/kg, ml/l/cl, pièce + ustensiles)
- Menus : quantité par personne (1 portion = 1 personne) ; consommation proportionnelle
  aux enfants présents selon les proportions par âge ; valeur consommée FIGàE
  au CMP du jour d'application (un changement de CMP ultérieur ne modifie rien).
"""
import datetime

from conftest import login


def _buy(client, admin_headers, name, qty, unit, price_cents):
    r = client.post("/api/products/purchase", json={
        "name": name, "unit": unit, "quantity": qty,
        "purchase_price_cents": price_cents, "labels": [], "allergens": [],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_purchase_kg_to_grams(client, admin_headers):
    """Purchase kg to grams.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    _buy(client, admin_headers, "Riz basmati", 1, "kg", 300)
    _buy(client, admin_headers, "Lait demi-écrémé", 25, "cl", 60)

    products = {p["name"]: p for p in client.get("/api/products", headers=admin_headers).json()}
    assert products["Riz basmati"]["quantity_in_stock"] == 1000
    assert products["Riz basmati"]["unit"] == "g"
    assert products["Riz basmati"]["cmp_cents"] == 0.3  # 300 / 1000 = 0,3 cts/g
    assert products["Lait demi-écrémé"]["quantity_in_stock"] == 250
    assert products["Lait demi-écrémé"]["unit"] == "ml"


def test_purchase_recompute_cmp_with_conversion(client, admin_headers):
    """Purchase recompute cmp with conversion.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    _buy(client, admin_headers, "Yaourts nature", 6, "unité", 180)  # 30 cts / yaourt
    res = _buy(client, admin_headers, "Yaourts nature", 4, "unité", 100)  # 25 cts / yaourt
    products = {p["name"]: p for p in client.get("/api/products", headers=admin_headers).json()}
    yaourts = products["Yaourts nature"]
    assert yaourts["quantity_in_stock"] == 10
    # CMP = (6*30 + 100) / 10 = 280/10 = 28
    assert yaourts["cmp_cents"] == 28
    assert res["new_stock"] == 10


def test_purchase_invalid_conversion(client, admin_headers):
    """Purchase invalid conversion.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    r = client.post("/api/products/purchase", json={
        "name": "Riz", "unit": "kg", "quantity": 0, "purchase_price_cents": 100,
        "labels": [], "allergens": [],
    }, headers=admin_headers)
    assert r.status_code == 400

    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    assert client.post("/api/products/purchase", json={
        "name": "Riz", "unit": "kg", "quantity": 1, "purchase_price_cents": 100,
        "labels": [], "allergens": [],
    }, headers=parent1[0]).status_code == 403


def test_unit_conversions_endpoint(client, admin_headers, parent1_headers):
    """Unit conversions endpoint.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    r = client.get("/api/unit-conversions", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["factors"]["kg"] == 1000
    assert data["factors"]["l"] == 1000
    assert data["factors"]["cl"] == 10
    assert data["factors"]["cuillère à soupe"] == 15
    assert "g" in data["options"]["g"] and "kg" in data["options"]["g"]
    assert "ml" in data["options"]["ml"] and "l" in data["options"]["ml"] and "cl" in data["options"]["ml"]
    assert "unité" in data["options"]["unit"]
    assert client.get("/api/unit-conversions", headers=parent1_headers).status_code == 403


def test_menu_ingredient_kg_conversion(client, admin_headers):
    """Menu ingredient kg conversion.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    _buy(client, admin_headers, "Riz", 1, "kg", 300)
    product = next(p for p in client.get("/api/products", headers=admin_headers).json()
                   if p["name"] == "Riz")

    iso = datetime.date.today().isocalendar()
    entries = [{
        "day_of_week": iso[2],
        "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": product["id"], "amount": 50, "unit": "kg"}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": product["id"], "amount": 25, "unit": "kg"}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": product["id"], "amount": 1, "unit": "kg"}]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": product["id"], "amount": 25, "unit": "kg"}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": product["id"], "amount": 50, "unit": "kg"}]},
        ]
    }]
    r = client.post("/api/menus", json={"year": iso[0], "week": iso[1], "entries": entries},
                    headers=admin_headers)
    assert r.status_code == 200

    menu = client.get(f"/api/menus?year={iso[0]}&week={iso[1]}", headers=admin_headers).json()
    day = next(e for e in menu["entries"] if e["day_of_week"] == iso[2])
    dejeuner = next(m for m in day["meals"] if m["type"] == "dejeuner")
    assert dejeuner["ingredients"][0]["amount"] == 1000  # 1 kg ��€��€ 1000 g


def test_menu_apply_portion_scaling(client, admin_headers):
    """Menu apply portion scaling.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    _buy(client, admin_headers, "Riz", 2, "kg", 300)  # 2000 g en stock pour couvrir 1400 g consommés
    product = next(p for p in client.get("/api/products", headers=admin_headers).json()
                   if p["name"] == "Riz")

    today0 = datetime.date.today()
    past = today0 - datetime.timedelta(days=14)
    day_date = past - datetime.timedelta(days=(past.weekday() - 3) % 7)  # jeudi passé, jour ISO 4
    iso = day_date.isocalendar()

    # Supprimer toutes les présences ET schedules (depuis 03/09/2026 : fallback planning)
    from database import get_session, Attendance, Schedule
    db = get_session()
    try:
        db.query(Attendance).delete()
        db.query(Schedule).delete()
        db.commit()
    finally:
        db.close()

    # Utiliser les enfants démo existants (4 enfants ��€��€ 400% avec targets vides)
    children = client.get("/api/children", headers=admin_headers).json()
    assert len(children) >= 4, "Besoin de 4 enfants pour le test"
    child_ids = [c["id"] for c in children[:4]]
    for cid in child_ids:
        client.post("/api/attendance/regularize", json={
            "child_id": cid, "date": day_date.isoformat(),
            "check_in": "08:00", "check_out": "12:00"
        }, headers=admin_headers)

    entries = [{
        "day_of_week": 4,
        "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": product["id"], "amount": 50}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": product["id"], "amount": 25}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": product["id"], "amount": 200}]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": product["id"], "amount": 25}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": product["id"], "amount": 50}]},
        ]
    }]
    r = client.post("/api/menus", json={"year": iso[0], "week": iso[1], "entries": entries},
                    headers=admin_headers)
    assert r.status_code == 200

    r = client.post(f"/api/menus/apply?year={iso[0]}&week={iso[1]}&day_of_week=4",
                    headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "success"
    assert "Riz" in data["consumed"]
    # 4 enfants présents à 350 g à 100% = 1400 g
    assert data["consumed"]["Riz"] == 1400
    assert data["entries"][0]["present_children"] == 4

    # Sans enfants présents ��€��€ aucune consommation
    _buy(client, admin_headers, "Riz", 1, "kg", 300)
    r = client.post("/api/menus", json={"year": iso[0], "week": iso[1], "entries": [
        {"day_of_week": 3, "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": product["id"], "amount": 50}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": product["id"], "amount": 25}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": product["id"], "amount": 500}]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": product["id"], "amount": 25}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": product["id"], "amount": 50}]},
        ]},
    ]}, headers=admin_headers)
    assert r.status_code == 200
    r = client.post(f"/api/menus/apply?year={iso[0]}&week={iso[1]}&day_of_week=3",
                    headers=admin_headers)
    assert r.json()["consumed"]["Riz"] == 0  # pas d'enfants présents ��€��€ 0 consommé


def test_menu_apply_consume_at_least_unit_with_low_age_pct(client, admin_headers):
    """Menu apply consume at least unit with low age pct.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer.
    Avec des proportions par âge < 100 % (ex. 24m+ = 35 %), un seul enfant présent
    donnait round(1 à 35 / 100) = 0 : le stock n'était pas consommé du tout.
    Régression : une portion servie consomme au moins 1 unité (arrondi supérieur)."""
    _buy(client, admin_headers, "Compote pct", 10, "unité", 100)  # 10 pots en stock
    product = next(p for p in client.get("/api/products", headers=admin_headers).json()
                   if p["name"] == "Compote pct")

    # Proportions par âge : 24m+ = 35 % (le défaut serait 100 % et masquerait le bug)
    r = client.put("/api/settings", json={"meal_age_targets": {"24m+": 35}}, headers=admin_headers)
    assert r.status_code == 200, r.text

    # Purge des présences + schedules du seed pour un état contrôlé
    from database import get_session, Attendance, Schedule
    db = get_session()
    try:
        db.query(Attendance).delete()
        db.query(Schedule).delete()
        db.commit()
    finally:
        db.close()

    # Un seul enfant 24m+ (3 ans) ��€��€ child_total_pct = 35
    family = client.post("/api/families", json={"name": "Famille Pct"}, headers=admin_headers).json()
    family_id = family.get("family_id") or family["id"]
    crea = client.post("/api/children", json={
        "family_id": family_id, "first_name": "Léo", "last_name": "Test",
        "birth_date": (datetime.date.today() - datetime.timedelta(days=365 * 3)).isoformat()
    }, headers=admin_headers).json()
    child_id = crea.get("child_id") or crea["id"]

    today0 = datetime.date.today()
    past = today0 - datetime.timedelta(days=14)
    monday = past - datetime.timedelta(days=past.weekday() % 7)  # lundi passé
    iso = monday.isocalendar()
    r = client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": monday.isoformat(),
        "check_in": "08:00", "check_out": "18:00"
    }, headers=admin_headers)
    assert r.status_code == 200, r.text

    entries = [{"day_of_week": 1, "meals": [
        {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": product["id"], "amount": 1}]},
        {"type": "collation", "name": "Collation", "ingredients": [{"product_id": product["id"], "amount": 1}]},
        {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": product["id"], "amount": 1}]},
        {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": product["id"], "amount": 1}]},
        {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": product["id"], "amount": 1}]},
    ]}]
    r = client.post("/api/menus", json={"year": iso[0], "week": iso[1], "entries": entries},
                    headers=admin_headers)
    assert r.status_code == 200, r.text

    applied = client.post(f"/api/menus/apply?year={iso[0]}&week={iso[1]}&day_of_week=1",
                          headers=admin_headers).json()
    assert applied["status"] == "success"
    # 5 repas à 1 unité : 0,35 ��€��€ 1 pot (avant fix : round(0,35)=0, stock non déduit)
    assert applied["consumed"]["Compote pct"] == 5

    compote_after = next(p for p in client.get("/api/products", headers=admin_headers).json()
                         if p["name"] == "Compote pct")
    assert compote_after["quantity_in_stock"] == 5  # 10 - 5 pots consommés


def test_repas_stock_cmp_frozen(client, admin_headers):
    """Repas stock cmp frozen.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    """La valeur consommée par un menu est FIGàE au CMP du jour d'application :
    un achat ultérieur qui fait bouger le CMP ne change pas les montants déjà consommés
    (ni la couverture des repas dans la rentabilité)."""
    _buy(client, admin_headers, "Purée figée", 1000, "g", 10000)
    product = next(p for p in client.get("/api/products", headers=admin_headers).json()
                   if p["name"] == "Purée figée")
    assert product["cmp_cents"] == 10

    today = datetime.date.today()
    iso_year, iso_week, dow = today.isocalendar()

    # 50 g par personne
    r = client.post("/api/menus", json={
        "year": iso_year, "week": iso_week,
        "entries": [{"day_of_week": dow,
                     "meals": [
                         {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": product["id"], "amount": 25}]},
                         {"type": "collation", "name": "Collation", "ingredients": [{"product_id": product["id"], "amount": 10}]},
                         {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": product["id"], "amount": 50}]},
                         {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": product["id"], "amount": 10}]},
                         {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": product["id"], "amount": 25}]},
                     ]}]
    }, headers=admin_headers)
    assert r.status_code == 200

    children = client.get("/api/children", headers=admin_headers).json()
    client.post("/api/attendance/regularize", json={
        "child_id": children[0]["id"], "date": today.isoformat(),
        "check_in": "08:00", "check_out": "12:00"
    }, headers=admin_headers)
    client.post("/api/attendance/regularize", json={
        "child_id": children[1]["id"], "date": today.isoformat(),
        "check_in": "09:00", "check_out": "12:30"
    }, headers=admin_headers)

    r = client.post(f"/api/menus/apply?year={iso_year}&week={iso_week}&day_of_week={dow}",
                    headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["consumed"]["Purée figée"] == 240  # 2 enfants présents à 120 g = 240 g

    renta_before = client.get(f"/api/rentabilite?year={today.year}&month={today.month}",
                              headers=admin_headers).json()
    before_stock = renta_before["repas"]["stock_cents"]
    assert before_stock >= 500  # ��€�� 50 g à 10 cts (figé)

    # Nouveau CMP pondéré : (760*10 + 20000) / 1760 ��€��œ 15.68 cts/g ; la trace reste figée
    _buy(client, admin_headers, "Purée figée", 1000, "g", 20000)
    products = {p["name"]: p for p in client.get("/api/products", headers=admin_headers).json()}
    assert products["Purée figée"]["cmp_cents"] == 15.68

    renta_after = client.get(f"/api/rentabilite?year={today.year}&month={today.month}",
                             headers=admin_headers).json()
    assert renta_after["repas"]["stock_cents"] == before_stock  # inchangé (100 g à 10 cts)


def test_menu_shopping_list(client, admin_headers):
    """Menu shopping list.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    _buy(client, admin_headers, "Riz", 1, "kg", 300)  # 1000 g en stock
    product = next(p for p in client.get("/api/products", headers=admin_headers).json()
                   if p["name"] == "Riz")

    # Supprimer les présences ET le planning par défaut pour ne pas fausser
    # le calcul (depuis 03/09/2026 : fallback planning dans la liste de courses).
    from database import get_session, Attendance, Schedule
    db = get_session()
    try:
        db.query(Attendance).delete()
        db.query(Schedule).delete()
        db.commit()
    finally:
        db.close()

    iso = datetime.date.today().isocalendar()
    r = client.post("/api/menus", json={"year": iso[0], "week": iso[1], "entries": [
        {"day_of_week": 1, "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": product["id"], "amount": 50}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": product["id"], "amount": 25}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": product["id"], "amount": 200}]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": product["id"], "amount": 25}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": product["id"], "amount": 50}]},
        ]},
        {"day_of_week": 2, "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": product["id"], "amount": 50}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": product["id"], "amount": 25}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": product["id"], "amount": 200}]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": product["id"], "amount": 25}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": product["id"], "amount": 50}]},
        ]},
    ]}, headers=admin_headers)
    assert r.status_code == 200

    data = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers).json()
    assert data["year"] == iso[0] and data["week"] == iso[1]
    item = next(i for i in data["items"] if i["product_name"] == "Riz")
    # Pas d'enfants planifiés/pointés (fixture purge Attendance + Schedule)
    # ��€��€ stock_professionnel = 0
    # Règle 03/09/2026 16h46 (utilisatrice) : si aucun enfant éligible ce jour,
    # le foyer est pris à 100% (1 portion = 1 famille), indépendamment de
    # meal_adult_count et meal_assmat_children_count.
    # ��€��€ famille_assmat = 350g (total/jour) à 100% à 2 jours = 700
    assert item["stock_professionnel"] == 0
    assert item["famille_assmat"] == 700  # 100% à 350 à 2 jours
    assert item["total_needed"] == 700     # stock_professionnel + famille_assmat
    assert item["in_stock"] == 1000
    # Règle 03/09/2026 : to_buy = max(0, total_needed - in_stock - already_consumed).
    # = max(0, 700 - 1000 - 0) = 0 (le stock couvre le besoin foyer seul).
    assert item["to_buy"] == 0

    # Semaine sans menu ��€��€ liste vide
    empty_week = iso[1] + 1 if iso[1] < 52 else 1
    data = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={empty_week}", headers=admin_headers).json()
    assert data["items"] == []

    # Parent : lecture seule interdite
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    assert client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=parent1[0]).status_code == 403


def test_menu_replace_for_child(client, admin_headers):
    """Menu replace for child.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    _buy(client, admin_headers, "Pâtes", 2, "kg", 200)       # 2000 g en stock
    _buy(client, admin_headers, "Steak haché", 500, "g", 800) # 500 g en stock
    products = {p["name"]: p for p in client.get("/api/products", headers=admin_headers).json()}
    pates = products["Pâtes"]
    steak = products["Steak haché"]

    # Supprimer toutes les présences ET schedules (depuis 03/09/2026 : fallback planning)
    from database import get_session, Attendance, Schedule
    db = get_session()
    try:
        db.query(Attendance).delete()
        db.query(Schedule).delete()
        db.commit()
    finally:
        db.close()

    # Créer 2 enfants à 100% (24m+) pour un calcul déterministe
    family = client.post("/api/families", json={"name": "Famille Replace"}, headers=admin_headers).json()
    family_id = family.get("family_id") or family["id"]

    child1_resp = client.post("/api/children", json={
        "first_name": "Léo", "last_name": "Test",
        "family_id": family_id,
        "birth_date": (datetime.date.today() - datetime.timedelta(days=365*3)).isoformat()
    }, headers=admin_headers).json()
    child1_id = child1_resp["child_id"]

    child2_resp = client.post("/api/children", json={
        "first_name": "Chloé", "last_name": "Test",
        "family_id": family_id,
        "birth_date": (datetime.date.today() - datetime.timedelta(days=365*3)).isoformat()
    }, headers=admin_headers).json()
    child2_id = child2_resp["child_id"]

    # Planning : les deux enfants sont présents lundi
    for cid in (child1_id, child2_id):
        client.post("/api/schedules", json={"child_id": cid, "day_of_week": 1, "planned_arrival": "08:00", "planned_departure": "18:00"}, headers=admin_headers)

    iso = datetime.date.today().isocalendar()
    r = client.post("/api/menus", json={"year": iso[0], "week": iso[1], "entries": [
        {"day_of_week": 1, "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pates["id"], "amount": 100}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pates["id"], "amount": 50}]},
            {"type": "dejeuner", "name": "Pâtes", "ingredients": [
                {"product_id": pates["id"], "amount": 200},
                {"product_id": steak["id"], "amount": 50, "replace_for": [child1_id]}
            ]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pates["id"], "amount": 50}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pates["id"], "amount": 100}]},
        ]}
    ]}, headers=admin_headers)
    assert r.status_code == 200, r.text

    menu_get = client.get(f"/api/menus?year={iso[0]}&week={iso[1]}", headers=admin_headers).json()
    meal = next(m for m in menu_get["entries"][0]["meals"] if m["type"] == "dejeuner")
    assert len(meal["ingredients"]) == 2
    assert meal["ingredients"][0]["replace_for"] is None
    assert meal["ingredients"][1]["replace_for"] == ["Léo"]

    # Présence : les 2 enfants sont présents ��€��€ consommation pâtes 850g + steak 50g
    client.post("/api/attendance/regularize", json={"child_id": child1_id, "date": str(datetime.date.fromisocalendar(iso[0], iso[1], 1)), "check_in": "08:00", "check_out": "18:00"}, headers=admin_headers)
    client.post("/api/attendance/regularize", json={"child_id": child2_id, "date": str(datetime.date.fromisocalendar(iso[0], iso[1], 1)), "check_in": "08:00", "check_out": "18:00"}, headers=admin_headers)

    apply_r = client.post(f"/api/menus/apply?year={iso[0]}&week={iso[1]}&day_of_week=1", headers=admin_headers)
    assert apply_r.status_code == 200, apply_r.text
    apply_data = apply_r.json()
    assert apply_data["status"] == "success"
    assert "Pâtes" in apply_data["consumed"]
    assert apply_data["consumed"]["Pâtes"] == 1000   # 500 g à 2 enfants à 100% = 1000 g
    assert "Steak haché" in apply_data["consumed"]
    assert apply_data["consumed"]["Steak haché"] == 50  # 50 g à 1 enfant remplacé = 50 g

    # Stock après application
    pates_after = next(p for p in client.get("/api/products", headers=admin_headers).json() if p["name"] == "Pâtes")
    steak_after = next(p for p in client.get("/api/products", headers=admin_headers).json() if p["name"] == "Steak haché")
    assert pates_after["quantity_in_stock"] == 1000  # 2000 g - 1000 g consommés
    assert steak_after["quantity_in_stock"] == 450   # 500 g - 50 g consommés pour 1 enfant remplacé

    # Liste de courses : le remplacement est inclus dans le stock professionnel
    shop = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers).json()
    pates_item = next(i for i in shop["items"] if i["product_name"] == "Pâtes")
    steak_item = next(i for i in shop["items"] if i["product_name"] == "Steak haché")
    assert pates_item["stock_professionnel"] == 1000   # 2 enfants présents à 500 g = 1000 g
    assert steak_item["stock_professionnel"] == 50     # 1 enfant remplacé présent à 50 g = 50 g
    assert pates_item["famille_assmat"] == 1250         # 2 adultes à 500 g + 1 enfant assmat à 50% à 500 g = 1250 g
    assert steak_item["famille_assmat"] == 0            # remplacement non compté dans la famille
    assert pates_item["total_needed"] == 2250           # 1000 + 1250
    assert steak_item["total_needed"] == 50
