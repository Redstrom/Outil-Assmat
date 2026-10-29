"""
Tests de l'application de thèmes sur le calendrier (/api/themes/{id}/apply).

Couverture :
- apply avec activités seulement
- apply avec menus seulement
- apply mixte activités + menus
- idempotence (re-apply ne crée pas de doublons)
- repeat_yearly : persistance du flag + des semaines de début/fin
- PATCH repeat_yearly=False : désactivation
- clean_future : suppression des activités futures créées par le thème
- validations : semaine invalide, fin < début, thème vide
"""
import datetime

from conftest import login


def _iso_week_monday(year, week):
    return datetime.date.fromisocalendar(year, week, 1)


def test_theme_apply_activities_only(client, admin_headers):
    """Theme apply activities only.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "Activités"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "Lundi"}, headers=admin_headers)
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 3, "title": "Mercredi"}, headers=admin_headers)

    r = client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["created"] == 2

    start = _iso_week_monday(2026, 10)
    end = start + datetime.timedelta(days=6)
    ev = client.get(f"/api/general-activities/events?start={start}&end={end}", headers=admin_headers).json()["events"]
    titles = sorted(e["title"] for e in ev)
    assert titles == ["Lundi", "Mercredi"]


def test_theme_apply_menus_only(client, admin_headers):
    """Theme apply menus only.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "Menus"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/menus", json={"day_of_week": 2, "meal_type": "Déjeuner", "name": "Pâtes"}, headers=admin_headers)

    r = client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)
    assert r.status_code == 200, r.text

    menu = client.get("/api/menus?year=2026&week=10", headers=admin_headers).json()
    dej = next(m for e in menu["entries"] for m in e["meals"] if m["type"] == "dejeuner")
    assert dej.get("name") == "Pâtes"
    # theme_id n'est pas exposé dans la réponse GET /api/menus


def test_theme_apply_mixed_activities_and_menus(client, admin_headers):
    """Theme apply mixed activities and menus.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "Mixte"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "Lundi"}, headers=admin_headers)
    client.post(f"/api/themes/{theme}/menus", json={"day_of_week": 1, "meal_type": "Déjeuner", "name": "Soupe"}, headers=admin_headers)

    r = client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["created"] == 1  # 1 activité ; le menu ne crée pas d'activité

    start = _iso_week_monday(2026, 10)
    end = start + datetime.timedelta(days=6)
    ev = client.get(f"/api/general-activities/events?start={start}&end={end}", headers=admin_headers).json()["events"]
    assert len(ev) == 1
    assert ev[0]["title"] == "Lundi"

    menu = client.get("/api/menus?year=2026&week=10", headers=admin_headers).json()
    assert any(m.get("name") == "Soupe" for e in menu["entries"] for m in e["meals"])


def test_theme_apply_is_idempotent(client, admin_headers):
    """Theme apply is idempotent.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "Idem"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "X"}, headers=admin_headers)

    client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)
    r2 = client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)
    assert r2.status_code == 200
    assert r2.json()["created"] == 0
    assert r2.json()["updated"] == 1


def test_theme_repeat_yearly_persists(client, admin_headers):
    """Theme repeat yearly persists.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "Repeat"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "R"}, headers=admin_headers)

    r = client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 12, "year": 2026, "repeat_yearly": True}, headers=admin_headers)
    assert r.status_code == 200, r.text

    t = client.get("/api/themes", headers=admin_headers).json()["themes"]
    t = next(x for x in t if x["id"] == theme)
    assert t["repeat_yearly"] is True
    assert t["repeat_week_start"] == 10
    assert t["repeat_week_end"] == 12


def test_theme_repeat_yearly_can_be_disabled(client, admin_headers):
    """Theme repeat yearly can be disabled.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "NoRepeat"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "R"}, headers=admin_headers)
    client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026, "repeat_yearly": True}, headers=admin_headers)

    r = client.patch(f"/api/themes/{theme}", json={"repeat_yearly": False}, headers=admin_headers)
    assert r.status_code == 200, r.text
    t = next(x for x in client.get("/api/themes", headers=admin_headers).json()["themes"] if x["id"] == theme)
    assert t["repeat_yearly"] is False
    assert t.get("repeat_week_start") is None
    assert t.get("repeat_week_end") is None


