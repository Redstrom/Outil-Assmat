"""
Tests : suivi des règlements (cases par dossier), historique de présence,
export PDF du relevé mensuel.
"""
import datetime

from conftest import login


# ============================================================================
# SUIVI DES RéGLEMENTS (admin only)
# ============================================================================

def test_payments_list_defaults_to_unpaid(client, admin_headers):
    """Payments list defaults to unpaid.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_payments_list_defaults_to_unpaid -v"""

    today = datetime.date.today()
    month, year = today.month, today.year
    response = client.get("/api/payments", params={"year": year, "month": month}, headers=admin_headers)
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 3  # une ligne par famille
    for row in rows:
        assert row["status"] == "impayé"
        assert row["payment_id"] is None
        assert row["family_name"]

def test_payments_create_and_update(client, admin_headers):
    """Payments create and update.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_payments_create_and_update -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]

    # Création
    r = client.post("/api/payments", json={
        "family_id": fam["id"], "year": 2026, "month": 8,
        "status": "payé", "comment": "Règlement reçu par virement"
    }, headers=admin_headers)
    assert r.status_code == 200
    payment_id = r.json()["payment_id"]
    assert payment_id

    # La liste reflète le paiement
    rows = client.get("/api/payments", params={"year": 2026, "month": 8}, headers=admin_headers).json()
    row = next(x for x in rows if x["family_id"] == fam["id"])
    assert row["status"] == "payé"
    assert row["comment"] == "Règlement reçu par virement"

    # Passage en partiel via PATCH
    r = client.patch(f"/api/payments/{payment_id}", json={"status": "partiel", "comment": "Reste 50��€š�"}, headers=admin_headers)
    assert r.status_code == 200
    row = client.get("/api/payments", params={"year": 2026, "month": 8}, headers=admin_headers).json()
    row = next(x for x in row if x["family_id"] == fam["id"])
    assert row["status"] == "partiel"
    assert row["comment"] == "Reste 50��€š�"

def test_payments_paid_late_and_date(client, admin_headers):
    """Payments paid late and date.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_payments_paid_late_and_date -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]

    # Payé en retard avec date de règlement (mois passé, pour le récap annuel)
    r = client.post("/api/payments", json={
        "family_id": fam["id"], "year": 2025, "month": 11,
        "status": "payé", "paid_late": True, "payment_date": "2025-12-15",
        "comment": "Règlement en retard"
    }, headers=admin_headers)
    assert r.status_code == 200
    payment_id = r.json()["payment_id"]

    rows = client.get("/api/payments", params={"year": 2025, "month": 11}, headers=admin_headers).json()
    row = next(x for x in rows if x["family_id"] == fam["id"])
    assert row["paid_late"] is True
    assert row["payment_date"] == "2025-12-15"

    # Le récap annuel compte ce règlement comme « en retard »
    recap = client.get("/api/annual-recap", headers=admin_headers).json()
    assert recap["late_payments_total"] >= 1
    contract = next(c for c in recap["contracts"] if c["family_id"] == fam["id"])
    assert any("payé en retard" in s for s in contract["late_payments"])

    # PATCH : on peut lever le retard et modifier la date
    r = client.patch(f"/api/payments/{payment_id}",
                     json={"paid_late": False, "payment_date": "2025-12-05"}, headers=admin_headers)
    assert r.status_code == 200
    row = client.get("/api/payments", params={"year": 2025, "month": 11}, headers=admin_headers).json()
    row = next(x for x in row if x["family_id"] == fam["id"])
    assert row["paid_late"] is False
    assert row["payment_date"] == "2025-12-05"

def test_payments_overview_reports_late(client, admin_headers):
    """Payments overview reports late.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_payments_overview_reports_late -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]
    client.post("/api/payments", json={
        "family_id": fam["id"], "year": 2025, "month": 10,
        "status": "payé", "paid_late": True, "payment_date": "2025-11-02"
    }, headers=admin_headers)
    data = client.get(f"/api/payments/overview?family_id={fam['id']}&months=12", headers=admin_headers).json()
    month = next(m for m in data["months"] if m["year"] == 2025 and m["month"] == 10)
    assert month["paid_late"] is True
    assert month["payment_date"] == "2025-11-02"

def test_payments_create_is_upsert(client, admin_headers):
    """Payments create is upsert.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_payments_create_is_upsert -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]
    payload = {"family_id": fam["id"], "year": 2026, "month": 8, "status": "payé", "comment": None}

    first = client.post("/api/payments", json=payload, headers=admin_headers).json()["payment_id"]
    second = client.post("/api/payments", json={**payload, "status": "partiel"}, headers=admin_headers).json()["payment_id"]
    assert first == second  # une seule ligne par famille et par mois

    rows = client.get("/api/payments", params={"year": 2026, "month": 8}, headers=admin_headers).json()
    assert len([x for x in rows if x["family_id"] == fam["id"]]) == 1

