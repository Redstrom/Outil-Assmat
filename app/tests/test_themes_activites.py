"""
Tests du lot activités : thèmes d'activités (templates) + positionnement sur le
calendrier + pointage par enfant.
- /api/themes : CRUD thèmes + activités du thème par jour de semaine
- /api/themes/{id}/apply : crée des GeneralActivity sur une période
- /api/themes/{id}/duplicate : réutilisation d'un thème
- /api/activities/pointage : activité prévue/réalisée par enfant
"""
import datetime

from conftest import login


def test_theme_crud(client, admin_headers):
    """Theme crud.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""

    r = client.post("/api/themes", json={
        "name": "La mer", "color": "#0ea5e9", "description": "Thème océan"
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    theme_id = r.json()["theme_id"]

    # Ajout d'activités par jour (lundi=1, mercredi=3)
    for payload in [
        {"day_of_week": 1, "title": "Piscine", "start_time": "09:00", "end_time": "10:30"},
        {"day_of_week": 1, "title": "Chant marin", "start_time": "14:00"},
        {"day_of_week": 3, "title": "Peinture", "start_time": "09:00"},
    ]:
        r = client.post(f"/api/themes/{theme_id}/activities", json=payload, headers=admin_headers)
        assert r.status_code == 200, r.text

    lst = client.get("/api/themes", headers=admin_headers).json()["themes"]
    t = next(x for x in lst if x["id"] == theme_id)
    assert t["name"] == "La mer"
    assert t["color"] == "#0ea5e9"
    assert len(t["activities"]) == 3
    assert [a["day_of_week"] for a in t["activities"]] == [1, 1, 3]

    # Modif d'une activité
    act_id = t["activities"][0]["id"]
    r = client.patch(f"/api/themes/{theme_id}/activities/{act_id}", json={"title": "Piscine couverte"}, headers=admin_headers)
    assert r.status_code == 200, r.text

    # Renommage du thème
    r = client.patch(f"/api/themes/{theme_id}", json={"name": "Océan"}, headers=admin_headers)
    assert r.status_code == 200, r.text
    lst = client.get("/api/themes", headers=admin_headers).json()["themes"]
    assert next(x for x in lst if x["id"] == theme_id)["name"] == "Océan"

def test_theme_crud(client, admin_headers):
    """Theme crud.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""

    r = client.post("/api/themes", json={
        "name": "La mer", "color": "#0ea5e9", "description": "Thème océan"
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    theme_id = r.json()["theme_id"]

    # Ajout d'activités par jour (lundi=1, mercredi=3)
    for payload in [
        {"day_of_week": 1, "title": "Piscine", "start_time": "09:00", "end_time": "10:30"},
        {"day_of_week": 1, "title": "Chant marin", "start_time": "14:00"},
        {"day_of_week": 3, "title": "Peinture", "start_time": "09:00"},
    ]:
        r = client.post(f"/api/themes/{theme_id}/activities", json=payload, headers=admin_headers)
        assert r.status_code == 200, r.text

    lst = client.get("/api/themes", headers=admin_headers).json()["themes"]
    t = next(x for x in lst if x["id"] == theme_id)
    assert t["name"] == "La mer"
    assert t["color"] == "#0ea5e9"
    assert len(t["activities"]) == 3
    assert [a["day_of_week"] for a in t["activities"]] == [1, 1, 3]

    # Modif d'une activité
    act_id = t["activities"][0]["id"]
    r = client.patch(f"/api/themes/{theme_id}/activities/{act_id}", json={"title": "Piscine couverte"}, headers=admin_headers)
    assert r.status_code == 200, r.text

    # Renommage du thème
    r = client.patch(f"/api/themes/{theme_id}", json={"name": "Océan"}, headers=admin_headers)
    assert r.status_code == 200, r.text
    lst = client.get("/api/themes", headers=admin_headers).json()["themes"]
    assert next(x for x in lst if x["id"] == theme_id)["name"] == "Océan"

def test_theme_validation(client, admin_headers):
    """Theme validation.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""

    assert client.post("/api/themes", json={"name": "  "}, headers=admin_headers).status_code == 400
    r = client.post("/api/themes", json={"name": "Ok"}, headers=admin_headers)
    tid = r.json()["theme_id"]
    assert client.post(f"/api/themes/{tid}/activities", json={"day_of_week": 0, "title": "X"}, headers=admin_headers).status_code == 400
    assert client.post(f"/api/themes/{tid}/activities", json={"day_of_week": 8, "title": "X"}, headers=admin_headers).status_code == 400
    assert client.post(f"/api/themes/{tid}/activities", json={"day_of_week": 1, "title": "  "}, headers=admin_headers).status_code == 400
    assert client.delete("/api/themes/nope", headers=admin_headers).status_code == 404
    assert client.patch(f"/api/themes/{tid}/activities/nope", json={"title": "X"}, headers=admin_headers).status_code == 404

def test_theme_apply_creates_general_activities(client, admin_headers):
    """Theme apply creates general activities.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""

    r = client.post("/api/themes", json={"name": "La mer", "color": "#0ea5e9"}, headers=admin_headers)
    theme_id = r.json()["theme_id"]
    for payload in [
        {"day_of_week": 1, "title": "Piscine", "start_time": "09:00"},
        {"day_of_week": 3, "title": "Peinture", "start_time": "09:00"},
        {"day_of_week": 7, "title": "Sortie plage"},
    ]:
        client.post(f"/api/themes/{theme_id}/activities", json=payload, headers=admin_headers)

    # Période du lundi 2026-03-02 au dimanche 2026-03-08 (semaine ISO 10)
    r = client.post(f"/api/themes/{theme_id}/apply", json={
        "week_start": 10, "week_end": 10, "year": 2026
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.json()["created"] == 3  # lundi, mercredi, dimanche

    ev = client.get("/api/general-activities/events?start=2026-03-02&end=2026-03-08", headers=admin_headers).json()["events"]
    dates = sorted(e["date"] for e in ev)
    assert dates == ["2026-03-02", "2026-03-04", "2026-03-08"]
    piscine = next(e for e in ev if e["title"] == "Piscine")
    assert piscine["start_time"] == "09:00"
    assert piscine["color"] == "#0ea5e9"

    # Appliquer de nouveau : idempotent, les activités restantes ne sont pas doublées
    r = client.post(f"/api/themes/{theme_id}/apply", json={
        "week_start": 10, "week_end": 10, "year": 2026
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    ev2 = client.get("/api/general-activities/events?start=2026-03-02&end=2026-03-08", headers=admin_headers).json()["events"]
    assert len(ev2) == 3

    # Thème sans activité : refus
    r2 = client.post("/api/themes", json={"name": "Vide"}, headers=admin_headers)
    tid2 = r2.json()["theme_id"]
    assert client.post(f"/api/themes/{tid2}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers).status_code == 400

def test_theme_duplicate(client, admin_headers):
    """Theme duplicate.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""

    r = client.post("/api/themes", json={"name": "La mer"}, headers=admin_headers)
    theme_id = r.json()["theme_id"]
    client.post(f"/api/themes/{theme_id}/activities", json={"day_of_week": 1, "title": "Piscine"}, headers=admin_headers)

    r = client.post(f"/api/themes/{theme_id}/duplicate", json={}, headers=admin_headers)
    assert r.status_code == 200, r.text
    copy_id = r.json()["theme_id"]
    lst = client.get("/api/themes", headers=admin_headers).json()["themes"]
    copy = next(x for x in lst if x["id"] == copy_id)
    assert copy["name"] == "La mer (copie)"
    assert len(copy["activities"]) == 1
    assert copy["activities"][0]["title"] == "Piscine"

def test_theme_delete_does_not_touch_calendar(client, admin_headers):
    """Theme delete does not touch calendar.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""

    r = client.post("/api/themes", json={"name": "La mer"}, headers=admin_headers)
    theme_id = r.json()["theme_id"]
    client.post(f"/api/themes/{theme_id}/activities", json={"day_of_week": 1, "title": "Piscine"}, headers=admin_headers)
    client.post(f"/api/themes/{theme_id}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)

    assert client.delete(f"/api/themes/{theme_id}", headers=admin_headers).status_code == 200
    ev = client.get("/api/general-activities/events?start=2026-03-02&end=2026-03-02", headers=admin_headers).json()["events"]
    assert len(ev) == 1  # l'activité positionnée reste

def test_pointage_planifies_et_realises(client, admin_headers, parent1_headers):
    """Pointage planifies et realises.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""

    theme = client.post("/api/themes", json={"name": "La mer"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "Piscine", "start_time": "09:00"}, headers=admin_headers)
    client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)

    pt = client.get("/api/activities/pointage?date=2026-03-02", headers=admin_headers).json()
    assert pt["date"] == "2026-03-02"
    assert pt["children"]
    for c in pt["children"]:
        if c["present"]:
            assert any(p["title"] == "Piscine" for p in c["planned"])

    # Enregistrement d'une activité corrigée pour un enfant présent
    target = next(c for c in pt["children"] if c["present"])
    r = client.post("/api/activities/pointage", json={
        "child_id": target["child_id"], "date": "2026-03-02", "realised": "Jeux libres (l'enfant n'a pas aimé la piscine)"
    }, headers=admin_headers)
    assert r.status_code == 200, r.text

    pt2 = client.get("/api/activities/pointage?date=2026-03-02", headers=admin_headers).json()
    updated = next(c for c in pt2["children"] if c["child_id"] == target["child_id"])
    assert updated["realised"] == "Jeux libres (l'enfant n'a pas aimé la piscine)"

    # Le parent voit l'activité générale de la journée
    pv = client.get("/api/general-activities/parent?start=2026-03-02&end=2026-03-02", headers=parent1_headers)
    assert pv.status_code == 200
    assert len(pv.json()["events"]) == 1
    assert pv.json()["events"][0]["title"] == "Piscine"

    # Un parent ne peut PAS accéder au pointage (admin only)
    assert client.get("/api/activities/pointage?date=2026-03-02", headers=parent1_headers).status_code == 403

    # Date invalide
    assert client.get("/api/activities/pointage?date=zzz", headers=admin_headers).status_code == 400

def test_pointage_planifies_et_realises(client, admin_headers, parent1_headers):
    """Pointage planifies et realises.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""

    theme = client.post("/api/themes", json={"name": "La mer"}, headers=admin_headers).json()["theme_id"]
    client.post(f"/api/themes/{theme}/activities", json={"day_of_week": 1, "title": "Piscine", "start_time": "09:00"}, headers=admin_headers)
    client.post(f"/api/themes/{theme}/apply", json={"week_start": 10, "week_end": 10, "year": 2026}, headers=admin_headers)

    pt = client.get("/api/activities/pointage?date=2026-03-02", headers=admin_headers).json()
    assert pt["date"] == "2026-03-02"
    assert pt["children"]
    for c in pt["children"]:
        if c["present"]:
            assert any(p["title"] == "Piscine" for p in c["planned"])

    # Enregistrement d'une activité corrigée pour un enfant présent
    target = next(c for c in pt["children"] if c["present"])
    r = client.post("/api/activities/pointage", json={
        "child_id": target["child_id"], "date": "2026-03-02", "realised": "Jeux libres (l'enfant n'a pas aimé la piscine)"
    }, headers=admin_headers)
    assert r.status_code == 200, r.text

    pt2 = client.get("/api/activities/pointage?date=2026-03-02", headers=admin_headers).json()
    updated = next(c for c in pt2["children"] if c["child_id"] == target["child_id"])
    assert updated["realised"] == "Jeux libres (l'enfant n'a pas aimé la piscine)"

    # Le parent voit l'activité générale de la journée
    pv = client.get("/api/general-activities/parent?start=2026-03-02&end=2026-03-02", headers=parent1_headers)
    assert pv.status_code == 200
    assert len(pv.json()["events"]) == 1
    assert pv.json()["events"][0]["title"] == "Piscine"

    # Un parent ne peut PAS accéder au pointage (admin only)
    assert client.get("/api/activities/pointage?date=2026-03-02", headers=parent1_headers).status_code == 403

    # Date invalide
    assert client.get("/api/activities/pointage?date=zzz", headers=admin_headers).status_code == 400

def test_theme_repeat_yearly(client, admin_headers):
    """Theme repeat yearly.
    Aller sur l'onglet Themes, creer un theme avec activites/menus, l'appliquer."""

    r = client.post("/api/themes", json={"name": "Jardin printemps"}, headers=admin_headers)
    theme_id = r.json()["theme_id"]
    client.post(f"/api/themes/{theme_id}/activities", json={"day_of_week": 1, "title": "Semis"}, headers=admin_headers)
    client.post(f"/api/themes/{theme_id}/activities", json={"day_of_week": 3, "title": "Arrosage"}, headers=admin_headers)

    # Appliquer semaine 10 de 2026 avec repeat_yearly
    r = client.post(f"/api/themes/{theme_id}/apply", json={
        "week_start": 10, "week_end": 10, "year": 2026, "repeat_yearly": True
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    # repeat_yearly applique sur l'année courante + 5 ans suivants
    expected_years = 6
    assert r.json()["created"] == 2 * expected_years

    # Le thème doit avoir repeat_yearly + repeat_week_start/end
    lst = client.get("/api/themes", headers=admin_headers).json()["themes"]
    t = next(x for x in lst if x["id"] == theme_id)
    assert t["repeat_yearly"] is True
    assert t["repeat_week_start"] == 10
    assert t["repeat_week_end"] == 10

    # PATCH repeat_yearly via update
    r = client.patch(f"/api/themes/{theme_id}", json={"repeat_yearly": False}, headers=admin_headers)
    assert r.status_code == 200
    lst2 = client.get("/api/themes", headers=admin_headers).json()["themes"]
    t2 = next(x for x in lst2 if x["id"] == theme_id)
    assert t2["repeat_yearly"] is False
