"""
P2 �—�€ Cartographie + robustification des tests.
Complète la couverture des endpoints de l'API encore dépourvus de tests :
/api/holidays, /api/menus/favorites (CRUD), /api/present-children,
/api/cmg-bareme (+ history), tuteurs (guardians) CRUD, /auth/logout, /health.
Les endpoints à dépendance externe (simulate-cout-employeur, send-credentials SMTP,
uploads/regulatory) ne sont pas testés automatiquement (réseau/disque).
"""
import datetime

from conftest import login


def _family_id(client, headers, name="Famille Martin"):
    families = client.get("/api/families", headers=headers).json()
    return next(f["id"] for f in families if f["name"] == name)


# ---------------------------------------------------------------------------
# Endpoints simples / sante
# ---------------------------------------------------------------------------

def test_health(client):
    """Health.
    Rejouer en terminal : python -m pytest app/tests/test_p2_endpoint_coverage.py::test_health -v"""
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_auth_logout(client, admin_headers):
    """Auth logout.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    r = client.post("/auth/logout", headers=admin_headers)
    assert r.status_code == 200


# ---------------------------------------------------------------------------
# Jours fériés
# ---------------------------------------------------------------------------

def test_holidays_metropole(client):
    """Holidays metropole.
    Rejouer en terminal : python -m pytest app/tests/test_p2_endpoint_coverage.py::test_holidays_metropole -v"""
    year = datetime.date.today().year
    # L'endpoint est public (pas de Depends admin) : on appelle sans auth.
    r = client.get(f"/api/holidays?year={year}&calendar=metropole")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    assert len(data) > 0
    # Le 14 juillet est férié en métropole.
    assert f"{year}-07-14" in data


def test_holidays_alsace_blood_christmas(client):
    """Holidays alsace blood christmas.
    Rejouer en terminal : python -m pytest app/tests/test_p2_endpoint_coverage.py::test_holidays_alsace_blood_christmas -v"""
    year = datetime.date.today().year
    r = client.get(f"/api/holidays?year={year}&calendar=alsace")
    assert r.status_code == 200
    data = r.json()
    # Vendredi saint présent en Alsace-Moselle.
    easter = _easter(year)
    good_friday = easter - datetime.timedelta(days=2)
    assert good_friday.isoformat() in data


def _easter(year):
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return datetime.date(year, month, day)


# ---------------------------------------------------------------------------
# Menus favoris (CRUD)
# ---------------------------------------------------------------------------

def test_menus_favorites_crud(client, admin_headers):
    """Menus favorites crud.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    # Liste vide au depart (base de demo sans favori).
    r = client.get("/api/menus/favorites", headers=admin_headers)
    assert r.status_code == 200
    assert isinstance(r.json(), list)

    # Création.
    r = client.post("/api/menus/favorites", headers=admin_headers, json={
        "name": "Dahl lentilles",
        "dishes": [{"type": "dejeuner", "name": "Dahl", "ingredients": ["lentilles"]}],
        "recipe_url": "https://example.com/recette",
    })
    assert r.status_code == 200, r.text
    fav = r.json()
    assert fav["name"] == "Dahl lentilles"
    assert fav["recipe_url"] == "https://example.com/recette"
    fid = fav["id"]

    # Mise à jour.
    r = client.patch(f"/api/menus/favorites/{fid}", headers=admin_headers, json={"name": "Dahl lentilles épicé"})
    assert r.status_code == 200
    assert r.json()["name"] == "Dahl lentilles épicé"

    # Suppression.
    r = client.delete(f"/api/menus/favorites/{fid}", headers=admin_headers)
    assert r.status_code == 200
    r = client.get("/api/menus/favorites", headers=admin_headers)
    assert all(m["id"] != fid for m in r.json())


