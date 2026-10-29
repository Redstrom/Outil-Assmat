"""
Tests unitaires pour le module notifications (SMTP, SMS, WhatsApp).
Couvre les chemins nominaux, les échecs, et le mode démo.
"""
import os
import sys
import smtplib
from unittest import mock

# Configurer l'environnement AVANT l'import du module
os.environ.setdefault('TOOL_DB_URL', 'sqlite:///:memory:')
os.environ.setdefault('TOOL_JWT_SECRET', 'test-secret')

sys.path.insert(0, 'app/backend')

import notifications


class TestSendEmailDemoMode:
    """Mode démo : SMTP non configuré, l'envoi retourne False."""

    def test_returns_false_when_smtp_not_configured(self):
        """Si host/user/password sont vides, retourne False sans tenter de connexion."""
        with mock.patch.object(notifications, 'SMTP_HOST', ''), \
             mock.patch.object(notifications, 'SMTP_USER', ''), \
             mock.patch.object(notifications, 'SMTP_PASSWORD', ''):
            result = notifications.send_email(
                to_email='test@example.com',
                subject='Test',
                html_body='<p>Hello</p>',
            )
            assert result is False

    def test_is_demo_true_when_no_config(self):
        """_is_demo() doit retourner True sans config."""
        with mock.patch.object(notifications, 'SMTP_HOST', ''), \
             mock.patch.object(notifications, 'SMS_PROVIDER', ''):
            assert notifications._is_demo() is True

    def test_is_demo_false_when_smtp_configured(self):
        """_is_demo() doit retourner False si SMTP_HOST est défini."""
        with mock.patch.object(notifications, 'SMTP_HOST', 'smtp.example.com'), \
             mock.patch.object(notifications, 'SMS_PROVIDER', ''):
            assert notifications._is_demo() is False


class TestSendEmailSuccess:
    """Chemin nominal : SMTP configuré, envoi réussi."""

    def test_sends_email_via_smtp(self):
        """Avec config, smtplib.SMTP doit être appelé et retourner True."""
        with mock.patch.object(notifications, 'SMTP_HOST', 'smtp.test.com'), \
             mock.patch.object(notifications, 'SMTP_PORT', 587), \
             mock.patch.object(notifications, 'SMTP_USER', 'user@test.com'), \
             mock.patch.object(notifications, 'SMTP_PASSWORD', 'secret'), \
             mock.patch.object(notifications, 'SMTP_FROM', 'user@test.com'), \
             mock.patch.object(notifications, 'SMTP_USE_TLS', True), \
             mock.patch('smtplib.SMTP') as mock_smtp:
            server_instance = mock_smtp.return_value.__enter__.return_value
            result = notifications.send_email(
                to_email='dest@test.com',
                subject='Sujet',
                html_body='<b>Hello</b>',
                text_body='Hello',
            )
            assert result is True
            assert server_instance.starttls.called
            assert server_instance.login.called
            assert server_instance.sendmail.called
            # Vérifier que sendmail a été appelé avec les bons args
            call_args = server_instance.sendmail.call_args
            assert call_args[0][0] == 'user@test.com'  # sender
            assert call_args[0][1] == ['dest@test.com']  # recipients
            assert 'Subject: Sujet' in call_args[0][2]  # message

    def test_with_explicit_smtp_params(self):
        """Les paramètres explicites smtp_host etc. doivent surcharger les env."""
        with mock.patch('smtplib.SMTP') as mock_smtp:
            server_instance = mock_smtp.return_value.__enter__.return_value
            result = notifications.send_email(
                to_email='d@t.com',
                subject='S',
                html_body='<p></p>',
                smtp_host='custom.smtp.com',
                smtp_port=465,
                smtp_user='custom_user',
                smtp_password='custom_pwd',
                smtp_from='custom_from@d.com',
                smtp_use_tls=False,
            )
            assert result is True
            # Vérifier que le serveur a été créé avec custom.smtp.com:465
            mock_smtp.assert_called_once_with('custom.smtp.com', 465, timeout=10)
            # starttls ne doit PAS avoir été appelé (use_tls=False)
            assert not server_instance.starttls.called


