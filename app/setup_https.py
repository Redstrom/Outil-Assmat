# -*- coding: utf-8 -*-
"""Génère une CA locale + certificat serveur pour servir l'outil en HTTPS
sur le réseau local (test depuis un téléphone). Réutilise la CA existante et
réémet le certificat serveur si l'adresse IP locale a changé."""

import ipaddress
import os
import socket
from datetime import datetime, timedelta, timezone
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

CERT_DIR = Path(__file__).resolve().parent / "certs"
CA_CERT = CERT_DIR / "ca.pem"
CA_KEY = CERT_DIR / "ca.key"
SERVER_CERT = CERT_DIR / "server.pem"
SERVER_KEY = CERT_DIR / "server.key"

CN_SERVER = "outil-local"
CA_NAME = "Mon Outil d'Accueil Local CA"


def lan_ips():
    """IPs IPv4 privées de cette machine (celles utiles au réseau local)."""
    ips = set()
    try:
        _, _, aliases = socket.gethostbyname_ex(socket.gethostname())
        for ip in aliases:
            try:
                addr = ipaddress.ip_address(ip)
                if addr.version == 4 and addr.is_private:
                    ips.add(ip)
            except ValueError:
                pass
    except Exception:
        pass
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ips.add(s.getsockname()[0])
        s.close()
    except Exception:
        pass
    return sorted(ips)


def _key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


def _issuer_for_ca(ca_key, ca_cert, now):
    return (
        x509.CertificateBuilder()
        .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, CA_NAME)]))
        .issuer_name(ca_cert.subject)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=3650))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .add_extension(
            x509.SubjectAlternativeName([x509.DNSName(CN_SERVER)]),
            critical=False,
        )
        .sign(ca_key, hashes.SHA256())
    )


def ensure_certs():
    """Crée les certificats s'ils manquent, ou réémet le certificat serveur
    si les IPs locales ont changé. Renvoie (cert, key, ips)."""
    ips = lan_ips()
    if not ips:
        raise RuntimeError("Aucune adresse IP locale détectée")
    CERT_DIR.mkdir(exist_ok=True)

    if not (CA_CERT.exists() and CA_KEY.exists()):
        ca_key = _key()
        ca_cert = (
            x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, CA_NAME)]))
            .issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, CA_NAME)]))
            .public_key(ca_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(datetime.now(timezone.utc) - timedelta(minutes=5))
            .not_valid_after(datetime.now(timezone.utc) + timedelta(days=3650))
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(ca_key, hashes.SHA256())
        )
        CA_CERT.write_bytes(ca_cert.public_bytes(serialization.Encoding.PEM))
        CA_KEY.write_bytes(
            ca_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )

    ca_cert = x509.load_pem_x509_certificate(CA_CERT.read_bytes())
    ca_key = serialization.load_pem_private_key(CA_KEY.read_bytes(), password=None)

    renew = False
    if not (SERVER_CERT.exists() and SERVER_KEY.exists()):
        renew = True
    else:
        try:
            existing = x509.load_pem_x509_certificate(SERVER_CERT.read_bytes())
            existing_ips = {ip.value for ip in existing.extensions.get_extension_for_class(
                x509.SubjectAlternativeName).value.get_values_for_type(x509.IPAddress)}
            if set(ips) != existing_ips:
                renew = True
        except Exception:
            renew = True

    if renew:
        server_key = _key()
        now = datetime.now(timezone.utc)
        san = [x509.DNSName(CN_SERVER)] + [x509.IPAddress(ipaddress.ip_address(ip)) for ip in ips]
        server_cert = (
            x509.CertificateBuilder()
            .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, CN_SERVER)]))
            .issuer_name(ca_cert.subject)
            .public_key(server_key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=5))
            .not_valid_after(now + timedelta(days=825))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.SubjectAlternativeName(san), critical=False)
            .sign(ca_key, hashes.SHA256())
        )
        SERVER_CERT.write_bytes(server_cert.public_bytes(serialization.Encoding.PEM))
        SERVER_KEY.write_bytes(
            server_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )

    return SERVER_CERT, SERVER_KEY, ips


if __name__ == "__main__":
    cert, key, ips = ensure_certs()
    print("Certificats HTTPS prêts :")
    for ip in ips:
        print(f"  https://{ip}:8443")
    print(f"\nFichiers : {CERT_DIR}")