def test_menus_favorites_missing_name(client, admin_headers):
    """Menus favorites missing name.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    r = client.post("/api/menus/favorites", headers=admin_headers, json={"name": ""})
    assert r.status_code == 400


def test_menus_favorites_accepts_plat_sans_ingredients(client, admin_headers):
    """Menus favorites accepts plat sans ingredients.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    r = client.post("/api/menus/favorites", headers=admin_headers, json={
        "name": "Repas simple",
        "dishes": [
            {"type": "dejeuner", "name": "Purée de carottes", "ingredients": []},
            {"type": "gouter", "name": "Un nom sans ingrédients"},
        ],
        "recipe_url": "https://example.com/recette",
    })
    assert r.status_code == 200, r.text
    dish = r.json()["dishes"]
    assert dish[0]["ingredients"] == []
    assert dish[1]["ingredients"] == []
    # La mise à jour accepte aussi des plats sans titre ni ingrédients
    fid = r.json()["id"]
    r2 = client.patch(f"/api/menus/favorites/{fid}", headers=admin_headers, json={
        "dishes": [{"type": "dejeuner", "name": "", "ingredients": []}]
    })
    assert r2.status_code == 200, r2.text
    r3 = client.delete(f"/api/menus/favorites/{fid}", headers=admin_headers)
    assert r3.status_code == 200


def test_menus_favorites_image_upload_and_serve(client, admin_headers):
    """Menus favorites image upload and serve.
    Aller sur l'onglet Menus, choisir un jour, ajouter un plat avec ingredients, enregistrer."""
    r = client.post("/api/menus/favorites", headers=admin_headers, json={
        "name": "Avec photo", "dishes": [{"type": "dejeuner", "name": "Plat", "ingredients": ["pommes"]}]
    })
    assert r.status_code == 200
    fid = r.json()["id"]

    up = client.post(f"/api/menus/favorites/{fid}/image", headers=admin_headers,
                     files={"file": ("photo.png", b"\x89PNG\r\n\x1a\nIMG", "image/png")})
    assert up.status_code == 200, up.text
    assert up.json()["image"]

    # La liste renvoie le nom du fichier image
    menus = client.get("/api/menus/favorites", headers=admin_headers).json()
    fav = next(f for f in menus if f["id"] == fid)
    assert fav["image"]

    # Service du fichier
    serve = client.get(f"/api/menus/favorites/{fid}/image", headers=admin_headers)
    assert serve.status_code == 200
    assert serve.content.startswith(b"\x89PNG")

    # Suppression du favori supprime aussi l'image
    assert client.delete(f"/api/menus/favorites/{fid}", headers=admin_headers).status_code == 200
    assert client.get(f"/api/menus/favorites/{fid}/image", headers=admin_headers).status_code == 404


# ---------------------------------------------------------------------------
# Enfants présents
# ---------------------------------------------------------------------------

