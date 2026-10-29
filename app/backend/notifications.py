"""
Module de notifications : envoi de mots de passe / codes TOTP par mail, SMS ou WhatsApp.
Aucun envoi n'est effectué en mode démo/sans configuration.
"""

import os
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from typing import Optional, List

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SMTP_HOST = os.environ.get("TOOL_SMTP_HOST", "")
SMTP_PORT = int(os.environ.get("TOOL_SMTP_PORT", "587"))
SMTP_USER = os.environ.get("TOOL_SMTP_USER", "")
SMTP_PASSWORD = os.environ.get("TOOL_SMTP_PASSWORD", "")
SMTP_FROM = os.environ.get("TOOL_SMTP_FROM", SMTP_USER or "outil@local")
SMTP_USE_TLS = os.environ.get("TOOL_SMTP_TLS", "true").lower() != "false"

# SMS / WhatsApp (fournisseur à définir)
SMS_PROVIDER = os.environ.get("TOOL_SMS_PROVIDER", "")  # "twilio" | "whatsapp" | ""
SMS_API_KEY = os.environ.get("TOOL_SMS_API_KEY", "")
SMS_API_SECRET = os.environ.get("TOOL_SMS_API_SECRET", "")
SMS_FROM_NUMBER = os.environ.get("TOOL_SMS_FROM_NUMBER", "")
SMS_WHATSAPP_NUMBER = os.environ.get("TOOL_SMS_WHATSAPP_NUMBER", "")


# ---------------------------------------------------------------------------
# Helpers génériques
# ---------------------------------------------------------------------------

def _is_demo() -> bool:
    return not SMTP_HOST and not SMS_PROVIDER


def _mask(value: Optional[str]) -> str:
    if not value:
        return "(vide)"
    if len(value) <= 4:
        return "*" * len(value)
    return value[:2] + "*" * (len(value) - 4) + value[-2:]


# ---------------------------------------------------------------------------
# Mail
# ---------------------------------------------------------------------------

def send_email(to_email: str, subject: str, html_body: str, text_body: Optional[str] = None, attachments: Optional[List[str]] = None, *, smtp_host: Optional[str] = None, smtp_port: Optional[int] = None, smtp_user: Optional[str] = None, smtp_password: Optional[str] = None, smtp_from: Optional[str] = None, smtp_use_tls: Optional[bool] = None) -> bool:
    """Envoie un mail via SMTP. Retourne True si envoyé, False sinon."""
    host = smtp_host or SMTP_HOST
    port = int(smtp_port or SMTP_PORT)
    user = smtp_user or SMTP_USER
    password = smtp_password or SMTP_PASSWORD
    sender = smtp_from or SMTP_FROM
    use_tls = smtp_use_tls if smtp_use_tls is not None else SMTP_USE_TLS

    if not all([host, user, password]):
        logger.warning("[NOTIF] SMTP non configuré.")
        return False
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = to_email
    if text_body:
        msg.attach(MIMEText(text_body, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))
    if attachments:
        for path in attachments:
            try:
                with open(path, "rb") as f:
                    part = MIMEBase("application", "octet-stream")
                    part.set_payload(f.read())
                encoders.encode_base64(part)
                part.add_header("Content-Disposition", "attachment", filename=os.path.basename(path))
                msg.attach(part)
            except Exception as exc:
                logger.warning("[NOTIF] Pièce jointe ignorée (%s) : %s", path, exc)
    try:
        with smtplib.SMTP(host, port, timeout=10) as server:
            if use_tls:
                server.starttls()
            server.login(user, password)
            server.sendmail(sender, [to_email], msg.as_string())
        logger.info("[NOTIF] Mail envoyé à %s : %s", to_email, subject)
        return True
    except Exception as exc:  # pragma: no cover - réseau
        logger.error("[NOTIF] àchec envoi mail à %s : %s", to_email, exc)
        return False


# ---------------------------------------------------------------------------
# SMS / WhatsApp
# ---------------------------------------------------------------------------

def send_sms(to_number: str, message: str) -> bool:
    """Envoie un SMS via le fournisseur configuré."""
    if _is_demo():
        logger.warning("[NOTIF] SMS non envoyé (démo) : destinataire=%s", _mask(to_number))
        return False
    if SMS_PROVIDER == "twilio":
        return _send_twilio_sms(to_number, message)
    logger.warning("[NOTIF] Fournisseur SMS non supporté : %s", SMS_PROVIDER)
    return False


def send_whatsapp(to_number: str, message: str) -> bool:
    """Envoie un message WhatsApp via le fournisseur configuré."""
    if _is_demo():
        logger.warning("[NOTIF] WhatsApp non envoyé (démo) : destinataire=%s", _mask(to_number))
        return False
    if SMS_PROVIDER == "whatsapp":
        return _send_whatsapp_message(to_number, message)
    logger.warning("[NOTIF] Fournisseur WhatsApp non supporté : %s", SMS_PROVIDER)
    return False


def _send_twilio_sms(to_number: str, message: str) -> bool:
    try:
        from twilio.rest import Client
        client = Client(SMS_API_KEY, SMS_API_SECRET)
        client.messages.create(body=message, from_=SMS_FROM_NUMBER, to=to_number)
        logger.info("[NOTIF] SMS Twilio envoyé à %s", _mask(to_number))
        return True
    except Exception as exc:  # pragma: no cover - réseau
        logger.error("[NOTIF] àchec SMS Twilio : %s", exc)
        return False


def _send_whatsapp_message(to_number: str, message: str) -> bool:
    # Placeholder : intégrer ici l'API WhatsApp Business / Twilio WhatsApp
    logger.warning("[NOTIF] WhatsApp non implémenté.")
    return False
