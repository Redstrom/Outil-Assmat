"""
Tests des nouvelles fonctionnalités dossier famille :
- Création / modification de la fiche famille et du contrat (modal admin)
- Plannings hebdomadaires par enfant (éditeur tabulaire)
- Grille de présence : surlignage des plages (presence_ranges) + enveloppe
  arrivée/départ, lecture d'un jour, historique avec plages
"""
import datetime

from conftest import login


def _family_id(client, headers, name="Famille Martin"):
    families = client.get("/api/families", headers=headers).json()
    return next(f["id"] for f in families if f["name"] == name)


def _child_of(client, headers, family_id):
    children = client.get("/api/children", headers=headers).json()
    return next(c for c in children if c["family_id"] == family_id)


def test_family_create_patch_contract(client, admin_headers):
    """Family create patch contract.
    Rejouer en terminal : python -m pytest app/tests/test_families_and_presence_grid.py::test_family_create_patch_contract -v"""
    future_start = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
    r = client.post("/api/families", json={
        "name": "Famille Test",
        "contract_start_date": future_start,
        "status": "pending",
        "hourly_rate": 520,
        "maintenance_fee": 5800,
        "payment_mode": "virement",
        "payment_delay_days": 15,
        "absence_policy": "Prevenir avant 8h, justificatif sous 48h",
    }, headers=admin_headers)
    assert r.status_code == 200
    fam_id = r.json()["family_id"]

    fam = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == fam_id)
    assert fam["name"] == "Famille Test"
    assert fam["status"] == "pending"
    assert fam["contract_start_date"] == future_start
    assert fam["hourly_rate"] == 520
    assert fam["maintenance_fee"] == 5800
    assert fam["payment_mode"] == "virement"
    assert fam["payment_delay_days"] == 15
    assert fam["absence_policy"] == "Prevenir avant 8h, justificatif sous 48h"

    # PATCH : on modifie le contrat
    r = client.patch(f"/api/families/{fam_id}", json={
        "status": "active",
        "hourly_rate": 540,
        "payment_mode": "liquide",
        "contract_start_date": "2026-08-15",
    }, headers=admin_headers)
    assert r.status_code == 200

    fam = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == fam_id)
    assert fam["status"] == "active"
    assert fam["hourly_rate"] == 540
    assert fam["payment_mode"] == "liquide"
    assert fam["contract_start_date"] == "2026-08-15"
    assert fam["maintenance_fee"] == 5800  # inchangé

    # Validations
    r = client.post("/api/families", json={"name": "  "}, headers=admin_headers)
    assert r.status_code == 400
    r = client.post("/api/families", json={"name": "X", "contract_start_date": "pas-une-date"},
                    headers=admin_headers)
    assert r.status_code == 400
    r = client.patch(f"/api/families/{fam_id}", json={"name": ""}, headers=admin_headers)
    assert r.status_code == 400
    r = client.patch(f"/api/families/{fam_id}", json={"contract_start_date": "bad"},
                     headers=admin_headers)
    assert r.status_code == 400

    # Admin only
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.post("/api/families", json={"name": "Famille Pirate"}, headers=parent1[0])
    assert r.status_code == 403
    r = client.patch(f"/api/families/{fam_id}", json={"name": "Hack"}, headers=parent1[0])
    assert r.status_code == 403


def test_schedule_upsert_via_grid(client, admin_headers):
    """Schedule upsert via grid.
    Rejouer en terminal : python -m pytest app/tests/test_families_and_presence_grid.py::test_schedule_upsert_via_grid -v"""
    martin = _family_id(client, admin_headers)
    child = _child_of(client, admin_headers, martin)

    # 7 jours renseignés comme dans la grille (Lun..Dim)
    for dow in range(1, 8):
        r = client.post("/api/schedules", json={
            "child_id": child["id"],
            "day_of_week": dow,
            "planned_arrival": "07:30",
            "planned_departure": "18:00",
        }, headers=admin_headers)
        assert r.status_code == 200

    scheds = client.get(f"/api/schedules/{child['id']}", headers=admin_headers).json()
    assert len(scheds) == 7
    assert all(s["planned_arrival"] == "07:30" for s in scheds)

    # Mise à jour d'un jour précis
    r = client.post("/api/schedules", json={
        "child_id": child["id"], "day_of_week": 3,
        "planned_arrival": "09:00", "planned_departure": "12:00",
    }, headers=admin_headers)
    assert r.status_code == 200
    scheds = client.get(f"/api/schedules/{child['id']}", headers=admin_headers).json()
    wed = next(s for s in scheds if s["day_of_week"] == 3)
    assert wed["planned_arrival"] == "09:00"
    assert wed["planned_departure"] == "12:00"

    # Parent ne modifie pas les plannings
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    r = client.post("/api/schedules", json={
        "child_id": child["id"], "day_of_week": 1,
        "planned_arrival": "10:00", "planned_departure": "11:00",
    }, headers=parent1[0])
    assert r.status_code == 403


