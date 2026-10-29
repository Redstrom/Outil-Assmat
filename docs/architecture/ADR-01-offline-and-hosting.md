# ADR 01 : Architecture Hors-ligne (Local-First) et Stratégie d'Hébergement Sécurisé

## Statut
Proposé / Validé par l'utilisateur

## Contexte
L'utilisateur souhaite cibler en priorité une **version hors-ligne (local-first)** de l'outil dans un premier temps. La partie hébergement pour l'accès aux parents et les détails de déploiement sécurisé seront traités ultérieurement.

---

## 1. Choix Technologiques pour la Version Hors-ligne (Local-First)

Pour permettre un fonctionnement 100% local, autonome et sans connexion internet tout en facilitant une migration future transparente vers le web, nous adoptons l'architecture suivante :

1.  **Base de données locale : SQLite dans le dossier OneDrive**
    *   *Pourquoi :* SQLite stocke toutes les données dans un unique fichier local (ex: `tool.db`). Pour éviter tout frais d'hébergement ou de serveur tout en garantissant une sauvegarde automatique et sécurisée, le fichier de base de données SQLite (ainsi que les fichiers stockés) seront placés directement dans votre dossier local OneDrive synchronisé (ex: `C:\Users\Redstrom\OneDrive\Tool\`).
    *   *Bénéfice :* Vos données sont sauvegardées en continu et gratuitement sur votre cloud Microsoft OneDrive personnel, sans aucun coût d'infrastructure.
    *   *Transition future :* L'ORM (SQLAlchemy) permettra de basculer vers PostgreSQL en modifiant simplement une variable d'environnement le jour où l'accès en ligne des parents sera activé.
2.  **Moteur Backend : FastAPI (Python 3)**
    *   *Pourquoi :* Léger, s'exécute localement très facilement (`uvicorn`), et fournit une API REST documentée (OpenAPI/Swagger) qui servira aussi bien pour l'application locale que pour le futur serveur en ligne.
3.  **Interface Frontend : React (PWA - Progressive Web App)**
    *   *Pourquoi :* Une PWA peut être installée localement sur PC, tablette ou mobile. Elle s'exécute directement dans le navigateur en mode déconnecté grâce aux Service Workers et au cache local.
4.  **Chiffrement Local :**
    *   Les documents sensibles (contrats, fiches de présence) seront chiffrés localement sur le disque de la machine avant d'être ouverts, garantissant qu'un vol du PC ou du disque dur ne révèle pas les données des enfants sans la clé d'application (dérivée du mot de passe maître par Argon2id).

---

## 2. Recommandations d'Hébergement et Sécurité (Pour la phase future)

Lorsque le moment sera venu d'ouvrir l'accès aux parents et d'héberger le logiciel en ligne, voici la stratégie recommandée pour maximiser la sécurité et la confidentialité :

### A. Où héberger ? (Solutions recommandées)
1.  **Hébergeur Cloud Souverain (ex: OVHcloud, Scaleway, Infomaniak)**
    *   *Pourquoi :* Les données de santé (allergies) et les documents administratifs de mineurs sont soumis au RGPD de manière très stricte. Choisir un hébergeur français ou européen garantit qu'aucune loi extraterritoriale (comme le Cloud Act américain) ne permet d'accéder à vos données.
    *   *Type d'hébergement :* Un petit serveur privé virtuel (VPS) sécurisé (environ 5��€š�/mois) ou une instance de conteneurs (Docker) managée.
2.  **Auto-hébergement sécurisé (ex: sur un NAS Synology ou Raspberry Pi à la maison)**
    *   Possible uniquement si vous maîtrisez la sécurité de votre réseau domestique et possédez une IP fixe avec nom de domaine.

### B. Comment sécuriser l'accès ?
1.  **HTTPS / TLS obligatoire :** Certificat SSL gratuit via Let's Encrypt pour chiffrer toutes les communications entre le mobile de la nounou, le téléphone du parent et le serveur.
2.  **Double Facteur (MFA/TOTP) :** Obligatoire pour le compte de l'assistante maternelle (via Google Authenticator ou FreeOTP) afin d'interdire l'accès aux données même si un mot de passe est compromis.
3.  **Isolation des fichiers (OneDrive chiffré ou S3 chiffré) :** Les fichiers ne sont jamais stockés en clair sur l'hébergeur. Ils sont chiffrés côté applicatif avec une clé unique par famille. Si le serveur web est piraté, les attaquants ne récupèrent que des fichiers chiffrés inutilisables.
4.  **Accès Parent par Liste Blanche :** Les parents n'accèdent qu'à une API restreinte (sans accès aux coûts réels de la nounou, stocks, ou données des autres familles).

---

## 3. Méthode Simplifiée de Contrôle de l'Avancement (Sans compiler d'Exécutable à chaque fois)

Compiler un fichier `.exe` à chaque étape prendrait beaucoup de temps. ��‚� la place, nous allons utiliser une méthode de **double-clic instantanée** extrêmement pratique pour tester l'avancement :

1.  **Frontend pré-packagé :** Je vais compiler l'application React en fichiers statiques (HTML, CSS, JS) directement servis par le backend FastAPI.
2.  **Lanceur Double-Clic (`Demarrer_outil.bat`) :** Je vais créer un script Windows (`.bat`) sur votre bureau.
3.  **Fonctionnement :** En double-cliquant dessus, il démarrera en 1 seconde le serveur local (en utilisant le Python déjà installé sur votre machine) et ouvrira automatiquement votre navigateur (Chrome, Edge...) à l'adresse `http://localhost:8000`.
4.  **Expérience :** Vous aurez exactement la même expérience qu'un logiciel installé, vous pourrez tester les fonctionnalités (ajouter des enfants, faire des pointages, planifier des repas) et valider mon travail à chaque étape, sans aucune manipulation technique.

## 4. Plan d'Action Immédiat pour la version locale

1.  **Créer la structure des répertoires** :
    ```
    app/
    ��€��“��€��‚���€��‚� backend/        # API FastAPI locale, stockage SQLite OneDrive, Chiffrement, Modèles
    ��€��“��€��‚���€��‚� frontend/       # React (compilé en fichiers statiques servis par FastAPI)
    ```
2.  **Créer le script de lancement `Demarrer_outil.bat`** sur votre machine.
