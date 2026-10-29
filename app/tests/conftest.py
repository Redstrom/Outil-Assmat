"""
Infrastructure de tests pour l'outil d'accueil.
Chaque test s'exécute sur une base SQLite temporaire isolée :
- TOOL_DB_URL redirige SQLAlchemy vers un fichier de test jetable
- TOOL_JWT_SECRET fournit une clé de signature dédiée aux tests
- La base est réinitialisée (drop + create + seed de démo) avant chaque test
"""
import os
import sys
import tempfile

import pytest
from fastapi.testclient import TestClient

# --- Isolation : base de test + clé JWT dédiée (AVANT tout import backend) ---
_TMP_DIR = tempfile.mkdtemp(prefix="tool_test_")
os.environ["TOOL_DB_URL"] = f"sqlite:///{os.path.join(_TMP_DIR, 'test.db')}"
os.environ["TOOL_JWT_SECRET"] = "test-secret-key-for-automated-tests"
os.environ["TOOL_BCRYPT_ROUNDS"] = "4"  # Accélère le hashing en test

BACKEND_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "backend")
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from database import reset_engine, init_db  # noqa: E402
import main as main_module  # noqa: E402
from main import app, rate_limiter  # noqa: E402


def login(client, email, password):
    """Connexion de test : retourne (headers_authentifiés, payload_login)."""
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data.get("access_token")
    headers = {"Authorization": f"Bearer {data['access_token']}"}
    return headers, data


def _get_parent_headers(client, family_id):
    """Helper : cree un user parent pour la famille et retourne ses headers (token admin)."""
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


@pytest.fixture()
def client():
    """Client de test sur une base fraîche, réinitialisée pour chaque test."""
    reset_engine()
    rate_limiter.attempts.clear()
    init_db(force_reset=True)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def admin_headers(client):
    """Connexion admin : assistante@outil.local / admin123."""
    headers, _ = login(client, "assistante@outil.local", "admin123")
    return headers


@pytest.fixture()
def parent1_headers(client):
    """Connexion parent famille 1 : jean.martin@example.com."""
    headers, _ = login(client, "jean.martin@example.com", "TempPass123!")
    return headers


@pytest.fixture()
def parent2_headers(client):
    """Connexion parent famille 2 : sarah.dubois@example.com."""
    headers, _ = login(client, "sarah.dubois@example.com", "TempPass456!")
    return headers