def test_theme_apply_rejects_empty_theme(client, admin_headers):
    """Theme apply rejects empty theme.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "Vide"}, headers=admin_headers).json()["theme_id"]
    assert client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers).status_code == 400


def test_theme_apply_rejects_invalid_weeks(client, admin_headers):
    """Theme apply rejects invalid weeks.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "X"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "X"}, headers=admin_headers)

    assert client.post(f"/api/themes/{theme}/apply", json={"week_start": 0, "week_end": 1, "year": 2026}, headers=admin_headers).status_code == 400
    assert client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 9, "year": 2026}, headers=admin_headers).status_code == 400
    assert client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026, "repeat_yearly": True}, headers=admin_headers).status_code == 200


def test_theme_clean_future_deletes_activities(client, admin_headers):
    """Theme clean future deletes activities.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "Clean"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "Lundi"}, headers=admin_headers)

    client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 12, "year": 2026}, headers=admin_headers)

    start = _iso_week_monday(2026, 10)
    end = start + datetime.timedelta(days=20)
    ev_before = client.get(f"/api/general-activities/events?start={start}&end={end}", headers=admin_headers).json()["events"]
    assert len(ev_before) == 3  # semaines 10, 11, 12

    r = client.delete(f"/api/themes/{theme}/future?from_date=2026-03-16", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["deleted"] == 1  # uniquement lundi 16 mars ( >= 2026-03-16 )

    ev_after = client.get(f"/api/general-activities/events?start={start}&end={end}", headers=admin_headers).json()["events"]
    assert len(ev_after) == 2  # lundis 2 et 9 mars conservés ; 16 mars supprimé
    dates_after = sorted(e["date"] for e in ev_after)
    assert dates_after == ["2026-03-02", "2026-03-09"]


def test_theme_apply_updates_existing_activities(client, admin_headers):
    """Theme apply updates existing activities.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "Maj"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "Ancien"}, headers=admin_headers)
    client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)

    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "Nouveau", "start_time": "10:00"}, headers=admin_headers)
    client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)

    start = _iso_week_monday(2026, 10)
    end = start + datetime.timedelta(days=6)
    ev = client.get(f"/api/general-activities/events?start={start}&end={end}", headers=admin_headers).json()["events"]
    assert len(ev) == 1
    assert ev[0]["title"] == "Nouveau"
    assert ev[0]["start_time"] == "10:00"


def test_theme_repeat_yearly_applies_to_multiple_years(client, admin_headers):
    """Theme repeat yearly applies to multiple years.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "Multi"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "R"}, headers=admin_headers)

    year = datetime.date.today().year
    r = client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": year, "repeat_yearly": True}, headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["created"] >= 1

    for y in [year, year + 1, year + 2]:
        start = _iso_week_monday(y, 10)
        end = start + datetime.timedelta(days=6)
        ev = client.get(f"/api/general-activities/events?start={start}&end={end}", headers=admin_headers).json()["events"]
        assert any(e["title"] == "R" for e in ev), f"Activité manquante en {y}"


def test_theme_apply_surfaces_in_calendar_events(client, admin_headers):
    """Theme apply surfaces in calendar events.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    """Un thème appliqué (activité + menu) doit apparaître dans le calendrier global
    agrégé /api/calendar/events : activité générale libellée + menu du jour (au fil de l'eau)."""
    theme_name = "CalendrierTest"
    theme = client.post("/api/themes", json={"name": theme_name}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "Lundi theme"}, headers=admin_headers)
    client.post(f"/api/themes/{theme}/menus", json={"day_of_week": 1, "meal_type": "Dejeuner", "name": "Soupe theme"}, headers=admin_headers)

    r = client.post(f"/api/themes/{theme}/apply", json={"week_start": 14, "week_end": 14, "year": 2026}, headers=admin_headers)
    assert r.status_code == 200, r.text

    start = _iso_week_monday(2026, 14)
    end = start + datetime.timedelta(days=6)
    ev = client.get(f"/api/calendar/events?start={start}&end={end}", headers=admin_headers).json()["events"]

    all_ev = [e for day in ev.values() for e in day]
    general = [e for e in all_ev if e.get("type") == "general"]
    assert any(e.get("label") == "Lundi theme" and e.get("theme_name") == theme_name for e in general), "Activité de thème absente du calendrier"
    menus = [e for e in all_ev if e.get("type") == "menu"]
    assert any(any(d.get("name") == "Soupe theme" for d in (e.get("dishes") or [])) for e in menus), "Menu de thème absent du calendrier"
