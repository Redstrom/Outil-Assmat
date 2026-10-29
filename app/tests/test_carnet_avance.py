"""
Tests du carnet enrichi et des jauges nutritionnelles :
- Couches/change structuré (urines/selles, texture, suspicion d'irritation) : stockage
  via DailyLog.diapers, lecture admin + parent
- Photos/dessins du jour : upload, liste, service du fichier, suppression (admin only),
  séparation parent (403)
- Médicaments : CRUD admin, validation parents, 403 pour une autre famille, registre mensuel
- Fiche produit : PATCH nutrition/Nutri-Score/NOVA/code-barres, recherche OpenFoodFacts (mockée)
- Jauges nutritionnelles des menus : agrégation par produit renseigné, cibles configurables
- Documents PAI rattachés à un enfant (document_type='pai'), partage parents
"""
import datetime
import json

from conftest import login
from database import get_session, WeeklyMenu, Attendance, Schedule, Child


def _iso(d):
    return d.isoformat()


def _today():
    return datetime.date.today()


def _family_id(client, admin_headers, name="Famille Martin"):
    fams = client.get("/api/families", headers=admin_headers).json()
    fam = next(f for f in fams if f["name"] == name)
    return fam["id"]


def _child_id(client, admin_headers, first_name="Léo"):
    children = client.get("/api/children", headers=admin_headers).json()
    return next(c["id"] for c in children if c["first_name"] == first_name)


def _product_id(client, admin_headers, name):
    products = client.get("/api/products", headers=admin_headers).json()
    return next(p["id"] for p in products if p["name"] == name)


# --- Couches / change structuré (F3 hygiène) ---

def test_daily_log_diapers_crud(client, admin_headers, parent1_headers):
    """Daily log diapers crud.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    child_id = _child_id(client, admin_headers)
    date = _iso(_today())
    diapers = [
        {"time": "09:15", "kind": "urine", "texture": "normales", "irritation": False},
        {"time": "11:00", "kind": "selles", "texture": "molles", "irritation": True},
    ]
    res = client.post("/api/daily-logs", headers=admin_headers, json={
        "child_id": child_id, "date": date, "sleep": "Sieste 1h", "diapers": diapers
    })
    assert res.status_code == 200, res.text

    log = client.get(f"/api/daily-logs?child_id={child_id}&date={date}", headers=admin_headers).json()
    assert log["diapers"] == diapers
    assert log["sleep"] == "Sieste 1h"

    # Mise à jour sans diapers : conservé si absent, remplacé si fourni
    client.post("/api/daily-logs", headers=admin_headers, json={
        "child_id": child_id, "date": date, "diapers": [{"time": "15:00", "kind": "urine", "texture": "", "irritation": False}]
    })
    log = client.get(f"/api/daily-logs?child_id={child_id}&date={date}", headers=admin_headers).json()
    assert len(log["diapers"]) == 1
    assert log["diapers"][0]["time"] == "15:00"

    # Le parent de la famille voit les couches
    plog = client.get(f"/api/daily-logs?child_id={child_id}&date={date}", headers=parent1_headers).json()
    assert plog["diapers"][0]["kind"] == "urine"


# --- Photos / dessins du jour (F1) ---

def test_daily_photos_upload_list_serve_delete(client, admin_headers, parent1_headers, parent2_headers, monkeypatch, tmp_path):
    """Daily photos upload list serve delete.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    import main as main_module
    monkeypatch.setattr(main_module, "get_base_dir", lambda: tmp_path)
    child_id = _child_id(client, admin_headers)
    date = _iso(_today())
    payload = {"child_id": child_id, "date": date}
    res = client.post(
        "/api/daily-logs/photos", headers=admin_headers,
        data=payload, files={"file": ("dessin.jpg", b"\xff\xd8\xff\xe0IMG", "image/jpeg")}
    )
    assert res.status_code == 200, res.text
    photo = res.json()["photo"]
    pid = photo["id"]

    # Visible dans le carnet (admin + parent)
    log = client.get(f"/api/daily-logs?child_id={child_id}&date={date}", headers=admin_headers).json()
    assert len(log["photos"]) == 1
    assert log["photos"][0]["id"] == pid
    plog = client.get(f"/api/daily-logs?child_id={child_id}&date={date}", headers=parent1_headers).json()
    assert len(plog["photos"]) == 1

    # Service du fichier
    served = client.get(f"/api/daily-logs/photos/{pid}/file", headers=admin_headers)
    assert served.status_code == 200
    assert served.content == b"\xff\xd8\xff\xe0IMG"

    # Parent d'une autre famille : 403
    child2 = _child_id(client, admin_headers, first_name="Chloé")
    date2 = _iso(_today())
    payload2 = {"child_id": child2, "date": date2}
    client.post("/api/daily-logs/photos", headers=admin_headers,
                data=payload2, files={"file": ("a.jpg", b"\xff\xd8\xff\xe0", "image/jpeg")})
    photos2 = client.get(f"/api/daily-logs/photos?child_id={child2}&date={date2}", headers=admin_headers).json()["photos"]
    assert client.get(f"/api/daily-logs/photos/{photos2[0]['id']}/file", headers=parent1_headers).status_code == 403

    # Suppression admin
    assert client.delete(f"/api/daily-logs/photos/{pid}", headers=admin_headers).status_code == 200
    log = client.get(f"/api/daily-logs?child_id={child_id}&date={date}", headers=admin_headers).json()
    assert log["photos"] == []


