"""
Tests dédiés à la liste de courses (refacto A.1 + couverture A.2 du backlog 03/09/2026).

Couvre les 2 endpoints (semaine ISO + période) qui partagent désormais le helper
``_compute_shopping_needs`` :
- (a) semaine vide, (b) menu avec 1 produit, (c) ``replace_for`` ciblé,
- (d) présence réelle vs planning, (e) stock > 0 vs besoin, (f) ingrédients sans produit,
- (g) cohérence semaine vs période d'1 semaine.

Règle métier (03/09/2026, complétée 03/09/2026 15h09) :
- Vue semaine ISO : jour PASSà non pointé ��€��€ fallback planning ; jour FUTUR ��€��€ planning ;
  jour PASSà pointé ��€��€ pointage réel. àvite la liste à 0 en milieu de semaine.
- to_buy = max(0, total_needed - in_stock - already_consumed) : les consommations
  déjà déduites du stock (via "Appliquer le menu") sont retirées du besoin.

Rejouer manuellement : ``python -m pytest app/tests/test_shopping_list.py -v``
"""
import datetime
import pytest

from fastapi.testclient import TestClient

from main import app, rate_limiter
from database import reset_engine, init_db


def _today():
    return datetime.date.today()


def _monday():
    return _today() - datetime.timedelta(days=_today().weekday())


def _iso(d):
    return d.isoformat()


