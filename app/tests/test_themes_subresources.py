"""Tests pour les sous-ressources themes (activities + menus).

Couvre les endpoints PATCH/DELETE sur /api/themes/{tid}/{activities,menus}/*
et /api/themes/{tid}/future, qui etaient non couverts par l'audit.
"""
import datetime

from conftest import login


def test_theme_activity_delete(client, admin_headers):
    """Theme activity delete.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    r = client.post("/api/themes", json={"name": "Test delete act", "color": "#0ea5e9"}, headers=admin_headers)
    theme_id = r.json()["theme_id"]
    r = client.post(f"/api/themes/{theme_id}/activities",
                    json={"day_of_week": 1, "title": "Piscine"},
                    headers=admin_headers)
    act_id = r.json()["activity_id"]

    # Suppression
    r = client.delete(f"/api/themes/{theme_id}/activities/{act_id}", headers=admin_headers)
    assert r.status_code == 200, r.text

    # Verifier que l'activite n'apparait plus
    lst = client.get("/api/themes", headers=admin_headers).json()["themes"]
    t = next(x for x in lst if x["id"] == theme_id)
    assert act_id not in [a["id"] for a in t["activities"]]

    # 404 si on supprime a nouveau
    r = client.delete(f"/api/themes/{theme_id}/activities/{act_id}", headers=admin_headers)
    assert r.status_code == 404


def test_theme_menu_crud(client, admin_headers):
    """Theme menu crud.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    r = client.post("/api/themes", json={"name": "Test menu", "color": "#0ea5e9"}, headers=admin_headers)
    theme_id = r.json()["theme_id"]

    # Creer un produit (pour les ingredients)
    p = client.post("/api/products", json={"name": "Pomme test", "unit": "g"},
                    headers=admin_headers).json()

    # Creer un menu pour ce theme
    r = client.post(f"/api/themes/{theme_id}/menus", json={
        "day_of_week": 2,
        "meal_type": "dejeuner",
        "name": "Poulet riz",
        "ingredients": [{"product_id": p["id"], "product_name": "Pomme test", "amount": 100, "unit": "g"}]
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    menu_id = r.json()["menu_id"]

    # Verifier dans le theme (la cle est 'theme_menus', pas 'menus')
    lst = client.get("/api/themes", headers=admin_headers).json()["themes"]
    t = next(x for x in lst if x["id"] == theme_id)
    assert any(m["id"] == menu_id for m in t["theme_menus"])

    # PATCH (renommer)
    r = client.patch(f"/api/themes/{theme_id}/menus/{menu_id}",
                     json={"name": "Poulet riz legumes"},
                     headers=admin_headers)
    assert r.status_code == 200, r.text
    lst = client.get("/api/themes", headers=admin_headers).json()["themes"]
    t = next(x for x in lst if x["id"] == theme_id)
    m = next(m for m in t["theme_menus"] if m["id"] == menu_id)
    assert m["name"] == "Poulet riz legumes"

    # PATCH avec day_of_week invalide -> 400
    r = client.patch(f"/api/themes/{theme_id}/menus/{menu_id}",
                     json={"day_of_week": 8},
                     headers=admin_headers)
    assert r.status_code == 400, r.text

    # DELETE
    r = client.delete(f"/api/themes/{theme_id}/menus/{menu_id}", headers=admin_headers)
    assert r.status_code == 200, r.text

    # Verifier suppression
    lst = client.get("/api/themes", headers=admin_headers).json()["themes"]
    t = next(x for x in lst if x["id"] == theme_id)
    assert menu_id not in [m["id"] for m in t["theme_menus"]]

    # 404 si on supprime a nouveau
    r = client.delete(f"/api/themes/{theme_id}/menus/{menu_id}", headers=admin_headers)
    assert r.status_code == 404


def test_theme_menu_not_found(client, admin_headers):
    """Theme menu not found.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    r = client.post("/api/themes", json={"name": "Test", "color": "#000"}, headers=admin_headers)
    tid = r.json()["theme_id"]
    # PATCH sur menu inexistant
    r = client.patch(f"/api/themes/{tid}/menus/nope",
                     json={"name": "X"}, headers=admin_headers)
    assert r.status_code == 404
    # DELETE sur menu inexistant
    r = client.delete(f"/api/themes/{tid}/menus/nope", headers=admin_headers)
    assert r.status_code == 404


def test_theme_delete_future(client, admin_headers):
    """Theme delete future.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    r = client.post("/api/themes", json={"name": "Test futur", "color": "#0ea5e9"}, headers=admin_headers)
    tid = r.json()["theme_id"]

    # Ajouter des activites
    client.post(f"/api/themes/{tid}/activities",
                json={"day_of_week": 1, "title": "Lundi"},
                headers=admin_headers)
    client.post(f"/api/themes/{tid}/activities",
                json={"day_of_week": 3, "title": "Mercredi"},
                headers=admin_headers)

    # Trouver une semaine ISO passee (semaine 10) et appliquee
    r = client.post(f"/api/themes/{tid}/apply",
                    json={"week_start": 10, "week_end": 12, "year": 2026},
                    headers=admin_headers)
    assert r.status_code == 200, r.text
    created = r.json().get("created", 0)
    assert created > 0

    # Suppression des futures a partir d'aujourd'hui
    today = datetime.date.today().isoformat()
    r = client.delete(f"/api/themes/{tid}/future?from_date={today}", headers=admin_headers)
    assert r.status_code == 200, r.text

    # 404 si theme inexistant
    r = client.delete("/api/themes/nope/future?from_date=2026-01-01", headers=admin_headers)
    assert r.status_code == 404