# --- Médicaments + validation parents (F4) ---

def test_medications_crud_and_parent_validation(client, admin_headers, parent1_headers, parent2_headers):
    """Medications crud and parent validation.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    child_id = _child_id(client, admin_headers)
    date = _iso(_today())
    res = client.post("/api/medications", headers=admin_headers, json={
        "child_id": child_id, "date": date, "time": "09:00",
        "name": "Doliprane", "dosage": "1 dose", "reason": "Fièvre", "given": True
    })
    assert res.status_code == 200, res.text
    med_id = res.json()["medication"]["id"]

    # Heure invalide refusée
    assert client.post("/api/medications", headers=admin_headers, json={
        "child_id": child_id, "date": date, "time": "9h", "name": "X"
    }).status_code == 400

    data = client.get(f"/api/medications?child_id={child_id}&date={date}", headers=admin_headers).json()
    assert len(data["medications"]) == 1
    m = data["medications"][0]
    assert m["id"] == med_id and m["name"] == "Doliprane" and m["given"] and not m["parent_validated"]

    # Validation parents (famille 1)
    assert client.post(f"/api/medications/{med_id}/validate", headers=parent1_headers, json={"validated": True}).status_code == 200
    m = client.get(f"/api/medications?child_id={child_id}&date={date}", headers=parent1_headers).json()["medications"][0]
    assert m["parent_validated"]

    # Parent d'une autre famille : 403
    assert client.post(f"/api/medications/{med_id}/validate", headers=parent2_headers, json={"validated": True}).status_code == 403
    assert client.get(f"/api/medications?child_id={child_id}&date={date}", headers=parent2_headers).status_code == 403

    # PATCH admin (basculer administré)
    assert client.patch(f"/api/medications/{med_id}", headers=admin_headers, json={"given": False}).status_code == 200
    m = client.get(f"/api/medications?child_id={child_id}&date={date}", headers=admin_headers).json()["medications"][0]
    assert not m["given"]

    # Registre mensuel
    month = date[:7]
    data = client.get(f"/api/medications?child_id={child_id}&month={month}", headers=admin_headers).json()
    assert len(data["medications"]) == 1

    # Suppression
    assert client.delete(f"/api/medications/{med_id}", headers=admin_headers).status_code == 200
    assert client.get(f"/api/medications?child_id={child_id}&date={date}", headers=admin_headers).json()["medications"] == []


# --- Fiche produit : nutrition + OpenFoodFacts (F2) ---

def test_product_nutrition_patch(client, admin_headers):
    """Product nutrition patch.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    pid = _product_id(client, admin_headers, "Purée d'épinards")
    res = client.patch(f"/api/products/{pid}", headers=admin_headers, json={
        "barcode": "3017620422003",
        "nutrition": {"energy_kcal": 60, "proteins_g": 2.5, "fat_g": 1, "carbohydrates_g": 8, "sugars_g": 1, "salt_g": 0.5, "fiber_g": 3},
        "nutriscore": "a",
        "nova_group": 3,
    })
    assert res.status_code == 200, res.text
    assert res.json()["barcode"] == "3017620422003"
    assert res.json()["nutrition"]["energy_kcal"] == 60

    products = client.get("/api/products", headers=admin_headers).json()
    p = next(x for x in products if x["id"] == pid)
    assert p["nutrition"]["proteins_g"] == 2.5
    assert p["nutriscore"] == "a"
    assert p["nova_group"] == 3

    # Nutri-Score invalide refusé
    assert client.patch(f"/api/products/{pid}", headers=admin_headers, json={"nutriscore": "z"}).status_code == 400
    # Produit introuvable
    assert client.patch("/api/products/inconnu", headers=admin_headers, json={"nutrition": {}}).status_code == 404


