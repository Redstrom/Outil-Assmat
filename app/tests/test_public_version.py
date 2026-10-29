"""Tests pour /api/public/version.

Couvre l'endpoint public qui expose la version de l'outil sans auth.
Cible l'audit de couverture : 1 endpoint passe de 'non couvert' a 'couvert'.
"""
from app.tests.conftest import *  # noqa


def test_public_version_no_auth_required():
    """Public version no auth required.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    from fastapi.testclient import TestClient
    from main import app
    c = TestClient(app)
    r = c.get("/api/public/version")
    assert r.status_code == 200, r.text
    data = r.json()
    assert "version" in data
    assert "name" in data
    assert data["version"]  # non vide
    assert data["name"]


def test_public_version_format_semver():
    """Public version format semver.
    Rejouer en terminal : python -m pytest app/tests/test_public_version.py::test_public_version_format_semver -v"""
    from fastapi.testclient import TestClient
    from main import app
    c = TestClient(app)
    r = c.get("/api/public/version")
    import re
    assert re.match(r"^\d+\.\d+", r.json()["version"]), f"Version non semver: {r.json()['version']}"


def test_public_version_matches_version_file():
    """Public version matches version file.
    Rejouer en terminal : python -m pytest app/tests/test_public_version.py::test_public_version_matches_version_file -v"""
    from fastapi.testclient import TestClient
    from main import app
    c = TestClient(app)
    r = c.get("/api/public/version").json()
    # La version doit provenir de __version__.py et etre exposee aussi par FastAPI
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))
    from __version__ import VERSION, VERSION_NAME
    assert r["version"] == VERSION
    assert r["name"] == VERSION_NAME
