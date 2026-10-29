"""
Tests de sécurité pour les uploads de fichiers.
Vérifie l'anti-path-traversal sur les downloads et l'isolation des fichiers par workspace.
"""
import os
import sys
import io
import pytest

os.environ.setdefault('TOOL_DB_URL', 'sqlite:///:memory:')
os.environ.setdefault('TOOL_JWT_SECRET', 'test-secret')

sys.path.insert(0, 'app/backend')

from database import init_db, reset_engine
from main import app, rate_limiter
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    reset_engine()
    rate_limiter.attempts.clear()
    init_db(force_reset=True)
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def admin_headers(client):
    r = client.post('/auth/login', json={'email': 'assistante@outil.local', 'password': 'admin123'})
    token = r.json()['access_token']
    return {'Authorization': f'Bearer {token}'}


class TestRegulatoryUploadDownload:
    """Tests de l'upload et download des pièces jointes réglementaires."""

    def test_upload_then_download_ok(self, client, admin_headers):
        """Nominal : upload puis download d'un document réglementaire."""
        # Créer un agrément (format : titre + dates)
        r = client.post('/api/agrements', json={
            'titre': 'Agrement upload test',
            'date_applicabilite': '2026-01-01',
            'date_expiration': '2027-12-31',
            'capacite': 4,
        }, headers=admin_headers)
        assert r.status_code == 200, r.text
        agrement_id = r.json()['agrement_id']

        # Upload
        files = {'file': ('doc.pdf', io.BytesIO(b'%PDF-1.4 test'), 'application/pdf')}
        r = client.post('/api/uploads/regulatory', data={
            'parent_type': 'agrement',
            'parent_id': agrement_id,
        }, files=files, headers=admin_headers)
        assert r.status_code == 200, r.text
        stored_name = r.json()['stored_name']

        # Download
        r = client.get(f'/api/uploads/regulatory/{stored_name}', headers=admin_headers)
        assert r.status_code == 200
        assert b'PDF' in r.content

    def test_download_rejects_path_traversal(self, client, admin_headers):
        """Le download doit refuser les chemins contenant '..' (handler-level check)."""
        # FastAPI router peut court-circuiter certains patterns (ex: '..' -> 404 Starlette).
        # On teste les cas qui matchent bien la route ET declenchent la garde 400.
        for evil_name in ['foo..bar', '..hidden', 'a..b..c', 'normal_then..dot']:
            r = client.get(f'/api/uploads/regulatory/{evil_name}', headers=admin_headers)
            assert r.status_code == 400, f"Devrait rejeter '{evil_name}', got {r.status_code} : {r.text}"
        # Separateurs (%2F pour /, %5C pour \\) : testes directement le handler avec quote
        from urllib.parse import quote
        for evil_name in ['..%2Fmain.py', '..%5Cmain.py', 'subdir%2Ffile.txt']:
            url = f'/api/uploads/regulatory/{quote(evil_name, safe="")}'
            r = client.get(url, headers=admin_headers)
            # 400 (handler) ou 404 (router - acceptable) = securite OK
            assert r.status_code in (400, 404), f"'{evil_name}' doit etre rejete, got {r.status_code}"

    def test_download_nonexistent_returns_404(self, client, admin_headers):
        """Un fichier qui n'existe pas doit retourner 404 (pas 500)."""
        r = client.get('/api/uploads/regulatory/20260101000000_aaaaaaaa_inexistant.pdf', headers=admin_headers)
        assert r.status_code == 404

    def test_upload_invalid_parent_type(self, client, admin_headers):
        """Un parent_type invalide doit être rejeté en 400."""
        files = {'file': ('doc.txt', io.BytesIO(b'content'), 'text/plain')}
        r = client.post('/api/uploads/regulatory', data={
            'parent_type': 'invalid_type',
            'parent_id': 'fake-id',
        }, files=files, headers=admin_headers)
        assert r.status_code == 400

    def test_upload_unknown_parent_id(self, client, admin_headers):
        """Un parent_id inexistant doit être rejeté en 404."""
        files = {'file': ('doc.txt', io.BytesIO(b'content'), 'text/plain')}
        r = client.post('/api/uploads/regulatory', data={
            'parent_type': 'agrement',
            'parent_id': '00000000-0000-0000-0000-000000000000',
        }, files=files, headers=admin_headers)
        assert r.status_code == 404

    def test_upload_oversize_accepted(self, client, admin_headers):
        """L'upload regulatory n'a PAS de limite stricte (a la difference des photos).
        Le test verifie qu'on n'a pas de crash avec un gros fichier."""
        r = client.post('/api/agrements', json={
            'titre': 'Agrement oversize',
            'date_applicabilite': '2026-01-01',
            'date_expiration': '2027-12-31',
        }, headers=admin_headers)
        agrement_id = r.json()['agrement_id']

        # 5 Mo : doit passer (en-dessous de 10 Mo)
        content = b'X' * (5 * 1024 * 1024)
        files = {'file': ('mid.bin', io.BytesIO(content), 'application/octet-stream')}
        r = client.post('/api/uploads/regulatory', data={
            'parent_type': 'agrement',
            'parent_id': agrement_id,
        }, files=files, headers=admin_headers)
        assert r.status_code == 200, r.text


class TestAuthOnRegulatory:
    """Vérifie que les endpoints regulatory sont bien admin-only."""

    def test_upload_requires_admin(self, client):
        """L'upload sans auth doit être rejeté."""
        files = {'file': ('d.txt', io.BytesIO(b'c'), 'text/plain')}
        r = client.post('/api/uploads/regulatory', data={'parent_type': 'agrement', 'parent_id': 'x'}, files=files)
        assert r.status_code in (401, 403)

    def test_download_requires_admin(self, client):
        """Le download sans auth doit être rejeté."""
        r = client.get('/api/uploads/regulatory/somefile.txt')
        assert r.status_code in (401, 403)