def test_product_lookup_barcode_openfoodfacts(client, admin_headers, monkeypatch):
    """Product lookup barcode openfoodfacts.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    import urllib.request
    import main as main_module

    payload = json.dumps({
        "status": 1,
        "product": {
            "product_name": "Yaourt nature",
            "nutriments": {"energy-kcal_100g": 62, "proteins_100g": 4, "fat_100g": 3,
                           "carbohydrates_100g": 5, "sugars_100g": 4, "salt_100g": 0.1},
            "nutriscore_grade": "a",
            "nova_group": 3,
            "ecoscore_grade": "a",
            "labels_tags": ["en:organic"],
            "allergens_tags": ["en:milk"],
        }
    }).encode("utf-8")

    class FakeResp:
        def read(self):
            return payload

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(url, timeout=10):
        return FakeResp()

    monkeypatch.setattr(main_module.urllib.request, "urlopen", fake_urlopen)

    # Configurer le mapping OFF pour le test (table par défaut vide)
    client.put("/api/settings", headers=admin_headers, json={"off_tag_map": [
        {"off_tag": "organic", "target": "Bio", "category": "label"},
        {"off_tag": "milk", "target": "Lait", "category": "allergene"},
    ]})

    res = client.post("/api/products/lookup-barcode", headers=admin_headers, json={"barcode": "3017620422003"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["product_name"] == "Yaourt nature"
    assert data["nutrition"]["energy_kcal"] == 62
    assert data["nutrition"]["salt_g"] == 0.1
    assert data["nutriscore"] == "A"
    assert data["nova_group"] == 3
    assert data["labels"] == ["Bio"]

    # Produit inconnu ��€��€ 404
    monkeypatch.setattr(main_module, "_lookup_openfoodfacts", lambda bc: None)
    assert client.post("/api/products/lookup-barcode", headers=admin_headers, json={"barcode": "0000000000000"}).status_code == 404


def test_product_from_barcode_creates_and_enriches(client, admin_headers, monkeypatch):
    """Product from barcode creates and enriches.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    import main as main_module

    def off_fake(bc):
        return {
            "barcode": bc,
            "product_name": "Yaourt nature",
            "nutrition": {"energy_kcal": 62, "proteins_g": 4, "fat_g": 3,
                          "carbohydrates_g": 5, "sugars_g": 4, "salt_g": 0.1},
            "nutriscore": "A",
            "nova_group": 3,
            "ecoscore": "A",
            "labels": ["organic"],
            "allergens": ["milk"],
        }

    monkeypatch.setattr(main_module, "_lookup_openfoodfacts", off_fake)

    # Configurer le mapping OFF pour le test (table par défaut vide)
    client.put("/api/settings", headers=admin_headers, json={"off_tag_map": [
        {"off_tag": "organic", "target": "Bio", "category": "label"},
        {"off_tag": "milk", "target": "Lait", "category": "allergene"},
    ]})

    # Création
    res = client.post("/api/products/from-barcode", headers=admin_headers, json={"barcode": "3017620422003"})
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["created"] is True
    pid = data["product_id"]
    assert data["name"] == "Yaourt nature"
    assert data["nutrition"]["energy_kcal"] == 62
    assert data["nutriscore"] == "A"
    assert data["nova_group"] == 3

    products = client.get("/api/products", headers=admin_headers).json()
    p = next(x for x in products if x["id"] == pid)
    assert p["barcode"] == "3017620422003"
    assert p["unit"] == "g"
    assert p["allergens"] == ["Lait"]
    assert p["labels"] == ["Bio"]

    # Second scan : enrichit (pas de doublon)
    res = client.post("/api/products/from-barcode", headers=admin_headers, json={
        "barcode": "3017620422003", "name": "Yaourt nature brassé"
    })
    assert res.status_code == 200
    assert res.json()["created"] is False
    products = client.get("/api/products", headers=admin_headers).json()
    same = [x for x in products if x["barcode"] == "3017620422003"]
    assert len(same) == 1
    assert same[0]["name"] == "Yaourt nature brassé"
    assert same[0]["nutrition"]["proteins_g"] == 4

    # Unité saisie convertie vers la base (kg ��€��€ g)
    res = client.post("/api/products/from-barcode", headers=admin_headers, json={
        "barcode": "4000000000001", "unit": "kg"
    })
    assert res.status_code == 200, res.text
    products = client.get("/api/products", headers=admin_headers).json()
    p2 = next(x for x in products if x["id"] == res.json()["product_id"])
    assert p2["unit"] == "g"


