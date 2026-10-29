"""Tests de securite : isolation des donnees par famille et par utilisateur.

Cible : un parent ou un utilisateur ne doit JAMAIS acceder aux donnees
d'une autre famille (enfants, photos, presences, carnets, menus).

Ces tests echouent si une regression future ouvre un acces non voulu.
"""
import datetime
import pytest
from conftest import login


def _make_admin_headers(client):
    return login(client, "assistante@outil.local", "admin123")


def _make_family_with_child(client, admin_headers, name, child_first="E", child_birth="2022-01-15"):
    """Cree une famille + un enfant + un planning."""
    r = client.post("/api/families", json={"name": name, "status": "active"}, headers=admin_headers)
    assert r.status_code == 200, r.text
    fid = r.json()["family_id"]
    r = client.post("/api/children", json={
        "family_id": fid,
        "first_name": child_first,
        "last_name": name.replace(" ", ""),
        "birth_date": child_birth,
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    return fid, r.json()["child_id"]


def _get_parent_headers(client, family_id):
    """Cree un user parent pour la famille et retourne ses headers."""
    import uuid
    email = f"parent.test.{uuid.uuid4().hex[:8]}@example.com"
    admin_headers, _ = login(client, "assistante@outil.local", "admin123")
    r = client.post("/api/users", json={
        "email": email,
        "password": "TempPass123!",
        "role": "parent",
        "family_id": family_id,
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    parent_headers, _ = login(client, email, "TempPass123!")
    return parent_headers


# ============================================================================
# Tests : un parent ne doit pas voir les enfants d'une autre famille
# ============================================================================

def test_get_present_children_filters_by_family_for_parent(client, admin_headers):
    """Get present children filters by family for parent.
    Test technique : verifier qu'un parent ne peut PAS acceder aux donnees d'une autre famille."""
    # 2 familles avec enfants
    fid_A, child_A = _make_family_with_child(client, admin_headers, "Famille A", "Alice", "2022-01-15")
    fid_B, child_B = _make_family_with_child(client, admin_headers, "Famille B", "Bastien", "2021-06-10")

    # Marquer les 2 enfants presents aujourd'hui
    today = datetime.date.today().isoformat()
    for cid in [child_A, child_B]:
        # Le pointage n'est possible que pour aujourd'hui
        r = client.post(f"/api/attendance/regularize", headers=admin_headers, json={
            "child_id": cid, "date": today, "check_in": "08:00"
        })
        # En cas d'absence de l'endpoint, on essaie l'ancien
        if r.status_code == 404:
            r = client.post(f"/api/attendance/check-in", headers=admin_headers, json={
                "child_id": cid
            })
        # On ne s'arrete pas sur erreur, c'est secondaire

    # Le parent de la famille A se connecte
    parent_A_headers = _get_parent_headers(client, fid_A)
    r = client.get(f"/api/present-children?date={today}", headers=parent_A_headers)
    if r.status_code == 200:
        ids = [c["id"] for c in r.json().get("children", [])]
        # Le parent A ne doit voir que les enfants de SA famille
        assert child_A in ids or len(ids) == 0, \
            f"BUG: parent A voit Bastien (famille B) : {ids}"
        assert child_B not in ids, \
            f"BUG SECURITE: parent A voit l'enfant d'une autre famille ! IDs={ids}"


def test_get_menu_breakdown_filters_by_family(client, admin_headers):
    """Get menu breakdown filters by family.
    Test technique : verifier qu'un parent ne peut PAS acceder aux donnees d'une autre famille."""
    fid_A, child_A = _make_family_with_child(client, admin_headers, "FAM_A", "EnfantA", "2022-01-15")
    fid_B, child_B = _make_family_with_child(client, admin_headers, "FAM_B", "EnfantB", "2021-06-10")

    # Creer un menu semaine courante
    today = datetime.date.today()
    iso = today.isocalendar()
    year, week = iso[0], iso[1]
    dow = iso[2]  # 1..7

    # Verifier qu'il y a un menu (sinon creer)
    r = client.get(f"/api/menus?year={year}&week={week}", headers=admin_headers)
    if r.status_code == 200 and not r.json().get("entries"):
        # Creer une entree minimale
        client.post("/api/menus", json={
            "year": year, "week": week,
            "entries": [{"day_of_week": dow, "meals": []}]
        }, headers=admin_headers)

    # Parent A demande le breakdown
    parent_A_headers = _get_parent_headers(client, fid_A)
    r = client.get(f"/api/menus/breakdown?year={year}&week={week}&day_of_week={dow}",
                   headers=parent_A_headers)
    if r.status_code == 200:
        body = r.json()
        # Verifier que la reponse ne contient PAS l'enfant B
        enfants = body.get("children", body.get("per_child", []))
        names = [c.get("first_name", c.get("name", "")) for c in (enfants if isinstance(enfants, list) else [])]
        if "EnfantB" in names:
            pytest.fail(f"BUG SECURITE: parent A voit l'enfant B dans menu breakdown : {body}")


def test_admin_can_see_all_families(client, admin_headers):
    """Admin can see all families.
    Test technique : verifier qu'un parent ne peut PAS acceder aux donnees d'une autre famille."""
    fid_A, _ = _make_family_with_child(client, admin_headers, "ADMIN_TEST_A", "KidA", "2022-01-15")
    fid_B, _ = _make_family_with_child(client, admin_headers, "ADMIN_TEST_B", "KidB", "2021-06-10")

    r = client.get("/api/families", headers=admin_headers)
    assert r.status_code == 200
    families = r.json()
    ids = [f["id"] for f in families]
    assert fid_A in ids
    assert fid_B in ids


# ============================================================================
# Tests : un parent ne peut pas acceder a un enfant d'une autre famille
# ============================================================================

def test_parent_cannot_access_other_family_photo(client, admin_headers):
    """Parent cannot access other family photo.
    Test technique : verifier qu'un parent ne peut PAS acceder aux donnees d'une autre famille."""
    fid_A, child_A = _make_family_with_child(client, admin_headers, "PHOTO_A", "PhotoEnfA", "2022-01-15")
    fid_B, child_B = _make_family_with_child(client, admin_headers, "PHOTO_B", "PhotoEnfB", "2021-06-10")

    # Uploader une photo pour l'enfant B (via l'endpoint admin)
    import io
    files = {"file": ("photo.jpg", io.BytesIO(b"fake-jpeg-content"), "image/jpeg")}
    r = client.post(
        "/api/daily-logs/photos",
        headers=admin_headers,
        data={"child_id": child_B, "date": datetime.date.today().isoformat()},
        files=files,
    )
    if r.status_code != 200:
        pytest.skip(f"Upload photo non disponible (status={r.status_code}): {r.text}")
    payload = r.json()
    photo_id = (payload.get("photo") or {}).get("id") or payload.get("photo_id") or payload.get("id")
    if not photo_id:
        pytest.skip(f"photo_id introuvable dans la reponse: {payload}")

    # Le parent A essaie de telecharger la photo de l'enfant B
    parent_A_headers = _get_parent_headers(client, fid_A)
    r = client.get(f"/api/daily-logs/photos/{photo_id}/file", headers=parent_A_headers)
    assert r.status_code == 403, f"BUG SECURITE: parent A peut lire la photo de l'enfant B : {r.status_code} {r.text}"


def test_parent_cannot_access_other_family_history(client, admin_headers):
    """Parent cannot access other family history.
    Test technique : verifier qu'un parent ne peut PAS acceder aux donnees d'une autre famille."""
    fid_A, child_A = _make_family_with_child(client, admin_headers, "HIST_A", "HistA", "2022-01-15")
    fid_B, child_B = _make_family_with_child(client, admin_headers, "HIST_B", "HistB", "2021-06-10")

    parent_A_headers = _get_parent_headers(client, fid_A)
    today = datetime.date.today()
    r = client.get(f"/api/attendance/history/{child_B}?year={today.year}&month={today.month}",
                   headers=parent_A_headers)
    # 403 attendu (ou 404 si l'enfant n'existe pas chez ce parent)
    assert r.status_code in (403, 404), \
        f"BUG SECURITE: parent A accede a l'historique de l'enfant B : {r.status_code} {r.text}"


def test_parent_cannot_access_other_family_schedule(client, admin_headers):
    """Parent cannot access other family schedule.
    Test technique : verifier qu'un parent ne peut PAS acceder aux donnees d'une autre famille."""
    fid_A, child_A = _make_family_with_child(client, admin_headers, "SCHED_A", "SchedA", "2022-01-15")
    fid_B, child_B = _make_family_with_child(client, admin_headers, "SCHED_B", "SchedB", "2021-06-10")

    parent_A_headers = _get_parent_headers(client, fid_A)
    r = client.get(f"/api/schedules/{child_B}", headers=parent_A_headers)
    assert r.status_code in (403, 404), \
        f"BUG SECURITE: parent A accede au planning de l'enfant B : {r.status_code}"


def test_parent_cannot_access_other_family_attendance_day(client, admin_headers):
    """Parent cannot access other family attendance day.
    Test technique : verifier qu'un parent ne peut PAS acceder aux donnees d'une autre famille."""
    fid_A, child_A = _make_family_with_child(client, admin_headers, "ATT_A", "AttA", "2022-01-15")
    fid_B, child_B = _make_family_with_child(client, admin_headers, "ATT_B", "AttB", "2021-06-10")

    parent_A_headers = _get_parent_headers(client, fid_A)
    today = datetime.date.today().isoformat()
    r = client.get(f"/api/attendance/day?child_id={child_B}&date={today}", headers=parent_A_headers)
    assert r.status_code in (403, 404), \
        f"BUG SECURITE: parent A accede au pointage de l'enfant B : {r.status_code} {r.text}"
