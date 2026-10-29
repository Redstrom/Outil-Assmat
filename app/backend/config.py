import os
import sys
from pathlib import Path

def get_base_dir() -> Path:
    """
    Détecte dynamiquement le dossier de sauvegarde.
    Cherche en priorité le dossier OneDrive de l'utilisateur Windows actif.
    Si non trouvé (ou si on n'est pas sous Windows), utilise un dossier local dans le projet.
    """
    # 1. Vérification des variables d'environnement OneDrive standard
    onedrive_env = os.environ.get("ONEDRIVE") or os.environ.get("ONEDRIVECONSUMER")
    if onedrive_env:
        path = Path(onedrive_env) / "Tool"
        try:
            path.mkdir(parents=True, exist_ok=True)
            return path
        except Exception:
            pass

    # 2. Alternative : Chemin par défaut de OneDrive dans le dossier utilisateur
    user_profile = os.environ.get("USERPROFILE") or os.path.expanduser("~")
    if user_profile:
        path = Path(user_profile) / "OneDrive" / "Tool"
        try:
            path.mkdir(parents=True, exist_ok=True)
            return path
        except Exception:
            pass

    # 3. Repli (Fallback) : Dossier local data dans l'arborescence du projet
    fallback_path = Path(__file__).parent.parent / "data"
    fallback_path.mkdir(parents=True, exist_ok=True)
    return fallback_path

def get_sqlite_db_url() -> str:
    """
    Génère l'URL de connexion SQLAlchemy pour la base SQLite locale.
    La variable d'environnement TOOL_DB_URL permet de rediriger vers une
    base de test (tests automatisés, environnement CI).
    """
    url_override = os.environ.get("TOOL_DB_URL")
    if url_override:
        return url_override
    db_path = get_base_dir() / "tool.db"
    # Utilisation de absolute() pour garantir la compatibilité multi-plateforme
    return f"sqlite:///{db_path.absolute()}"

def get_uploads_dir() -> Path:
    """
    Dossier de stockage pour les documents chiffrés.
    """
    uploads_path = get_base_dir() / "uploads"
    uploads_path.mkdir(parents=True, exist_ok=True)
    return uploads_path
