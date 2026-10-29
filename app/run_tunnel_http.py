# -*- coding: utf-8 -*-
"""Démarre l'outil en HTTP local (127.0.0.1:8090) pour un tunnel de partage
de démonstration (Cloudflare/ngrok). N'écoute QUE sur la boucle locale :
le tunnel publie l'URL publique, le serveur lui-même n'est pas exposé."""

import os
import sys
from pathlib import Path

PORT = int(os.environ.get("TOOL_TUNNEL_PORT", "8090"))


def close_previous_instances():
    """Ferme proprement toute instance précédente de ce script (via le port).

    Identique à run_local_https.py : une ancienne instance restée en vie
    continue d'occuper le port et de servir d'anciennes pages. On la ferme
    avec taskkill /T (arbre complet, inclut le worker uvicorn) sauf soi-même."""
    import subprocess

    me = os.getpid()
    try:
        netstat = subprocess.run(
            ["netstat", "-ano"], capture_output=True, text=True,
            errors="replace", timeout=20,
        ).stdout or ""
    except Exception:
        return
    killed = set()
    marker = f":{PORT}"
    for line in netstat.splitlines():
        parts = line.split()
        if len(parts) < 5 or "LISTENING" not in line.upper():
            continue
        addr = parts[1]
        if marker not in addr:
            continue
        pid = parts[-1]
        if not pid.isdigit() or int(pid) == me or pid in killed:
            continue
        subprocess.run(
            ["taskkill", "/PID", pid, "/T", "/F"],
            capture_output=True, text=True, errors="replace", timeout=20,
        )
        killed.add(pid)
        print(f"Ancienne instance du tunnel fermée (PID {pid}).")


def main():
    print("=" * 60)
    print("   MON OUTIL D'ACCUEIL - HTTP LOCAL POUR TUNNEL DE DàMO")
    print("=" * 60)
    print(f"   àcoute sur http://127.0.0.1:{PORT} (réservé au tunnel).")
    print("   Lancez le tunnel : cloudflared tunnel --url http://127.0.0.1:8090")
    print("=" * 60)

    current_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.join(current_dir, "backend")
    sys.path.insert(0, backend_dir)

    import socket
    close_previous_instances()
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        probe.bind(("127.0.0.1", PORT))
    except OSError:
        print(f"\n[ERREUR] Le port {PORT} est déjà utilisé.")
        print("Une autre instance écoute déjà sur ce port (peut-être le réseau local 8443).")
        input("Appuyez sur Entrée pour fermer cette fenêtre...")
        sys.exit(1)
    finally:
        probe.close()

    import uvicorn
    try:
        uvicorn.run(
            "main:app",
            host="127.0.0.1",
            port=PORT,
            app_dir=backend_dir,
        )
    except OSError as e:
        print(f"\n[ERREUR] Au démarrage du serveur : {e}")
        input("Appuyez sur Entrée pour fermer cette fenêtre...")
        sys.exit(1)


if __name__ == "__main__":
    main()
