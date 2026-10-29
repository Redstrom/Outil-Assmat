"""
Tests de la « zone d'ombre » �—�€ endpoints documentés (tutoriel mode_emploi.md / specs)
mais qui n'avaient AUCUNE couverture de test automatisée au moment de la revue.
Chaque test vérifie un comportement réel d'un endpoint non couvert.

Endpoint désormais couverts ici :
- POST /api/account/totp/disable        (désactivation 2FA, §16 + §3 du tutoriel)
- GET  /api/public/config               (identité publique de l'outil, page de connexion, §16)
- POST /api/admin/send-credentials      (envoi des identifiants, §3 �—�€ chemins sans SMTP)
- GET  /api/parent/weekly-news          (nouveautés semaine parent, §17)
- GET  /api/activities/global           (activités prévues toutes familles, §11 calendrier global)
- GET  /api/activities/realise          (activités réellement réalisées par enfant, §11 / §6 carnet)
- GET  /api/carnet/annual               (agrégation couches par mois, §6 carnet)
- GET  /api/menus/shopping-list-period  (liste de courses sur une période, §7.5)
"""
import datetime

from conftest import login


def _iso(d):
    return d.isoformat()


def _today():
    return datetime.date.today()


def _family_id(client, admin_headers, name="Famille Martin"):
    fams = client.get("/api/families", headers=admin_headers).json()
    return next(f["id"] for f in fams if f["name"] == name)


def _child_id(client, admin_headers, first_name="Léo"):
    children = client.get("/api/children", headers=admin_headers).json()
    return next(c["id"] for c in children if c["first_name"] == first_name)


# ---------------------------------------------------------------------------
# TOTP : désactivation (POST /api/account/totp/disable)
# ---------------------------------------------------------------------------

def test_totp_disable_flow(client, admin_headers):
    """Totp disable flow.
    Activer la 2FA dans Parametres, scanner un QR, valider un code, se deconnecter/reconnecter."""
    """La 2FA activée et vérifiée se désactive : le login repasse en simple mot de
    passe. Un mot de passe erroné lors de la désactivation est refusé (401)."""
    import pyotp

    # 1. Activation + vérification (comme l'existant test_totp_enable_flow)
    r = client.post("/api/account/totp/enable", headers=admin_headers)
    assert r.status_code == 200
    secret = r.json()["secret"]
    code = pyotp.TOTP(secret).now()
    assert client.post("/api/account/totp/verify", json={"code": code}, headers=admin_headers).status_code == 200

    # 2. L'état est bien « activé »
    me = client.get("/api/account/me", headers=admin_headers).json()
    assert me["totp_enabled"] is True
    # login sans code : refusé tant que la 2FA est active
    assert client.post("/auth/login", json={"email": "assistante@outil.local", "password": "admin123"}).status_code == 403

    # 3. Mauvais mot de passe ��€��€ 401, la 2FA reste active
    r2 = client.post("/api/account/totp/disable", json={"password": "mauvais"}, headers=admin_headers)
    assert r2.status_code == 401

    # 4. Bon mot de passe ��€��€ 200, 2FA désactivée
    r3 = client.post("/api/account/totp/disable", json={"password": "admin123"}, headers=admin_headers)
    assert r3.status_code == 200

    # 5. àtat basculé + login sans code à nouveau possible
    me = client.get("/api/account/me", headers=admin_headers).json()
    assert me["totp_enabled"] is False
    assert client.post("/auth/login", json={"email": "assistante@outil.local", "password": "admin123"}).status_code == 200


# ---------------------------------------------------------------------------
# Config publique (GET /api/public/config) �—�€ page de connexion
# ---------------------------------------------------------------------------

def test_public_config_public_identity(client, admin_headers):
    """Public config public identity.
    Rejouer en terminal : python -m pytest app/tests/test_zone_ombre.py::test_public_config_public_identity -v"""
    """/api/public/config est accessible SANS authentification et renvoie le nom,
    l'icône et les initiales de l'outil (affichés sur la page de connexion, §16)."""
    r = client.get("/api/public/config")  # aucun header
    assert r.status_code == 200
    data = r.json()
    for key in ("tool_name", "tool_icon", "tool_initials"):
        assert key in data, f"clé manquante : {key}"
    # La sauvegarde d'un nom d'outil personnalisé est reflétée publiquement.
    r2 = client.put("/api/settings", json={"tool_name": "Jardin des P'tits"}, headers=admin_headers)
    assert r2.status_code == 200, r2.text
    data = client.get("/api/public/config").json()
    assert data["tool_name"] == "Jardin des P'tits"


# ---------------------------------------------------------------------------
# Envoi des identifiants (POST /api/admin/send-credentials) �—�€ chemins sans SMTP
# ---------------------------------------------------------------------------