def test_product_nature_change_to_empty_and_reopen(client, admin_headers, monkeypatch):
    """Product nature change to empty and reopen.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    import main as main_module

    def off_fake(bc):
        return {
            "barcode": bc,
            "product_name": "Bisque de homard",
            "categories_tags": ["en:seafood"],
            "allergens_tags": ["en:crustaceans"],
            "nutrition": {"energy_kcal": 80},
        }

    monkeypatch.setattr(main_module, "_lookup_openfoodfacts", off_fake)

    client.put("/api/settings", headers=admin_headers, json={
        "off_tag_map": [{"off_tag": "en:seafood", "target": "Fruits de mer", "category": "nature"}],
        "product_natures": ["Fruits", "Fruits de mer", "Légumes"],
    })

    res = client.post("/api/products/from-barcode", headers=admin_headers,
                      json={"barcode": "3036811358846"})
    assert res.status_code == 200, res.text
    pid = res.json()["product_id"]
    assert res.json()["nature"] == "Fruits de mer"

    # Changer la nature vers vide
    res = client.patch(f"/api/products/{pid}", headers=admin_headers, json={"nature": ""})
    assert res.status_code == 200, f"àchec sauvegarde : {res.text}"

    res = client.get("/api/products", headers=admin_headers)
    p = next(x for x in res.json() if x["id"] == pid)
    assert not p.get("nature"), f"Attendu vide, eu {p.get('nature')!r}"


def test_product_nature_change_to_other_value(client, admin_headers, monkeypatch):
    """Product nature change to other value.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    import main as main_module

    def off_fake(bc):
        return {
            "barcode": bc,
            "product_name": "Bisque de homard",
            "categories_tags": ["en:seafood"],
        }

    monkeypatch.setattr(main_module, "_lookup_openfoodfacts", off_fake)

    client.put("/api/settings", headers=admin_headers, json={
        "off_tag_map": [{"off_tag": "en:seafood", "target": "Fruits de mer", "category": "nature"}],
        "product_natures": ["Fruits", "Fruits de mer", "Légumes"],
    })

    res = client.post("/api/products/from-barcode", headers=admin_headers,
                      json={"barcode": "3036811358846"})
    assert res.status_code == 200
    pid = res.json()["product_id"]
    assert res.json()["nature"] == "Fruits de mer"

    res = client.patch(f"/api/products/{pid}", headers=admin_headers, json={"nature": "Légumes"})
    assert res.status_code == 200, f"àchec sauvegarde : {res.text}"

    res = client.get("/api/products", headers=admin_headers)
    p = next(x for x in res.json() if x["id"] == pid)
    assert p["nature"] == "Légumes", f"Attendu 'Légumes', eu {p.get('nature')!r}"


def test_multi_category_mapping(client, admin_headers, monkeypatch):
    """Multi category mapping.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    import main as main_module

    def off_fake(bc):
        return {
            "barcode": bc,
            "product_name": "Lait",
            "allergens": ["milk"],
            "categories_tags": ["milk"],
        }

    monkeypatch.setattr(main_module, "_lookup_openfoodfacts", off_fake)

    client.put("/api/settings", headers=admin_headers, json={
        "off_tag_map": [
            {"off_tag": "milk", "target": "Lait", "category": "allergene"},
            {"off_tag": "milk", "target": "Produit laitier", "category": "nature"},
        ],
        "product_natures": ["Produit laitier", "Fruits", "Légumes"],
    })

    res = client.post("/api/products/from-barcode", headers=admin_headers,
                      json={"barcode": "9999999999999"})
    assert res.status_code == 200, res.text
    pid = res.json()["product_id"]

    res = client.get("/api/products", headers=admin_headers)
    p = next(x for x in res.json() if x["id"] == pid)
    assert "Lait" in p.get("allergens", []), f"Attendu Lait dans allergens, eu {p.get('allergens')}"
    assert p.get("nature") == "Produit laitier", f"Attendu 'Produit laitier', eu {p.get('nature')!r}"


# --- Jauges nutritionnelles des menus (F2) ---

def test_menu_nutrition_gauges(client, admin_headers):
    """Menu nutrition gauges.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    pid = _product_id(client, admin_headers, "Purée d'épinards")
    client.patch(f"/api/products/{pid}", headers=admin_headers, json={
        "nutrition": {"energy_kcal": 60, "proteins_g": 2.5, "fat_g": 1, "carbohydrates_g": 8, "sugars_g": 1, "salt_g": 0.5, "fiber_g": 3}
    })
    today = _today()
    iso = today.isocalendar()  # (year, week, weekday 1-7, lundi=1)
    year, week = iso[0], iso[1]
    dow = 1  # Lundi �—�€ les enfants ont toujours un planning le lundi

    # Ensure schedules exist for lundi (demo data already has them, but be safe)
    children = client.get("/api/children", headers=admin_headers).json()
    for c in children:
        client.put("/api/schedules", headers=admin_headers, json={
            "child_id": c["id"], "day_of_week": 1, "planned_arrival": "08:00", "planned_departure": "17:00"
        })

    # La démo planifie la semaine ISO courante : on repart d'une semaine vide
    db = get_session()
    db.query(WeeklyMenu).delete()
    db.commit()
    db.close()

    res = client.post("/api/menus", headers=admin_headers, json={
        "year": year, "week": week,
        "entries": [{"day_of_week": dow, "meals": [
            {"type": "petit_dejeuner", "name": "Petit déjeuner", "ingredients": [{"product_id": pid, "amount": 25}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 10}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100}]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 10}]},
            {"type": "diner", "name": "Dîner", "ingredients": [{"product_id": pid, "amount": 25}]},
        ]}]
    })
    assert res.status_code == 200, res.text

    data = client.get(f"/api/menus/nutrition?year={year}&week={week}&day_of_week={dow}", headers=admin_headers).json()
    # totals = réalisation agrégée (convertie à l'assiette), per_child = moyenne par enfant
    nb_children = len(data.get("children", []))
    assert nb_children > 0
    assert abs(data["per_child"]["energy_kcal"] * nb_children - data["totals"]["energy_kcal"]) < 1
    assert data["per_child"]["energy_kcal"] > 0
    # Cibles pondérées par âge des enfants présents (auto-calcul)
    assert isinstance(data["targets"], dict) and data["targets"]["energy_kcal"] > 0
    assert "all_targets" in data

    # Cibles configurables via les réglages (format par tranche d'âge)
    custom_targets = {age: {"energy_kcal": 900, "proteins_g": 20, "fat_g": 30, "carbohydrates_g": 120, "sugars_g": 30, "salt_g": 0.5, "fiber_g": 5}
                      for age in ["adult", "0-3m", "3-6m", "6-12m", "12-24m", "24m+"]}
    assert client.put("/api/settings", headers=admin_headers, json={"nutrition_targets": custom_targets}).status_code == 200
    data = client.get(f"/api/menus/nutrition?year={year}&week={week}&day_of_week={dow}", headers=admin_headers).json()
    # Les 5 repas du menu sont servis : part de journée = 0.20+0.075+0.375+0.10+0.25 = 1.00
    # ��€��€ cible proportionnée = 900 * 1.00 = 900 (jour complet chez l'atmat)
    assert data["targets"]["energy_kcal"] == 900

    # Jour sans menu ��€��€ 404
    assert client.get(f"/api/menus/nutrition?year={year}&week={week}&day_of_week={(dow % 7) + 1}", headers=admin_headers).status_code == 404


