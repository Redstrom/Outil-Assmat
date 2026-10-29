"""
Tests du schéma : vérifie que la base fraîche est bien créée et que les
colonnes prévues pour le futur 2FA existent (sans implémenter le 2FA).
"""
from database import get_session, User
from sqlalchemy import inspect


def test_user_has_2fa_columns(client):
    """User has 2fa columns.
    Rejouer en terminal : python -m pytest app/tests/test_schema.py::test_user_has_2fa_columns -v"""

    db = get_session()
    try:
        inspector = inspect(db.bind)
        columns = {col["name"] for col in inspector.get_columns("users")}
        assert "totp_secret" in columns
        assert "totp_enabled" in columns

        admin = db.query(User).filter(User.role == "admin").first()
        assert admin.totp_enabled is False
        assert admin.totp_secret is None
    finally:
        db.close()

def test_2fa_not_active_by_default(client, admin_headers):
    """2fa not active by default.
    Rejouer en terminal : python -m pytest app/tests/test_schema.py::test_2fa_not_active_by_default -v"""

    response = client.post("/auth/login", json={"email": "assistante@outil.local", "password": "admin123"})
    assert response.status_code == 200
    assert response.json()["role"] == "admin"

def test_2fa_not_active_by_default(client, admin_headers):
    """2fa not active by default.
    Rejouer en terminal : python -m pytest app/tests/test_schema.py::test_2fa_not_active_by_default -v"""

    response = client.post("/auth/login", json={"email": "assistante@outil.local", "password": "admin123"})
    assert response.status_code == 200
    assert response.json()["role"] == "admin"
