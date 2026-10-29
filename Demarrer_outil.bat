@echo off
title Mon outil d'accueil - Lanceur
if "%1"=="parefeu-admin" goto parefeu_admin
echo ====================================================
echo           MON OUTIL D'ACCUEIL - LANCEUR
echo ====================================================
echo.
echo   Demarrage de l'outil (ordinateur et telephone)
echo   Adresse : https://localhost:8443
echo.

:: Verifier si Python est present
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERREUR] Python n'est pas installe ou n'est pas dans votre PATH.
    pause
    exit /b
)

cd /d "%~dp0app"
python run_local_https.py
if %errorlevel% neq 0 (
    echo.
    echo [ERREUR] Le serveur s'est arrete de maniere inattendue.
    pause
)
exit /b

:parefeu
:: Reglage unique du pare-feu : se relance en administrateur (boite UAC) si besoin.
:: A lancer manuellement si besoin : Demarrer_outil.bat parefeu
>nul 2>&1 net session
if %errorlevel% neq 0 (
    echo Demande des droits administrateur...
    powershell -Command "Start-Process -FilePath '%~f0' -ArgumentList 'parefeu-admin' -Verb RunAs"
    exit /b
)
:parefeu_admin
netsh advfirewall firewall delete rule name="Mon outil d'accueil HTTPS local (LAN)" >nul 2>&1
netsh advfirewall firewall add rule name="Mon outil d'accueil HTTPS local (LAN)" dir=in action=allow protocol=TCP localport=8443 profile=private remoteip=localsubnet
echo.
echo Regle pare-feu creee : port TCP 8443 - profil Prive - sous-reseau local uniquement.
echo L'adresse reste inaccessible depuis internet (aucune redirection de port).
pause
exit /b