def test_menu_nutrition_atmat_3_repas_55pct(client, admin_headers):
    """Menu nutrition atmat 3 repas 55pct.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    """Scénario type assistante maternelle : collation + déjeuner + goûter = 55% de la journée.

    Les cibles nutritionnelles journalières doivent être proportionnées à la part réellement
    prise chez l'atmat (0.075 + 0.375 + 0.10 = 0.55) plutôt qu'au quota journalier complet."""
    pid = _product_id(client, admin_headers, "Purée d'épinards")
    client.patch(f"/api/products/{pid}", headers=admin_headers, json={
        "nutrition": {"energy_kcal": 60, "proteins_g": 2.5, "fat_g": 1, "carbohydrates_g": 8, "sugars_g": 1, "salt_g": 0.5, "fiber_g": 3}
    })
    today = _today()
    year, week = today.isocalendar()[0], today.isocalendar()[1]
    dow = 1

    # planning lundi garanti
    for c in client.get("/api/children", headers=admin_headers).json():
        client.put("/api/schedules", headers=admin_headers, json={
            "child_id": c["id"], "day_of_week": dow, "planned_arrival": "08:00", "planned_departure": "17:00"
        })

    db = get_session()
    db.query(WeeklyMenu).delete()
    db.commit()
    db.close()

    # Cibles configurables fixes : 900 kcal/jour pour toutes les tranches
    custom_targets = {age: {"energy_kcal": 900, "proteins_g": 20, "fat_g": 30, "carbohydrates_g": 120, "sugars_g": 30, "salt_g": 0.5, "fiber_g": 5}
                      for age in ["adult", "0-3m", "3-6m", "6-12m", "12-24m", "24m+"]}
    assert client.put("/api/settings", headers=admin_headers, json={"nutrition_targets": custom_targets}).status_code == 200

    # Seulement collation + déjeuner + goûter (les repas typiques pris chez l'atmat)
    res = client.post("/api/menus", headers=admin_headers, json={
        "year": year, "week": week,
        "entries": [{"day_of_week": dow, "meals": [
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 10}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100}]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 10}]},
        ]}]
    })
    assert res.status_code == 200, res.text

    data = client.get(f"/api/menus/nutrition?year={year}&week={week}&day_of_week={dow}", headers=admin_headers).json()
    # Part de journée de 3 repas atmat = 0.075 + 0.375 + 0.10 = 0.55 ��€��€ cible = 900 * 0.55 = 495
    assert data["targets"]["energy_kcal"] == 495


def test_dashboard_nutrition_proportion_atmat(client, admin_headers):
    """Dashboard nutrition proportion atmat.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    pid = _product_id(client, admin_headers, "Purée d'épinards")
    client.patch(f"/api/products/{pid}", headers=admin_headers, json={
        "nutrition": {"energy_kcal": 60, "proteins_g": 2.5, "fat_g": 1, "carbohydrates_g": 8, "sugars_g": 1, "salt_g": 0.5, "fiber_g": 3}
    })
    today = _today()
    year, week = today.isocalendar()[0], today.isocalendar()[1]

    for c in client.get("/api/children", headers=admin_headers).json():
        client.put("/api/schedules", headers=admin_headers, json={
            "child_id": c["id"], "day_of_week": 1, "planned_arrival": "08:00", "planned_departure": "17:00"
        })

    db = get_session()
    db.query(WeeklyMenu).delete()
    db.commit()
    db.close()

    custom_targets = {age: {"energy_kcal": 900, "proteins_g": 20, "fat_g": 30, "carbohydrates_g": 120, "sugars_g": 30, "salt_g": 0.5, "fiber_g": 5}
                      for age in ["adult", "0-3m", "3-6m", "6-12m", "12-24m", "24m+"]}
    client.put("/api/settings", headers=admin_headers, json={"nutrition_targets": custom_targets})

    # Lundi avec collation + déjeuner + goûter
    res = client.post("/api/menus", headers=admin_headers, json={
        "year": year, "week": week,
        "entries": [{"day_of_week": 1, "meals": [
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 10}]},
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100}]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 10}]},
        ]}]
    })
    assert res.status_code == 200, res.text

    dash = client.get("/api/dashboard/enriched", headers=admin_headers).json()
    nutrition = dash.get("nutrition", [])
    lundi = next((d for d in nutrition if d.get("day") == 1), None)
    assert lundi is not None, "jour 1 absent de nutrition dashboard"
    # La cible agrégée = 900 * 0.55 * nb d'enfants réellement présents ce jour (réel si pointé,
    # sinon planning). On dérive du nombre d'enfants renvoyés par le jour lui-même (robuste au seed).
    nb_present = len(lundi["children"])
    assert nb_present > 0
    expected = round(900 * 0.55 * nb_present, 1)
    assert abs(lundi["targets"]["energy_kcal"] - expected) < 0.2


