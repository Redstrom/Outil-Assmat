"""
Tests du journal des entrées/sorties de stock (lot retour utilisateur « fiche article ») :
- Les achats, les consommations de menu et les ajustements créent des lignes datées
  avec CMP figé au moment du mouvement et solde après opération.
- Ajouter / corriger / supprimer une ligne régularise le stock (stock = somme des variations).
- Ajustement d'inventaire : saisie de la quantité réelle comptée.
- Migration : les produits existants sans historique reçoivent une ligne de départ.
"""
import datetime

from conftest import login

from database import get_session, Product, StockConsumption
import main as main_module


def _buy(client, admin_headers, name, qty, unit, price_cents):
    r = client.post("/api/products/purchase", json={
        "name": name, "unit": unit, "quantity": qty,
        "purchase_price_cents": price_cents, "labels": [], "allergens": [],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    return r.json()


def _pid(client, admin_headers, name):
    products = client.get("/api/products", headers=admin_headers).json()
    return next(p for p in products if p["name"] == name)["id"]


def _movs(client, admin_headers, pid):
    r = client.get(f"/api/products/{pid}/movements", headers=admin_headers)
    assert r.status_code == 200
    return r.json()


def test_purchase_creates_movement(client, admin_headers):
    """Purchase creates movement.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    _buy(client, admin_headers, "Riz basmati", 1, "kg", 300)
    pid = _pid(client, admin_headers, "Riz basmati")
    data = _movs(client, admin_headers, pid)
    assert data["quantity_in_stock"] == 1000
    assert data["cmp_cents"] == 0.3  # 300 / 1000 g ��€��€ 0,3 cts/g (Float)
    assert len(data["movements"]) == 1
    m = data["movements"][0]
    assert m["type"] == "purchase" and m["type_label"] == "Entrée"
    assert m["quantity"] == 1000
    assert m["balance_after"] == 1000
    assert m["price_cents"] == 300
    assert m["date"] == datetime.date.today().isoformat()


def test_manual_movement_sortie_and_entree(client, admin_headers):
    """Manual movement sortie and entree.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    _buy(client, admin_headers, "Yaourts nature", 10, "unité", 200)
    pid = _pid(client, admin_headers, "Yaourts nature")

    # Sortie manuelle pour régulariser (ex. donnés à une autre famille)
    r = client.post(f"/api/products/{pid}/movements", json={
        "type": "consume", "quantity": 3, "unit": "unité",
        "date": datetime.date.today().isoformat(), "note": "Donnés à la voisine",
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["new_stock"] == 7

    # Entrée manuelle avec prix : CMP pondéré = (7*20 + 60) / (7+3) = 20
    r = client.post(f"/api/products/{pid}/movements", json={
        "type": "purchase", "quantity": 3, "unit": "unité", "price_cents": 60,
        "date": datetime.date.today().isoformat(),
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["new_stock"] == 10
    assert r.json()["new_cmp_cents"] == 20

    data = _movs(client, admin_headers, pid)
    assert data["quantity_in_stock"] == 10
    types = [m["type"] for m in data["movements"]]
    assert types == ["purchase", "consume", "purchase"]  # plus récent en premier
    sortie = next(m for m in data["movements"] if m["note"] == "Donnés à la voisine")
    assert sortie["quantity"] == -3
    assert sortie["cmp_cents"] == 20  # CMP figé au moment de la sortie


def test_consume_over_stock_refused(client, admin_headers):
    """Consume over stock refused.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    _buy(client, admin_headers, "Lait", 1, "l", 120)
    pid = _pid(client, admin_headers, "Lait")
    r = client.post(f"/api/products/{pid}/movements", json={
        "type": "consume", "quantity": 2, "unit": "l",
    }, headers=admin_headers)
    assert r.status_code == 400
    assert "dépasserait le stock" in r.json()["detail"]


def test_adjust_inventaire(client, admin_headers):
    """Adjust inventaire.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    """L'ajustement saisit la quantité réelle comptée : le stock est recalé, la ligne
    porte la variation et le nouveau solde."""
    _buy(client, admin_headers, "Carottes", 2, "kg", 300)
    pid = _pid(client, admin_headers, "Carottes")
    r = client.post(f"/api/products/{pid}/movements", json={
        "type": "adjust", "quantity": 1.5, "unit": "kg",
        "date": datetime.date.today().isoformat(), "note": "Inventaire mensuel",
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["new_stock"] == 1500  # 1,5 kg réel compté
    m = _movs(client, admin_headers, pid)["movements"][0]
    assert m["type"] == "adjust" and m["type_label"] == "Ajustement"
    assert m["quantity"] == -500   # ��œ�€500 g : le stock comptait 2 kg mais il n'y a que 1,5 kg
    assert m["balance_after"] == 1500
    assert m["note"] == "Inventaire mensuel"
    assert m["cmp_cents"] == 0.15  # CMP figé au moment de l'ajustement (300/2000)


def test_edit_movement_recomputes_stock(client, admin_headers):
    """Edit movement recomputes stock.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    _buy(client, admin_headers, "Riz basmati", 1, "kg", 300)
    pid = _pid(client, admin_headers, "Riz basmati")
    mid = _movs(client, admin_headers, pid)["movements"][0]["id"]

    r = client.put(f"/api/products/{pid}/movements/{mid}", json={
        "quantity": 2, "unit": "kg", "price_cents": 500,
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["new_stock"] == 2000
    assert r.json()["new_cmp_cents"] == 0.25  # 500 / 2000 g = 0,25 cts/g

    data = _movs(client, admin_headers, pid)
    assert data["quantity_in_stock"] == 2000
    m = data["movements"][0]
    assert m["quantity"] == 2000 and m["balance_after"] == 2000
    assert m["price_cents"] == 500


def test_edit_consume_movement_updates_stock(client, admin_headers):
    """Edit consume movement updates stock.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    _buy(client, admin_headers, "Lait", 1, "l", 120)
    pid = _pid(client, admin_headers, "Lait")
    r = client.post(f"/api/products/{pid}/movements", json={
        "type": "consume", "quantity": 200, "unit": "ml",
    }, headers=admin_headers)
    assert r.json()["new_stock"] == 800
    mid = _movs(client, admin_headers, pid)["movements"][0]["id"]

    r = client.put(f"/api/products/{pid}/movements/{mid}", json={
        "quantity": 500, "unit": "ml",
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["new_stock"] == 500  # 1000 ��œ�€ 500
    m = _movs(client, admin_headers, pid)["movements"][0]
    assert m["quantity"] == -500


def test_delete_movement_restores_stock(client, admin_headers):
    """Delete movement restores stock.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    _buy(client, admin_headers, "Yaourts nature", 10, "unité", 200)
    pid = _pid(client, admin_headers, "Yaourts nature")
    client.post(f"/api/products/{pid}/movements", json={
        "type": "consume", "quantity": 4, "unit": "unité",
    }, headers=admin_headers)
    assert _movs(client, admin_headers, pid)["quantity_in_stock"] == 6

    mid = _movs(client, admin_headers, pid)["movements"][0]["id"]  # la sortie
    r = client.delete(f"/api/products/{pid}/movements/{mid}", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["new_stock"] == 10

    data = _movs(client, admin_headers, pid)
    assert data["quantity_in_stock"] == 10
    assert all(m["type"] != "consume" for m in data["movements"])


def test_menu_consume_creates_movement_with_frozen_cmp(client, admin_headers):
    """Menu consume creates movement with frozen cmp.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    """L'application d'un menu trace une sortie ; le CMP figé de la ligne ne change pas
    quand on achète ensuite plus cher."""
    _buy(client, admin_headers, "Couscous", 500, "g", 500)  # CMP 1
    product = next(p for p in client.get("/api/products", headers=admin_headers).json()
                   if p["name"] == "Couscous")

    # Jour passé (jeudi, ~2 à 3 semaines en arrière) pour rester compatible avec
    # l'interdiction de consommer le stock pour une date future.
    today0 = datetime.date.today()
    past = today0 - datetime.timedelta(days=14)
    day_date = past - datetime.timedelta(days=(past.weekday() - 3) % 7)  # jeudi
    iso = day_date.isocalendar()

    # Supprimer toutes les présences pour garantir un état propre
    from database import get_session, Attendance
    db = get_session()
    try:
        db.query(Attendance).delete()
        db.commit()
    finally:
        db.close()

    # Créer un enfant spécifique à 100% (24m+) pour que la consommation attendue soit 450 g
    family = client.post("/api/families", json={"name": "Famille CMP"}, headers=admin_headers).json()
    family_id = family.get("family_id") or family["id"]
    child = client.post("/api/children", json={
        "first_name": "Consommation",
        "last_name": "Test",
        "family_id": family_id,
        "birth_date": (datetime.date.today() - datetime.timedelta(days=365*3)).isoformat()
    }, headers=admin_headers).json()
    child_id = child["child_id"]
    client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": day_date.isoformat(),
        "check_in": "08:00", "check_out": "12:00"
    }, headers=admin_headers)

    r = client.post("/api/menus", json={"year": iso[0], "week": iso[1], "entries": [
        {"day_of_week": 4,
         "meals": [
             {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": product["id"], "amount": 50}]},
             {"type": "collation", "name": "Collation", "ingredients": [{"product_id": product["id"], "amount": 25}]},
             {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": product["id"], "amount": 300}]},
             {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": product["id"], "amount": 25}]},
             {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": product["id"], "amount": 50}]},
         ]}
    ]}, headers=admin_headers)
    assert r.status_code == 200
    r = client.post(f"/api/menus/apply?year={iso[0]}&week={iso[1]}&day_of_week=4",
                    headers=admin_headers)
    assert r.status_code == 200

    pid = product["id"]
    data = _movs(client, admin_headers, pid)
    assert data["quantity_in_stock"] == 50
    consume_movements = [m for m in data["movements"] if m["type"] == "consume"]
    total_consumed = sum(m["quantity"] for m in consume_movements)
    assert total_consumed == -450  # 5 ingrédients à 1 enfant = 450 g
    assert all(m["cmp_cents"] == 1 for m in consume_movements)  # CMP figé sur chaque ligne

    # Achat ultérieur plus cher : CMP pondéré (50à1 + 200à2.5) / 250 = 2.2
    _buy(client, admin_headers, "Couscous", 200, "g", 500)
    data = _movs(client, admin_headers, pid)
    assert all(m["cmp_cents"] == 1 for m in consume_movements)  # CMP figé sur chaque ligne
    assert data["cmp_cents"] == 2.2


def test_parent_forbidden(client, admin_headers):
    """Parent forbidden.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    _buy(client, admin_headers, "Riz", 1, "kg", 300)
    pid = _pid(client, admin_headers, "Riz")
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    headers = parent1[0]
    assert client.get(f"/api/products/{pid}/movements", headers=headers).status_code == 403
    assert client.post(f"/api/products/{pid}/movements", json={
        "type": "consume", "quantity": 1, "unit": "kg"}, headers=headers).status_code == 403
    assert client.put(f"/api/products/{pid}/movements/xyz", json={}, headers=headers).status_code == 403
    assert client.delete(f"/api/products/{pid}/movements/xyz", headers=headers).status_code == 403


def test_migration_baseline_for_legacy_products(client, admin_headers):
    """Migration baseline for legacy products.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    """Un produit hérité (stock existant + consommations tracées) reçoit une ligne de
    départ et ses consommations : la somme des variations du journal = stock actuel."""
    db = get_session()
    workspace = db.query(main_module.Workspace).first()
    p = Product(workspace_id=workspace.id, name="Farine", unit="g",
                quantity_in_stock=800, cmp=30, labels=[], allergens=[])
    db.add(p)
    db.flush()
    db.add(StockConsumption(product_id=p.id, product_name="Farine", quantity=200,
                            unit="g", cmp_cents=30, date=datetime.date(2026, 8, 1)))
    db.commit()
    pid = p.id
    db.close()

    created = main_module._migrate_stock_movements(get_session())
    assert created >= 2

    data = _movs(client, admin_headers, pid)
    assert data["quantity_in_stock"] == 800
    baseline = next(m for m in data["movements"] if m["type"] == "adjust")
    assert baseline["quantity"] == 1000  # stock actuel 800 + déjà consommé 200
    assert baseline["balance_after"] == 1000
    cons = next(m for m in data["movements"] if m["type"] == "consume")
    assert cons["quantity"] == -200
    assert cons["cmp_cents"] == 30
    assert sum(m["quantity"] for m in data["movements"]) == 800

    # Idempotence : un second passage n'ajoute rien
    assert main_module._migrate_stock_movements(get_session()) == 0


def test_delete_product_removes_references(client, admin_headers):
    """Delete product removes references.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    pid = _pid(client, admin_headers, "Purée d'épinards")
    r = client.delete(f"/api/products/{pid}", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["deleted"] == "Purée d'épinards"
    products = client.get("/api/products", headers=admin_headers).json()
    assert not any(p["id"] == pid for p in products)


def test_global_recent_movements(client, admin_headers):
    """Global recent movements.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    _buy(client, admin_headers, "Riz global", 1, "kg", 300)
    _buy(client, admin_headers, "Lait global", 1, "l", 120)
    r = client.get("/api/stock/movements?limit=10", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "movements" in data
    assert len(data["movements"]) >= 2
    names = [m["product_name"] for m in data["movements"]]
    assert "Riz global" in names
    assert "Lait global" in names


def test_menu_apply_future_date_is_blocked(client, admin_headers):
    """Menu apply future date is blocked.
    Aller sur l'onglet Stock, ajouter un produit, faire un achat, verifier le CMP."""
    """Blocage de la consommation pour une date future (demande utilisateur).

    Consommer le stock pour un menu dont le jour est dans le futur doit être refusé (400),
    le stock restant intact et aucune ligne « consume » créée. Un jour passé, lui, est accepté.
    """
    _buy(client, admin_headers, "Pates futur", 1, "kg", 300)
    pid = _pid(client, admin_headers, "Pates futur")

    future = datetime.date.today() + datetime.timedelta(days=10)
    iso_f = future.isocalendar()
    r = client.post("/api/menus", json={"year": iso_f[0], "week": iso_f[1], "entries": [
        {"day_of_week": iso_f[2], "meals": [
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100, "unit": "g"}]}
        ]}
    ]}, headers=admin_headers)
    assert r.status_code == 200, r.text

    r = client.post(f"/api/menus/apply?year={iso_f[0]}&week={iso_f[1]}&day_of_week={iso_f[2]}",
                    headers=admin_headers)
    assert r.status_code == 400, r.text
    data = _movs(client, admin_headers, pid)
    assert data["quantity_in_stock"] == 1000
    assert not any(m["type"] == "consume" for m in data["movements"])

    past = datetime.date.today() - datetime.timedelta(days=10)
    iso_p = past.isocalendar()
    r = client.post("/api/menus", json={"year": iso_p[0], "week": iso_p[1], "entries": [
        {"day_of_week": iso_p[2], "meals": [
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100, "unit": "g"}]}
        ]}
    ]}, headers=admin_headers)
    assert r.status_code == 200, r.text
    r = client.post(f"/api/menus/apply?year={iso_p[0]}&week={iso_p[1]}&day_of_week={iso_p[2]}",
                    headers=admin_headers)
    assert r.status_code == 200, r.text
