"""
Tests de l'endpoint `/api/attendance/month` (présences agrégées du mois).

Comment rejouer : `python -m pytest app/tests/test_attendance_month_api.py -v`
"""
import datetime

from conftest import login


def test_attendance_month_admin(client, admin_headers):
    """Attendance month admin.
    Rejouer en terminal : python -m pytest app/tests/test_attendance_month_api.py::test_attendance_month_admin -v"""
    today = datetime.date.today()
    y, m = today.year, today.month

    children = client.get("/api/children", headers=admin_headers).json()
    child_id = children[0]["id"]

    client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": today.isoformat(), "check_in": "08:00", "check_out": "12:00"
    }, headers=admin_headers)

    r = client.get(f"/api/attendance/month?year={y}&month={m}", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    assert "days" in data
    assert "capacity" in data
    assert "present_days" in data
    assert "absences" in data
    today_str = today.isoformat()
    today_entry = next((d for d in data["days"] if d["date"] == today_str), None)
    assert today_entry is not None
    assert today_entry["present"] >= 1


def test_attendance_month_parent_forbidden(client):
    """Attendance month parent forbidden.
    Rejouer en terminal : python -m pytest app/tests/test_attendance_month_api.py::test_attendance_month_parent_forbidden -v"""
    parent_headers, _ = login(client, "jean.martin@example.com", "TempPass123!")
    today = datetime.date.today()
    r = client.get(f"/api/attendance/month?year={today.year}&month={today.month}", headers=parent_headers)
    assert r.status_code == 403


def test_attendance_month_full_month_days(client, admin_headers):
    """Attendance month full month days.
    Rejouer en terminal : python -m pytest app/tests/test_attendance_month_api.py::test_attendance_month_full_month_days -v"""
    today = datetime.date.today()
    y, m = today.year, today.month
    r = client.get(f"/api/attendance/month?year={y}&month={m}", headers=admin_headers)
    assert r.status_code == 200, r.text
    data = r.json()
    import calendar
    expected_days = calendar.monthrange(y, m)[1]
    assert len(data["days"]) == expected_days
    for d in data["days"]:
        assert "date" in d
        assert "present" in d
        assert "capacity" in d
        assert "fte" in d
        assert "pct_capacity" in d


def test_attendance_month_aggregate_counts(client, admin_headers):
    """Attendance month aggregate counts.
    Rejouer en terminal : python -m pytest app/tests/test_attendance_month_api.py::test_attendance_month_aggregate_counts -v"""
    today = datetime.date.today()
    y, m = today.year, today.month
    data = client.get(f"/api/attendance/month?year={y}&month={m}", headers=admin_headers).json()
    sum_present = sum(d["present"] for d in data["days"])
    assert data["present_days"] == sum_present
    assert data["full_days"] == sum(1 for d in data["days"] if d["present"] >= data["capacity"])
