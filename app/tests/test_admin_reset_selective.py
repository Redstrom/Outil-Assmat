"""
Tests du reset selectif.
POST /api/admin/reset avec options par categorie.

Reutilise le `client` du conftest (base isolee force_reset=True) et se branche
sur l'admin de demo. On ajoute juste un seed metier minimal.
"""
import os
import sys
from datetime import date

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database import (  # noqa: E402
    get_session,
    Workspace, User, Family, Child, Product, Recipe, WeeklyMenu,
    StockMovement, Attendance, Schedule, Theme,
    GeneralActivity, FamilyPayment,
    FavoriteMenu, FixedAsset, Agrement,
    AuthorizedContact, BankTransaction, ScanSession, ScanItem,
    ThemeActivity, ThemeMenu, Medication, DailyLog,
)


@pytest.fixture
def admin_headers(client):
    r = client.post("/auth/login", json={"email": "assistante@outil.local", "password": "admin123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def seed_minimal(client):
    """Cree 1 ligne par categorie, SANS seed de demo. Purge les donnees
    potentiellement creees par le conftest (WeeklyMenu, Attendance, etc.)."""
    db = get_session()
    try:
        # Purge des tables potentiellement peuplees par le conftest
        for model in [StockMovement, Attendance, Schedule, Theme, GeneralActivity,
                      FavoriteMenu, FixedAsset, Agrement, WeeklyMenu, Recipe, Product,
                      FamilyPayment, Child, Family]:
            db.query(model).delete()
        ws = db.query(Workspace).first()
        ws.capacity = 6
        ws.cmg_bareme_json = {"test": True}
        ws.off_tag_map = [{"off_tag": "en:organic", "target": "Bio", "category": "label"}]
        db.commit()
        ws_id = ws.id
        # Familles
        f = Family(name="Famille Test", status="active", workspace_id=ws_id)
        db.add(f); db.flush()
        sch_c = Child(family_id=f.id, first_name="Lea", last_name="Test", birth_date=date(2020, 1, 1))
        db.add(sch_c); db.flush()
        db.add(FamilyPayment(family_id=f.id, year=2026, month=9, status="paye"))
        # Stock
        p = Product(name="Pomme", quantity_in_stock=1000, unit="g", cmp=0.0, archived=False, workspace_id=ws_id)
        db.add(p); db.flush()
        db.add(Recipe(name="Recette Test", ingredients=[], base_cost=0, workspace_id=ws_id))
        db.add(WeeklyMenu(year=2026, week=20, entries=[], workspace_id=ws_id))
        db.add(StockMovement(product_id=p.id, product_name="Pomme", type="Achat", quantity=100, unit="g",
                              cmp_cents=0, balance_after=1100, date=date(2026, 9, 1)))
        # Planning
        db.add(Attendance(child_id=sch_c.id, date=date(2026, 9, 1), absence_billed_hours=0.0))
        db.add(Schedule(child_id=sch_c.id, day_of_week=1, planned_arrival="08:00", planned_departure="17:00"))
        db.add(Theme(name="Theme test", workspace_id=ws_id))
        db.add(GeneralActivity(title="Activite test", start_date=date(2026, 9, 1), end_date=date(2026, 9, 1), recurrence="aucune", workspace_id=ws_id))
        db.add(FavoriteMenu(name="Menu test", dishes=[], workspace_id=ws_id))
        # Documents
        db.add(FixedAsset(name="Table", cost_cents=5000, residual_value_cents=0, acquisition_date=date(2026, 1, 1), archived=False, workspace_id=ws_id))
        db.add(Agrement(titre="Agrement test", date_applicabilite=date(2026, 1, 1), date_expiration=date(2031, 1, 1), workspace_id=ws_id))
        # Contacts
        from database import get_uuid
        db.add(User(id=get_uuid(), email="parent1@test.local", hashed_password="x", role="parent", family_id=f.id, workspace_id=ws_id))
        # AuthorizedContact (enfant, categorie)
        db.add(AuthorizedContact(child_id=sch_c.id, first_name="Oncle", last_name="Paul", relationship="famille", workspace_id=ws_id))
        # ScanSession + ScanItem
        ss = ScanSession(workspace_id=ws_id, status="active")
        db.add(ss); db.flush()
        db.add(ScanItem(session_id=ss.id, barcode="1234567890", name="Test scan", quantity=1, unit="g", price_cents=100))
        # BankTransaction
        db.add(BankTransaction(workspace_id=ws_id, date=date(2026, 9, 1), amount_cents=1000, label="Test virement", matched=False))
        # ThemeActivity + ThemeMenu (FK Theme)
        th_id = db.query(Theme).first().id
        db.add(ThemeActivity(theme_id=th_id, day_of_week=1, title="Activité theme test"))
        db.add(ThemeMenu(theme_id=th_id, day_of_week=1, meal_type="dejeuner", name="Menu theme test"))
        db.commit()
    finally:
        db.close()


def test_reset_requires_confirmation(client, admin_headers):
    r = client.post("/api/admin/reset", json={}, headers=admin_headers)
    assert r.status_code == 400
    assert "RESET" in r.json()["detail"]


def test_reset_requires_uppercase_confirmation(client, admin_headers):
    r = client.post("/api/admin/reset", json={"confirmation": "reset"}, headers=admin_headers)
    assert r.status_code == 400


def test_reset_default_keeps_admin_workspace_settings_and_off(client, admin_headers, seed_minimal):
    r = client.post("/api/admin/reset", json={"confirmation": "RESET"}, headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "success"
    assert data["removed"] > 0
    db = get_session()
    try:
        # Admin et workspace preserved
        admin = db.query(User).filter(User.role == "admin").first()
        assert admin is not None
        ws = db.query(Workspace).first()
        assert ws is not None
        # Parametres preserved (par defaut)
        assert ws.capacity == 6
        assert ws.cmg_bareme_json == {"test": True}
        # Table OFF preserved (par defaut)
        assert ws.off_tag_map == [{"off_tag": "en:organic", "target": "Bio", "category": "label"}]
        # NOTRE famille effacee
        assert db.query(Family).filter(Family.name == "Famille Test").count() == 0
        # NOTRE produit efface
        assert db.query(Product).filter(Product.name == "Pomme").count() == 0
        # NOTRE compte parent efface
        assert db.query(User).filter(User.email == "parent1@test.local").count() == 0
    finally:
        db.close()


def test_reset_keep_families_preserves_family_data(client, admin_headers, seed_minimal):
    r = client.post("/api/admin/reset", json={"confirmation": "RESET", "keep_families": True}, headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    try:
        # Notre famille et son enfant sont preserves
        test_fam = db.query(Family).filter(Family.name == "Famille Test").first()
        assert test_fam is not None
        assert db.query(Child).filter(Child.first_name == "Lea").count() == 1
        # FamilyPayment de notre famille preserve
        assert db.query(FamilyPayment).filter(FamilyPayment.family_id == test_fam.id).count() == 1
        # Mais le stock de NOTRE categorie est efface
        assert db.query(Product).count() == 0
    finally:
        db.close()


def test_reset_keep_stock_preserves_products_and_recipes(client, admin_headers, seed_minimal):
    r = client.post("/api/admin/reset", json={"confirmation": "RESET", "keep_stock": True}, headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    try:
        # Notre produit Pomme preserve
        assert db.query(Product).filter(Product.name == "Pomme").count() == 1
        # Mais le planning de NOTRE categorie est efface
        assert db.query(Attendance).count() == 0
        assert db.query(Schedule).count() == 0
    finally:
        db.close()


def test_reset_keep_planning_preserves_attendance_and_themes(client, admin_headers, seed_minimal):
    r = client.post("/api/admin/reset", json={"confirmation": "RESET", "keep_planning": True}, headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    try:
        # Notre planning preserve
        assert db.query(Theme).filter(Theme.name == "Theme test").count() == 1
        assert db.query(GeneralActivity).filter(GeneralActivity.title == "Activite test").count() == 1
        assert db.query(FavoriteMenu).filter(FavoriteMenu.name == "Menu test").count() == 1
        # Notre famille effacee (autre categorie)
        assert db.query(Family).filter(Family.name == "Famille Test").count() == 0
    finally:
        db.close()


def test_reset_keep_documents_preserves_assets_and_agrements(client, admin_headers, seed_minimal):
    r = client.post("/api/admin/reset", json={"confirmation": "RESET", "keep_documents": True}, headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    try:
        assert db.query(FixedAsset).filter(FixedAsset.name == "Table").count() == 1
        assert db.query(Agrement).filter(Agrement.titre == "Agrement test").count() == 1
        # Notre famille effacee
        assert db.query(Family).filter(Family.name == "Famille Test").count() == 0
    finally:
        db.close()


def test_reset_keep_contacts_preserves_parent_accounts(client, admin_headers, seed_minimal):
    r = client.post("/api/admin/reset", json={"confirmation": "RESET", "keep_contacts": True}, headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    try:
        parents = db.query(User).filter(User.role == "parent", User.email == "parent1@test.local").all()
        assert len(parents) == 1
        # Mais notre famille est effacee
        assert db.query(Family).filter(Family.name == "Famille Test").count() == 0
    finally:
        db.close()


def test_reset_drop_off_mapping(client, admin_headers, seed_minimal):
    r = client.post("/api/admin/reset", json={"confirmation": "RESET", "keep_off_mapping": False}, headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        assert ws.off_tag_map is None
    finally:
        db.close()


def test_reset_drop_settings(client, admin_headers, seed_minimal):
    r = client.post("/api/admin/reset", json={"confirmation": "RESET", "keep_settings": False}, headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        assert ws.capacity == 4
        assert ws.cmg_bareme_json is None
        assert ws.off_tag_map == [{"off_tag": "en:organic", "target": "Bio", "category": "label"}]
    finally:
        db.close()


def test_reset_workspaces_always_preserved(client, admin_headers, seed_minimal):
    r = client.post("/api/admin/reset", json={
        "confirmation": "RESET",
        "keep_settings": False,
        "keep_off_mapping": False,
        "keep_families": False,
        "keep_stock": False,
        "keep_planning": False,
        "keep_documents": False,
        "keep_contacts": False,
    }, headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    try:
        assert db.query(Workspace).count() == 1
        assert db.query(User).filter(User.role == "admin").count() == 1
    finally:
        db.close()


def test_reset_clears_orphan_tables(client, admin_headers, seed_minimal):
    """Verifie que les 5 modeles qui etaient oublies dans la v1 du reset
    (ScanSession, ScanItem, ThemeActivity, ThemeMenu, AuthorizedContact, BankTransaction)
    sont bien effaces par defaut."""
    r = client.post("/api/admin/reset", json={"confirmation": "RESET"}, headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    try:
        # Tous les modeles des categories effacables par defaut
        assert db.query(AuthorizedContact).count() == 0
        assert db.query(ScanSession).count() == 0
        assert db.query(ScanItem).count() == 0
        assert db.query(ThemeActivity).count() == 0
        assert db.query(ThemeMenu).count() == 0
        # BankTransaction est dans la categorie "documents"
        assert db.query(BankTransaction).count() == 0
        # Workspace et admin preserves
        assert db.query(Workspace).count() == 1
        assert db.query(User).filter(User.role == "admin").count() == 1
    finally:
        db.close()


def test_reset_keep_settings_preserves_conges_periods(client, admin_headers, seed_minimal):
    """Si 'Parametres' est coche (defaut), conges_periods est preserve (design)."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        ws.conges_periods = [{"start": "2026-08-01", "end": "2026-08-15", "type": "cp"}]
        db.commit()
    finally:
        db.close()
    r = client.post("/api/admin/reset", json={"confirmation": "RESET"}, headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        # conges_periods preserve car Parametres coche par defaut
        assert ws.conges_periods == [{"start": "2026-08-01", "end": "2026-08-15", "type": "cp"}]
    finally:
        db.close()


def test_reset_drop_settings_clears_conges_periods(client, admin_headers, seed_minimal):
    """Si 'Parametres' est decoche, conges_periods est remis a None."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        ws.conges_periods = [{"start": "2026-08-01", "end": "2026-08-15", "type": "cp"}]
        db.commit()
    finally:
        db.close()
    r = client.post("/api/admin/reset", json={"confirmation": "RESET", "keep_settings": False}, headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        assert ws.conges_periods is None
    finally:
        db.close()
