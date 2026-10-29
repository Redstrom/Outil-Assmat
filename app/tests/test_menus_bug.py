"""
Test spécifique : vérifier que les menus par jour fonctionnent correctement
- Sauvegarde d'un menu pour un jour
- Changement de jour : le menu du premier jour est toujours là
- Lecture historique (menus passés)
"""
import datetime
from conftest import login


def _week_info(date=None):
    if date is None:
        date = datetime.date.today()
    iso = date.isocalendar()
    return iso[0], iso[1], date.isoweekday()


def test_menu_per_day_persists_across_saves(client, admin_headers):
    """Menu per day persists across saves.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    year, week, dow = _week_info()

    # Trouver un produit
    products = client.get("/api/products", headers=admin_headers).json()
    assert len(products) > 0, "Pas de produits en stock pour le test"
    pid = products[0]["id"]

    # 1) Sauvegarder menu AUJOURD'HUI (dejeuner)
    r1 = client.post("/api/menus", headers=admin_headers, json={
        "year": year, "week": week,
        "entries": [{
            "day_of_week": dow,
            "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
                {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 200}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 25}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
            ]
        }]
    })
    assert r1.status_code == 200, r1.text

    # 2) Relire : le menu doit contenir AUJOURD'HUI
    r2 = client.get(f"/api/menus?year={year}&week={week}", headers=admin_headers)
    assert r2.status_code == 200
    entries = r2.json().get("entries", [])
    today_entries = [e for e in entries if e["day_of_week"] == dow]
    assert len(today_entries) == 1, f"Menu AUJOURD'HUI manquant! Entries: {entries}"
    today_meals = today_entries[0].get("meals", [])
    dej_meals = [m for m in today_meals if m["type"] == "dejeuner"]
    assert len(dej_meals) == 1
    assert len(dej_meals[0].get("ingredients", [])) == 1
    print(f"OK: menu aujourd'hui trouvé avec {len(dej_meals[0]['ingredients'])} ingrédient(s)")

    # 3) Sauvegarder pour UN AUTRE jour (pas le même)
    dow_other = 1 if dow != 1 else 2
    r3 = client.post("/api/menus", headers=admin_headers, json={
        "year": year, "week": week,
        "entries": [{
            "day_of_week": dow_other,
            "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
                {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 100}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
            ]
        }]
    })
    assert r3.status_code == 200, r3.text

    # 4) Relire : les DEUX menus doivent être présents
    r4 = client.get(f"/api/menus?year={year}&week={week}", headers=admin_headers)
    assert r4.status_code == 200
    entries2 = r4.json().get("entries", [])
    today_found = any(e["day_of_week"] == dow for e in entries2)
    other_found = any(e["day_of_week"] == dow_other for e in entries2)

    print(f"Après 2e sauvegarde: {len(entries2)} entries")
    for e in entries2:
        meals_summary = [(m["type"], len(m.get("ingredients", []))) for m in e.get("meals", [])]
        print(f"  dow={e['day_of_week']}: {meals_summary}")

    assert today_found, f"BUG: menu AUJOURD'HUI (dow={dow}) a DISPARU après sauvegarde d'un autre jour!"
    assert other_found, f"Menu dow={dow_other} pas trouvé"

    # Vérifier les ingrédients du jour d'aujourd'hui sont toujours là
    today_e = next(e for e in entries2 if e["day_of_week"] == dow)
    today_dej = next(m for m in today_e["meals"] if m["type"] == "dejeuner")
    assert len(today_dej["ingredients"]) == 1
    assert today_dej["ingredients"][0]["amount"] == 200
    print(f"OK: ingrédient toujours là: {today_dej['ingredients'][0]}")


def test_menu_historique_lecture(client, admin_headers):
    """Menu historique lecture.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    today = datetime.date.today()
    # Menu de la semaine dernière
    last_week = today - datetime.timedelta(weeks=1)
    iso = last_week.isocalendar()
    year_lw, week_lw = iso[0], iso[1]
    dow_lw = last_week.isoweekday()

    products = client.get("/api/products", headers=admin_headers).json()
    pid = products[0]["id"]

    # Sauvegarder menu semaine dernière
    r1 = client.post("/api/menus", headers=admin_headers, json={
        "year": year_lw, "week": week_lw,
        "entries": [{
            "day_of_week": dow_lw,
            "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
                {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 300}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 25}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
            ]
        }]
    })
    assert r1.status_code == 200, r1.text

    # Maintenant sauvegarder menu cette semaine
    year_now, week_now, dow_now = _week_info()
    r2 = client.post("/api/menus", headers=admin_headers, json={
        "year": year_now, "week": week_now,
        "entries": [{
            "day_of_week": dow_now,
            "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
                {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 150}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 25}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
            ]
        }]
    })
    assert r2.status_code == 200

    # Relire la semaine dernière : doit toujours y être
    r3 = client.get(f"/api/menus?year={year_lw}&week={week_lw}", headers=admin_headers)
    assert r3.status_code == 200
    entries_lw = r3.json().get("entries", [])
    lw_found = any(e["day_of_week"] == dow_lw for e in entries_lw)
    assert lw_found, f"BUG: menu semaine dernière (dow={dow_lw}) PERDU!"
    print(f"OK: menu historique semaine {week_lw} toujours présent")

    # Relire cette semaine : doit aussi y être
    r4 = client.get(f"/api/menus?year={year_now}&week={week_now}", headers=admin_headers)
    assert r4.status_code == 200
    entries_now = r4.json().get("entries", [])
    now_found = any(e["day_of_week"] == dow_now for e in entries_now)
    assert now_found, f"BUG: menu cette semaine (dow={dow_now}) PERDU!"
    print(f"OK: menu semaine {week_now} toujours présent")


def test_menu_sauvegarde_ecrase_correctement(client, admin_headers):
    """Menu sauvegarde ecrase correctement.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    year, week, dow = _week_info()
    products = client.get("/api/products", headers=admin_headers).json()
    pid = products[0]["id"]

    # Premier enregistrement
    r1 = client.post("/api/menus", headers=admin_headers, json={
        "year": year, "week": week,
        "entries": [{
            "day_of_week": dow,
            "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
                {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 25}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
            ]
        }]
    })
    assert r1.status_code == 200

    # Deuxième enregistrement même jour
    r2 = client.post("/api/menus", headers=admin_headers, json={
        "year": year, "week": week,
        "entries": [{
            "day_of_week": dow,
            "meals": [
                {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 50}]},
                {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 25}]},
                {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 400}]},
                {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 25}]},
                {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 50}]},
            ]
        }]
    })
    assert r2.status_code == 200

    # Relire : il doit y avoir UNE seule entry pour ce dow
    r3 = client.get(f"/api/menus?year={year}&week={week}", headers=admin_headers)
    entries = r3.json().get("entries", [])
    same_dow = [e for e in entries if e["day_of_week"] == dow]
    assert len(same_dow) == 1, f"Doublon détecté: {len(same_dow)} entries pour dow={dow}"
    dej = next(m for m in same_dow[0]["meals"] if m["type"] == "dejeuner")
    assert dej["ingredients"][0]["amount"] == 400
    print(f"OK: écrasement correct, amount=400")
