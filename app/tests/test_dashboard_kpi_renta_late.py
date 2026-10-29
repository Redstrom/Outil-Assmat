"""Tests àtape 2 (Suivi des règlements) + àtape 3 (KPI rentabilité Dashboard).

Couvre :
- /api/payments/expected : structure enrichie (montant, days_late, late_kpi)
- /api/dashboard/enriched : nouveaux champs renta_kpi et late_kpi
- Validation des règles métier :
  * un mois terminé sans FamilyPayment = impayé silencieux (considéré en retard)
  * paid_late + payment_date ��€��€ jours de retard = payment_date ��œ�€ fin_mois
  * taux de marge = profit / revenue, couverture immo = amort / revenue
"""
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.backend.database import (
    Family, FamilyPayment, FixedAsset, Workspace, get_session,
)
from app.backend.main import app


def _purge_families_payments_assets(db):
    """Purge ciblée des tables Famille / Payment / FixedAsset (le reste reste seed démo)."""
    db.query(FamilyPayment).delete()
    db.query(FixedAsset).delete()
    db.query(Family).delete()
    db.commit()


def _make_family(db, name, contract_start_days_from_today, status="active"):
    today = date.today()
    cs = today + timedelta(days=contract_start_days_from_today)
    ws = db.query(Workspace).first()
    fam = Family(
        name=name, status=status, contract_start_date=cs,
        hourly_rate=450, maintenance_fee=350,
        workspace_id=ws.id if ws else None,
    )
    db.add(fam)
    db.commit()
    db.refresh(fam)
    return fam


def _admin_client(client, admin_headers):
    return client  # le fixture `client` est déjà sur la base de test


def test_payments_expected_returns_enhanced_structure(client, admin_headers):
    """L'endpoint /api/payments/expected renvoie la structure enrichie (paiements + late_kpi)."""
    db = get_session()
    try:
        _purge_families_payments_assets(db)
        _make_family(db, "MartinTest", -30)
        _make_family(db, "DuboisTest", -30)
    finally:
        db.close()

    r = client.get("/api/payments/expected", headers=admin_headers)
    assert r.status_code == 200, r.text[:200]
    d = r.json()
    assert "payments" in d
    assert "late_kpi" in d
    assert "month_label" in d
    assert d["year"] == date.today().year
    assert d["month"] == date.today().month
    # 2 familles actives avec contrat en cours
    assert len(d["payments"]) == 2
    # Chaque paiement a les nouveaux champs
    p = d["payments"][0]
    for key in ("family_id", "family_name", "status", "paid_late", "monthly_due_cents", "days_late", "is_overdue"):
        assert key in p, f"Missing key: {key}"
    # late_kpi est structuré
    lk = d["late_kpi"]
    for key in ("expected_total", "unpaid_count", "late_count", "avg_days_late", "max_days_late", "by_family"):
        assert key in lk, f"Missing late_kpi key: {key}"


def test_payments_expected_overdue_silently_counted(client, admin_headers):
    """Une famille sans FamilyPayment pour un mois terminé est comptée impayée + en retard."""
    db = get_session()
    try:
        _purge_families_payments_assets(db)
        _make_family(db, "FamilleTestRetard", -180)
    finally:
        db.close()

    # Mois précédent (mois terminé ��€��€ en retard silencieux)
    today = date.today()
    if today.month == 1:
        prev_y, prev_m = today.year - 1, 12
    else:
        prev_y, prev_m = today.year, today.month - 1
    r = client.get(f"/api/payments/expected?year={prev_y}&month={prev_m}", headers=admin_headers)
    assert r.status_code == 200, r.text[:200]
    d = r.json()
    assert d["late_kpi"]["late_count"] >= 1
    assert d["late_kpi"]["unpaid_count"] >= 1
    assert d["late_kpi"]["avg_days_late"] > 0
    # La famille doit être marquée is_overdue
    assert any(p["is_overdue"] for p in d["payments"])