class TestSendEmailFailure:
    """Chemin d'erreur : la connexion SMTP échoue."""

    def test_returns_false_on_smtp_exception(self):
        """Si smtplib.SMTP lève une exception, retourne False."""
        with mock.patch.object(notifications, 'SMTP_HOST', 'smtp.test.com'), \
             mock.patch.object(notifications, 'SMTP_USER', 'u'), \
             mock.patch.object(notifications, 'SMTP_PASSWORD', 'p'), \
             mock.patch('smtplib.SMTP', side_effect=OSError('connection refused')):
            result = notifications.send_email(
                to_email='d@t.com',
                subject='S',
                html_body='<p></p>',
            )
            assert result is False

    def test_returns_false_on_auth_error(self):
        """Si l'authentification échoue, retourne False."""
        with mock.patch.object(notifications, 'SMTP_HOST', 'smtp.test.com'), \
             mock.patch.object(notifications, 'SMTP_USER', 'u'), \
             mock.patch.object(notifications, 'SMTP_PASSWORD', 'bad'), \
             mock.patch('smtplib.SMTP') as mock_smtp:
            server = mock_smtp.return_value.__enter__.return_value
            server.login.side_effect = smtplib.SMTPAuthenticationError(535, b'auth failed')
            result = notifications.send_email(
                to_email='d@t.com',
                subject='S',
                html_body='<p></p>',
            )
            assert result is False


class TestSendEmailAttachments:
    """Tests des pièces jointes."""

    def test_attachments_loaded_from_disk(self, tmp_path):
        """Si attachments est fourni, le fichier doit être lu et ajouté au message."""
        # Créer un fichier temporaire
        f = tmp_path / "doc.txt"
        f.write_text("content of attachment")
        with mock.patch.object(notifications, 'SMTP_HOST', 'smtp.test.com'), \
             mock.patch.object(notifications, 'SMTP_USER', 'u'), \
             mock.patch.object(notifications, 'SMTP_PASSWORD', 'p'), \
             mock.patch('smtplib.SMTP') as mock_smtp:
            server = mock_smtp.return_value.__enter__.return_value
            result = notifications.send_email(
                to_email='d@t.com',
                subject='S',
                html_body='<p></p>',
                attachments=[str(f)],
            )
            assert result is True
            # Vérifier que sendmail a été appelé (le message contient la PJ)
            assert server.sendmail.called
            msg_body = server.sendmail.call_args[0][2]
            # Le nom de fichier doit apparaître dans le message MIME
            assert 'doc.txt' in msg_body

    def test_missing_attachment_ignored(self, tmp_path):
        """Si une pièce jointe n'existe pas, on continue (warning) sans planter."""
        missing = str(tmp_path / "nope.txt")
        with mock.patch.object(notifications, 'SMTP_HOST', 'smtp.test.com'), \
             mock.patch.object(notifications, 'SMTP_USER', 'u'), \
             mock.patch.object(notifications, 'SMTP_PASSWORD', 'p'), \
             mock.patch('smtplib.SMTP') as mock_smtp:
            server = mock_smtp.return_value.__enter__.return_value
            result = notifications.send_email(
                to_email='d@t.com',
                subject='S',
                html_body='<p></p>',
                attachments=[missing],
            )
            # L'envoi doit tout de même réussir (la PJ manquante est juste ignorée)
            assert result is True


class TestSms:
    """Tests des envois SMS."""

    def test_sms_demo_mode(self):
        """En mode démo, send_sms retourne False."""
        with mock.patch.object(notifications, 'SMTP_HOST', ''), \
             mock.patch.object(notifications, 'SMS_PROVIDER', ''):
            assert notifications.send_sms('+33612345678', 'hello') is False

    def test_sms_unsupported_provider(self):
        """Si SMS_PROVIDER n'est pas dans la whitelist, retourne False."""
        with mock.patch.object(notifications, 'SMTP_HOST', 'smtp.test.com'), \
             mock.patch.object(notifications, 'SMS_PROVIDER', 'unknown_provider'):
            assert notifications.send_sms('+33612345678', 'hello') is False


class TestMask:
    """Tests du helper _mask pour masquer les numéros."""

    def test_mask_empty(self):
        assert notifications._mask(None) == '(vide)'
        assert notifications._mask('') == '(vide)'

    def test_mask_short(self):
        # <= 4 caractères : tout masqué
        assert notifications._mask('12') == '**'
        assert notifications._mask('1234') == '****'

    def test_mask_long(self):
        # > 4 caractères : 2 premières + *** + 2 dernières
        # NB : la 1re '*' est partagée avec la dernière (len - 4 étoiles au milieu)
        m = notifications._mask('12345678')
        assert m.startswith('12') and m.endswith('78') and '*' in m
        m = notifications._mask('+33612345678')
        assert m.startswith('+3') and m.endswith('78') and '*' in m