def test_presence_ranges_envelope_and_day_endpoint(client, admin_headers, parent1_headers, parent2_headers):
    """Presence ranges envelope and day endpoint.
    Rejouer en terminal : python -m pytest app/tests/test_families_and_presence_grid.py::test_presence_ranges_envelope_and_day_endpoint -v"""
    martin = _family_id(client, admin_headers)
    child = _child_of(client, admin_headers, martin)
    dubois_child = _child_of(client, admin_headers, _family_id(client, admin_headers, "Famille Dubois"))
    today = datetime.date.today().isoformat()

    ranges = [
        {"start": "07:00", "end": "12:00"},
        {"start": "13:30", "end": "20:00"},
    ]
    r = client.post("/api/attendance/regularize", json={
        "child_id": child["id"], "date": today, "presence_ranges": ranges
    }, headers=admin_headers)
    assert r.status_code == 200

    # Enveloppe : min des arrivées, max des départs (ex 7h��€��€20h)
    day = client.get(f"/api/attendance/day?child_id={child['id']}&date={today}", headers=admin_headers).json()
    assert day["check_in"] == "07:00"
    assert day["check_out"] == "20:00"
    assert day["presence_ranges"] == ranges

    # Historique : expose les plages
    year, month = today.split("-")[:2]
    hist = client.get(f"/api/attendance/history/{child['id']}?year={int(year)}&month={int(month)}",
                      headers=admin_headers).json()
    dayh = next(d for d in hist["days"] if d["date"] == today)
    assert dayh["presence_ranges"] == ranges
    assert dayh["check_in"] == "07:00"
    assert dayh["check_out"] == "20:00"
    assert dayh["duration"] == 13.0  # enveloppe 07:00 ��€��€ 20:00

    # Le parent lit son enfant, pas les autres
    r = client.get(f"/api/attendance/day?child_id={child['id']}&date={today}", headers=parent1_headers)
    assert r.status_code == 200
    assert r.json()["presence_ranges"] == ranges
    r = client.get(f"/api/attendance/day?child_id={dubois_child['id']}&date={today}", headers=parent1_headers)
    assert r.status_code == 403
    r = client.get(f"/api/attendance/day?child_id={dubois_child['id']}&date={today}", headers=parent2_headers)
    assert r.status_code == 200

    # Plages vides ��€��€ check_in/check_out remis à zéro
    r = client.post("/api/attendance/regularize", json={
        "child_id": child["id"], "date": today, "presence_ranges": []
    }, headers=admin_headers)
    assert r.status_code == 200
    day = client.get(f"/api/attendance/day?child_id={child['id']}&date={today}", headers=admin_headers).json()
    assert day["presence_ranges"] == []
    assert day["check_in"] is None
    assert day["check_out"] is None

    # Absence : plages vidées également
    r = client.post("/api/attendance/regularize", json={
        "child_id": child["id"], "date": today, "presence_ranges": ranges, "absence_reason": "Malade"
    }, headers=admin_headers)
    assert r.status_code == 200
    day = client.get(f"/api/attendance/day?child_id={child['id']}&date={today}", headers=admin_headers).json()
    assert day["presence_ranges"] == []
    assert day["absence_reason"] == "Malade"
    assert day["check_in"] is None

    # Date invalide refusée
    r = client.get(f"/api/attendance/day?child_id={child['id']}&date=pas-une-date", headers=admin_headers)
    assert r.status_code == 400