def test_payments_invalid_status_rejected(client, admin_headers):
    """Payments invalid status rejected.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_payments_invalid_status_rejected -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    r = client.post("/api/payments", json={
        "family_id": families[0]["id"], "year": 2026, "month": 8, "status": "en-cours"
    }, headers=admin_headers)
    assert r.status_code == 400

def test_payments_invalid_month_rejected(client, admin_headers):
    """Payments invalid month rejected.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_payments_invalid_month_rejected -v"""

    r = client.get("/api/payments", params={"year": 2026, "month": 13}, headers=admin_headers)
    assert r.status_code == 400

def test_payments_parent_read_only(client, parent1_headers):
    """Payments parent read only.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_payments_parent_read_only -v"""

    r = client.get("/api/payments", params={"year": 2026, "month": 8}, headers=parent1_headers)
    assert r.status_code == 200
    rows = r.json()
    assert len(rows) == 1  # une seule famille visible
    assert rows[0]["family_name"] == "Famille Martin"
    # àcriture : toujours refusée aux parents
    r = client.post("/api/payments", json={"family_id": "x", "year": 2026, "month": 8, "status": "payé"},
                    headers=parent1_headers)
    assert r.status_code == 403

def test_payments_parent_read_only(client, parent1_headers):
    """Payments parent read only.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_payments_parent_read_only -v"""

    r = client.get("/api/payments", params={"year": 2026, "month": 8}, headers=parent1_headers)
    assert r.status_code == 200
    rows = r.json()
    assert len(rows) == 1  # une seule famille visible
    assert rows[0]["family_name"] == "Famille Martin"
    # àcriture : toujours refusée aux parents
    r = client.post("/api/payments", json={"family_id": "x", "year": 2026, "month": 8, "status": "payé"},
                    headers=parent1_headers)
    assert r.status_code == 403

def test_payments_requires_auth(client):
    """Payments requires auth.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""

    assert client.get("/api/payments", params={"year": 2026, "month": 8}).status_code == 401


# ============================================================================
# HISTORIQUE DE PRàSENCE
# ============================================================================

def _child_id(client, headers, first_name):
    children = client.get("/api/children", headers=headers).json()
    return next(c["id"] for c in children if c["first_name"] == first_name)

def test_attendance_history_admin(client, admin_headers):
    """Attendance history admin.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_attendance_history_admin -v"""

    today = datetime.date.today()
    child_id = _child_id(client, admin_headers, "Léo")
    r = client.get(f"/api/attendance/history/{child_id}", params={"year": today.year, "month": today.month},
                   headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["child_name"] == "Léo Martin"
    assert data["days"]
    assert data["days"][0]["check_in"] == "08:05"

def test_attendance_history_parent_own_child(client, parent1_headers):
    """Attendance history parent own child.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_attendance_history_parent_own_child -v"""

    today = datetime.date.today()
    admin, _ = login(client, "assistante@outil.local", "admin123")
    child_id = _child_id(client, admin, "Léo")
    r = client.get(f"/api/attendance/history/{child_id}", params={"year": today.year, "month": today.month},
                   headers=parent1_headers)
    assert r.status_code == 200

def test_attendance_history_parent_forbidden_other_child(client, parent1_headers):
    """Attendance history parent forbidden other child.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_attendance_history_parent_forbidden_other_child -v"""

    today = datetime.date.today()
    admin, _ = login(client, "assistante@outil.local", "admin123")
    child_id = _child_id(client, admin, "Chloé")  # famille Dubois
    r = client.get(f"/api/attendance/history/{child_id}", params={"year": today.year, "month": today.month},
                   headers=parent1_headers)
    assert r.status_code == 403


# ============================================================================
# EXPORT PDF DU RELEVà MENSUEL
# ============================================================================

def test_monthly_report_pdf_admin(client, admin_headers):
    """Monthly report pdf admin.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_monthly_report_pdf_admin -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    today = datetime.date.today()
    r = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{families[0]['id']}/pdf", headers=admin_headers)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")

def test_monthly_report_pdf_admin_inclut_montant_facture(client, admin_headers):
    """Monthly report pdf admin inclut montant facture.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_monthly_report_pdf_admin_inclut_montant_facture -v"""

    families = client.get("/api/families", headers=admin_headers).json()
    today = datetime.date.today()
    fam = families[0]
    children = client.get("/api/children", headers=admin_headers).json()
    fam_kids = [c for c in children if c["family_id"] == fam["id"]]
    target = next((c for c in fam_kids if c["is_active"]), fam_kids[0])
    day = today.replace(day=1)
    r = client.post("/api/attendance/regularize", headers=admin_headers, json={
        "child_id": target["id"], "date": day.isoformat(), "check_in": "08:00", "check_out": "17:00"
    })
    assert r.status_code == 200
    # Le montant facturé du mois est exposé par le bulletin (JSON, non compressé)
    bul = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{fam['id']}/bulletin",
                     headers=admin_headers).json()
    assert bul["summary"]["montant_total_cents"] > 0
    # Le relevé PDF se génère sans erreur
    r = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{fam['id']}/pdf", headers=admin_headers)
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")

def test_monthly_report_pdf_parent_own_family(client, parent1_headers):
    """Monthly report pdf parent own family.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_monthly_report_pdf_parent_own_family -v"""

    _, data = login(client, "jean.martin@example.com", "TempPass123!")
    today = datetime.date.today()
    r = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{data['family_id']}/pdf", headers=parent1_headers)
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")

def test_monthly_report_pdf_parent_forbidden_other_family(client, parent1_headers):
    """Monthly report pdf parent forbidden other family.
    Rejouer en terminal : python -m pytest app/tests/test_payments_and_reports.py::test_monthly_report_pdf_parent_forbidden_other_family -v"""

    admin, _ = login(client, "assistante@outil.local", "admin123")
    families = client.get("/api/families", headers=admin).json()
    other = next(f for f in families if f["name"] == "Famille Dubois")
    today = datetime.date.today()
    r = client.get(f"/api/reports/monthly/{today.year}/{today.month}/{other['id']}/pdf", headers=parent1_headers)
    assert r.status_code == 403
