"""
Tests de la vue semaine du calendrier et du code couleur par thème.

Comment rejouer : `python -m pytest app/tests/test_calendar_views.py -v`
"""
import datetime

from conftest import login


def _iso_week_monday(year, week):
    return datetime.date.fromisocalendar(year, week, 1)


def test_agenda_week_view_renders_7_days(client, admin_headers):
    """Agenda week view renders 7 days.
    Rejouer en terminal : python -m pytest app/tests/test_calendar_views.py::test_agenda_week_view_renders_7_days -v"""
    theme = client.post("/api/themes", json={"name": "Semaine", "color": "#ff0000"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "Lundi"}, headers=admin_headers)
    client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)
    r = client.get("/api/general-activities/events?start=2026-03-02&end=2026-03-08", headers=admin_headers)
    assert r.status_code == 200
    events = r.json()["events"]
    assert len(events) == 1
    assert events[0]["date"] == "2026-03-02"
    assert events[0]["theme_color"] == "#ff0000"


def test_agenda_month_view_uses_theme_color(client, admin_headers):
    """Agenda month view uses theme color.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "Couleur", "color": "#00ff00"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "Vert"}, headers=admin_headers)
    client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)
    r = client.get("/api/general-activities/events?start=2026-03-02&end=2026-03-08", headers=admin_headers)
    assert r.status_code == 200
    events = r.json()["events"]
    assert any(e["theme_color"] == "#00ff00" for e in events)


def test_parent_sees_theme_color(client, admin_headers, parent1_headers):
    """Parent sees theme color.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""
    theme = client.post("/api/themes", json={"name": "Parent", "color": "#0000ff"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "Bleu"}, headers=admin_headers)
    client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)
    r = client.get("/api/general-activities/parent?start=2026-03-02&end=2026-03-08", headers=parent1_headers)
    assert r.status_code == 200
    events = r.json()["events"]
    assert any(e["theme_color"] == "#0000ff" for e in events)


def test_calendar_birthday_event(client, admin_headers):
    """Calendar birthday event.
    Rejouer en terminal : python -m pytest app/tests/test_calendar_views.py::test_calendar_birthday_event -v"""
    today = datetime.date.today()
    year = today.year
    fam = client.post("/api/families", json={"name": "Famille Anniv"}, headers=admin_headers).json()
    child = client.post("/api/children", json={
        "family_id": fam["family_id"], "first_name": "Leo", "last_name": "Test",
        "birth_date": f"{year}-{str(today.month).zfill(2)}-{str(today.day).zfill(2)}",
        "is_active": True
    }, headers=admin_headers).json()
    r = client.get(f"/api/calendar/events?start={today.isoformat()}&end={today.isoformat()}", headers=admin_headers)
    assert r.status_code == 200
    events = r.json()["events"].get(today.isoformat(), [])
    bday = next((e for e in events if e["type"] == "anniversaire"), None)
    assert bday is not None
    assert "Leo" in bday["label"]


def test_calendar_allergen_event(client, admin_headers):
    """Calendar allergen event.
    Rejouer en terminal : python -m pytest app/tests/test_calendar_views.py::test_calendar_allergen_event -v"""
    today = datetime.date.today()
    fam = client.post("/api/families", json={"name": "Famille Allerg"}, headers=admin_headers).json()
    child = client.post("/api/children", json={
        "family_id": fam["family_id"], "first_name": "Chloe", "last_name": "TestAllerg",
        "birth_date": "2022-01-01", "is_active": True,
        "allergies": ["arachides", "lait"]
    }, headers=admin_headers).json()
    client.post("/api/schedules", json={
        "child_id": child["child_id"], "day_of_week": today.weekday() + 1,
        "planned_arrival": "08:00", "planned_departure": "17:00"
    }, headers=admin_headers)
    r = client.get(f"/api/calendar/events?start={today.isoformat()}&end={today.isoformat()}", headers=admin_headers)
    assert r.status_code == 200
    events = r.json()["events"].get(today.isoformat(), [])
    algs = [e for e in events if e["type"] == "allergene"]
    assert algs, "aucune alerte allergene"
    mine = next((e for e in algs if e["child"] == "Chloe TestAllerg"), None)
    assert mine is not None
    assert "arachides" in mine["allergens"]
