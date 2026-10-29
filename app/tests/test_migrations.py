"""
Tests : migration automatique d'une base ANCIENNE (schéma incomplet).

Régression détectée en conditions réelles : la table `users` d'une base
préexistante n'avait pas la colonne `status` (ni is_active, family_id,
colonnes 2FA...) -> le démarrage plantait. La migration générique
(_apply_column_migrations) doit ajouter toutes les colonnes manquantes
SANS perdre les données existantes.
"""
import os
import sqlite3
import tempfile

from sqlalchemy import inspect

from database import reset_engine, init_db, get_session, User


def _create_old_schema_db():
    """Crée une base SQLite avec l'ancien schéma `users` (sans colonnes récentes)."""
    old_dir = tempfile.mkdtemp(prefix="old_schema_")
    old_db = os.path.join(old_dir, "old.db")
    conn = sqlite3.connect(old_db)
    conn.execute(
        "CREATE TABLE users ("
        " id VARCHAR PRIMARY KEY,"
        " workspace_id VARCHAR NOT NULL,"
        " email VARCHAR UNIQUE NOT NULL,"
        " hashed_password VARCHAR NOT NULL,"
        " role VARCHAR DEFAULT 'parent'"
        ")"
    )
    conn.execute(
        "INSERT INTO users (id, workspace_id, email, hashed_password, role)"
        " VALUES ('u_old', 'w_old', 'old@test.local', 'notbcrypt', 'admin')"
    )
    conn.commit()
    conn.close()
    return old_db


def test_old_schema_is_migrated_without_data_loss():
    """Old schema is migrated without data loss.
    Rejouer en terminal : python -m pytest app/tests/test_migrations.py::test_old_schema_is_migrated_without_data_loss -v"""
    old_db = _create_old_schema_db()
    previous_url = os.environ.get("TOOL_DB_URL")
    os.environ["TOOL_DB_URL"] = f"sqlite:///{old_db}"
    reset_engine()
    try:
        init_db(force_reset=False)  # NE PAS écraser les données existantes

        # 1. Les colonnes manquantes ont bien été ajoutées en base
        db_columns = {c["name"] for c in inspect(get_session().get_bind()).get_columns("users")}
        assert {"status", "is_active", "family_id", "failed_login_attempts",
                "last_login", "password_change_deadline", "totp_secret",
                "totp_enabled"} <= db_columns

        # 2. La ligne existante est préservée et interrogeable
        #    (c'était exactement l'erreur : "no such column: users.status")
        admin = get_session().query(User).filter(User.role == "admin").first()
        assert admin is not None
        assert admin.email == "old@test.local"
        assert admin.status == "pending"  # défaut appliqué sur la ligne migrée
    finally:
        os.environ["TOOL_DB_URL"] = previous_url or ""
        reset_engine()


def test_startup_and_login_work_on_migrated_old_db():
    """Startup and login work on migrated old db.
    Ouvrir la page de connexion, saisir un mauvais mot de passe, observer le message d'erreur."""
    from fastapi.testclient import TestClient
    from main import app, rate_limiter

    old_db = _create_old_schema_db()
    previous_url = os.environ.get("TOOL_DB_URL")
    os.environ["TOOL_DB_URL"] = f"sqlite:///{old_db}"
    reset_engine()
    rate_limiter.attempts.clear()
    try:
        with TestClient(app) as test_client:
            # Startup : migration auto (init_db) + réparation du hash admin
            # Le hash 'notbcrypt' est remplacé par bcrypt(admin123) et status -> active
            resp = test_client.post("/auth/login", json={
                "email": "old@test.local",
                "password": "admin123"
            })
            assert resp.status_code == 200, resp.text
            assert resp.json().get("access_token")
    finally:
        os.environ["TOOL_DB_URL"] = previous_url or ""
        reset_engine()
