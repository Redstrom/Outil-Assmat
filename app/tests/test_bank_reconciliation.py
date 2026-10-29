"""
Tests : rapprochement bancaire (import CSV, matching transactions/règlements).

Comment rejouer : `python -m pytest app/tests/test_bank_reconciliation.py -v`
"""
import datetime

from conftest import login


def test_bank_import_csv(client, admin_headers):
    """Bank import csv.
    Rejouer en terminal : python -m pytest app/tests/test_bank_reconciliation.py::test_bank_import_csv -v"""
    r = client.post("/api/bank/import", json={
        "csv_text": "2026-08-25,450.00,Virement Martin\n2026-08-26,320.50,Virement Dubois\ninvalid\n2026-08-27,100.00,"
    }, headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["imported"] == 3
    assert data["skipped"] == 0


def test_bank_import_duplicates(client, admin_headers):
    """Bank import duplicates.
    Rejouer en terminal : python -m pytest app/tests/test_bank_reconciliation.py::test_bank_import_duplicates -v"""
    csv = "2026-08-25,450.00,Virement Martin"
    r1 = client.post("/api/bank/import", json={"csv_text": csv}, headers=admin_headers)
    assert r1.status_code == 200
    r2 = client.post("/api/bank/import", json={"csv_text": csv}, headers=admin_headers)
    assert r2.status_code == 200
    assert r2.json()["skipped"] == 1


def test_bank_list_transactions(client, admin_headers):
    """Bank list transactions.
    Rejouer en terminal : python -m pytest app/tests/test_bank_reconciliation.py::test_bank_list_transactions -v"""
    client.post("/api/bank/import", json={"csv_text": "2026-08-25,450.00,Virement Martin"}, headers=admin_headers)
    r = client.get("/api/bank/transactions?unmatched=true", headers=admin_headers)
    assert r.status_code == 200
    txs = r.json()
    assert len(txs) == 1
    assert txs[0]["amount_cents"] == 45000
    assert txs[0]["label"] == "Virement Martin"


def test_bank_unmatched_payments(client, admin_headers):
    """Bank unmatched payments.
    Rejouer en terminal : python -m pytest app/tests/test_bank_reconciliation.py::test_bank_unmatched_payments -v"""
    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]
    client.post("/api/payments", json={"family_id": fam["id"], "year": 2026, "month": 8, "status": "impayé"}, headers=admin_headers)
    r = client.get("/api/bank/unmatched-payments", headers=admin_headers)
    assert r.status_code == 200
    payments = r.json()
    assert len(payments) >= 1
    assert any(p["family_id"] == fam["id"] for p in payments)


def test_bank_match_transaction(client, admin_headers):
    """Bank match transaction.
    Rejouer en terminal : python -m pytest app/tests/test_bank_reconciliation.py::test_bank_match_transaction -v"""
    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]
    client.post("/api/bank/import", json={"csv_text": "2026-08-25,450.00,Virement Martin"}, headers=admin_headers)
    txs = client.get("/api/bank/transactions?unmatched=true", headers=admin_headers).json()
    tx_id = txs[0]["id"]
    pay = client.post("/api/payments", json={"family_id": fam["id"], "year": 2026, "month": 8, "status": "impayé"}, headers=admin_headers)
    payment_id = pay.json()["payment_id"]
    r = client.post("/api/bank/match", json={"transaction_id": tx_id, "payment_id": payment_id}, headers=admin_headers)
    assert r.status_code == 200
    txs = client.get("/api/bank/transactions?unmatched=true", headers=admin_headers).json()
    assert not any(t["id"] == tx_id for t in txs)
    rows = client.get("/api/payments", params={"year": 2026, "month": 8}, headers=admin_headers).json()
    row = next(x for x in rows if x["family_id"] == fam["id"])
    assert row["status"] == "payé"


