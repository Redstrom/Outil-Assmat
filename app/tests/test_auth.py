"""
Tests d'authentification : login, token, blocage de compte, rate limiting.

Comment rejouer : `python -m pytest app/tests/test_auth.py -v`
"""
from conftest import login


def test_login_admin_success(client):
    """Login admin success.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    headers, data = login(client, "assistante@outil.local", "admin123")
    assert data["role"] == "admin"
    assert data["email"] == "assistante@outil.local"
    assert data["family_id"] is None
    assert data["token_type"] == "bearer"


def test_login_parent_success(client):
    """Login parent success.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    _, data = login(client, "jean.martin@example.com", "TempPass123!")
    assert data["role"] == "parent"
    assert data["family_id"] is not None


def test_login_wrong_password(client):
    """Login wrong password.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    response = client.post("/auth/login", json={"email": "assistante@outil.local", "password": "mauvais-mdp"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Email ou mot de passe invalide"


def test_login_unknown_email(client):
    """Login unknown email.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    response = client.post("/auth/login", json={"email": "inconnu@example.com", "password": "motdepasse"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Email ou mot de passe invalide"


def test_login_invalid_body(client):
    """Login invalid body.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    response = client.post("/auth/login", json={"email": "x"})
    assert response.status_code == 422


def test_protected_endpoint_requires_token(client):
    """Protected endpoint requires token.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    response = client.get("/api/dashboard")
    assert response.status_code == 401


def test_invalid_token_rejected(client):
    """Invalid token rejected.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    response = client.get("/api/dashboard", headers={"Authorization": "Bearer token-fake"})
    assert response.status_code == 401


def test_bad_auth_scheme_rejected(client):
    """Bad auth scheme rejected.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    response = client.get("/api/dashboard", headers={"Authorization": "Basic abc123"})
    assert response.status_code == 401


def test_account_locked_after_5_failures(client):
    """Account locked after 5 failures.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    email = "assistante@outil.local"
    for _ in range(5):
        client.post("/auth/login", json={"email": email, "password": "mauvais-mdp"})
    # Le 5e échec a bloqué le compte ; le rate limiter est vidé pour tester le verrouillage
    from main import rate_limiter
    rate_limiter.attempts.clear()
    response = client.post("/auth/login", json={"email": email, "password": "admin123"})
    assert response.status_code == 403


def test_rate_limiting_blocks_repeated_attempts(client):
    """Rate limiting blocks repeated attempts.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    from main import rate_limiter
    email = "assistante@outil.local"
    for _ in range(5):
        client.post("/auth/login", json={"email": email, "password": "mauvais-mdp"})
    rate_limiter.attempts.clear()
    # Rejouer 5 tentatives (le blocage du compte n'empêche pas le rate limit)
    statuses = []
    for _ in range(5):
        r = client.post("/auth/login", json={"email": "inconnu2@example.com", "password": "x"})
        statuses.append(r.status_code)
    response = client.post("/auth/login", json={"email": "inconnu2@example.com", "password": "x"})
    assert response.status_code == 429


def test_account_me_returns_user_info(client, admin_headers):
    """Account me returns user info.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    response = client.get("/api/account/me", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "assistante@outil.local"
    assert data["role"] == "admin"
    assert "totp_enabled" in data
    assert data["totp_enabled"] is False


def test_change_password_flow(client):
    """Change password flow.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    headers, _ = login(client, "jean.martin@example.com", "TempPass123!")
    response = client.post(
        "/api/account/change-password",
        json={"old_password": "TempPass123!", "new_password": "NouveauMdp123!"},
        headers=headers,
    )
    assert response.status_code == 200

    # L'ancien password ne fonctionne plus, le nouveau oui
    old = client.post("/auth/login", json={"email": "jean.martin@example.com", "password": "TempPass123!"})
    assert old.status_code == 401
    new = client.post("/auth/login", json={"email": "jean.martin@example.com", "password": "NouveauMdp123!"})
    assert new.status_code == 200


def test_reset_password_admin_only(client, admin_headers, parent1_headers):
    """Reset password admin only.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    response = client.post("/api/account/reset-password?email=jean.martin@example.com", headers=parent1_headers)
    assert response.status_code == 403
    response = client.post("/api/account/reset-password?email=jean.martin@example.com", headers=admin_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["temp_password"]


def test_totp_enable_flow(client, admin_headers):
    """Totp enable flow.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    r = client.post("/api/account/totp/enable", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "secret" in data
    assert "uri" in data
    import pyotp
    totp = pyotp.TOTP(data["secret"])
    code = totp.now()
    r2 = client.post("/api/account/totp/verify", json={"code": code}, headers=admin_headers)
    assert r2.status_code == 200
    assert r2.json()["message"] == "2FA activée"


def test_totp_login_blocked_without_code(client):
    """Totp login blocked without code.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    import pyotp
    secret = pyotp.random_base32()
    from database import get_session
    db = get_session()
    try:
        user = db.query(__import__('database', fromlist=['User']).User).filter_by(email="assistante@outil.local").first()
        user.totp_secret = secret
        user.totp_enabled = True
        db.commit()
    finally:
        db.close()
    r = client.post("/auth/login", json={"email": "assistante@outil.local", "password": "admin123"})
    assert r.status_code == 403
    assert "TOTP" in r.json()["detail"]


def test_totp_login_with_code_succeeds_and_wrong_code_rejected(client):
    """Totp login with code succeeds and wrong code rejected.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    import pyotp
    secret = pyotp.random_base32()
    from database import get_session
    db = get_session()
    try:
        user = db.query(__import__('database', fromlist=['User']).User).filter_by(email="assistante@outil.local").first()
        user.totp_secret = secret
        user.totp_enabled = True
        db.commit()
    finally:
        db.close()

    totp = pyotp.TOTP(secret)

    # Code erroné => 401 « Code TOTP invalide »
    r = client.post("/auth/login", json={
        "email": "assistante@outil.local", "password": "admin123", "totp_code": "000000"})
    assert r.status_code == 401

    # Code correct => 200 + access_token
    r = client.post("/auth/login", json={
        "email": "assistante@outil.local", "password": "admin123", "totp_code": totp.now()})
    assert r.status_code == 200
    assert r.json()["access_token"]


def test_totp_enable_reuses_secret_on_reclick(client, admin_headers):
    """Totp enable reuses secret on reclick.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    """Un re-clic « Activer la 2FA » ne doit PAS réinitialiser le secret déjà scanné :
    sinon le code de l'application de l'utilisateur ne correspond plus (TOTP invalide)."""
    import pyotp
    r1 = client.post("/api/account/totp/enable", headers=admin_headers)
    assert r1.status_code == 200
    secret1 = r1.json()["secret"]
    # l'utilisateur « scanne » le secret, puis reclique par erreur sur Activer
    r2 = client.post("/api/account/totp/enable", headers=admin_headers)
    assert r2.status_code == 200
    assert r2.json()["secret"] == secret1, "Le re-clic ne doit pas changer le secret scanné"

    # le code scanné fonctionne donc toujours pour activer
    totp = pyotp.TOTP(secret1)
    rv = client.post("/api/account/totp/verify", json={"code": totp.now()}, headers=admin_headers)
    assert rv.status_code == 200


def test_totp_login_tolerates_small_clock_skew(client):
    """Totp login tolerates small clock skew.
    Taper dans un terminal : python -m pytest app/tests/test_auth.py -v"""
    """La tolérance d'horloge (±1 pas de 30 s) évite les « TOTP invalide » dus à une
    petite dérive d'horloge du téléphone : un code d'un pas précédent reste accepté."""
    import pyotp, time
    secret = pyotp.random_base32()
    from database import get_session
    db = get_session()
    try:
        user = db.query(__import__('database', fromlist=['User']).User).filter_by(email="assistante@outil.local").first()
        user.totp_secret = secret
        user.totp_enabled = True
        db.commit()
    finally:
        db.close()
    totp = pyotp.TOTP(secret)
    # code du pas précédent (30 s avant) �—�€ rejeté sans tolérance, accepté avec notre helper
    prev_code = totp.at(int(time.time()) - 30)
    r = client.post("/auth/login", json={
        "email": "assistante@outil.local", "password": "admin123", "totp_code": prev_code})
    assert r.status_code == 200
    assert r.json()["access_token"]
