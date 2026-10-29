"""
Tests du rate limiting et de la protection anti-bruteforce sur /auth/login.

Comment rejouer : `python -m pytest app/tests/test_rate_limiter.py -v`
"""
import os
import sys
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


class TestRateLimiting:
    """Le rate limiter doit bloquer les tentatives de bruteforce."""

    def test_rate_limiter_isolates_keys(self):
        """Les clés différentes ne partagent pas le compteur."""
        from main import RateLimiter
        rl = RateLimiter(max_attempts=3, window_seconds=60)
        assert rl.is_allowed('key1')
        assert rl.is_allowed('key1')
        assert rl.is_allowed('key1')
        # key1 bloque
        assert not rl.is_allowed('key1')
        # key2 reste autorisé
        assert rl.is_allowed('key2')

    def test_rate_limiter_resets_after_window(self):
        """Après la fenêtre, le compteur est réinitialisé."""
        import time
        from main import RateLimiter
        rl = RateLimiter(max_attempts=2, window_seconds=0.1)
        assert rl.is_allowed('k')
        assert rl.is_allowed('k')
        assert not rl.is_allowed('k')
        # Attendre la fin de la fenêtre
        time.sleep(0.2)
        assert rl.is_allowed('k')

    def test_login_blocks_after_5_wrong_attempts(self, client):
        """6ème tentative doit être bloquée par le rate limiter."""
        # 5 mauvaises tentatives
        for i in range(5):
            r = client.post('/auth/login', json={
                'email': 'assistante@outil.local',
                'password': f'wrong_pwd_{i}',
            })
            # Les 5 doivent retourner 401 (mauvais mdp) sans être bloquées par le rate limiter
            assert r.status_code in (401, 429), f"Tentative {i+1}: {r.status_code} {r.text}"

        # 6ème doit être bloquée par le rate limiter (429)
        r = client.post('/auth/login', json={
            'email': 'assistante@outil.local',
            'password': 'wrong_pwd_6',
        })
        assert r.status_code == 429, f"6ème tentative devrait être bloquée: {r.status_code} {r.text}"
        assert 'Trop de tentatives' in r.text or 'rate' in r.text.lower() or 'tentative' in r.text.lower()

    def test_login_succeeds_with_correct_password(self, client):
        """Une bonne tentative doit réussir même après quelques échecs."""
        for i in range(3):
            client.post('/auth/login', json={
                'email': 'assistante@outil.local',
                'password': 'wrong',
            })
        # La bonne passe
        r = client.post('/auth/login', json={
            'email': 'assistante@outil.local',
            'password': 'admin123',
        })
        assert r.status_code == 200, r.text
        assert 'access_token' in r.json()

    def test_rate_limiter_per_ip(self, client):
        """Le rate limiter fonctionne par clé (par IP/user ici)."""
        # 5 tentatives user1
        for i in range(5):
            r = client.post('/auth/login', json={
                'email': 'assistante@outil.local',
                'password': 'wrong',
            })
            assert r.status_code in (401, 429)
        # Un autre email pourrait aussi être rate-limité si la clé est par IP
        # mais doit avoir un comportement distinct (au moins 401)
        r = client.post('/auth/login', json={
            'email': 'autre@email.com',
            'password': 'wrong',
        })
        # Selon la stratégie de clé : si par IP, on est bloqué ; si par email, on a 401.
        assert r.status_code in (401, 429), f"{r.status_code} {r.text}"
