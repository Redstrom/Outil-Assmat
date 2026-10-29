"""Debug payments, attendance, indirect-cost."""
from conftest import login


def test_debug_payments(client, admin_headers):
    """Debug payments.
    Rejouer en terminal : python -m pytest app/tests/test_debug_endpoints.py::test_debug_payments -v"""
    r = client.get("/api/families", headers=admin_headers)
    families = r.json()
    family_id = families[0]["id"]
    year = 2026
    month = 9
    r = client.post("/api/payments", json={
        "family_id": family_id,
        "year": year,
        "month": month,
        "status": "paid",
        "comment": "Test paiement"
    }, headers=admin_headers)
    print("PAYMENTS", r.status_code, r.text)


def test_debug_attendance(client, admin_headers):
    """Debug attendance.
    Rejouer en terminal : python -m pytest app/tests/test_debug_endpoints.py::test_debug_attendance -v"""
    children = client.get("/api/children", headers=admin_headers).json()
    child_id = children[0]["id"]
    today = "2026-08-25"
    r = client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": today,
        "check_in": "08:00", "check_out": "17:00"
    }, headers=admin_headers)
    print("REGULARIZE", r.status_code, r.text)


def test_debug_indirect_cost(client, admin_headers):
    """Debug indirect cost.
    Rejouer en terminal : python -m pytest app/tests/test_debug_endpoints.py::test_debug_indirect_cost -v"""
    r = client.post("/api/families", json={"name": "Famille Rentable"}, headers=admin_headers)
    family = r.json()
    family_id = family.get("family_id") or family.get("id")
    r = client.post(f"/api/families/{family_id}/indirect-cost", json={
        "year": 2026,
        "month": 9,
        "amount_cents": 1000,
        "label": "Frais test"
    }, headers=admin_headers)
    print("INDIRECT COST", r.status_code, r.text)