def test_dashboard_nutrition_global_gauge(client, admin_headers):
    """Dashboard nutrition global gauge.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    pid = _product_id(client, admin_headers, "Purée d'épinards")
    client.patch(f"/api/products/{pid}", headers=admin_headers, json={
        "nutrition": {"energy_kcal": 60, "proteins_g": 2.5, "fat_g": 1, "carbohydrates_g": 8, "sugars_g": 1, "salt_g": 0.5, "fiber_g": 3}
    })
    today = _today()
    year, week = today.isocalendar()[0], today.isocalendar()[1]

    for c in client.get("/api/children", headers=admin_headers).json():
        for dow in (1, 2):
            client.put("/api/schedules", headers=admin_headers, json={
                "child_id": c["id"], "day_of_week": dow, "planned_arrival": "08:00", "planned_departure": "17:00"
            })

    db = get_session()
    db.query(WeeklyMenu).delete()
    db.commit()
    db.close()

    custom_targets = {age: {"energy_kcal": 900, "proteins_g": 20, "fat_g": 30, "carbohydrates_g": 120, "sugars_g": 30, "salt_g": 0.5, "fiber_g": 5}
                      for age in ["adult", "0-3m", "3-6m", "6-12m", "12-24m", "24m+"]}
    client.put("/api/settings", headers=admin_headers, json={"nutrition_targets": custom_targets})

    res = client.post("/api/menus", headers=admin_headers, json={
        "year": year, "week": week,
        "entries": [
            {"day_of_week": 1, "meals": [{"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100}]},
                                          {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 10}]}]},
            {"day_of_week": 2, "meals": [{"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100}]}]},
        ]
    })
    assert res.status_code == 200, res.text

    dash = client.get("/api/dashboard/enriched", headers=admin_headers).json()
    days = [d for d in dash.get("nutrition", []) if d.get("totals")]
    assert len(days) >= 2, "au moins 2 jours avec de la nutrition"
    lundi = next(d for d in days if d.get("day") == 1)
    # Même tableau que l'onglet Menus : labels, per_child, cible par enfant, détail par repas
    assert lundi.get("labels") and "energy_kcal" in lundi["labels"]
    assert lundi.get("per_child") and lundi["per_child"]["energy_kcal"] > 0
    assert lundi.get("per_child_targets") and lundi["per_child_targets"]["energy_kcal"] > 0
    assert lundi.get("children") and len(lundi["children"]) > 0
    assert any(m.get("per_child") for m in (lundi.get("meal_totals") or []))
    # Cohérence par enfant : per_child * nb_enfants ~ totals
    nb_child = len(lundi["children"])
    assert abs(lundi["per_child"]["energy_kcal"] * nb_child - lundi["totals"]["energy_kcal"]) < 1
    # Jauge globale hebdomadaire
    summary = dash.get("nutrition_summary")
    assert summary is not None
    assert summary.get("overall") is not None and summary["overall"] > 0
    assert summary.get("totals") and summary["totals"]["energy_kcal"] > 0


def test_dashboard_nutrition_real_presence_vs_planning(client, admin_headers):
    """Dashboard nutrition real presence vs planning.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    pid = _product_id(client, admin_headers, "Purée d'épinards")
    client.patch(f"/api/products/{pid}", headers=admin_headers, json={
        "nutrition": {"energy_kcal": 60, "proteins_g": 2.5, "fat_g": 1, "carbohydrates_g": 8, "sugars_g": 1, "salt_g": 0.5, "fiber_g": 3}
    })
    today = _today()
    year, week = today.isocalendar()[0], today.isocalendar()[1]
    monday = datetime.date.fromisocalendar(year, week, 1)

    children = client.get("/api/children", headers=admin_headers).json()
    for c in children:
        client.put("/api/schedules", headers=admin_headers, json={
            "child_id": c["id"], "day_of_week": 1, "planned_arrival": "08:00", "planned_departure": "17:00"
        })

    db = get_session()
    db.query(WeeklyMenu).delete()
    db.commit()
    db.close()

    # Menu uniquement le lundi
    res = client.post("/api/menus", headers=admin_headers, json={
        "year": year, "week": week,
        "entries": [{"day_of_week": 1, "meals": [{"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100}]}]}]
    })
    assert res.status_code == 200, res.text

    dash = client.get("/api/dashboard/enriched", headers=admin_headers).json()

    # 1) On pointe TOUS les enfants le lundi ��€��€ la présence réelle devient tous les enfants
    for c in children:
        client.post("/api/attendance/regularize", headers=admin_headers, json={
            "child_id": c["id"], "date": monday.isoformat(), "check_in": "08:00", "check_out": "17:00"
        })
    dash2 = client.get("/api/dashboard/enriched", headers=admin_headers).json()
    lundi2 = next(d for d in dash2["nutrition"] if d.get("day") == 1)
    assert len(lundi2["children"]) == len(children), "jour pointé ��€��€ présence réelle (tous les enfants)"

    # 2) Jour sans menu ��€��€ réalisé vide, pas de per_child
    mardi = next(d for d in dash2["nutrition"] if d.get("day") == 2)
    assert mardi["totals"] == {} and not mardi.get("per_child"), "jour sans menu ��€��€ réalisé vide"

    # 3) Résumé hebdo présent même si seul le lundi a un menu (mar-vend comptent pour 0 %)
    summary = dash2.get("nutrition_summary")
    assert summary is not None
    assert summary.get("overall") is not None
    assert summary.get("targets") and summary["targets"]["energy_kcal"] > 0


# --- Documents PAI rattachés à un enfant (F4) ---

def test_pai_document_per_child(client, admin_headers, parent1_headers):
    """Pai document per child.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    fam_id = _family_id(client, admin_headers)
    child_id = _child_id(client, admin_headers)
    res = client.post(
        "/api/documents", headers=admin_headers,
        data={"family_id": fam_id, "description": "PAI de Léo", "shared": "true",
              "child_id": child_id, "document_type": "pai"},
        files={"file": ("pai_leo.pdf", b"%PDF-1.4", "application/pdf")}
    )
    assert res.status_code == 200, res.text
    doc_id = res.json()["document_id"]

    docs = client.get(f"/api/documents?family_id={fam_id}", headers=admin_headers).json()
    d = next(x for x in docs if x["id"] == doc_id)
    assert d["child_id"] == child_id
    assert d["document_type"] == "pai"
    assert d["shared"] is True

    # Le parent (famille 1) peut télécharger le PAI partagé
    res = client.get(f"/api/documents/{doc_id}/download", headers=parent1_headers)
    assert res.status_code == 200
    assert res.content == b"%PDF-1.4"


# --- Taux d'occupation (Dashboard KPI) ---

def test_dashboard_occupancy_rate_realized_over_planned(client, admin_headers):
    """Dashboard occupancy rate realized over planned.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    """Le taux d'occupation est borné ��€�� 100 % et reflète présences réalisées / jours prévus,
    pas un mélange d'unités (pointages cumulés vs enfants distincts)."""
    today = _today()
    week_start = today - datetime.timedelta(days=today.weekday())

    db = get_session()
    try:
        # Repartir d'une base propre pour le calcul
        db.query(Attendance).delete()
        db.query(Schedule).delete()
        db.commit()

        children = db.query(Child).filter(Child.is_active == True).all()
        assert len(children) >= 2, "le seed doit fournir au moins 2 enfants actifs"
        child_a, child_b = children[0], children[1]

        # 2 enfants accueillis du lundi au vendredi = 10 jours d'accueil prévus/semaine
        for dow in range(1, 6):
            db.add(Schedule(child_id=child_a.id, day_of_week=dow,
                            planned_arrival="08:00", planned_departure="17:00"))
            db.add(Schedule(child_id=child_b.id, day_of_week=dow,
                            planned_arrival="08:00", planned_departure="17:00"))

        # 5 présences réellement pointées (lundi��€��€vendredi) pour l'un des deux enfants
        for i in range(5):
            db.add(Attendance(child_id=child_a.id, date=week_start + datetime.timedelta(days=i),
                              check_in="08:00"))
        db.commit()
    finally:
        db.close()

    dash = client.get("/api/dashboard/enriched", headers=admin_headers).json()
    usage = dash["kpi"]
    assert usage["attendance_week"] == 5
    # prévu = 10 jours, réalisé = 5 ��€��€ 50 % (et non 250 % comme l'ancien calcul)
    assert usage["occupancy_rate"] == 50.0

    # Saturation : pointer TOUS les jours prévus ��€��€ au plus 100 % (jamais > 100 %)
    db = get_session()
    try:
        children = db.query(Child).filter(Child.is_active == True).all()
        ca, cb = children[0], children[1]
        for i in range(5):
            db.add(Attendance(child_id=ca.id, date=week_start + datetime.timedelta(days=i),
                              check_in="08:15"))
            db.add(Attendance(child_id=cb.id, date=week_start + datetime.timedelta(days=i),
                              check_in="08:30"))
        db.commit()
    finally:
        db.close()

    dash = client.get("/api/dashboard/enriched", headers=admin_headers).json()
    assert dash["kpi"]["attendance_week"] == 15  # 5 + 5 + 5
    assert dash["kpi"]["occupancy_rate"] <= 100.0


# --- Suppression d'UN repas du menu d'un jour (menu contextuel calendrier) ---

def test_delete_single_menu_meal_keeps_others(client, admin_headers):
    """Delete single menu meal keeps others.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    pid = _product_id(client, admin_headers, "Purée d'épinards")
    today = _today()
    year, week = today.isocalendar()[0], today.isocalendar()[1]
    dow = 1

    db = get_session()
    db.query(WeeklyMenu).delete()
    db.commit()
    db.close()

    res = client.post("/api/menus", headers=admin_headers, json={
        "year": year, "week": week,
        "entries": [{"day_of_week": dow, "meals": [
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": pid, "amount": 100}]},
            {"type": "gouter", "name": "Goûter", "ingredients": [{"product_id": pid, "amount": 10}]},
            {"type": "collation", "name": "Collation", "ingredients": [{"product_id": pid, "amount": 10}]},
        ]}]
    })
    assert res.status_code == 200, res.text

    data = client.get(f"/api/menus?year={year}&week={week}", headers=admin_headers).json()
    day = next(e for e in data["entries"] if e["day_of_week"] == dow)
    by_type = {m["type"]: m for m in day["meals"]}
    assert {"dejeuner", "gouter", "collation"} <= set(by_type)
    assert by_type["gouter"]["ingredients"], "le goûter est renseigné avant suppression"

    # Suppression du seul goûter
    res = client.delete(f"/api/menus/meal?year={year}&week={week}&day_of_week={dow}&meal_type=gouter",
                        headers=admin_headers)
    assert res.status_code == 200, res.text

    data = client.get(f"/api/menus?year={year}&week={week}", headers=admin_headers).json()
    day = next(e for e in data["entries"] if e["day_of_week"] == dow)
    by_type = {m["type"]: m for m in day["meals"]}
    assert not by_type["gouter"]["ingredients"], "le goûter est vidé après suppression"
    assert by_type["dejeuner"]["ingredients"], "le déjeuner est conservé"
    assert by_type["collation"]["ingredients"], "la collation est conservée"

    # Re-supprimer le goûter ��€��€ 404 (déjà absent)
    res = client.delete(f"/api/menus/meal?year={year}&week={week}&day_of_week={dow}&meal_type=gouter",
                        headers=admin_headers)
    assert res.status_code == 404