def test_admin_send_credentials_validation(client, admin_headers, parent1_headers):
    """Admin send credentials validation.
    Rejouer en terminal : python -m pytest app/tests/test_zone_ombre.py::test_admin_send_credentials_validation -v"""
    """Les identifiants ne s'envoient qu'à un utilisateur existant, par un admin,
    sur un canal valide. (Chemins déterministes, sans dépendance SMTP réseau.)"""
    # Utilisateur inconnu ��€��€ 404
    assert client.post("/api/admin/send-credentials",
                       json={"email": "nobody@example.com"}, headers=admin_headers).status_code == 404

    # Non-admin (parent) ��€��€ 403
    assert client.post("/api/admin/send-credentials",
                       json={"email": "jean.martin@example.com", "generate_password": False},
                       headers=parent1_headers).status_code == 403

    # Canal invalide ��€��€ 400 (l'utilisateur existe dans la démo)
    r = client.post("/api/admin/send-credentials",
                    json={"email": "sarah.dubois@example.com", "channel": "pigeon",
                          "generate_password": False}, headers=admin_headers)
    assert r.status_code == 400


# ---------------------------------------------------------------------------
# Nouveautés de la semaine pour le parent (GET /api/parent/weekly-news)
# ---------------------------------------------------------------------------

def test_parent_weekly_news_structure_and_scope(client, parent1_headers):
    """Parent weekly news structure and scope.
    Rejouer en terminal : python -m pytest app/tests/test_zone_ombre.py::test_parent_weekly_news_structure_and_scope -v"""
    """Le parent reçoit les nouveautés de la semaine (menus / pointages / carnet)
    comparées à la semaine précédente : structure stable et données cohérentes."""
    r = client.get("/api/parent/weekly-news", headers=parent1_headers)
    assert r.status_code == 200
    data = r.json()
    assert "week" in data and data["week"]
    assert isinstance(data["news"], list)
    for item in data["news"]:
        assert item["type"] in ("menu", "presence", "carnet")
        for key in ("label", "count"):
            assert key in item


# ---------------------------------------------------------------------------
# Activités : prévues (global) et réalisées (realise) �—�€ §11 calendrier global
# ---------------------------------------------------------------------------

def test_activities_global_and_realise(client, admin_headers, parent1_headers):
    """Activities global and realise.
    Rejouer en terminal : python -m pytest app/tests/test_zone_ombre.py::test_activities_global_and_realise -v"""
    """Une activité planifiée d'une famille apparaît dans /api/activities/global ;
    une activité renseignée au carnet apparaît dans /api/activities/realise.
    Endpoints admin only, dates invalides refusées."""
    fam_id = _family_id(client, admin_headers)
    child_id = _child_id(client, admin_headers)
    today = _today()
    start = _iso(today - datetime.timedelta(days=3))
    end = _iso(today + datetime.timedelta(days=3))

    # Activité planifiée (POST /api/activities)
    r = client.post("/api/activities", json={
        "family_id": fam_id, "date": _iso(today), "description": "Peinture au parc"
    }, headers=admin_headers)
    assert r.status_code == 200, r.text

    # Réalisée au carnet (POST /api/daily-logs avec activity)
    r = client.post("/api/daily-logs", json={
        "child_id": child_id, "date": _iso(today), "activity": "Peinture au parc"
    }, headers=admin_headers)
    assert r.status_code == 200, r.text

    # /api/activities/global : admin only, la planif remonte avec le nom de famille
    g = client.get(f"/api/activities/global?start={start}&end={end}", headers=admin_headers)
    assert g.status_code == 200
    global_rows = [x for x in g.json() if x["description"] == "Peinture au parc"]
    assert global_rows and global_rows[0]["family_name"] == "Famille Martin"

    # /api/activities/realise : admin only, la réalisation remonte avec le nom d'enfant
    g = client.get(f"/api/activities/realise?start={start}&end={end}", headers=admin_headers)
    assert g.status_code == 200
    real = [x for x in g.json() if x["activity"] == "Peinture au parc"]
    assert real and real[0]["child_id"] == child_id

    # Protections : dates invalides ��€��€ 400 ; parent ��€��€ 403
    assert client.get("/api/activities/global?start=bad&end=2026-01-10", headers=admin_headers).status_code == 400
    assert client.get("/api/activities/realise?start=bad&end=2026-01-10", headers=admin_headers).status_code == 400
    assert client.get(f"/api/activities/global?start={start}&end={end}", headers=parent1_headers).status_code == 403
    assert client.get(f"/api/activities/realise?start={start}&end={end}", headers=parent1_headers).status_code == 403


