@echo off
REM ============================================================
REM  DEMO A DISTANCE - tunnel Cloudflare (trycloudflare.com)
REM  Montre l'outil a des professionnels sur Internet, sans
REM  toucher a la box et sans certificat errone.
REM
REM  Attention : l'URL publique est TEMPORAIRE et CHANGE a chaque
REM  lancement. Donner donc l'URL affichee ci-dessous.
REM  Le serveur lui-meme n'ecoute QUE sur 127.0.0.1 (securise).
REM ============================================================
setlocal

set "CFLD=C:\Program Files (x86)\cloudflared\cloudflared.exe"
set "PORT=8090"

if not exist "%CFLD%" (
  echo [ERREUR] cloudflared introuvable.
  echo Installez-le :  winget install --id Cloudflare.cloudflared
  pause
  exit /b 1
)

echo ============================================================
echo  MON OUTIL D'ACCUEIL - DEMO A DISTANCE (Cloudflare Tunnel)
echo ============================================================
echo.
echo  Etape 1: demarrage du serveur local HTTP sur 127.0.0.1:%PORT%
echo  Etape 2: demarrage du tunnel... l'URL publique s'affichera.
echo.
echo  IMPORTANT : cette URL est TEMPORAIRE. Elle change a chaque
echo  lancement. Copiez-la et envoyez-la aux professionnels.
echo.
echo  Arret : fermez ces fenetres. Pensez a arreter le tunnel.
echo.

REM Lancer le serveur HTTP local en arriere-plan
start "Outil HTTP tunnel" cmd /k "cd /d %~dp0app && python run_tunnel_http.py"

REM Petite pause pour laisser le serveur demarrer
timeout /t 3 /nobreak >nul

REM Lancer le tunnel Cloudflare
"%CFLD%" tunnel --url http://127.0.0.1:%PORT%

echo.
echo Tunnel arrete. Fermez aussi la fenetre du serveur HTTP.
pause
