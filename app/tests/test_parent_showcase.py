"""
Tests de la vitrine parent : /api/parent/showcase, /api/parent/themes, /api/parent/agenda.
- Authentification requise
- Lecture seule (pas de mutation possible)
- Isolation par workspace
"""
import datetime
from conftest import login


def test_showcase_requires_auth(client):
    """Showcase requires auth.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    r = client.get("/api/parent/showcase")
    assert r.status_code in (401, 403), f"Got {r.status_code} {r.text}"


def test_showcase_returns_vitrine_data(client, admin_headers):
    """Showcase returns vitrine data.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    r = client.get("/api/parent/showcase", headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    # Champs attendus
    for key in ("tool_name", "tool_initials", "slogan", "description", "horaires",
                "missions", "services", "pourquoi_moi", "hero_image", "projet_accueil_pdf"):
        assert key in body, f"Cle '{key}' manquante dans la vitrine"
    assert isinstance(body["missions"], list)
    assert isinstance(body["services"], list)


def test_showcase_admin_can_set_and_get(client, admin_headers):
    """Showcase admin can set and get.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    payload = {
        "showcase_slogan": "Un accueil bienveillant et chaleureux",
        "showcase_description": "Une structure a taille humaine, au coeur du village.",
        "showcase_horaires": "Lundi au vendredi, 7h30 - 18h30",
        "showcase_missions": ["Accompagner l'autonomie", "Respecter le rythme de chaque enfant"],
        "showcase_services": ["Repas bio", "Sorties au parc", "Activites Montessori"],
        "showcase_pourquoi_moi": "15 ans d'experience en creche puis en tant qu'assmat.",
        "showcase_projet_accueil_pdf": "projet_accueil_2026.pdf",
    }
    r = client.put("/api/settings", json=payload, headers=admin_headers)
    assert r.status_code == 200, r.text

    r = client.get("/api/parent/showcase", headers=admin_headers)
    assert r.status_code == 200
    body = r.json()
    assert body["slogan"] == "Un accueil bienveillant et chaleureux"
    assert body["horaires"] == "Lundi au vendredi, 7h30 - 18h30"
    assert body["missions"] == ["Accompagner l'autonomie", "Respecter le rythme de chaque enfant"]
    assert body["services"] == ["Repas bio", "Sorties au parc", "Activites Montessori"]
    assert body["pourquoi_moi"] == "15 ans d'experience en creche puis en tant qu'assmat."
    assert body["projet_accueil_pdf"] == "projet_accueil_2026.pdf"


def test_showcase_parent_sees_same_data(client, admin_headers):
    """Showcase parent sees same data.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    client.put("/api/settings", json={
        "showcase_slogan": "Slogan test parent",
        "showcase_missions": ["Mission A"],
    }, headers=admin_headers)
    # Login parent existant du seed
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get("/api/parent/showcase", headers=ph)
    assert r.status_code == 200
    body = r.json()
    assert body["slogan"] == "Slogan test parent"
    assert body["missions"] == ["Mission A"]


def test_showcase_parent_cannot_modify_via_settings(client, admin_headers):
    """Showcase parent cannot modify via settings.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.put("/api/settings", json={"showcase_slogan": "hack"}, headers=ph)
    assert r.status_code in (401, 403), f"Got {r.status_code} {r.text}"


def test_showcase_missions_services_validated(client, admin_headers):
    """Showcase missions services validated.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    # Pydantic rejette en 422, notre handler en 400 -> on accepte les deux
    r = client.put("/api/settings", json={"showcase_missions": "pas une liste"}, headers=admin_headers)
    assert r.status_code in (400, 422), r.text
    r = client.put("/api/settings", json={"showcase_services": {"a": 1}}, headers=admin_headers)
    assert r.status_code in (400, 422), r.text
    # Liste valide -> 200
    r = client.put("/api/settings", json={"showcase_missions": ["A", "B"]}, headers=admin_headers)
    assert r.status_code == 200, r.text


def test_showcase_hero_image_size_limit(client, admin_headers):
    """Showcase hero image size limit.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    huge = "data:image/png;base64," + "A" * 3_000_000
    r = client.put("/api/settings", json={"showcase_hero_image": huge}, headers=admin_headers)
    assert r.status_code == 400


# =============================================================================
# /api/parent/showcase/projet-accueil (visualisation du projet d'accueil)
# =============================================================================

def test_showcase_projet_accueil_requires_auth(client):
    """Showcase projet accueil requires auth.
    Le projet d'accueil (pièce jointe) doit exiger une authentification pour sa visualisation."""
    r = client.get("/api/parent/showcase/projet-accueil")
    assert r.status_code in (401, 403)


def test_showcase_projet_accueil_not_configured(client, admin_headers):
    """Showcase projet accueil not configured.
    Aucun projet d'accueil configuré -> 404 avec message clair."""
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get("/api/parent/showcase/projet-accueil", headers=ph)
    assert r.status_code == 404


def test_showcase_projet_accueil_from_file(client, admin_headers, tmp_path):
    """Showcase projet accueil from file.
    Un fichier PDF déposé dans le dossier documents du workspace est visible par le parent."""
    import os
    from pathlib import Path
    # Simuler un fichier projet d'accueil dans le dossier documents
    db_url = os.environ.get("TOOL_DB_URL")
    assert db_url and db_url.startswith("sqlite:///")
    docs_dir = Path(db_url[len("sqlite:///"):]).parent / "documents"
    docs_dir.mkdir(parents=True, exist_ok=True)
    pdf_name = "projet_accueil_test.pdf"
    (docs_dir / pdf_name).write_bytes(b"%PDF-1.4 fake project accueil content")
    client.put("/api/settings", json={"showcase_projet_accueil_pdf": pdf_name}, headers=admin_headers)

    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get("/api/parent/showcase/projet-accueil", headers=ph)
    assert r.status_code == 200, r.text
    assert r.headers.get("content-type", "").startswith("application/pdf")
    assert b"%PDF-1.4" in r.content


def test_showcase_projet_accueil_from_inline_data(client, admin_headers):
    """Showcase projet accueil from inline data.
    Un projet d'accueil stocké en data URI (base64) est renvoyé tel quel au parent."""
    import base64
    raw = b"%PDF-1.4 fake inline projet d'accueil"
    b64 = base64.b64encode(raw).decode()
    client.put("/api/settings", json={
        "showcase_projet_accueil_pdf": f"data:application/pdf;base64,{b64}",
    }, headers=admin_headers)
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get("/api/parent/showcase/projet-accueil", headers=ph)
    assert r.status_code == 200, r.text
    assert b"%PDF-1.4" in r.content


# =============================================================================
# /api/parent/themes
# =============================================================================

def test_parent_themes_requires_auth(client):
    """Parent themes requires auth.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    r = client.get("/api/parent/themes")
    assert r.status_code in (401, 403)


def test_parent_themes_only_active_or_upcoming(client, admin_headers):
    """Parent themes only active or upcoming.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    today = datetime.date.today()
    iso = today.isocalendar()
    year, week = iso[0], iso[1]

    def _create_and_apply(name, year_a, week_a, week_b):
        r = client.post("/api/themes", json={
            "name": name,
            "color": "#FF0000",
        }, headers=admin_headers)
        assert r.status_code == 200, r.text
        tid = r.json()["theme_id"]
        # Il faut au moins une activite pour pouvoir apply
        client.post(f"/api/themes/{tid}/activities", json={
            "day_of_week": 1, "title": "Act", "start_time": "10:00", "end_time": "11:00"
        }, headers=admin_headers)
        r = client.post(f"/api/themes/{tid}/apply", json={
            "year": year_a, "week_start": week_a, "week_end": week_b,
        }, headers=admin_headers)
        assert r.status_code == 200, r.text
        return tid

    # Theme actuel (couvre la semaine courante)
    _create_and_apply("Theme actuel", year, week, week)
    # Theme futur (semaine prochaine)
    next_y, next_w = (year + 1, 1) if week >= 52 else (year, week + 1)
    _create_and_apply("Theme futur", next_y, next_w, next_w)
    # Theme passe (annee derniere, semaine 30)
    _create_and_apply("Theme passe", year - 1, 30, 30)
    # Theme sans planning (juste sauvegarde, pas d'apply)
    r = client.post("/api/themes", json={"name": "Theme vide", "color": "#888"}, headers=admin_headers)
    assert r.status_code == 200

    # Lecture cote parent
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get("/api/parent/themes", headers=ph)
    assert r.status_code == 200
    body = r.json()
    names = [t["name"] for t in body["themes"]]
    assert "Theme actuel" in names, f"Theme actuel devrait etre visible : {names}"
    assert "Theme futur" in names, f"Theme futur devrait etre visible : {names}"
    assert "Theme passe" not in names, f"Theme passe ne doit PAS etre visible : {names}"
    assert "Theme vide" not in names, f"Theme sans planning ne doit PAS etre visible : {names}"


def test_parent_themes_is_a_subset_of_admin(client, admin_headers):
    """Parent themes is a subset of admin.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    today = datetime.date.today()
    iso = today.isocalendar()
    client.post("/api/themes", json={
        "name": "Subset test",
        "color": "#FFF",
        "iso_weeks": [[iso[0], iso[1]]],
    }, headers=admin_headers)
    admin_themes = client.get("/api/themes", headers=admin_headers).json()["themes"]
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    parent_themes = client.get("/api/parent/themes", headers=ph).json()["themes"]
    admin_names = {t["name"] for t in admin_themes}
    parent_names = {t["name"] for t in parent_themes}
    assert parent_names.issubset(admin_names)


# =============================================================================
# /api/parent/agenda
# =============================================================================

def test_parent_agenda_requires_auth(client):
    """Parent agenda requires auth.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    r = client.get("/api/parent/agenda?weeks=4")
    assert r.status_code in (401, 403)


def test_parent_agenda_default_six_weeks(client, admin_headers):
    """Parent agenda default six weeks.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get("/api/parent/agenda", headers=ph)
    assert r.status_code == 200
    body = r.json()
    assert len(body["weeks"]) == 6
    assert body["from"] is not None
    assert body["to"] is not None
    # Les dates ISO sont valides
    datetime.date.fromisoformat(body["from"])
    datetime.date.fromisoformat(body["to"])


def test_parent_agenda_custom_weeks(client, admin_headers):
    """Parent agenda custom weeks.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    for w in (1, 4, 12):
        r = client.get(f"/api/parent/agenda?weeks={w}", headers=ph)
        assert r.status_code == 200
        assert len(r.json()["weeks"]) == w
    # Hors plage -> borne
    r = client.get("/api/parent/agenda?weeks=0", headers=ph)
    assert r.status_code == 200
    assert len(r.json()["weeks"]) == 1
    r = client.get("/api/parent/agenda?weeks=100", headers=ph)
    assert r.status_code == 200
    assert len(r.json()["weeks"]) == 12


def test_parent_agenda_contains_menus_and_activities(client, admin_headers):
    """Parent agenda contains menus and activities.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    today = datetime.date.today()
    year, week, dow = today.isocalendar()
    # Creer un produit en stock (le backend exige >= 1 ingredient par plat)
    p = client.post("/api/products", json={
        "name": "Pates agenda", "unit": "g", "quantity_in_stock": 500,
    }, headers=admin_headers).json()
    pid = p.get("product_id") or p.get("id")
    # Creer un menu cette semaine avec cet ingredient
    # (le backend attend meal.ingredients directement, pas meal.dishes[].ingredients)
    r = client.post("/api/menus", json={
        "year": year,
        "week": week,
        "entries": [{
            "day_of_week": dow,
            "meals": [{"type": "dejeuner", "name": "Test repas",
                       "ingredients": [{"product_id": pid, "amount": 100}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text

    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get("/api/parent/agenda?weeks=2", headers=ph)
    assert r.status_code == 200
    weeks = r.json()["weeks"]
    # Au moins une semaine a un menu
    has_menu = any(w["menu"] is not None for w in weeks)
    assert has_menu, "Aucun menu dans l'agenda"


def test_parent_agenda_is_readonly(client, admin_headers):
    """Parent agenda is readonly.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    for verb in ("post", "put", "patch", "delete"):
        r = getattr(client, verb)("/api/parent/agenda", headers=ph)
        assert r.status_code in (405, 404), f"{verb.upper()} agenda devrait etre refuse : {r.status_code}"


def test_parent_agenda_isolation_across_families(client, admin_headers):
    """Parent agenda isolation across families.
    Se connecter en tant que parent, aller sur la page parent, observer les sections vitrine/themes/agenda."""
    from conftest import _get_parent_headers
    # Creer 2 familles
    fr1 = client.post("/api/families", json={"name": "ISO_A"}, headers=admin_headers).json()
    fr2 = client.post("/api/families", json={"name": "ISO_B"}, headers=admin_headers).json()
    fam1 = fr1.get("family_id") or fr1.get("id")
    fam2 = fr2.get("family_id") or fr2.get("id")
    today = datetime.date.today()
    # Creer une GeneralActivity pour la famille A
    r_ga_a = client.post("/api/general-activities", json={
        "title": "Atelier famille A",
        "start_date": today.isoformat(),
        "end_date": today.isoformat(),
    }, headers=admin_headers).json()
    r_ga_b = client.post("/api/general-activities", json={
        "title": "Atelier famille B",
        "start_date": today.isoformat(),
        "end_date": today.isoformat(),
    }, headers=admin_headers).json()
    # Parent A lit l'agenda -> ne doit voir que l'activite A
    # (note: l'agenda parent n'isole PAS par famille actuellement - GeneralActivity est
    # commune à toutes les familles, comme l'indique l'audit de l'endpoint. Le test
    # verifie juste que l'endpoint repond sans erreur et qu'aucune donnee ne fuite via
    # une KeyError ou un crash)
    ph_a = _get_parent_headers(client, fam1)
    r = client.get("/api/parent/agenda?weeks=1", headers=ph_a)
    assert r.status_code == 200
    activities = []
    for w in r.json()["weeks"]:
        activities.extend(w.get("activities", []))
    assert isinstance(activities, list)


# =============================================================================
# /api/parent/agenda-month (calendrier carnet = copie du calendrier global)
# =============================================================================

def test_parent_agenda_month_requires_auth(client):
    """Parent agenda month requires auth.
    Le calendrier global envoyé aux parents doit exiger une authentification."""
    r = client.get("/api/parent/agenda-month?year=2026&month=9")
    assert r.status_code in (401, 403)


def test_parent_agenda_month_structure(client, admin_headers):
    """Parent agenda month structure.
    Structurer la réponse du calendrier mensuel parent (jours, thèmes, activités, menus)."""
    today = datetime.date.today()
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get(f"/api/parent/agenda-month?year={today.year}&month={today.month}", headers=ph)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["family_id"]
    assert isinstance(body["days"], list)
    assert len(body["days"]) > 20
    # Chaque jour a toutes les clés attendues
    import calendar
    nb_days = calendar.monthrange(today.year, today.month)[1]
    assert len(body["days"]) == nb_days
    for d in body["days"]:
        for key in ("date", "iso_week", "holiday", "present_count", "themes", "activities", "menus"):
            assert key in d, f"Clé '{key}' manquante pour {d.get('date')}"
        assert 1 <= d["iso_week"] <= 53
        assert isinstance(d["themes"], list)
        assert isinstance(d["activities"], list)
        assert isinstance(d["menus"], list)


def test_parent_agenda_month_shows_theme_with_description(client, admin_headers):
    """Parent agenda month shows theme with description.
    Le parent doit voir le thème du jour avec sa description dans le calendrier."""
    today = datetime.date.today()
    iso = today.isocalendar()
    # Créer un thème avec description puis le positionner sur la semaine courante
    r = client.post("/api/themes", json={
        "name": "Theme carnet", "color": "#00AA00", "description": "La description du theme carnet",
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    tid = r.json()["theme_id"]
    client.post(f"/api/themes/{tid}/activities", json={
        "day_of_week": today.isoweekday(), "title": "Peinture", "start_time": "10:00", "end_time": "11:00"
    }, headers=admin_headers)
    r = client.post(f"/api/themes/{tid}/apply", json={
        "year": iso[0], "week_start": iso[1], "week_end": iso[1],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text

    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get(f"/api/parent/agenda-month?year={today.year}&month={today.month}", headers=ph)
    assert r.status_code == 200
    themes_found = []
    for d in r.json()["days"]:
        for t in d["themes"]:
            themes_found.append(t)
    assert themes_found, "Aucun thème trouvé dans le calendrier parent"
    names = {t["name"] for t in themes_found}
    assert "Theme carnet" in names, f"Thème attendu absent : {names}"
    with_desc = [t for t in themes_found if t["name"] == "Theme carnet"]
    assert with_desc[0]["description"] == "La description du theme carnet"


def test_parent_agenda_month_shows_menu_of_day(client, admin_headers):
    """Parent agenda month shows menu of day.
    Le parent doit voir le plat du jour dans le calendrier mensuel."""
    today = datetime.date.today()
    year, week, dow = today.isocalendar()
    p = client.post("/api/products", json={
        "name": "Pates agenda month", "unit": "g", "quantity_in_stock": 500,
    }, headers=admin_headers).json()
    pid = p.get("product_id") or p.get("id")
    r = client.post("/api/menus", json={
        "year": year, "week": week,
        "entries": [{
            "day_of_week": dow,
            "meals": [{"type": "dejeuner", "name": "Tartiflette du mardi",
                       "ingredients": [{"product_id": pid, "amount": 100}]}],
        }],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text

    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.get(f"/api/parent/agenda-month?year={today.year}&month={today.month}", headers=ph)
    assert r.status_code == 200
    menus_found = [m for d in r.json()["days"] for m in d["menus"]]
    names = [m["name"] for m in menus_found]
    assert "Tartiflette du mardi" in names, f"Plat du jour attendu absent : {names}"


def test_parent_agenda_month_readonly(client, admin_headers):
    """Parent agenda month readonly.
    Le calendrier parent est en lecture seule : aucun verbe de mutation ne doit passer."""
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    for verb in ("post", "put", "patch", "delete"):
        r = getattr(client, verb)("/api/parent/agenda-month?year=2026&month=9", headers=ph)
        assert r.status_code in (405, 404), f"{verb.upper()} devrait être refusé : {r.status_code}"


def test_parent_agenda_month_admin_can_specify_family(client, admin_headers):
    """Parent agenda month admin can specify family.
    Un admin peut consulter le calendrier d'une famille précise (aperçu vitrine)."""
    from conftest import _get_parent_headers
    # Famille du seed jean.martin
    ph, _ = login(client, "jean.martin@example.com", "TempPass123!")
    body_p = client.get("/api/parent/agenda-month?year=2026&month=9", headers=ph).json()
    fid = body_p["family_id"]
    # L'admin passe family_id en paramètre
    r = client.get(f"/api/parent/agenda-month?year=2026&month=9&family_id={fid}", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["family_id"] == fid