# ---------------------------------------------------------------------------
# Carnet annuel : agrégation couches par mois (GET /api/carnet/annual)
# ---------------------------------------------------------------------------

def test_carnet_annual_aggregation(client, admin_headers, parent1_headers, parent2_headers):
    """Carnet annual aggregation.
    Aller sur l'onglet Carnet, ajouter une entree, valider la conformite."""
    """/api/carnet/annual agrège urines/selles par mois pour un enfant ; lisible
    par le parent de la famille, refusé pour une autre famille."""
    child_id = _child_id(client, admin_headers)
    year = _today().year
    date = f"{year}-02-10"
    client.post("/api/daily-logs", headers=admin_headers, json={
        "child_id": child_id, "date": date, "diapers": [
            {"time": "09:00", "kind": "urine", "urine_color": "jaune"},
            {"time": "11:00", "kind": "urine", "urine_color": "jaune"},
            {"time": "15:00", "kind": "selles", "texture": "molles", "selles_color": "marron"},
        ]
    }).raise_for_status()

    r = client.get(f"/api/carnet/annual?child_id={child_id}&year={year}", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["child_id"] == child_id and data["year"] == year
    assert len(data["months"]) == 12
    feb = next(m for m in data["months"] if m["month"] == 2)
    assert feb["urine"] == {"jaune": 2}
    assert feb["selles"] == {"molles / marron": 1}
    # Un mois vide n'a aucune entrée
    jan = next(m for m in data["months"] if m["month"] == 1)
    assert jan["urine"] == {} and jan["selles"] == {}

    # Parent de la famille : OK ; autre famille : 403
    assert client.get(f"/api/carnet/annual?child_id={child_id}&year={year}", headers=parent1_headers).status_code == 200
    assert client.get(f"/api/carnet/annual?child_id={child_id}&year={year}", headers=parent2_headers).status_code == 403


# ---------------------------------------------------------------------------
# Liste de courses sur une période (GET /api/menus/shopping-list-period) �—�€ §7.5
# ---------------------------------------------------------------------------

def test_shopping_list_period(client, admin_headers):
    """Shopping list period.
    Rejouer en terminal : python -m pytest app/tests/test_zone_ombre.py::test_shopping_list_period -v"""
    """La liste de courses « période » agrège les besoins des jours entre start et
    end ; hors période ��€��€ vidée ; dates invalides / fin avant début ��€��€ 400 ; parent ��€��€ 403."""
    r = client.post("/api/products/purchase", json={
        "name": "Riz", "unit": "g", "quantity": 1000,
        "purchase_price_cents": 300, "labels": [], "allergens": [],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    product = next(p for p in client.get("/api/products", headers=admin_headers).json()
                   if p["name"] == "Riz")

    # Nettoyer les présences pour un calcul déterministe
    from database import get_session, Attendance
    db = get_session()
    try:
        db.query(Attendance).delete()
        db.commit()
    finally:
        db.close()

    iso = _today().isocalendar()
    # Menu le lundi de la semaine (day_of_week=1)
    r = client.post("/api/menus", json={"year": iso[0], "week": iso[1], "entries": [
        {"day_of_week": 1, "meals": [
            {"type": "dejeuner", "name": "Déjeuner", "ingredients": [{"product_id": product["id"], "amount": 200}]}
        ]}
    ]}, headers=admin_headers)
    assert r.status_code == 200, r.text

    monday = _today() - datetime.timedelta(days=_today().weekday())
    start = _iso(monday - datetime.timedelta(days=1))
    end = _iso(monday + datetime.timedelta(days=1))

    data = client.get(f"/api/menus/shopping-list-period?start={start}&end={end}", headers=admin_headers).json()
    items = [i for i in data["items"] if i["product_name"] == "Riz"]
    assert items, "le besoin du lundi doit remonter"
    assert items[0]["needed"] > 0
    assert data["total_to_buy"] >= 1

    # Hors période (une semaine avant) ��€��€ aucun besoin
    before = _iso(monday - datetime.timedelta(days=14))
    also = _iso(monday - datetime.timedelta(days=7))
    data2 = client.get(f"/api/menus/shopping-list-period?start={before}&end={also}", headers=admin_headers).json()
    assert data2["items"] == []

    # Validations
    assert client.get("/api/menus/shopping-list-period?start=bad&end=2026-01-10", headers=admin_headers).status_code == 400
    assert client.get(f"/api/menus/shopping-list-period?start={end}&end={start}", headers=admin_headers).status_code == 400

    # Parent : lecture seule interdite
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    assert client.get(f"/api/menus/shopping-list-period?start={start}&end={end}", headers=parent1[0]).status_code == 403