def test_present_children_empty(client, admin_headers):
    """Present children empty.
    Rejouer en terminal : python -m pytest app/tests/test_p2_endpoint_coverage.py::test_present_children_empty -v"""
    today = datetime.date.today().isoformat()
    r = client.get(f"/api/present-children?date={today}", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["date"] == today
    assert data["count"] == len(data["child_ids"])
    assert isinstance(data["child_ids"], list)
    assert isinstance(data["children"], list)


def test_present_children_invalid_date(client, admin_headers):
    """Present children invalid date.
    Rejouer en terminal : python -m pytest app/tests/test_p2_endpoint_coverage.py::test_present_children_invalid_date -v"""
    r = client.get("/api/present-children?date=not-a-date", headers=admin_headers)
    assert r.status_code == 400


# ---------------------------------------------------------------------------
# Barème CMG
# ---------------------------------------------------------------------------

def test_cmg_bareme(client, admin_headers):
    """Cmg bareme.
    Verifier le calcul CMG dans Devis (formule CAF post-reforme 2025)."""
    r = client.get("/api/cmg-bareme", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "bareme" in data
    assert isinstance(data["bareme"], dict)


def test_cmg_bareme_history(client, admin_headers):
    """Cmg bareme history.
    Verifier le calcul CMG dans Devis (formule CAF post-reforme 2025)."""
    r = client.get("/api/cmg-bareme/history", headers=admin_headers)
    assert r.status_code == 200
    assert isinstance(r.json()["history"], dict)


# ---------------------------------------------------------------------------
# Tuteurs (guardians) CRUD
# ---------------------------------------------------------------------------

def test_guardians_crud(client, admin_headers):
    """Guardians crud.
    Rejouer en terminal : python -m pytest app/tests/test_p2_endpoint_coverage.py::test_guardians_crud -v"""
    fid = _family_id(client, admin_headers)
    r = client.post(f"/api/families/{fid}/guardians", headers=admin_headers, json={
        "first_name": "Claire", "last_name": "Martin",
        "phone": "0600000000", "email": "claire.martin@example.com", "is_primary": True,
    })
    assert r.status_code == 200, r.text
    g = r.json()
    gid = g["id"]
    assert g["is_primary"] is True

    r = client.get(f"/api/families/{fid}/guardians", headers=admin_headers)
    assert r.status_code == 200
    assert any(x["id"] == gid for x in r.json())

    r = client.patch(f"/api/guardians/{gid}", headers=admin_headers, json={
        "first_name": "Claire", "last_name": "Martin", "email": "claire.m@example.com", "is_primary": False,
    })
    assert r.status_code == 200
    assert r.json()["is_primary"] is False

    r = client.delete(f"/api/guardians/{gid}", headers=admin_headers)
    assert r.status_code == 200
    r = client.get(f"/api/families/{fid}/guardians", headers=admin_headers)
    assert all(x["id"] != gid for x in r.json())


def test_guardian_not_found(client, admin_headers):
    """Guardian not found.
    Rejouer en terminal : python -m pytest app/tests/test_p2_endpoint_coverage.py::test_guardian_not_found -v"""
    r = client.patch("/api/guardians/inexistant", headers=admin_headers, json={
        "first_name": "X", "last_name": "Y", "email": "x@y.z",
    })
    assert r.status_code == 404


def test_guardian_lien_familial_et_telephones(client, admin_headers):
    """Guardians : lien familial + tél pro/perso créés, listés et mis à jour.
    Rejouer en terminal : python -m pytest app/tests/test_p2_endpoint_coverage.py::test_guardian_lien_familial_et_telephones -v"""
    fid = _family_id(client, admin_headers)
    r = client.post(f"/api/families/{fid}/guardians", headers=admin_headers, json={
        "first_name": "Claire", "last_name": "Martin",
        "relationship": "Maman",
        "phone_pro": "0611111111", "phone_perso": "0622222222",
        "email": "claire.martin@example.com", "is_primary": True,
    })
    assert r.status_code == 200, r.text
    g = r.json()
    gid = g["id"]
    assert g["relationship"] == "Maman"
    assert g["phone_pro"] == "0611111111"
    assert g["phone_perso"] == "0622222222"

    r = client.get(f"/api/families/{fid}/guardians", headers=admin_headers)
    assert r.status_code == 200
    g2 = next(x for x in r.json() if x["id"] == gid)
    assert g2["relationship"] == "Maman"
    assert g2["phone_pro"] == "0611111111"
    assert g2["phone_perso"] == "0622222222"

    r = client.patch(f"/api/guardians/{gid}", headers=admin_headers, json={
        "first_name": "Claire", "last_name": "Martin", "email": "claire.m@example.com",
        "relationship": "Maman (séparée)", "phone_pro": "0633333333", "phone_perso": None,
        "is_primary": False,
    })
    assert r.status_code == 200, r.text
    g3 = r.json()
    assert g3["relationship"] == "Maman (séparée)"
    assert g3["phone_pro"] == "0633333333"
    assert g3["phone_perso"] is None
