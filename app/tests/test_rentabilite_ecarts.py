"""
Tests : écarts de rentabilité �—�€ heures prévues vs facturées, heures retenues
sur une absence, entretien net (entretien ��œ�€ amortissement), et couverture des
repas (repas facturés vs valeur du stock consommé).
"""
import datetime

from conftest import login


def _family_id(client, headers, name="Famille Martin"):
    families = client.get("/api/families", headers=headers).json()
    return next(f["id"] for f in families if f["name"] == name)


def _child_of(client, headers, family_id):
    children = client.get("/api/children", headers=headers).json()
    return next(c for c in children if c["family_id"] == family_id)


def _absence_day(today):
    """Un jour ouvré du mois courant, différent d'aujourd'hui."""
    d = datetime.date(today.year, today.month, 1)
    while d.isoweekday() > 5 or d == today:
        d += datetime.timedelta(days=1)
        if d.month != today.month:
            d = today - datetime.timedelta(days=1)
            while d.isoweekday() > 5:
                d -= datetime.timedelta(days=1)
            break
    return d


def test_rentabilite_absence_billed_hours(client, admin_headers):
    """Rentabilite absence billed hours.
    Aller sur l'onglet Rentabilite, choisir un mois, observer les indicateurs."""
    """Une absence avec heures retenues (facturées) alimente le revenu, la colonne
    « Facturées » et l'écart, sans compter comme journée de présence."""
    print("START test_rentabilite_absence_billed_hours")
    martin = _family_id(client, admin_headers)
    print(f"martin family id: {martin}")
    today = datetime.date.today()

    # Créer un enfant de test propre (sans données de démo)
    r = client.post("/api/children", json={
        "family_id": martin, "first_name": "Test", "last_name": "Absence",
        "birth_date": "2023-01-01"
    }, headers=admin_headers)
    assert r.status_code == 200, f"child create failed: {r.status_code} {r.text}"
    child = r.json()
    child_id = child.get("child_id") or child.get("id")
    print(f"Created child: {child_id}")

    client.post(f"/api/families/{martin}/tariffs",
                json={"start_date": "2026-01-01", "hourly_rate": 450, "maintenance_fee": 500, "meal_fee": 350},
                headers=admin_headers)

    # Présence 4 h aujourd'hui
    client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": today.isoformat(), "check_in": "08:00", "check_out": "12:00"
    }, headers=admin_headers)

    # Absence 2 h retenues (facturées) un autre jour ouvré
    absent = _absence_day(today)
    r = client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": absent.isoformat(),
        "absence_reason": "maladie", "absence_billed_hours": 2
    }, headers=admin_headers)
    assert r.status_code == 200

    data = client.get(f"/api/rentabilite?year={today.year}&month={today.month}", headers=admin_headers).json()
    row = next(x for x in data["rows"] if x["child_id"] == child_id)
    assert row["real_hours"] >= 4.0
    assert row["billed_hours"] == round(row["real_hours"] + 2, 2)
    assert row["revenue_cents"] == round(row["billed_hours"] * 450)
    assert row["hours_variance"] == round(row["billed_hours"] - row["planned_hours"], 2)
    assert "net_entretien_cents" in row

    # L'historique expose les heures retenues
    hist = client.get(f"/api/attendance/history/{child_id}?year={today.year}&month={today.month}",
                      headers=admin_headers).json()
    hday = next(d for d in hist["days"] if d["date"] == absent.isoformat())
    assert hday["absence_reason"] == "maladie"
    assert hday["absence_billed_hours"] == 2

    # Le détail journalier : jour d'absence facturé sans journée de présence
    daily = client.get(f"/api/rentabilite/daily?year={today.year}&month={today.month}", headers=admin_headers).json()
    c = next(x for x in daily["children"] if x["child_id"] == child_id)
    ad = next(x for x in c["days"] if x["date"] == absent.isoformat())
    assert ad["status"] == "absent"
    assert ad["absence_billed_hours"] == 2
    assert ad["billed_hours"] == 2
    assert ad["revenue_cents"] == round(2 * c["hourly_rate_cents"])

    # Supprimer l'enfant de test
    client.delete(f"/api/children/{child_id}", headers=admin_headers)


def test_rentabilite_entretien_net(client, admin_headers):
    """Rentabilite entretien net.
    Aller sur l'onglet Rentabilite, choisir un mois, observer les indicateurs."""
    martin = _family_id(client, admin_headers)
    child = _child_of(client, admin_headers, martin)
    today = datetime.date.today()

    client.post(f"/api/families/{martin}/tariffs",
                json={"start_date": "2026-01-01", "hourly_rate": 450, "maintenance_fee": 500, "meal_fee": 350},
                headers=admin_headers)
    client.post("/api/attendance/regularize", json={
        "child_id": child["id"], "date": today.isoformat(), "check_in": "08:00", "check_out": "12:00"
    }, headers=admin_headers)

    # Immobilisation très coûteuse pour rendre l'amortissement > entretien
    client.post("/api/assets", json={
        "name": "Gros investissement", "cost_cents": 12000000,
        "acquisition_date": "2026-01-01", "useful_life_years": 1
    }, headers=admin_headers)

    data = client.get(f"/api/rentabilite?year={today.year}&month={today.month}", headers=admin_headers).json()
    row = next(x for x in data["rows"] if x["child_id"] == child["id"])
    assert row["net_entretien_cents"] == row["entretien_cents"] - row["amortization_cents"]
    assert row["profit_cents"] == row["revenue_cents"] - row["consumption_cents"] - row["amortization_cents"]


def test_rentabilite_repas_stock_couverture(client, admin_headers):
    """Rentabilite repas stock couverture.
    Aller sur l'onglet Rentabilite, choisir un mois, observer les indicateurs."""
    today = datetime.date.today()
    iso_year, iso_week, dow = today.isocalendar()

    # Un produit en stock : achat 1000 g à 10000 cts ��€��€ CMP 10 cts/g
    r = client.post("/api/products/purchase",
                    json={"name": "Purée test", "unit": "g", "quantity": 1000, "purchase_price_cents": 10000},
                    headers=admin_headers)
    assert r.status_code == 200
    product_id = r.json()["product_id"]

    # Menu du jour : 50 g de purée par personne
    r = client.post("/api/menus", json={
        "year": iso_year, "week": iso_week,
        "entries": [{
            "day_of_week": dow,
            "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": product_id, "amount": 25}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": product_id, "amount": 10}]},
                {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": product_id, "amount": 50}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": product_id, "amount": 10}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": product_id, "amount": 25}]},
            ]
        }]
    }, headers=admin_headers)
    assert r.status_code == 200

    # Un enfant présent ce jour-là pour que l'application du menu consomme le stock
    martin = _family_id(client, admin_headers)
    child = _child_of(client, admin_headers, martin)
    client.post("/api/attendance/regularize", json={
        "child_id": child["id"], "date": today.isoformat(), "check_in": "08:00", "check_out": "12:00"
    }, headers=admin_headers)

    # Application du menu ��€��€ trace de consommation stock
    r = client.post(f"/api/menus/apply?year={iso_year}&week={iso_week}&day_of_week={dow}", headers=admin_headers)
    assert r.status_code == 200

    data = client.get(f"/api/rentabilite?year={today.year}&month={today.month}", headers=admin_headers).json()
    assert data["repas"]["stock_cents"] >= 500  # ��€�� 50 g à 10 cts
    assert "meal_days" in data["repas"] and "billed_cents" in data["repas"]
