# -*- coding: utf-8 -*-
"""Démarre l'outil en HTTPS local (0.0.0.0:8443), pour tester depuis
un téléphone sur le même Wi-Fi. Trafic chiffré TLS ; accès restreint au
réseau local par le pare-feu."""

import os
import sys
import threading
import time
from pathlib import Path

import setup_https

PORT = int(os.environ.get("TOOL_HTTPS_PORT", "8443"))
HOST = os.environ.get("TOOL_HTTPS_HOST", "0.0.0.0")


def close_previous_instances():
    """Ferme proprement toute instance précédente de l'outil (ce script).

    Une ancienne instance restée en vie (fenêtre console, process zombie de
    l'ancienne version) continue d'occuper le port et de servir d'anciennes
    pages : le navigateur affiche alors un « chargement » sans fin ou des
    comportements incohérents. On la ferme avec taskkill /T (arbre complet,
    inclut le worker uvicorn) sauf le processus courant."""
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
        # Ligne d'écoute "TCP 0.0.0.0:8443 0.0.0.0:0 LISTENING <pid>"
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
        print(f"Ancienne instance de l'outil fermée (PID {pid}).")


def main():
    print("=" * 60)
    print("   MON OUTIL D'ACCUEIL - HTTPS LOCAL (test depuis un téléphone)")
    print("=" * 60)

    cert, key, ips = setup_https.ensure_certs()
    if not ips:
        print("\n[ERREUR] Aucune adresse IP locale détectée.")
        sys.exit(1)

    print("\nPour tester depuis votre téléphone (même Wi-Fi), ouvrez :")
    for ip in ips:
        print(f"   https://{ip}:{PORT}")
    print("\nPensez à installer la CA (certs/ca.pem) sur le téléphone")
    print("pour éviter l'avertissement de certificat.")

    current_dir = os.path.dirname(os.path.abspath(__file__))
    backend_dir = os.path.join(current_dir, "backend")
    sys.path.insert(0, backend_dir)

    def open_browser():
        time.sleep(2.0)
        print(f"\nOuverture locale : https://localhost:{PORT}")
        import webbrowser
        webbrowser.open(f"https://localhost:{PORT}")

    threading.Thread(target=open_browser, daemon=True).start()

    # Vérification du port : si une autre instance occupe déjà le port, la fermer
    # d'abord (ancienne version qui continue de répondre = comportements incohérents
    # et pages qui semblent bloquées), puis relancer proprement.
    import socket
    close_previous_instances()
    probe = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        probe.bind((HOST, PORT))
    except OSError:
        print(f"\n[ERREUR] Le port {PORT} est déjà utilisé.")
        print("Une autre instance de l'outil est probablement déjà lancée (peut-être une ancienne version).")
        print("Fermez TOUTES les fenêtres de l'outil (ou redémarrez le PC), puis relancez Demarrer_outil.bat")
        input("Appuyez sur Entrée pour fermer cette fenêtre...")
        sys.exit(1)
    finally:
        probe.close()

    import uvicorn
    print(f"[Lanceur] Mode rechargement auto: ON (reload=True, dossier {backend_dir})")
    print(f"[Lanceur] Toute modification d'un .py de ce dossier déclenchera un redémarrage du worker.")
    try:
        # Rechargement automatique : uvicorn --reload surveille les .py du
        # backend et relance le worker quand un fichier change. Le port est
        # libéré au préalable par close_previous_instances() pour éviter
        # les conflits avec une ancienne instance.
        uvicorn.run(
            "main:app",
            host=HOST,
            port=PORT,
            reload=True,
            reload_dirs=[backend_dir],
            app_dir=backend_dir,
            ssl_certfile=str(cert),
            ssl_keyfile=str(key),
        )
    except OSError as e:
        print(f"\n[ERREUR] Au démarrage du serveur : {e}")
        input("Appuyez sur Entrée pour fermer cette fenêtre...")
        sys.exit(1)


if __name__ == "__main__":
    main()