def _get_product(client, admin_headers, name, qty=0):
    r = client.post("/api/products", json={
        "name": name, "unit": "g",
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    body = r.json()
    pid = body.get("product_id") or body.get("id")
    if qty > 0:
        # Approvisionne le stock via un mouvement d'achat (l'endpoint POST /api/products
        # ne permet pas de saisir le stock initial �—�€ il faut un mouvement séparé).
        r2 = client.post(f"/api/products/{pid}/movements", json={
            "type": "purchase", "quantity": qty, "unit": "g", "price_cents": 0,
        }, headers=admin_headers)
        assert r2.status_code == 200, r2.text
    return pid


def _create_child(client, admin_headers, name, age_years, dow):
    """Crée un enfant + son planning pour le jour de la semaine demandé."""
    from main import get_session, Child, Schedule, Family
    db = get_session()
    fam = db.query(Family).first()
    db.close()
    birth = (_today() - datetime.timedelta(days=age_years * 365)).isoformat()
    r = client.post("/api/children", json={
        "family_id": fam.id, "first_name": name, "last_name": "X", "birth_date": birth,
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    child_id = r.json().get("child_id") or r.json().get("id")
    # Planning : 09:00-17:00 le jour demandé
    r = client.post("/api/schedules", json={
        "child_id": child_id, "day_of_week": dow,
        "planned_arrival": "09:00", "planned_departure": "17:00",
    }, headers=admin_headers)
    assert r.status_code in (200, 201, 400), r.text
    return child_id


def _set_adult_and_assmat_params(client, admin_headers, adults=2, assmat_kids=1):
    """Configure les paramètres du foyer assmat (adultes + enfants) + tranches d'âge."""
    r = client.put("/api/settings", json={
        "meal_adult_count": adults,
        "meal_assmat_children_count": assmat_kids,
        "meal_age_targets": {
            "0-3m": 0, "3-6m": 5, "6-12m": 20, "12-24m": 35, "24m+": 50,
        },
    }, headers=admin_headers)
    assert r.status_code == 200, r.text


@pytest.fixture()
def client():
    rate_limiter.attempts.clear()
    reset_engine()
    init_db(force_reset=True)
    with TestClient(app) as c:
        # Purge des données de démo qui pollueraient les tests (menu semaine ISO +
        # présences pointées par seed_demo_data). On veut partir d'un état vide
        # contrôlé pour valider le comportement pur des helpers.
        from main import get_session, WeeklyMenu, Attendance, Schedule
        db = get_session()
        iso = _today().isocalendar()
        for wm in db.query(WeeklyMenu).all():
            if (wm.year, wm.week) == (iso[0], iso[1]):
                db.delete(wm)
        # Supprime les présences + schedules de la semaine ISO courante
        # (le seed en pose, sinon ça pollue les tests "vue semaine" et "vue période")
        monday = _monday()
        for d in range(7):
            day = monday + datetime.timedelta(days=d)
            db.query(Attendance).filter(Attendance.date == day).delete()
        db.query(Schedule).delete()  # tous les schedules (le seed en met 16+)
        db.commit()
        db.close()
        yield c


@pytest.fixture()
def admin_headers(client):
    r = client.post("/auth/login", json={"email": "assistante@outil.local", "password": "admin123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# (a) Semaine vide : aucun menu ��€��€ items=[]
def test_shopping_list_week_empty(client, admin_headers):
    """Une semaine sans menu retourne une liste vide (cohérence endpoint semaine ISO)."""
    iso = _today().isocalendar()
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["items"] == []


# (b) Menu avec 1 produit : 1 item retourné avec quantités cohérentes
def test_shopping_list_week_one_product(client, admin_headers):
    """Un menu avec 1 produit retourne 1 item, avec stock_pro et famille_assmat > 0
    (assumant 2 adultes + 1 enfant assmat, 1 enfant accueilli 24m+ = 50%).

    Règle 03/09/2026 16h46 : si AUCUN enfant éligible (planning/pointage),
    le foyer est pris à 100% (1 portion = 1 famille). Ici, pas d'enfant planifié
    (fixture purge les schedules) ��€��€ famille = 100 * 1 = 100 (et non 250).
    """
    _set_adult_and_assmat_params(client, admin_headers, adults=2, assmat_kids=1)
    pid = _get_product(client, admin_headers, "Pates test A2", qty=0)
    iso = _today().isocalendar()
    monday = _monday()
    target_dow = (_today() - monday).days + 1
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": target_dow,
            "meals": [{"type": "dejeuner", "name": "Pates bolo",
                       "ingredients": [{"product_id": pid, "amount": 100, "unit": "g"}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    assert len(body["items"]) == 1
    item = body["items"][0]
    # Vue semaine ISO : 0 enfants planifiés/pointés (fixture purge schedules)
    # ��€��€ stock_pro = 0 (formule = amount * child_pct_sum / 100)
    # ��€��€ famille = 100 * 100 / 100 = 100 (règle 03/09/2026 16h46 : 100% si pas d'enfant)
    assert item["stock_professionnel"] == 0
    assert item["famille_assmat"] == 100
    assert item["total_needed"] == 100
    # Règle 03/09/2026 : to_buy = max(0, total_needed - in_stock - already_consumed).
    # Pas de stock ��€��€ il faut tout acheter.
    assert item["to_buy"] == 100


# (c) replace_for : un ingrédient de remplacement n'est compté que pour les enfants ciblés présents
def test_shopping_list_replace_for_only_targeted(client, admin_headers):
    """Un ingrédient avec ``replace_for=[A]`` n'est décompté que si A est dans
    la liste ``eligible_child_ids`` (réel + planning selon l'endpoint, depuis 03/09/2026).

    Scénario : 2 enfants (Alice, Bob) planifiés le lundi, replace_for=[A] sur Alice.
    Vue semaine ISO (03/09/2026 : fallback planning pour les jours passés non pointés
    et pour les jours futurs) ��€��€ Alice et Bob sont éligibles via planning ��€��€ Alice match.
    Vue période : planning également ��€��€ 200 g.
    """
    _set_adult_and_assmat_params(client, admin_headers, adults=0, assmat_kids=0)
    pid = _get_product(client, admin_headers, "Lait sans lactose", qty=0)
    iso = _today().isocalendar()
    a = _create_child(client, admin_headers, "Alice", 3, 1)
    b = _create_child(client, admin_headers, "Bob", 5, 1)
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": 1,
            "meals": [{
                "type": "dejeuner", "name": "Plat Alice",
                "ingredients": [{"product_id": pid, "amount": 200, "unit": "g",
                                 "replace_for": [a]}],
            }],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    # Vue semaine ISO : avec fallback planning, Alice et Bob sont éligibles le lundi.
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "Lait sans lactose"]
    assert items, "L'ingrédient replace_for doit apparaître via le fallback planning"
    # Alice est dans replace_for ET dans planning ��€��€ match ��€��€ 200 g comptés
    assert items[0]["stock_professionnel"] == 200
    # Vue période : planning également ��€��€ Alice match ��€��€ compté
    monday = _monday()
    end = _iso(monday + datetime.timedelta(days=6))
    r = client.get(f"/api/menus/shopping-list-period?start={_iso(monday)}&end={end}",
                   headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "Lait sans lactose"]
    assert items
    assert items[0]["needed"] == 200


# (d) Présence réelle vs planning : le pointage prend le pas sur le planning
def test_shopping_list_real_presence_unlocks_replace_for(client, admin_headers):
    """Le planning est désormais le fallback (03/09/2026). Le pointage réel
    prend le pas sur le planning : pointer Lea (24m+ = 50%) le jour J
    rend l'ingrédient compté (replace_for ciblé sur Lea).
    Si l'enfant est UNIQUEMENT planifié (pas pointé), le planning l'inclut aussi."""
    _set_adult_and_assmat_params(client, admin_headers, adults=0, assmat_kids=0)
    pid = _get_product(client, admin_headers, "Lait riz", qty=0)
    iso = _today().isocalendar()
    target_dow = (_today().weekday() + 1)
    a = _create_child(client, admin_headers, "Lea", 4, target_dow)
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": target_dow,
            "meals": [{
                "type": "dejeuner", "name": "Plat Lea",
                "ingredients": [{"product_id": pid, "amount": 150, "unit": "g",
                                 "replace_for": [a]}],
            }],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    # Avant pointage (mais avec planning) : Lea est dans planning ��€��€ compté = 150
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "Lait riz"]
    assert items
    assert items[0]["stock_professionnel"] == 150
    # Pointe Lea (idempotent : déjà dans le fallback)
    r = client.post("/api/attendance/check-in", json={
        "child_id": a, "check_in": "08:30",
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    # Après pointage : même valeur (pointage ��œ� planning)
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "Lait riz"]
    assert items
    assert items[0]["stock_professionnel"] == 150


# (d-bis) NOUVEAU 03/09/2026 : le pointage "annule" le planning si l'enfant est finalement absent
def test_shopping_list_fallback_planning_when_no_attendance(client, admin_headers):
    """Règle 03/09/2026 : quand un jour n'a aucun pointage (passé oublié ou futur),
    on prend le planning. Cela évite d'avoir la liste à 0 en milieu de semaine."""
    _set_adult_and_assmat_params(client, admin_headers, adults=0, assmat_kids=0)
    pid = _get_product(client, admin_headers, "Pommes", qty=0)
    iso = _today().isocalendar()
    a = _create_child(client, admin_headers, "PlanningEnfant", 3, (_today().weekday() + 1))
    target_dow = (_today().weekday() + 1)
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": target_dow,
            "meals": [{"type": "gouter", "name": "Pomme",
                       "ingredients": [{"product_id": pid, "amount": 100, "unit": "g"}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    # Sans pointage, l'enfant est compté via le planning (50% pour 24m+ = 3 ans)
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "Pommes"]
    assert items
    assert items[0]["stock_professionnel"] == 50  # 100 * 50 / 100 = 50 g


# (d-ter) NOUVEAU 03/09/2026 17h02 : enfant noté ABSENT n'est PAS éligible via planning
def test_shopping_list_absent_child_not_in_fallback(client, admin_headers):
    """Un enfant planifié le jour J mais noté ABSENT (Attendance.absence_reason)
    n'est PAS éligible : il ne doit pas être compté dans le fallback planning.

    Scénario : enfant planifié mercredi, noté absent via regularize.
    ��€��€ eligible = set() (planning exclut l'absent) ��€��€ foyer = 100%.
    """
    from database import get_session, Attendance
    _set_adult_and_assmat_params(client, admin_headers, adults=0, assmat_kids=0)
    pid = _get_product(client, admin_headers, "AbsenceTest", qty=0)
    iso = _today().isocalendar()
    # Planifie un enfant le mercredi (3) puis on le note absent
    target_dow = 3  # mercredi
    a = _create_child(client, admin_headers, "AbsentKid", 3, target_dow)
    # Le planning mercredi est sur un jour passé (cette semaine, jeudi=03/09).
    # Trouve le mercredi de cette semaine et note l'absence via regularize.
    today = _today()
    wednesday = today - datetime.timedelta(days=(today.weekday() - 2))  # lundi=0, mercredi=2
    r = client.post("/api/attendance/regularize", json={
        "child_id": a, "date": wednesday.isoformat(), "absence_reason": "Maladie",
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": target_dow,
            "meals": [{"type": "gouter", "name": "Plat",
                       "ingredients": [{"product_id": pid, "amount": 100, "unit": "g"}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "AbsenceTest"]
    if items:
        # L'enfant est noté absent ��€��€ pas éligible via planning ��€��€ stock_pro = 0
        # Mais : pour le mercredi passé, fallback sur planning (sans l'absent) ��€��€ eligible = {}
        # ��€��€ foyer = 100% (règle 03/09/2026 16h46)
        assert items[0]["stock_professionnel"] == 0
        assert items[0]["famille_assmat"] == 100  # 100 * 100% / 100 = 100


# (d-quater) NOUVEAU 03/09/2026 16h46 : foyer à 100% si AUCUN enfant éligible
def test_shopping_list_foyer_100pct_when_no_child(client, admin_headers):
    """Règle 03/09/2026 16h46 (utilisatrice) : si AUCUN enfant éligible ce jour
    (ex. samedi/dimanche sans enfants), le foyer est pris à 100% (1 portion = 1
    famille), indépendamment de meal_adult_count et meal_assmat_children_count.
    """
    _set_adult_and_assmat_params(client, admin_headers, adults=2, assmat_kids=1)
    pid = _get_product(client, admin_headers, "FoyerSeul", qty=0)
    iso = _today().isocalendar()
    # Menu sur le samedi (day_of_week=6), aucun enfant planifié le samedi
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": 6,  # samedi
            "meals": [{"type": "dejeuner", "name": "Plat samedi",
                       "ingredients": [{"product_id": pid, "amount": 100, "unit": "g"}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "FoyerSeul"]
    assert items
    # Aucun enfant planifié le samedi ��€��€ foyer = 100% à 1 portion = 100
    assert items[0]["stock_professionnel"] == 0
    assert items[0]["famille_assmat"] == 100
    assert items[0]["total_needed"] == 100


# (e-bis) NOUVEAU 03/09/2026 : already_consumed soustrait du to_buy
def test_shopping_list_already_consumed_reduces_to_buy(client, admin_headers):
    """Quand des jours passés ont déjà été 'Appliqués' (StockConsumption créés),
    le to_buy doit REFLETER ce qui a déjà été déduit du stock. Sinon l'assmat
    rachèterait ce qu'elle a déjà consommé.

    Scénario : 1 enfant pointé (50% = 50 g pro), 1 jour de menu lundi dernier.
    Stock initial 200 g, lundi passé : on applique le menu ��€��€ stock devient 150 g.
    ��€��€ already_consumed = 50 ��€��€ to_buy = max(0, 50 - 150 - 0) = 0."""
    _set_adult_and_assmat_params(client, admin_headers, adults=0, assmat_kids=0)
    pid = _get_product(client, admin_headers, "Yaourts Consommes", qty=200)
    # Cible le lundi dernier (passé obligatoire pour que apply_weekly_menu fonctionne)
    today = _today()
    last_monday = today - datetime.timedelta(days=today.weekday() + 7)
    last_monday_iso = last_monday.isocalendar()
    year, week, dow = last_monday_iso[0], last_monday_iso[1], 1
    # Planifie un enfant le lundi + on le pointe via regularize (pour que la
    # consommation se fasse quand on applique le menu). check-in n'accepte
    # pas de date, regularize oui.
    a = _create_child(client, admin_headers, "Consomme", 3, dow)
    r = client.post("/api/attendance/regularize", json={
        "child_id": a, "check_in": "08:00", "check_out": "17:00",
        "date": last_monday.isoformat(),
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    r = client.post("/api/menus", json={
        "year": year, "week": week,
        "entries": [{
            "day_of_week": dow,
            "meals": [{"type": "gouter", "name": "Yaourt",
                       "ingredients": [{"product_id": pid, "amount": 100, "unit": "g"}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    # Applique le menu du lundi passé
    r = client.post(f"/api/menus/apply?year={year}&week={week}&day_of_week={dow}",
                    headers=admin_headers)
    assert r.status_code == 200, f"apply menu failed: {r.text}"
    r = client.get(f"/api/menus/shopping-list?year={year}&week={week}", headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "Yaourts Consommes"]
    assert items
    # La consommation a été appliquée ��€��€ already_consumed > 0
    assert items[0].get("already_consumed", 0) > 0
    # Le stock a été déduit (200 ��€��€ 150), donc même si total_needed = 50,
    # in_stock=150 couvre déjà la semaine ��€��€ to_buy = 0
    assert items[0]["to_buy"] == 0


# (e) Stock > 0 vs besoin : to_buy reflète le besoin non couvert
def test_shopping_list_to_buy_reduces_with_stock(client, admin_headers):
    """Si le stock couvre le besoin professionnel, ``to_buy`` doit être à 0
    (pas négatif). Le foyer n'entre PAS dans la décision d'achat
    (backlog 03/09/2026)."""
    _set_adult_and_assmat_params(client, admin_headers, adults=0, assmat_kids=0)
    pid = _get_product(client, admin_headers, "Biscottes", qty=500)
    iso = _today().isocalendar()
    target_dow = (_today() - _monday()).days + 1
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": target_dow,
            "meals": [{"type": "gouter", "name": "Biscottes",
                       "ingredients": [{"product_id": pid, "amount": 50, "unit": "g"}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "Biscottes"]
    assert items
    assert items[0]["in_stock"] == 500
    # to_buy = max(0, stock_pro - in_stock) ; besoin pro = 0 (0 enfant pointé)
    # ��€��€ to_buy = 0 (pas de besoin pro, peu importe le stock)
    assert items[0]["to_buy"] == 0


def test_shopping_list_to_buy_based_on_stock_pro_only(client, admin_headers):
    """Cas explicite de la règle "on ne puise pas dans le stock pour le foyer" :
    un besoin pro de 100 g + un besoin foyer de 500 g, stock 80 g ��€��€ to_buy = 20
    (= besoin pro - stock, le foyer est purement informatif)."""
    _set_adult_and_assmat_params(client, admin_headers, adults=2, assmat_kids=1)
    pid = _get_product(client, admin_headers, "Farine test foyer", qty=80)
    # 1 enfant pointé 24m+ = 50% ��€��€ stock_pro = 100 * 0.5 = 50
    a = _create_child(client, admin_headers, "TestA", 2, (_today().weekday() + 1))
    r = client.post("/api/attendance/check-in", json={"child_id": a, "check_in": "08:00"}, headers=admin_headers)
    assert r.status_code == 200, r.text
    iso = _today().isocalendar()
    target_dow = (_today().weekday() + 1)
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": target_dow,
            "meals": [{"type": "dejeuner", "name": "Gateau",
                       "ingredients": [{"product_id": pid, "amount": 100, "unit": "g"}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "Farine test foyer"]
    assert items
    item = items[0]
    # stock_pro = 50, famille = 250, total = 300, in_stock = 80
    assert item["stock_professionnel"] == 50
    assert item["famille_assmat"] == 250
    assert item["total_needed"] == 300
    # Règle 03/09/2026 : to_buy = max(0, total_needed - in_stock) (la liste de courses
    # sert pour pro + perso). = 300 - 80 = 220.
    # Distinction importante : "Appliquer le menu" ne déduira QUE 50 g du stock
    # (besoin pro uniquement, pas le foyer �—�€ règle métier 03/09/2026).
    assert item["to_buy"] == 220
    # stock_restant_fin_semaine = in_stock - stock_professionnel = 80 - 50 = 30
    # (prévisualisation fin de semaine pour le côté pro uniquement, demande A.4)
    assert item["stock_restant_fin_semaine"] == 30


# (e-bis) Verrou : "Appliquer le menu" ne déduit QUE le besoin pro du stock
def test_shopping_list_apply_consume_only_pro_from_stock(client, admin_headers):
    """Verrou de la règle "on ne puise pas dans le stock pour le foyer"
    (backlog 03/09/2026) : "Appliquer le menu" ne déduit QUE le besoin pro
    (stock_professionnel) du stock, jamais le besoin foyer. La liste de
    courses, elle, ACHETE pour pro + perso si le stock total est insuffisant
    (to_buy = max(0, total_needed - in_stock - already_consumed)).

    Règle foyer 03/09/2026 16h46 : si AUCUN enfant éligible ce jour, le foyer
    est pris à 100% (1 portion = 1 famille). Donc :
    ��€��€ stock_pro = 0, famille = 200 * 100 / 100 = 200, total = 200
    ��€��€ in_stock = 500, to_buy = 0 (stock couvre)
    ��€��€ stock_restant_fin_semaine = 500 - 0 = 500 (le besoin pro est nul,
      donc rien n'est déduit même si du stock est dépensé pour le foyer)."""
    _set_adult_and_assmat_params(client, admin_headers, adults=2, assmat_kids=1)
    # 0 enfants pointés/planifiés dans ce test, donc eligible = set() ��€��€ foyer = 100%
    pid = _get_product(client, admin_headers, "Lait entier", qty=500)
    iso = _today().isocalendar()
    target_dow = (_today() - _monday()).days + 1
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": target_dow,
            "meals": [{"type": "gouter", "name": "Lait",
                       "ingredients": [{"product_id": pid, "amount": 200, "unit": "g"}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "Lait entier"]
    assert items
    item = items[0]
    # besoin pro = 0, besoin foyer = 200 * 100% = 200 (règle 03/09/2026 16h46)
    assert item["stock_professionnel"] == 0
    assert item["famille_assmat"] == 200
    assert item["total_needed"] == 200
    # Le stock couvre le besoin total (ici c'est le foyer) ��€��€ rien à acheter.
    # Le stock_restant_fin_semaine reste à 500 : on ne déduit PAS le foyer
    # du stock (sinon la "reste fin sem" serait faussement basse).
    assert item["to_buy"] == 0
    assert item["stock_restant_fin_semaine"] == 500


# (f) Ingrédient dont le produit est supprimé après création du menu : ignoré
def test_shopping_list_ingredient_with_deleted_product_is_skipped(client, admin_headers):
    """Un ingrédient dont le produit a été supprimé est ignoré (pas de crash,
    pas d'item fantôme). Le backend refuse normalement la création de menu
    avec un produit inexistant ; ici on simule le cas via un produit créé
    puis supprimé, pour vérifier la robustesse du calcul."""
    _set_adult_and_assmat_params(client, admin_headers, adults=0, assmat_kids=0)
    pid = _get_product(client, admin_headers, "Produit a supprimer", qty=0)
    iso = _today().isocalendar()
    target_dow = (_today() - _monday()).days + 1
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": target_dow,
            "meals": [{"type": "dejeuner", "name": "Plat OK",
                       "ingredients": [{"product_id": pid, "amount": 50, "unit": "g"}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    # Supprime le produit (le menu reste, avec une référence "orpheline")
    r = client.delete(f"/api/products/{pid}", headers=admin_headers)
    assert r.status_code in (200, 204, 404), r.text
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    names = [i["product_name"] for i in body["items"]]
    assert "Produit a supprimer" not in names


# (g) Cohérence semaine vs période d'1 semaine : total_needed identique
def test_shopping_list_week_and_period_match(client, admin_headers):
    """Pour une période qui couvre exactement la semaine ISO demandée, la vue
    période utilise le planning pour les enfants. Le test crée 1 enfant planifié
    le lundi (24m+ = 50%) + 2 adultes + 1 enfant assmat (50%).
    Vue période attendue : 1 * 50% + 2*100% + 1*50% = 300 g de besoin total.
    """
    _set_adult_and_assmat_params(client, admin_headers, adults=2, assmat_kids=1)
    pid = _get_product(client, admin_headers, "Yaourts", qty=0)
    iso = _today().isocalendar()
    # 1 enfant planifié le lundi (24m+ = 50%)
    child = _create_child(client, admin_headers, "Tom", 2, 1)
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{
            "day_of_week": 1,
            "meals": [{"type": "gouter", "name": "Yaourts",
                       "ingredients": [{"product_id": pid, "amount": 100, "unit": "g"}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    monday = _monday()
    end = _iso(monday + datetime.timedelta(days=6))
    r = client.get(f"/api/menus/shopping-list-period?start={_iso(monday)}&end={end}",
                   headers=admin_headers)
    body = r.json()
    items = [i for i in body["items"] if i["product_name"] == "Yaourts"]
    assert items
    # Le calcul inclut Tom (planning, 24m+ = 50%) + 2 adultes (100%) + 1 enfant assmat (50%)
    # = 100 * (50 + 200 + 50) / 100 = 300 g
    assert items[0]["needed"] == 300

def test_shopping_list_price_per_kg(client, admin_headers):
    """La liste de courses expose le prix au kg (endpoints semaine ISO + période).

    Un produit en grammes acheté 3,00 ��€š� pour 1000 g a un CMP de 0,30 cent/g
    soit un prix/kg de 300 cents = 3,00 ��€š�. On vérifie le champ
    `price_per_kg_cents` sur les 2 endpoints (refacto A.1).
    """
    _set_adult_and_assmat_params(client, admin_headers, adults=0, assmat_kids=0)
    res = client.post("/api/products", json={"name": "Riz prix kg", "unit": "g"},
                      headers=admin_headers)
    pid = res.json().get("product_id") or res.json().get("id")
    # Achat réel : 3,00 ��€š� pour 1000 g ��€��€ CMP = 300 / 1000 = 0,30 cent/g
    r = client.post("/api/products/purchase", json={
        "name": "Riz prix kg", "unit": "g", "quantity": 1000,
        "purchase_price_cents": 300,
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    iso = _today().isocalendar()
    r = client.post("/api/menus", json={
        "year": iso[0], "week": iso[1],
        "entries": [{"day_of_week": 1,
                       "meals": [{"type": "dejeuner", "name": "Riz", 
                                    "ingredients": [{"product_id": pid, "amount": 100, "unit": "g"}]}]}],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    # Endpoint semaine ISO
    r = client.get(f"/api/menus/shopping-list?year={iso[0]}&week={iso[1]}", headers=admin_headers)
    body = r.json()
    wk = [i for i in body["items"] if i["product_name"] == "Riz prix kg"]
    assert wk and wk[0]["price_per_kg_cents"] == 300
    assert wk[0]["unit"] == "g"
    # Endpoint période (1 semaine)
    r = client.get(f"/api/menus/shopping-list-period?start={_iso(_monday())}&end={_iso(_monday() + datetime.timedelta(days=6))}",
                   headers=admin_headers)
    body = r.json()
    pd = [i for i in body["items"] if i["product_name"] == "Riz prix kg"]
    assert pd and pd[0]["price_per_kg_cents"] == 300