def test_bank_unmatch_transaction(client, admin_headers):
    """Bank unmatch transaction.
    Rejouer en terminal : python -m pytest app/tests/test_bank_reconciliation.py::test_bank_unmatch_transaction -v"""
    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]
    client.post("/api/bank/import", json={"csv_text": "2026-08-25,450.00,Virement Martin"}, headers=admin_headers)
    txs = client.get("/api/bank/transactions?unmatched=true", headers=admin_headers).json()
    tx_id = txs[0]["id"]
    pay = client.post("/api/payments", json={"family_id": fam["id"], "year": 2026, "month": 8, "status": "impayé"}, headers=admin_headers)
    payment_id = pay.json()["payment_id"]
    client.post("/api/bank/match", json={"transaction_id": tx_id, "payment_id": payment_id}, headers=admin_headers)
    r = client.delete(f"/api/bank/transactions/{tx_id}", headers=admin_headers)
    assert r.status_code == 200
    txs = client.get("/api/bank/transactions?unmatched=true", headers=admin_headers).json()
    assert any(t["id"] == tx_id for t in txs)
    rows = client.get("/api/payments", params={"year": 2026, "month": 8}, headers=admin_headers).json()
    row = next(x for x in rows if x["family_id"] == fam["id"])
    assert row["status"] == "impayé"


def test_bank_auto_match(client, admin_headers):
    """Bank auto match.
    Rejouer en terminal : python -m pytest app/tests/test_bank_reconciliation.py::test_bank_auto_match -v"""
    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]
    client.post("/api/bank/import", json={"csv_text": "2026-08-25,450.00,Virement Martin"}, headers=admin_headers)
    client.post("/api/payments", json={"family_id": fam["id"], "year": 2026, "month": 8, "status": "impayé"}, headers=admin_headers)
    r = client.post("/api/bank/auto-match", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["matched"] >= 1
    txs = client.get("/api/bank/transactions?unmatched=true", headers=admin_headers).json()
    assert not any(t["label"] == "Virement Martin" for t in txs)


def test_bank_clear_unmatched_keeps_matched(client, admin_headers):
    """Bank clear unmatched keeps matched.
    Rejouer en terminal : python -m pytest app/tests/test_bank_reconciliation.py::test_bank_clear_unmatched_keeps_matched -v"""
    """à la sortie de l'onglet : les transactions jamais rapprochées sont supprimées,
    celles déjà associées à un règlement restent."""
    families = client.get("/api/families", headers=admin_headers).json()
    fam = families[0]
    client.post("/api/bank/import", json={
        "csv_text": "2026-08-25,450.00,Virement Martin\n2026-08-26,120.00,Virement Inconnu"
    }, headers=admin_headers)
    txs = client.get("/api/bank/transactions?unmatched=true", headers=admin_headers).json()
    linked = next(t for t in txs if t["label"] == "Virement Martin")
    pending = next(t for t in txs if t["label"] == "Virement Inconnu")
    pay = client.post("/api/payments", json={"family_id": fam["id"], "year": 2026, "month": 8, "status": "impayé"}, headers=admin_headers)
    client.post("/api/bank/match", json={"transaction_id": linked["id"], "payment_id": pay.json()["payment_id"]}, headers=admin_headers)

    r = client.post("/api/bank/clear-unmatched", headers=admin_headers)
    assert r.status_code == 200
    assert r.json()["removed"] == 1

    # La transaction jamais rapprochée a disparu des non rapprochées�—�
    txs = client.get("/api/bank/transactions?unmatched=true", headers=admin_headers).json()
    assert not any(t["id"] == pending["id"] for t in txs), "Transaction jamais rapprochée non supprimée"
    # �—�tandis que la transaction rapprochée est conservée (encore présente avec unmatched=false)
    all_txs = client.get("/api/bank/transactions?unmatched=false", headers=admin_headers).json()
    assert any(t["id"] == linked["id"] for t in all_txs), "Transaction rapprochée supprimée à tort"