def test_payments_expected_paid_late_records_days(client, admin_headers):
    """Un règlement 'payé' avec paid_late=True calcule correctement les jours de retard."""
    db = get_session()
    try:
        _purge_families_payments_assets(db)
        fam = _make_family(db, "FamillePayeRetard", -30)
        today = date.today()
        if today.month == 1:
            prev_y, prev_m = today.year - 1, 12
        else:
            prev_y, prev_m = today.year, today.month - 1
        # Fin de mois précédent + 5 jours
        if prev_m == 12:
            month_end = date(prev_y, 12, 31)
        else:
            month_end = date(prev_y, prev_m + 1, 1) - timedelta(days=1)
        pay_date = month_end + timedelta(days=5)
        pmt = FamilyPayment(
            family_id=fam.id, year=prev_y, month=prev_m,
            status="payé", paid_late=True, payment_date=pay_date,
        )
        db.add(pmt)
        db.commit()
    finally:
        db.close()

    r = client.get(f"/api/payments/expected?year={prev_y}&month={prev_m}", headers=admin_headers)
    assert r.status_code == 200, r.text[:200]
    d = r.json()
    assert d["late_kpi"]["late_count"] == 1
    assert d["late_kpi"]["avg_days_late"] == 5.0
    assert d["late_kpi"]["max_days_late"] == 5
    p = d["payments"][0]
    assert p["paid_late"] is True
    assert p["days_late"] == 5


def test_dashboard_enriched_exposes_renta_kpi_and_late_kpi(client, admin_headers):
    """L'endpoint /api/dashboard/enriched expose renta_kpi et late_kpi (àtape 3)."""
    db = get_session()
    try:
        _purge_families_payments_assets(db)
        _make_family(db, "MartinDash", -30)
        _make_family(db, "DuboisDash", -30)
    finally:
        db.close()

    r = client.get("/api/dashboard/enriched", headers=admin_headers)
    assert r.status_code == 200, r.text[:200]
    d = r.json()
    assert "renta_kpi" in d, "renta_kpi manquant dans /api/dashboard/enriched"
    assert "late_kpi" in d, "late_kpi manquant dans /api/dashboard/enriched"

    # Structure renta_kpi
    rk = d["renta_kpi"]
    for key in ("revenue_cents", "consumption_cents", "amortization_cents",
                "profit_cents", "billed_hours", "taux_marge_pct",
                "marge_horaire_cents", "couverture_immobilisations_pct"):
        assert key in rk, f"renta_kpi key manquante: {key}"

    # Structure late_kpi
    lk = d["late_kpi"]
    for key in ("expected_total", "unpaid_count", "late_count",
                "late_pct", "avg_days_late", "max_days_late", "by_family"):
        assert key in lk, f"late_kpi key manquante: {key}"


def test_dashboard_renta_kpi_with_asset_immobilisation(client, admin_headers):
    """Vérifie la structure renta_kpi : taux_marge, couverture_immo, profit sont des entiers."""
    db = get_session()
    try:
        _purge_families_payments_assets(db)
        _make_family(db, "TestImmob", -90)
        ws = db.query(Workspace).first()
        asset = FixedAsset(
            name="PoussetteTest", cost_cents=12000,
            acquisition_date=date.today() - timedelta(days=60),
            useful_life_months=12,
            workspace_id=ws.id if ws else None,
        )
        db.add(asset)
        db.commit()
    finally:
        db.close()

    r = client.get("/api/dashboard/enriched", headers=admin_headers)
    assert r.status_code == 200, r.text[:200]
    d = r.json()
    rk = d["renta_kpi"]
    # Sans pointage, revenue=0 ��€��€ taux_marge None (pas de division par zéro)
    assert rk["taux_marge_pct"] is None
    assert rk["couverture_immobilisations_pct"] is None
    # Les champs existent et sont des entiers
    assert isinstance(rk["revenue_cents"], int)
    assert isinstance(rk["amortization_cents"], int)
    assert isinstance(rk["profit_cents"], int)


