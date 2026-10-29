"""
Module d'authentification et sécurité pour l'outil d'accueil
- Hashing de passwords avec bcrypt
- JWT tokens
- Gestion des comptes utilisateurs
"""

import bcrypt
import jwt
import os
import secrets
import datetime
from typing import Optional
from pydantic import BaseModel

# Configuration JWT
JWT_ALGORITHM = "HS256"
JWT_EXPIRATION_HOURS = 24

def _load_or_create_secret() -> str:
    """
    Clé JWT externalisée :
    1. Variable d'environnement TOOL_JWT_SECRET (priorité, utilisée par les tests)
    2. Sinon, fichier local .jwt_secret dans le dossier de données (généré une fois)
    """
    env_secret = os.environ.get("TOOL_JWT_SECRET")
    if env_secret:
        return env_secret
    try:
        from config import get_base_dir
        secret_file = get_base_dir() / ".jwt_secret"
        if secret_file.exists():
            return secret_file.read_text().strip()
        secret = secrets.token_urlsafe(64)
        secret_file.write_text(secret)
        return secret
    except Exception:
        return "tool-dev-fallback-key"  # Ne jamais utiliser cette clé en production

JWT_SECRET_KEY = _load_or_create_secret()

# Configuration passwords
PASSWORD_MIN_LENGTH = 8
TEMP_PASSWORD_LENGTH = 12
ACCOUNT_LOCK_THRESHOLD = 5  # Nombre de tentatives avant blocage
ACCOUNT_LOCK_DURATION_MINUTES = 30
# Rounds bcrypt (12 en production, réduit à 4 par les tests via TOOL_BCRYPT_ROUNDS)
BCRYPT_ROUNDS = int(os.environ.get("TOOL_BCRYPT_ROUNDS", "12"))

# --- MODéLES PYDANTIC ---

class LoginRequest(BaseModel):
    email: str
    password: str
    totp_code: Optional[str] = None

class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    role: str
    family_id: Optional[str] = None

class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str

class ResetPasswordRequest(BaseModel):
    email: str

class ResetPasswordResponse(BaseModel):
    message: str
    temp_password: str  # à afficher UNE FOIS, pas à envoyer en clair par email

class TokenData(BaseModel):
    user_id: str
    email: str
    role: str
    exp: datetime.datetime
    family_id: Optional[str] = None

# --- FONCTIONS UTILITAIRES ---

def hash_password(password: str) -> str:
    """Hash un password avec bcrypt"""
    if not password or len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(f"Le mot de passe doit contenir au moins {PASSWORD_MIN_LENGTH} caractères")
    salt = bcrypt.gensalt(rounds=BCRYPT_ROUNDS)
    return bcrypt.hashpw(password.encode('utf-8'), salt).decode('utf-8')

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Vérifie un password contre son hash bcrypt"""
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))

def generate_temp_password() -> str:
    """Génère un mot de passe temporaire aléatoire sécurisé (maj, min, chiffres, symboles)."""
    import string
    alphabet = string.ascii_letters + string.digits + string.punctuation
    while True:
        pwd = ''.join(secrets.choice(alphabet) for _ in range(TEMP_PASSWORD_LENGTH))
        if (any(c.islower() for c in pwd) and any(c.isupper() for c in pwd)
                and any(c.isdigit() for c in pwd) and any(c in string.punctuation for c in pwd)):
            return pwd

def create_access_token(
    user_id: str,
    email: str,
    role: str,
    family_id: Optional[str] = None,
    expires_hours: Optional[int] = None,
) -> str:
    """Crée un JWT token pour l'utilisateur (family_id optionnel, ex. token « Vision parent »)."""
    payload = {
        'user_id': user_id,
        'email': email,
        'role': role,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(hours=expires_hours or JWT_EXPIRATION_HOURS),
        'iat': datetime.datetime.utcnow()
    }
    if family_id:
        payload['family_id'] = family_id
    token = jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return token

def verify_token(token: str) -> Optional[TokenData]:
    """Vérifie et décode un JWT token"""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        user_id = payload.get('user_id')
        email = payload.get('email')
        role = payload.get('role')
        
        if user_id is None or email is None or role is None:
            return None
        
        return TokenData(
            user_id=user_id,
            email=email,
            role=role,
            exp=datetime.datetime.fromtimestamp(payload.get('exp')),
            family_id=payload.get('family_id')
        )
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

def is_password_expired(user) -> bool:
    """Vérifie si le password d'un utilisateur a expiré"""
    if user.password_change_deadline is None:
        return False
    return datetime.datetime.utcnow() > user.password_change_deadline

def is_account_locked(user) -> bool:
    """Vérifie si un compte est verrouillé (après X tentatives échouées)"""
    if user.status == 'blocked':
        return True
    
    if user.failed_login_attempts >= ACCOUNT_LOCK_THRESHOLD:
        # Vérifier si le délai de verrouillage a expiré
        if user.last_failed_login:
            lock_expiry = user.last_failed_login + datetime.timedelta(minutes=ACCOUNT_LOCK_DURATION_MINUTES)
            if datetime.datetime.utcnow() < lock_expiry:
                return True
            else:
                # Le verrouillage a expiré, réinitialiser
                user.failed_login_attempts = 0
                user.last_failed_login = None
    
    return False

def increment_failed_login(user):
    """Incrémente le compteur d'échecs de connexion"""
    user.failed_login_attempts += 1
    user.last_failed_login = datetime.datetime.utcnow()
    if user.failed_login_attempts >= ACCOUNT_LOCK_THRESHOLD:
        user.status = 'blocked'

def reset_failed_login(user):
    """Réinitialise le compteur d'échecs de connexion après une connexion réussie"""
    user.failed_login_attempts = 0
    user.last_failed_login = None
    user.last_login = datetime.datetime.utcnow()
