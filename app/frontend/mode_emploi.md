# Mode d'emploi — Mon outil d'accueil

> Document vivant : il sera amendé au fil des évolutions de l'outil.
> Dernière mise à jour : 04/09/2026 (Étape 4 — Dashboard : nouveaux groupes « Stock & immobilisations » (valeur stock, ruptures, stock bas, amortissement mensuel, valeurs résiduelles) et « Familles » (tableau par famille : impayés, retard paiement max, retard arrivée, absences enfants, heures sup mois/année, heures contractualisées/semaine). Bouton « Pointer maintenant » pour pointage manuel hors planning via `/api/attendance/manual`. Bouclier 500 sur `conges/calc`, `conges/forecast`, `annual-recap`. 15 nouveaux tests.).

---

## Table des matières

1. [Principe général et limites](#1-principe-général-et-limites)
2. [Démarrer l'outil (ordinateur et téléphone)](#2-démarrer-loutil)
3. [Connexion et comptes](#3-connexion-et-comptes)
4. [Premier paramétrage (une seule fois)](#4-premier-paramétrage)
5. [Le quotidien : flux type d'une journée](#5-le-quotidien)
6. [Familles et dossiers enfants](#6-familles-et-dossiers-enfants)
7. [Menus, stock et courses](#7-menus-stock-et-courses)
8. [La session de scan (courses par codes-barres)](#8-session-de-scan)
9. [Devis et pré-inscription](#9-devis-et-pré-inscription)
10. [Congés payés](#10-congés-payés)
11. [Calendrier, activités et thèmes](#11-calendrier-activités-et-thèmes)
12. [Suivi réglementaire](#12-suivi-réglementaire)
12.5 [Suivi des règlements](#125-suivi-des-règlements)
13. [Immobilisations](#13-immobilisations)
14. [Rentabilité](#14-rentabilité)
15. [Récapitulatif annuel](#15-récapitulatif-annuel)
16. [Paramètres (détail de tous les réglages)](#16-paramètres)
17. [Espace parents](#17-espace-parents)
18. [Cas pratiques pas à pas](#18-cas-pratiques)
19. [Sauvegarde, sécurité, dépannage](#19-sauvegarde-sécurité-dépannage)
20. [Glossaire](#20-glossaire)

---

## 1. Principe général et limites

L'outil accompagne l'assistante maternelle sur toute la vie du métier :

```mermaid
flowchart TD
    A[Votre journée] --> B[Pointage\nprésences]
    A --> C[Menus du jour\n+ stock]
    A --> D[Activités\n+ thèmes]
    B --> E[Calcul heures\n+ rentabilité]
    C --> F[Liste de courses\n+ nutrition]
    D --> G[Calendrier global\n+ rapports]
    E --> H[Récapitulatif annuel\n+ alertes]
    F --> H
    G --> H
```

| Domaine | Ce que fait l'outil |
|---|---|
| Plannings et présences | Contrats hebdomadaires, pointage du jour, régularisation, grilles mensuelles |
| Familles | Dossier complet : contrat, contacts, enfants (allergies, PAI), documents, carnet |
| Argent côté familles | Périodes tarifaires, règlements manuels, relevés mensuels, impayés |
| Devis | Estimation avant inscription + estimation CAF (CMG) |
| Repas | Menus par personne, liste de courses, décompte automatique du stock, nutrition |
| Stock et achats | Produits, prix moyen (CMP), saisie de tickets, scan de codes-barres en masse |
| Suivi de soi | Rentabilité sur le RÉALISÉ, immobilisations amorties, récapitulatif annuel, congés payés |
| Obligations | Agréments, contrôles PMI, plafond d'heures réglementaire |

**Hors périmètre (volontaire)** : bulletins de paie et déclarations Pajemploi — ces démarches
restent dans vos outils habituels ; l'outil fournit les relevés qui permettent de les remplir.

Principes techniques utiles à connaître :
- Tout est **hors-ligne d'abord** : l'outil tourne chez vous, sur votre ordinateur.
- Les montants sont gérés **en centimes** en interne (affichage en euros partout).
- La base SQLite vit dans `%USERPROFILE%\OneDrive\Tool\` → **sauvegarde continue OneDrive**,
  repli automatique sur `app\data\` si OneDrive est absent.
- L'API est la source de vérité ; les pages ne font qu'afficher. Ne jamais modifier la base « à la main ».

---

## 2. Démarrer l'outil

### Ordinateur

1. Double-cliquez sur **`Demarrer_outil.bat`** (racine du dossier).
2. Une fenêtre noire s'ouvre, puis votre navigateur sur **https://localhost:8443**.
3. Au premier lancement, acceptez l'avertissement de certificat (« Avancé → Continuer ») :
   le certificat est auto-signé, généré pour votre réseau local uniquement.

### Téléphone (même Wi-Fi)

1. Lancez l'outil comme ci-dessus : l'écran affiche les adresses à utiliser
   (ex. `https://192.168.1.38:8443`).
2. Sur le téléphone, ouvrez cette adresse, installez si besoin la CA (`certs/ca.pem`)
   pour supprimer l'avertissement.
3. Le téléphone doit être sur le **même Wi-Fi**. Rien n'est accessible depuis Internet :
   le pare-feu limite au sous-réseau local (règle créée une fois via `Demarrer_outil.bat parefeu`).

### Messages de démarrage utiles

| Message | Signification |
|---|---|
| « Le port 8443 est déjà utilisé » | Une autre instance tourne encore (peut-être ancienne version). Fermez **toutes** les fenêtres noires de l'outil (ou redémarrez le PC) puis relancez. Sinon vous tomberiez sur l'ancienne version sans le savoir. |
| « Base de données initialisée avec données de démo » | Première exécution sur une base vide : des exemples sont créés pour explorer l'outil. |

> Après chaque mise à jour de l'outil : relancez le serveur ET faites Ctrl+F5 dans le navigateur
> (la page se met en cache).

---

## 3. Connexion et comptes

### Se connecter

- Page d'accueil : saisir e-mail + mot de passe → « Connexion ».
- Comptes de démonstration (base de démo) :
  - Admin : `assistante@outil.local` / `admin123`
  - Parents : `jean.martin@example.com` / `TempPass123!`, `sarah.dubois@example.com` / `TempPass456!`,
    `marc.lefebvre@example.com` / `TempPass789!`

### Rôles

| Rôle | Accès |
|---|---|
| **Administrateur** (vous) | Tout : onglets complets, paramétrage, finances |
| **Parent** | Espace limité : consultation du suivi de SON enfant uniquement (voir §17) |

### Créer un compte parent

Paramètres → **Gestion des comptes utilisateurs** → « Créer un compte » :
choisir « Parent », rattacher la famille, valider. Le compte est directement actif ;
communiquez le mot de passe par un canal sûr (SMS de préférence, pas par e-mail).

Autres actions sur un compte : **bloquer/débloquer** (suspend l'accès sans le supprimer),
**réinitialiser le mot de passe** (génère un temporaire à transmettre),
suppression pure quand nécessaire.

### Sécurité de connexion

- Mots de passe hachés (bcrypt) ; sessions par jetons signés.
- Après plusieurs échecs consécutifs, le compte est temporairement **verrouillé**.
- **Double authentification TOTP** : activation possible dans Paramètres (§16) pour le compte admin.
  Scan du QR code avec Google Authenticator/Aegis ; code requis à chaque login.
- « Mon compte » permet aussi de changer son mot de passe à tout moment.

---

## 4. Premier paramétrage

À faire **une fois**, dans l'ordre. Onglet **Paramètres** (détail complet au §16) :

1. **Général** : capacité d'accueil (nombre d'enfants max), tarif repas par défaut,
   semaines travaillées/an (base des congés payés), enfants à charge < 15 ans (impacte le CMG),
   nom de l'outil (affiché en haut de page) et son icône.
2. **Barème d'entretien** : tranches `{heures min → montant €/jour}`. Le montant du jour
   de présence est celui de la tranche contenant les heures réellement effectuées ;
   laisser « montant vide = contrat » pour utiliser l'indemnité contractuelle.
3. **Barème CMG** : plafonds et taux servant à l'estimation d'aide CAF
   (dont plafond spécifique situation de handicap).
4. **Cibles nutritionnelles** : repères par tranche d'âge (0-3 mois → adulte) utilisés
   par les jauges des menus. Modifiables librement.
5. **Proportions repas (courses perso)** : ratio adulte (par ex. 100 %), nombre d'adultes
   du foyer, enfants du foyer de l'assmat, et pourcentage de portion par tranche d'âge enfant.
   Sert aux listes de courses « personnelles ».
   **Règle métier 03/09/2026** : si AUCUN enfant éligible ce jour (pas de pointage, pas de planning,
   ou enfant noté absent), le foyer est pris à 100% (1 portion = 1 famille), indépendamment
   des paramètres ci-dessus. Sinon, on applique les proportions paramétrées
   (adultes × 100% + enfants du foyer × 50%).
6. **Correspondance des unités** : équivalences de saisie (g/kg, ml/L/cL, pièces…)
   utilisées quand vous saisissez « 1 kg de riz » ou « 25 cl ».
7. **Correspondance tags OpenFoodFacts** (TABLE UNIQUE depuis 01/09/2026) : traduction
   des tags anglais vers vos libellés français (Bio, Local, allergènes, régimes, natures
   de produits). Chaque recherche réussie y ajoute automatiquement les tags inconnus
   avec une cible vide : complétez-les au fil de l'eau. 4 catégories : `label`,
   `allergene`, `regime`, `nature`.
8. **Enfants de l'assmat à charge (`children_in_charge`)** : nombre d'enfants propres
   de l'assmat à charge (âge < 15 ans). Sert UNIQUEMENT au calcul des congés payés
   (+2 jours par enfant, plafonné à 30 - jours de base). N'impacte PAS la CMG,
   la rentabilité, le stock, ni la liste de courses. Pour la CMG, c'est le champ
   `nb_enfants_charge` du devis qui compte (enfant handicapé = +1 enfant dans le taux).
9. **Semaines travaillées + périodes de congés** (bloc congés payés du Récap annuel) :
   indispensable pour un compteur de CP juste. La gestion des comptes utilisateurs
   (parents, admins) se fait dans l'onglet **Comptes** dédié (sidebar), pas dans
   Paramètres.

---

## 5. Le quotidien

### Le matin : accueil et pointage

Onglet **Pointage** — l'onglet est divisé en trois sous-onglets (barre de sous-onglets en haut) :

1. **« Pointage du jour »** (par défaut) : les compteurs en haut résument la journée
   (familles, enfants, **attendus aujourd'hui** d'après les plannings, **présents**).
   Pour chaque enfant attendu, boutons **Arrivée** (check-in) et **Départ** (check-out).
   L'heure est prise à l'instant.
2. **En cas d'écart** (oubli, horaire différent) : **Régularisation** — saisissez l'heure
   réelle d'arrivée/départ de la date choisie. Le **frais d'entretien particulier** pour ce
   jour (s'il existe) remplace le barème pour ce jour et remonte comme écart dans la rentabilité.
3. **Absence** : déclarer une absence prévue ou non selon la politique du contrat.
4. **« Récap mensuel des présences »** : compteur global par jour (jours à 100 % de capacité,
   couverture menus, etc.) et table des présences par jour/enfant.
5. **« Vue mensuelle pointages »** : mini-calendrier mensuel par enfant (équivalent du
   « Détail du mois » de l'onglet Rentabilité). Heures réelles vs planifiées, **heures
   anormales en rouge** (supplémentaires > 45 h/sem, complémentaires au-delà du planning,
   ou en retard par rapport au planning prévu), absences en bleu. Cliquez un jour pour
   régulariser.

### Pendant la journée

- **Menus** : le menu du jour est visible ; « Appliquer » décompte automatiquement le stock
  selon les enfants présents (voir §7).
- **Carnet** (dans le dossier famille → sous-onglet Carnet) : saisie des 5 parties du carnet
  de correspondance, photos/dessins du jour, changes structurés (urines/selles, état cutané),
  médicaments du jour, activité réalisée.
- **Activités** : l'activité générale prévue se pointe « réalisée » enfant par enfant
  (le préremplissage vient des thèmes positionnés sur le calendrier).

### Le soir

1. Vérifier que chaque départ est pointé.
2. Jeter un Å"il au **Dashboard** : la liste d'alertes du jour ne doit rien laisser traîner
   (pointages manquants, règlements attendus…).

### Dashboard : votre liste de choses à faire

Le Dashboard agrège des alertes calculées en temps réel :

| Alerte | Déclenchée quand |
|---|---|
| Pointages à faire | Un enfant présent n'a pas d'heure d'arrivée/départ complète |
| Menu du jour | Aucune semaine de menus ne couvre aujourd'hui |
| Règlements attendus / impayés | Un règlement prévu n'est pas encaissé après sa date |
| Agrément proche échéance | Dans les 90 derniers jours de validité |
| Agrément expiré | Date dépassée |
| Arrivées cette semaine | Nouvelle famille/enfant dont le contrat démarre |
| Fin de contrat proche | Contrat se terminant bientôt |
| Heures supplémentaires | Plage hebdomadaire d'accueil > 45h pour une famille |

**Indicateurs d'usage** (KPI) :

- Pointages de la semaine, menus planifiés, carnets remplis ;
- Familles / enfants actifs ;
- Impayés du mois, couverture menus, taux d'occupation, valeur du stock, taux de présence, allergies.

Ces chiffres aident à piloter l'activité sans quitter l'accueil.

---

## 6. Familles et dossiers enfants

Onglet **Familles** : il regroupe désormais **trois sous-onglets** accessibles via la barre
horizontale juste sous le titre — **Familles** (gestion de la liste et des dossiers),
**Devis** (formulaire, barème CMG, liste) et **Contrats** (récapitulatif annuel des
contrats en cours, accessible aussi depuis le Dashboard §15).

- **Nouvelle famille** et **Nouveau devis** : deux boutons dans la barre d'actions en haut
  à droite. Cliquer sur « Nouveau devis » bascule automatiquement sur le sous-onglet Devis.
- Cliquer sur une famille ouvre son **dossier** (six sous-onglets : Contrat & Tarifs, Enfants,
  Contacts, Règlements, Carnet, Documents).

### Sous-onglet « Contrat & Tarifs »

- **Fiche famille** : nom, dates de début/fin de contrat, statut (active, en attente…),
  mode de paiement, délai de paiement, politique d'absence,
  revenus mensuels du foyer (base CAF), revenu fiscal de référence N-2 (nécessaire
  à l'estimation CMG), parent isolé. **Semaines travaillées / an** : affichée en
  lecture seule (valeur par défaut des Paramètres, base des congés payés).
- **Tarifs** : taux horaire (en €), indemnité d'entretien/jour, indemnité repas/jour.
- **Périodes tarifaires** : chaque avenant crée une nouvelle période avec sa date
  d'applicabilité ; l'historique complet est conservé et la rentabilité utilise
  toujours la bonne période selon la date. Bouton **« Initialiser depuis le contrat »**
  pour créer la première période à partir de la fiche.
- **Frais indirects** : charges récurrentes imputées à une famille (matériel, sorties…)
  qui alimentent la rentabilité.
- **Contacts autorisés** : personnes habilitées à récupérer l'enfant (nom, lien, téléphone).

### Enfants

Dans le même sous-onglet : ajouter/modifier un enfant — prénom, nom, date de naissance,
**situation de handicap** (impacte le plafond CMG), allergies (libres), restrictions
alimentaires (régimes : Végétarien, Sans porc, Halal…) et préférences.
La cohérence régime ↔ produit est vérifiée dans les menus : un ingrédient incompatible
avec le régime d'un enfant présent est signalé.

### Sous-onglet « Présences »

Grille mensuelle par enfant : plages horaires planifiées vs réalisées, surlignage des
plages, enveloppe contractuelle. C'est ici qu'on vérifie visuellement un mois complet.

### Sous-onglet « Règlements »

- Saisie des **règlements réellement reçus** (date, montant, mode, libellé).
- Vue d'ensemble du mois : événements (règlements attendus selon le contrat, reçus).
- Un règlement en retard remonte en alerte Dashboard et dans le Récap annuel.

### Sous-onglet « Documents »

GED du dossier : téléversement de tout document (attestations, courriers…),
champ type de document, option **partagé avec les parents**. Un document de type
« PAI » peut être rattaché directement à un enfant concerné.

### Sous-onglet « Carnet »

Carnet de correspondance par jour, cinq parties :
1. Sommeil ;
2. Repas (ce qui a été mangé, quantités indicatives) ;
3. Changes/couches structurés : urines, selles, texture, suspicion d'irritation ;
4. Activités (prérempli depuis l'agenda, modifiable) ;
5. Notes/médicaments du jour.

Plus : **photos et dessins du jour** (téléversement, consultation parents possible),
**médicaments** (saisis par vous, à **valider explicitement par le parent** — registre
mensuel consultable et exportable).

> Les relevés mensuels (« Relevé », PDF) reprennent présences, montants et carnet :
> ils servent de justificatif aux parents pour Pajemploi/CE. Les bulletins de paie
> restent hors périmètre (outil externe).

---

## 7. Menus, stock et courses

### 7.1 Produits et stock (onglet Stock)

- **Nouvel article** : nom, unité de gestion (**g**, **ml** ou **unité** — liste imposée,
  pas de texte libre), nature (Viande porc, Produit laitier, Hygiène & Entretien…),
  régimes compatibles (un produit « Charcuterie » ne conviendra pas à un enfant Halal),
  labels/allergènes français.
- **Achat rapide** : produit + quantité + prix payé → met à jour le stock et le
  **CMP** (coût moyen pondéré : nouveau prix lisse avec l'ancien).
- **Journal des mouvements** : chaque achat, consommation de menu et ajustement crée une
  ligne datée. Stock affiché = somme des variations ; **corriger/supprimer une ligne**
  régularise le stock (pas de saisie directe du solde).
- **Inventaire** : saisissez la quantité réellement comptée → un mouvement d'ajustement
  est créé pour rejoindre l'écart.
- Conversions acceptées à la saisie : « 1 kg » → 1000 g, « 25 cl » → 250 ml,
  « 2 L » → 2000 ml… (table Paramètres).

### 7.2 Fiche produit enrichie par OpenFoodFacts

Sur une fiche produit : bouton recherche par **code-barres** — si Internet est disponible,
l'outil interroge OpenFoodFacts et préremplit nom, quantité conditionnée, nutrition
(pour 100 g), Nutri-Score, groupe NOVA, Éco-Score, labels, allergènes, marques…
Les tags anglais sont traduits via la table de correspondance (§4.7) ; les tags encore
inconnus sont ajoutés automatiquement à cette table (cible vide) : complétez-les dans
Paramètres quand vous avez un moment.

### 7.3 Saisie d'un ticket de caisse

> **Fonctionnalité non disponible dans cette version.** La lecture automatique d'un ticket
> (photo/OCR ou PDF) n'est pas encore implémentée : aucun import de ticket n'existe dans le
> logiciel. Saisissez vos achats via l'onglet Stock (enregistrement d'un produit ou d'un
> achat, conversion des unités, CMP recalculé) ou via la **session de scan** par codes-barres
> (§8).

### 7.4 Menus (onglet Menus)

```mermaid
flowchart LR
    A[Vous saisissez\n1 portion = 1 adulte] --> B[L'outil calcule\npar enfant présent]
    B --> C[Application du menu\nle soir]
    C --> D[Stock décompté\n+ CMP figé]
    D --> E[Liste de courses\nmise à jour]
```

- Choisissez le mois puis cliquez un jour du calendrier pour l'éditer.
- Par jour : les 5 repas (petit-déjeuner, collation, déjeuner, goûter, dîner), chacun avec
  un nom de plat et ses ingrédients.
- **Quantités PAR PERSONNE** : vous saisissez la portion pour **1 adulte** (ex. 100 g de riz) ;
  l'outil multiplie selon les enfants présents du jour (proportionnels aux tranches d'âge)
  et, pour les listes de courses personnelles, selon vos paramètres foyer (§4.5).
- **Remplacement** : un ingrédient peut être marqué comme remplacement spécifique
  pour tel(s) enfant(s) (allergie) — il n'est alors décompté que pour eux.
- **Répartition par enfant** : sous chaque carte repas, un tableau indique pour chaque enfant
  présent la portion calculée selon la tranche d'âge (% adulte, reste, portions).
- Enregistrement **par jour** : cliquer « Enregistrer » ne touche que ce jour ;
  les autres jours de la semaine restent intacts.
- **Menus favoris** : sauvegardez une journée type et réutilisez-la.

### 7.5 Listes de courses

- **Liste de la semaine / d'une période** : agrège les besoins théoriques à partir des
  plannings (enfants prévus) et de vos paramètres foyer. Deux colonnes :
  - *stock professionnel* (ce que vous décomptez) ;
  - *famille assmat* (votre consommation personnelle : adultes à 100 %, enfants du foyer à 50 %).
- **Application du menu** (« Appliquer » sur un jour) : consomme réellement le stock
  professionnel selon les présents du jour, fige le CMP consommé, signale les **ruptures**
  (stock insuffisant). Idéalement à faire chaque soir.

### 7.6 Nutrition

Jauges par jour : totaux énergie/protéines/lipides/glucides/sucres/sel/fibres calculés
sur les ingrédients renseignés, comparés aux cibles pondérées par l'âge des enfants
présents (cibles configurables au §16). Un produit sans fiche nutritionnelle compte zéro :
complétez les fiches au fil des scans OpenFoodFacts.

**Fiche produit à compléter à la main** : ouvrez le produit depuis le stock → dans la fiche,
les champs nutrition (Énergie, Protéines, Lipides, Glucides, Sucres, Sel, Fibres), Nutri-Score,
NOVA, Ecoscore, Labels, Allergènes, Régimes et Nature sont tous **modifiables à la main**.
Le bouton **« Rechercher »** à côté du code-barres re-questionne OpenFoodFacts pour remplir
les valeurs dès qu'elles existent — un produit scanné hors-ligne ou sans fiche OFF peut donc
être complété manuellement, puis « Enregistrer » (07/09/2026).

Les cibles nutritionnelles (valeurs **journalières** par tranche d'âge) sont **proportionnées
à la part de la journée réellement prise chez l'assistante maternelle** : chaque type de repas a
un poids dans la journée (petit-déjeuner 20 %, collation 7,5 %, déjeuner 37,5 %, goûter 10 %,
dîner 25 % — somme = 100 %). Ex. une journée *déjeuner + goûter* couvre 47,5 % des besoins
journaliers, ou *collation + déjeuner + goûter* 55 % : une jauge à 100 % signifie que les repas
servis couvrent bien cette part de journée. Le même calcul s'applique au tableau de bord
(Dashboard), pour une lecture cohérente.

---

## 8. Session de scan

```mermaid
flowchart LR
    A[Démarrer la session] --> B[Scanner les codes-barres]
    B --> C[Enrichissement OpenFoodFacts]
    C --> D[Vous complétez quantité/prix]
    D --> E[Valider]
    E --> F[Stock mis à jour\n+ CMP recalculé]
```

Objectif : rentrer **tout un panier d'achats en scannant les codes-barres**, sans ressaisie.

1. Onglet Stock → carte **« Session de scan »** → bouton **Démarrer**.
   Une session temporaire s'ouvre et la confirmation caméra apparaît.
2. Scannez vos produits un à un : bip visuel/sonore à chaque code reconnu, la ligne
   s'ajoute à la liste temporaire (délai anti-double-scan de 3 secondes entre deux prises).
3. Quand le panier est fini : **Arrêter** (le même bouton caméra).
   L'outil interroge OpenFoodFacts **une seule fois** pour tous les articles inconnus :
   noms et conditionnements se remplissent (X/Y produits reconnus).
4. Complétez pour chaque ligne : quantité achetée (préremplie depuis la conditionnement OFF
   si trouvée), unité (g/ml/unité), **prix payé**. Supprimez les lignes superflues.
   Les articles non reconnus restent éditables à la main (nom obligatoire).
   La colonne **Nature** vous permet d'affecter une catégorie (Compote, Goûter, Produits
   transformés…) : votre choix est conservé pendant la session (même après l'enrichissement)
   et appliqué au produit à la validation, en priorité sur la catégorie OpenFoodFacts (07/09/2026).
5. **Valider** : chaque ligne devient/met à jour un produit (via code-barres), crée le
   mouvement d'achat, met à jour stock + CMP, applique la correspondance des tags.
6. La caméra nécessite HTTPS (votre lanceur) ou localhost ; OpenFoodFacts nécessite
   Internet — hors connexion, tout reste saisissable manuellement et la validation
   fonctionne quand même (recherche refaite plus tard impossible : le nom saisi prime).

Exemple réel : Nutella 3017620422003 scanné → enrichi « Nutella », validé → produit créé,
stock incrémenté, tags allergènes ajoutés à la table de correspondance.

---

## 9. Devis et pré-inscription

```mermaid
flowchart LR
    A[Nouveau devis] --> B[Infos famille\n+ enfants]
    B --> C[Revenu N-2\n+ CMG estimé]
    C --> D[Crédit d'impôt 50%\n+ garde alternée]
    D --> E[PDF envoyé aux parents]
    E --> F[Accord → création famille]
```

Onglet **Familles → sous-onglet Devis** (la sidebar ne contient plus l'onglet « Devis » seul) :
estimation mensuelle **avant inscription**, sans créer de dossier famille. Le bouton
**Nouveau devis** en haut à droite de l'onglet Familles bascule directement sur ce sous-onglet.

1. **Nouveau devis** : nom du prospect, enfants envisagés (âges), jours/heures prévus,
   taux horaire et indemnités pressentis.
2. Renseignez si possible le **revenu fiscal de référence N-2 ÷ 12** du foyer :
   l'outil ajoute l'estimation de l'aide CAF selon la formule CMG post-réforme (09/2025) :
   reste à charge = coût horaire de garde plafonné × (revenu mensuel × taux d'effort) ÷
   coût horaire de référence (4,85 €/h assmat). CMG = coût mensuel plafonné ☒ reste à charge.
3. Le reste à charge mensuel estimé s'affiche à côté du coût brut, avec le **crédit d'impôt
   50%** calculé automatiquement. En cas de **garde alternée**, ce crédit est divisé par 2.
4. Pipeline de statuts : `contact` → `entretien` → `devis envoyé` → `accord` / `refusé`.
5. Export **PDF** du devis pour envoi aux parents.
6. À l'accord : créez la famille réelle (§6) — le devis reste en historique.

> **Un devis par enfant** : chaque enfant d'une même famille a son propre devis
> (prénom/naissance/handicap propres), et la **CMG est estimée sur chaque devis**
> (auto selon le revenu du foyer renseigné sur ce devis). Après avoir **Enregistrer**,
> le formulaire repart à neuf : renseigner un 2e enfant crée un nouveau devis, il ne
> remplace pas le précédent. Pour corriger un devis existant, utilisez le bouton
> **« Modifier »** (icône stylo) de la carte du devis.

> **Automatismes par statut** — voir [`docs/PIPELINE_DEVIS.md`](../docs/PIPELINE_DEVIS.md) pour
> le détail complet : dates remplies auto, passage de la famille en `active` à l'accord,
> auto-activation des familles `pending` dont la date de contrat est atteinte, etc.

---

## 10. Congés payés

Onglet **Congés** :

- **Calendrier des congés** : positionnez vos périodes de congés (et celles des familles).
- **Compteur temps réel** : acquis (selon semaines travaillées/an déclarées en Paramètres,
  base période 1er juin N-1 → 31 mai N) ☒ pris (dérivés du calendrier). L'outil calcule
  les jours pris à partir des congés posés.
- **Projection fin d'exercice** : selon votre rythme actuel, l'outil projette le nombre de jours
  CP acquis et restants à la fin de l'exercice (31 mai).
- Les mêmes données alimentent le Récap annuel (§15).

> Règle d'or de l'outil : tout ce qui touche l'argent se base sur le **RÉALISÉ**
> (présences réelles, prorata), jamais sur des projections année pleine.

---

## 11. Calendrier, activités et thèmes

### Calendrier global (onglet « Calendrier global », section Suivi sous « Pointage »)

L'outil ne possède qu'un **seul** calendrier : celui de l'onglet **« Calendrier global »**
(section **Suivi**, bouton juste sous « Pointage »). Il centralise tout sur le même mois :
congés, menus, activités (générales et enfants), absences, planning, présences réelles,
anniversaires et alertes allergènes.

Deux vues sont disponibles :
- **Vue mois** : grille mensuelle compacte avec badges par jour : `M` (menu), `P` (présence), `A` (activité), `C` (congé). Les jours fériés sont signalés en rouge. Des points colorés indiquent les anniversaires des enfants et les alertes allergènes.
- **Vue semaine** : accessible via le bouton « Vue semaine », elle affiche les 7 jours côte à côte pour une lecture plus détaillée.

Un clic sur un jour ouvre le détail compact. C'est la vue « tout en un » de la semaine.
- Dans la cellule de chaque jour : badges menus/présences/activités/congés.
- Quand un **thème** est posé sur un jour, la carte du jour affiche sur la **1ère ligne le nom du
  thème sur fond coloré** (couleur du thème), puis sur la **2e ligne l'activité en texte simple** (sans
  fond).
- Dans le détail jour : sections séparées sous forme de chips pour les congés, anniversaires, alertes allergènes, activités générales par thème, menus, présences réelles et carnet.
- Sur un jour **avec menu**, s'affiche aussi la **table des valeurs nutritionnelles** (jauges par nutriment
  : réalisé vs cible, et détail par repas). Les cibles sont calculées selon l'âge des enfants prévus ce jour.

**Clic droit sur un jour** : un menu contextuel organisé en sous-menus permet de gérer le jour presque
tout depuis le calendrier :
- **Créer â–¸** : nouvelle activité générale, activité propre à l'enfant, menu ou absence.
- **Thème du jour â–¸** : liste des thèmes posés ce jour, avec « Retirer « nom » de ce jour »
  (supprime les activités du thème posées ce jour).
- **Activités â–¸** : liste des activités générales du jour avec une poubelle (supprimer), plus
  « Nouvelle activité générale ».
- **Menu â–¸** : aperçu des menus du jour, « Supprimer le menu de ce jour » et « Nouveau menu ».
- **Pointage / Régularisation â–¸** : **Pointage rapide** (liste des enfants prévus du jour avec
  boutons Arrivée / Départ / Absent) et **Régulariser** (définir les horaires d'arrivée/départ ou le
  motif d'absence pour le jour choisi, passé comme futur).

> **Dans le Dashboard**, seul le calendrier a été migré vers cet onglet ; le **Dashboard** ne conserve
> que la **progression nutritionnelle de la semaine en cours** (jauge globale). Le détail nutritionnel
> par jour et par repas se consulte dans l'onglet **Menus**.

### Activités & agenda (onglet Activités)

- **Activités générales** : événements valables pour tous les enfants, définis par période
  (avec récurrence jour de semaine), ex. « Jardinage le mardi matin pendant 6 semaines ».
- L'activité du jour se saisit dans l'agenda ; le suivi de ce que chaque enfant a
  *réellement fait* se note dans le **Carnet** (préremplissage depuis l'agenda).
- Outil de pointage d'activités : liste des enfants présents du jour avec activité
  prévue vs réalisée.

### Thèmes annuels (onglet Thèmes)

```mermaid
flowchart LR
    A[Créer un thème\nNom + couleur + jours] --> B[Définir les activités\npar jour de semaine]
    B --> C[Ajouter des menus\npar jour si besoin]
    C --> D[Positionner le thème\nsur le calendrier]
    D --> E[Les activités apparaissent\nautomatiquement sur la période]
    E --> F[Vous ajustez au jour le jour\nsans changer le thème]
```

Un **thème** est un modèle réutilisable : titre, description, couleur, activités par jour de la
semaine (et menus éventuels). Utilisation type :

1. **Nouveau thème** (« Semaine nature », « Automne »â€¦) avec ses activités lundi→vendredi.
2. Positionnez le thème sur une période du calendrier global → les activités sont
   **préremplies** sur toute la période.
3. **Dupliquer** un thème existant pour l'adapter à une autre période ;
   suppression possible limitée au futur (l'historique réalisé est conservé).

---

## 12. Suivi réglementaire

Onglet **Réglementaire**, deux listes :

- **Agréments** : titre, date d'applicabilité, date d'échéance, notes, pièces jointes.
  Statut dérivé automatiquement : `en cours`, `futur`, `expiré`, avec jours restants.
  Alerte Dashboard dans les 90 derniers jours puis à expiration.
- **Contrôles** : date, organisme (PMI…), résultat (Conforme / Avec réserves / Défavorable),
  compte rendu complet, notes de suivi. Tri du plus récent au plus ancien.

Pièces jointes : téléversement de documents réglementaires consultables depuis l'outil.

---

## 12.5 Suivi des règlements

```mermaid
flowchart LR
    A[Liste des règlements\nattendus par mois] --> B[Validation manuelle\nmodale]
    B --> C[Statut payé/partiel/impayé/exonéré]
    B --> D[Coche 'payé en retard'\nimpacte KPI retard moyen]
    A --> E[KPI retard]
    E --> F[Codes couleurs\nvert / orange / rouge]
    F --> G[Top familles\nles plus en retard]
```

L'onglet **Suivi des règlements** remplace l'ancien Rapprochement bancaire. Il ne nécessite
plus d'importer de CSV : la liste des règlements attendus est calculée directement par l'outil
à partir des contrats actifs.

- **KPI compacts** (en haut, codes couleurs) : règlements attendus, règlements en retard, retard moyen (jours), impayés en cours. Un mois est considéré en retard si (a) impayé/partiel et fin de mois < aujourd'hui, (b) payé avec flag `paid_late` (jours = date paiement ☒ fin de mois). Une famille sans saisie pour un mois terminé est silencieusement comptée en retard.
- **Top familles en retard** : chips cliquables (rouge > 3 mois, orange ≤ 3 mois).
- **Tableau principal** : une ligne par famille du mois sélectionné. Fond rouge si `is_overdue`, orange si partiel. Colonne « Retard » affiche le nombre de jours en couleur.
- **Validation** : cliquez sur l'icône âÅ"ï¸ d'une ligne pour ouvrir la modale. Champs : statut (payé/partiel/impayé/exonéré), date de paiement, checkbox « Payé en retard », commentaire. La sauvegarde envoie un `POST /api/payments` (admin). Le KPI retard moyen est mis à jour automatiquement.
- **Navigation** : â—€ â–¶ et input `type="month"` pour passer d'un mois à l'autre. Le bouton « Actualiser » recharge les KPI et le tableau.

> Si vous voulez un vrai rapprochement avec votre relevé bancaire, importez vos opérations dans
> un tableur (Gmail/Excel/CSV) puis mettez à jour le statut « payé » depuis cette modale.

---

## 13. Immobilisations

Onglet **Immobilisations** : vos biens durables (poussette, lit, mobilier…).

- Saisie : nom, **coût total**, date d'acquisition, durée de vie (**en mois**) ou années.
- Amortissement **linéaire sur le coût total** ; visualisation hebdomadaire/mensuelle/annuelle.
- Archivage manuel quand un bien sort (l'amortissement cesse) ; archivage automatique
  en fin de durée de vie.
- Détail journalier disponible pour comprendre un montant affiché.
- Ces amortissements alimentent directement la **Rentabilité** (§14) comme charge hebdomadaire.

---

## 14. Rentabilité

Onglet **Rentabilité** — répond à « est-ce que je gagne ma vie ? » **sur le réalisé**.
Le bloc **« Rentabilité du mois »** est aussi présent dans le **Tableau de bord** (avec
sélecteur de mois â—€ â–¶ pour naviguer entre les mois) — les deux endroits donnent la même
information.

### Vue mensuelle

Par enfant du mois :

| Colonne | Origine |
|---|---|
| Jours présents / heures réelles | Pointages (régularisés) |
| Recette | Heures réelles × taux horaire de la période tarifaire en vigueur |
| Consommation | Entretien (barème ou override du jour) + repas + frais indirects |
| Amortissement | Part hebdomadaire des immobilisations actives |
| **Profit** | Recette ☒ consommation ☒ amortissement |

Mini-calendrier « Détail du mois » pour comprendre un chiffre jour par jour.

### Vue année complète

12 points mensuels par enfant + totaux ; somme des profits mensuels ≘ profit annuel
(à 2 centimes près). Les éventuelles surprises (overrides d'entretien, périodes tarifaires,
absences non facturées) sont visibles directement dans le détail mensuel.

> La rentabilité n'utilise jamais les plannings théoriques : un mois avec des absences
> se voit immédiatement dans les heures réelles.
>
> Le **repas** facturé dans la rentabilité est celui renseigné dans la période tarifaire de
> chaque famille (sinon 0) — le « tarif repas par défaut » (paramétrage hors famille) ne
> sert qu'au **devis** et au **contrat**, jamais aux calculs financiers réels.

---

## 15. Récapitulatif annuel (intégré au Tableau de bord)

Le récapitulatif annuel a été **fusionné dans l'onglet Tableau de bord** (onglets d'accueil),
pour une lecture en un seul endroit. Le bouton « Exporter PDF » se trouve dans la barre
d'actions du Dashboard (à côté d'« Actualiser » et « Sauvegarder »).

- **Groupe « Aujourd'hui »** : enfants présents, menus du jour, alertes, priorité du jour.
- **Groupe « Cette semaine »** : pointages, menus planifiés, carnets remplis, familles / enfants actifs.
- **Groupe « Global »** : familles, enfants actifs, pointages du mois, menus de la semaine.
- **Groupe « Organisation »** : compteurs jour/semaine/mois pour voir l'activité d'un coup d'Å"il.
- **Groupe « Stock & immobilisations »** (Étape 4, 04/09/2026) :
  - **Produits en rupture** (rouge si > 0) — cliquable → onglet Stock
  - **Stock bas** < 2 unités (orange si > 0)
  - **Valeur du stock** = somme (quantité × CMP) + nombre de produits
  - **Amortissement / mois** + valeur nette + nombre d'immobilisations — cliquable → onglet Immobilisations
- **Groupe « Familles »** (Étape 4, 04/09/2026) : tableau par famille active avec :
  - Nombre d'enfants, **impayés**, **retard paiement max**, **retard arrivée** (pointages où l'arrivée
    réelle dépasse de plus de 15 min l'arrivée prévue), **absences enfants** du mois, **heures sup
    du mois et de l'année** (au-delà de 45 h/semaine, règle Code du travail), **heures contractualisées
    par semaine**. Cliquer sur le nom d'une famille → ouvre son dossier.
- **Bouton « Pointer maintenant »** dans la barre d'actions : ouvre une modale pour pointer
  rapidement la présence / absence d'un ou plusieurs enfants pour une date donnée (utile quand les
  parents appellent et qu'il faut pointer hors planning).
- **Groupe « Alertes & impayés »** : impayés, couverture menus, taux de présence, valeur stock,
  taux d'occupation, allergies.
- **Groupe « Finances du mois »** (Étape 3, KPI rentabilité + règlements avec codes couleurs) :
  - **Profit mensuel** (vert si ≥ 0, rouge sinon)
  - **Taux de marge nette** (vert ≥ 30 %, orange 10-30 %, rouge < 10 %)
  - **Marge horaire** = profit / heures facturées
  - **Couverture immobilisations** = amortissement / CA (vert ≤ 20 %, orange 20-35 %, rouge > 35 %)
  - **Règlements en retard** (vert 0, orange ≤ 30 %, rouge > 30 %)
  - **Retard moyen** en jours (vert 0, orange ≤ 15 j, rouge > 15 j)
  - **Impayés en cours** (vert 0, rouge > 0)
  - **Bouton « Voir les règlements »** vers l'onglet Suivi des règlements (§12.5)
  - **Top familles en retard** : chips cliquables (rouge > 3 mois, orange ≤ 3 mois)
- **Indicateurs complémentaires** : heures prévues/réalisées, durée moyenne, écart heures, etc.
- **Récap annuel** : plage d'accueil vs plafond 2 250 h/an, marge heures, heures supplémentaires,
  CP acquis / pris / restants, contrats des familles, suivi des règlements en retard.
- **Projection nutritionnelle** de la semaine en cours (progression par nutriment).
- **Rentabilité du mois** : graphique par enfant, tendance mensuelle, â—€ â–¶ pour naviguer entre mois.
- **Attestation annuelle de paiement (PDF)** : export pour crédit d'impôt, accessible depuis la fiche famille.
- Bloc « Semaines travaillées + périodes de congés » : source des calculs ci-dessus,
  modifiable dans l'onglet **Congés** (§10).

---

## 16. Paramètres

Onglet **Paramètres** — tous les réglages, sauvegarde explicite par bouton.
Le nom affiché de l'outil (`tool_name`) apparaît en haut de toutes les pages.

| Bloc | Contenu | Utilisé par |
|---|---|---|
| Général | Capacité d'accueil ; tarif repas par défaut ; semaines travaillées/an ; enfants à charge < 15 ans ; nom et icône de l'outil | Plafonds, repas, CP, CMG, interface |
| Barème entretien | Tranches `{heures min → montant €}` ; montant vide = valeur du contrat | Pointage, rentabilité |
| Barème CMG | Plafond horaire, coût horaire de référence (4,85 €/h), taux | Estimation CAF des devis |
| Cibles nutritionnelles | Repères par tranche d'âge (0-3 m → adulte), éditables | Jauges menus |
| Proportions repas (courses perso) | Ratio adulte (%), adultes foyer, enfants assmat, % par tranche d'enfant (clampé 10–150 %) | Listes courses personnelles |
| Correspondance des unités | Équivalences de saisie g/kg/ml/L/cL/pièces | Achats, recettes, menus |
| Tags OpenFoodFacts | Tag anglais → libellé/allergène français ; les tags inconnus s'y ajoutent seuls | Fiches produit, scan |
| Catégories → Natures | Catégorie OFF → nature interne du produit | Créations produits via scan/OFF |
| Messagerie (SMTP) | Serveur SMTP, port, identifiant, mot de passe d'application, expéditeur, TLS | Envoi de documents et alertes par email |
| Double authentification | Activation TOTP (QR code, Google Authenticator/Aegis) pour le compte admin | Sécurité login |
| Comptes utilisateurs | Création parent/admin, blocage, reset mot de passe (§3) | Sécurité |

Boutons : chaque bloc a son enregistrement dédié ; « Enregistrer » global disponible.
Un champ invalide est rejeté avec message (ex. proportions hors bornes → erreur claire).

---

## 17. Espace parents

Le parent se connecte avec le compte créé au §3 et ne voit **que son enfant** :

- Présences/planning du mois et relevés mensuels (PDF) ;
- Carnet de correspondance en lecture ;
- Photos/dessins partagés ;
- **Validation des médicaments** saisis par l'assmat (obligatoire, tracée) ;
- Documents partagés (dont PAI de l'enfant) ;
- Ses règlements (historique) ;
- **Contacts autorisés / urgence** (onglet dédié, lecture seule).

Toute route sensible renvoie 403 si un parent tente d'accéder aux données d'une autre famille ou aux écrans admin — c'est testé automatiquement à chaque évolution.

---

## 17b. Guide des parents (vue simplifiée)

Cette section est dédiée aux parents. Elle explique seulement ce que vous pouvez faire dans l'outil,
sans termes techniques.

### Vous connecter

- Ouvrez l'adresse transmise par votre assistante maternelle.
- Saisissez l'e-mail et le mot de passe fournis.
- Si vous avez oublié votre mot de passe, demandez-lui une réinitialisation.

### Ce que vous voyez

Sur la page d'accueil de votre espace, vous avez accès aux sections suivantes :

- **Présentation** : la vitrine de votre assistante maternelle (missions, services, horaires,
  « pour qui ça ») et le **projet d'accueil** en visualisation (nouvelle fenêtre).
- **Mon enfant** : sa fiche, ses allergies, ses régimes, ses préférences, ses contacts autorisés.
- **Contacts** : la liste des personnes autorisées à récupérer votre enfant, et les contacts d'urgence.
- **Présences** : le mois de votre enfant, avec les jours présents et les absences, et la grille
  des plages horaires (Arrivée / Départ).
- **Carnet de correspondance** : le calendrier du mois (thèmes, activités, menus du jour,
  présences, jours fériés, numéros de semaine) et le journal de bord (sommeil, repas, activités
  réalisées, photos, médicaments à valider).
- **Documents** : consultez les fichiers partagés par l'assmat (PAI, contrat, attestations,
  relevé annuel pour le crédit d'impôt).
- **Règlements** : l'historique des paiements de votre famille.
- **Actualités** : les messages postés par votre assmat pour votre famille.
- **Mon compte** : changer votre mot de passe, gérer votre authentification à deux facteurs
  (code reçu sur votre téléphone en plus du mot de passe).

### Ce que vous ne pouvez pas faire

- Modifier ou supprimer des informations : seul l'assistante maternelle peut le faire.
- Accéder aux dossiers des autres familles.
- Voir les menus, le stock, la rentabilité, le calendrier global (interne) ou les paramètres de l'outil.
- Modifier les tarifs, le contrat ou les paiements (c'est l'assmat qui gère).

### Bon à savoir

- L'outil est **hors-ligne** : il fonctionne chez votre assistante maternelle, pas sur Internet.
  Vos données ne quittent jamais son ordinateur.
- Les données sont sauvegardées automatiquement.
- Le **projet d'accueil** se visualise depuis l'onglet **Présentation** (bouton
  « Visualiser le projet d'accueil »).
- Pour toute question, contactez votre assistante maternelle.

---

## 18. Cas pratiques

### 18.1 Accueillir un nouveau contrat (du premier appel au premier jour)

1. **Devis** : créez le devis avec les besoins exprimés ; renseignez le revenu fiscal N-2 ÷ 12
   → le parent voit immédiatement coût brut / aide CAF estimée / reste à charge.
   Export PDF, statut « devis envoyé ».
2. Accord → **Familles → Nouvelle famille** : contrat (dates, taux horaire 450 = 4,50 €,
   entretien, repas), statut « active ».
3. Ajoutez l'enfant (allergies, régimes, handicap éventuel) et les contacts autorisés.
4. **Planning hebdomadaire** de l'enfant (éditeur tabulaire) — il alimente
   « attendus aujourd'hui » et les listes de courses théoriques.
5. « Initialiser depuis le contrat » pour créer la première période tarifaire.
6. Documents : téléversez le contrat signé ; PAI rattaché à l'enfant si besoin.
7. Créez le compte parent (§3) et communiquez le mot de passe.
8. Premier jour : pointez l'arrivée. Le Dashboard affiche l'alerte « arrivée cette semaine ».

### 18.2 Mes courses du samedi (flux complet)

1. Stock → **Démarrer une session de scan** → caméra → je scanne mes 25 articles (3 s min. entre deux).
2. **Arrêter** → OpenFoodFacts complète 22/25 noms automatiquement.
3. Je saisis les prix payés ligne par ligne (les quantités sont préremplies des conditionnements).
4. Les 3 produits inconnus : je nomme à la main (ou je les supprime).
5. **Valider** → stocks et CMP à jour, allergènes/labels traduits via ma table de correspondance.
6. Le soir de chaque jour gardé : **Appliquer le menu** → stock pro décompté selon présents.

### 18.3 Fin de mois administratif

1. Pointage → vérifier la **régularisation** de tous les jours du mois.
2. Familles → dossier → **Règlements** : enregistrer les virements reçus ;
   les manquants passent en alerte impayés.
3. Générer le **relevé mensuel PDF** pour chaque famille (justificatif Pajemploi/CE).
4. Rentabilité (vue mois) : contrôler profit par enfant ; corriger un override oublié
   si un écart saute aux yeux.
5. Récap annuel : jeter un Å"il au compteur 2 250 h et au compteur CP.

### 18.4 Un enfant intolérant au lactose arrive

1. Fiche enfant : restriction « Sans lactose » (+ allergie si avérée).
2. Produits concernés : régimes compatibles renseignés (fiche produit ou import OFF).
3. Menus : marquez le lait sans lactose comme **remplacement** `replace_for` pour cet enfant
   dans les repas concernés — il n'est décompté que pour lui.
4. La cohérence régime est vérifiée : un ingrédient incompatible est signalé dans le menu du jour.

### 18.5 Est-ce que mon activité est rentable cette année ?

Rentabilité → vue **Année complète** : 12 points mensuels par enfant, totaux,
amortissements inclus. Comparez le profit net aux revenus CAF perçus (fiche famille)
pour valider votre tarification avant le prochain avenant.

---

## 19. Sauvegarde, sécurité, dépannage

| Sujet | Pratique |
|---|---|
| Sauvegarde | Base SQLite synchronisée OneDrive en continu (`%USERPROFILE%\OneDrive\Tool\tool.db`). Repli automatique local si OneDrive absent. |
| Accès réseau | HTTPS auto-signé, port 8443 ouvert uniquement sur le sous-réseau local (règle pare-feu dédiée). Rien n'est exposé sur Internet. |
| Mots de passe | bcrypt + verrouillage après échecs ; TOTP optionnel admin ; reset possible par un admin. |
| Page figée / ancienne version | Relancer le serveur ET Ctrl+F5. Si « service absent » pendant un enrichissement scan → une ancienne instance répond encore : fermer toutes les fenêtres puis relancer. |
| Caméra refusée | Autoriser la caméra dans le navigateur ; en HTTP simple seul localhost fonctionne (votre lanceur est en HTTPS, donc téléphone OK). |
| OpenFoodFacts injoignable | Vérifier Internet ; hors-ligne tout reste saisissable main. |
| Deux instances | Impossible désormais : le lanceur refuse de démarrer si le port 8443 est occupé et vous prévient. |
| Tests internes | `python -m pytest app/tests -q --ignore=app/tests/test_frontend_real.py --ignore=app/tests/test_js_syntax.py` depuis la racine doit rester vert (411 tests verts, 416 au plan : 339 METIER + 77 TECHNIQUE) ; + esprima 13/13. |

---

## 20. Glossaire

| Terme | Définition |
|---|---|
| CMP | Coût Moyen Pondéré : prix unitaire lissé du produit après chaque achat |
| CMG | Complément de Libre Choix du Mode de Garde (aide CAF) |
| Revenu fiscal N-2 | Revenu fiscal de référence d'il y a deux ans, base du calcul CMG |
| Barème entretien | Tranches horaires journalières → indemnité fixe par jour de présence |
| Override | Frais d'entretien particulier saisi pour UN jour précis |
| Portion par personne | Quantité de menu saisie pour UNE personne ; multipliée selon présents et paramètres |
| `replace_for` | Ingrédient de **remplacement** réservé à un ou plusieurs enfants (allergie/intolérance) : c'est l'ingrédient de substitution que l'enfant allergique reçoit à la place de l'ingrédient standard. PAS une restriction régime. La consommation de stock est différenciée : ingrédient original = total_enfants ☒ len(replace_for), ingrédient de remplacement = len(replace_for). |
| Mouvement de stock | Trace de chaque achat, consommation, ajustement ou création de produit |
| Projection CP | Estimation des jours de congés payés acquis/restants en fin d'exercice |
| Alertes | Bandeau cliquable en haut de l'interface : stock bas, impayés, menus manquants, heures sup. |
| Période tarifaire | Segment daté de tarifs ; les avenants créent des périodes, l'historique est conservé |
| Session de scan | Import temporaire multi-articles par codes-barres, validé en bloc vers le stock |
| Thème | Modèle réutilisable d'activités hebdomadaires positionnable sur une période |
| Plafond 2 250 h | Maximum annuel légal de heures travaillées pour une assistante maternelle |

---

## Historique des amendements

| Date | Sections | Contenu |
|---|---|---|
| 24/08/2026 | Toutes | Version initiale couvrant l'intégralité de l'outil (v1.22.39) |
| 26/08/2026 | 5, 7, 11, 16 | Dashboard abouti (section « Aujourd'hui », KPI groupés, taux présence, valeur stock, taux occupation), Calendrier global cellules compactes badges M/P/A/C, clarification saisie menus « 1 portion = 1 adulte », éditeur menus thème aligné sur édition directe, mise jour tests 276 verts |
| 28/08/2026 | 7, 11, 16 | Suppression de l'onglet Calendrier (remplacé par le calendrier global unique du Dashboard), le Dashboard ne conserve que la progression nutritionnelle hebdomadaire, jauges nutritionnelles = réalisé par enfant selon l'âge (portion adulte/enfant), jours sans menu = 0 %, présence réelle si jour pointé sinon planning |
| 28/08/2026 | 11 | Migration du calendrier global vers l'onglet « Calendrier global » restauré (section Suivi, sous « Pointage ») ; le Dashboard ne conserve que la progression nutritionnelle hebdomadaire |
| 28/08/2026 | 11 | Menu contextuel du calendrier enrichi : clic droit sur un jour → sous-menus Créer / Thème du jour / Activités / Menu / Pointage / Régularisation, suppression d'une activité générale, retrait d'un thème ce jour, suppression du menu du jour, pointage rapide (Arrivée/Départ/Absent) et régularisation |
| 29/08/2026 | 16 | Correction du taux d'occupation du Dashboard : désormais = présences réellement pointées / jours d'accueil prévus de la semaine, plafonné à 100 % (avant, le mélange d'unités pouvait afficher des valeurs > 100 % comme 275 %) |
| 29/08/2026 | 11 | Menu contextuel du calendrier â–¸ Menu : chaque plat du jour a sa propre poubelle (suppression d'un seul repas, sans vider tout le jour) |
| 29/08/2026 | 13 | Test d'envoi SMTP : affiche désormais une erreur explicite si l'envoi échoue (plus de faux « ✓ Email de test envoyé ») ; l'email de test part vers l'adresse du compte SMTP configuré |
| 29/08/2026 | 13 | Connexion : la double authentification (2FA) est par compte ; si un compte a la 2FA activée, la page de connexion affiche un champ de code TOTP à saisir |
| 29/08/2026 | 13 | Paramètres → Double authentification : le statut affiche maintenant si la 2FA est active ou non sur le compte connecté (bouton Activer/Désactiver adapté) |
| 29/08/2026 | 11 | Rapprochement bancaire : à la sortie de l'onglet, les transactions importées mais jamais rapprochées disparaissent ; celles déjà associées à un règlement sont conservées |
| 29/08/2026 | 11 | Tutoriel : diagrammes Mermaid désormais rendus (lib localisée dans `vendor/`, plus de blocage CDN) ; en « Mode d'emploi » depuis l'espace parent, seuls le Guide des parents (vue simplifiée) est affiché |
| 30/08/2026 | 4, 12 | Correction de la formule CMG « emploi direct » (conformité réforme CAF 01/09/2025) : le reste à charge = coût horaire de garde plafonné × (revenu mensuel × taux d'effort) ÷ coût horaire de référence (4,85 €/h assmat), au lieu de revenu × taux directement. Le CMG surestimé (ex. 1188,90 € → ~978 € sur un cas parent isolé) est maintenant aligné sur le simulateur CAF. Ajout d'un champ « Coût horaire de référence » dans le barème CMG (Paramètres). Le parent isolé ne réduit plus le taux d'effort (avantage réglementaire hors périmètre de l'estimateur). |
| 31/08/2026 | 7.3, 16, 19 | Revue de couverture : l'« Import de ticket de caisse / OCR » (§7.3) décrit une fonctionnalité **non implémentée** — section reformulée pour l'indiquer (saisie manuelle / session de scan à la place) ; §16 référence « tickets » retirée de la table des unités ; §19 nombre de tests mis à jour (310). |
| 02/09/2026 | 9 | Documentation dédiée des automatismes par statut de devis (dates remplies auto, passage de la famille en `active` à l'accord, auto-activation des familles `pending` dont la date de contrat est atteinte, suppression d'un devis) — voir [`docs/PIPELINE_DEVIS.md`](../docs/PIPELINE_DEVIS.md). |
| 02/09/2026 | 6, 9 | Onglet Familles : bouton **Supprimer** (suppression définitive avec confirmation, cascade complète : enfants, contrats, paiements, devis, dépenses, activités, comptes parents). Filtre par défaut = **Actives** (les autres statuts restent accessibles via les chips). Onglet Devis : la modification d'un devis ouvre désormais une **modale** au-dessus de l'onglet, le formulaire original reste intact pour enchaîner un nouveau devis. SMTP : identifiants (`smtp_user`, `smtp_from`, `smtp_password`) ne sont plus jamais renvoyés par `GET /api/settings` (sécurité). |
| 04/09/2026 | 10 | Règles CP définitivement fixées (oralement) : acquisition `ceil((work_weeks/4)*2.5)` systématique (arrondi supérieur toujours) ; bonus enfants **+2 jours forfaitaires** dès qu'au moins un enfant de moins de 15 ans est à charge (pas +2 par enfant) ; décompte par **semaine calendrier** — 1re semaine (du 1er jour travaillé au samedi) = 3 ouvrables pour un planning 1 j/sem, semaines suivantes = 6 si la période atteint le samedi de la semaine (sinon 0). |
| 04/09/2026 | 6, 9, 15 | Refonte UI : le **Récap annuel** est désormais intégré au **Tableau de bord** (cartes KPI + tableau contrats + bouton PDF dans la barre d'actions) — l'onglet sidebar Récap annuel est supprimé. L'onglet **Familles** est converti en groupe de sous-onglets : **Familles** (liste + dossiers) / **Devis** (formulaire, barème CMG, liste) / **Contrats** (récapitulatif annuel des contrats en cours, aussi accessible depuis le Dashboard). La sidebar ne contient plus l'entrée « Devis » seule. |
| 04/09/2026 | 12.5, 15 | Étape 2 — onglet **Rapprochement bancaire** supprimé, remplacé par **Suivi des règlements** (liste enrichie des règlements attendus pour le mois, modale de validation avec statut + date + flag « payé en retard », KPI retard moyen / compteur par famille / top familles en retard, codes couleurs). Étape 3 — Dashboard : nouveau groupe **Finances du mois** (8 cartes compactes : profit mensuel, taux de marge nette, marge horaire, couverture immobilisations, règlements en retard, retard moyen, impayés en cours, bouton vers l'onglet Suivi) avec chips cliquables pour le top familles. Bloc « Projection congés payés » supprimé du Dashboard (redondant avec le Récap annuel). KPI rentabilité restaurés depuis l'historique. 5 nouveaux tests (`test_dashboard_kpi_renta_late.py`). |
| 04/09/2026 | 15 | Étape 4 — Dashboard : nouveaux groupes **Stock & immobilisations** (ruptures, stock bas, valeur stock, amortissement mensuel + valeur nette, tuiles cliquables) et **Familles** (tableau par famille : enfants, impayés, retard paiement max, retard arrivée, absences, heures sup mois/année, heures contractualisées/semaine, ligne cliquable vers le dossier famille). Bouton **Pointer maintenant** dans la barre d'actions → modale de pointage manuel pour une date donnée (parents appellent, assmat pointe hors planning). Endpoint `POST /api/attendance/manual` créé. **Bouclier 500** sur `conges/calc`, `conges/forecast`, `annual-recap` (try/except autour de `_conges_legal` qui renvoie `{error: ...}` au lieu de planter). 15 nouveaux tests (`test_dashboard_stats_stock_assets.py` × 6, `test_dashboard_500_safety.py` × 5, `test_dashboard_families_stats.py` × 9 dont families-stats + manual pointage). Suite : 461/461 verts. |
| 04/09/2026 | 5, 14 | Onglet **Pointage** enrichi d'un 3e sous-onglet « Vue mensuelle pointages » : mini-calendrier par enfant (heures réelles vs planifiées, heures anormales en rouge = supp / complémentaires / à rattraper, absences en bleu, clic sur un jour pour régulariser). Reprend le contenu de l'ancien « Détail du mois » de l'onglet Rentabilité. Le bloc **« Rentabilité du mois »** du **Tableau de bord** permet désormais de naviguer entre les mois via un sélecteur â—€ â–¶ (comme dans l'onglet Rentabilité). |
| 06/09/2026 | 6 | Dossier famille : onglet **« Enfants »** restauré dans la barre (cartes enfant : contrat/tarif par enfant, planning, allergies, détail CMG). Onglet **« Plannings »** : grille hebdomadaire globale des horaires de chaque enfant. Onglet **« Famille »** réorganisé : contacts en haut à gauche, données applicables en haut à droite, et **tableau CMG cumul** de tous les enfants actifs en dessous. Rapport **Bulletin** : la section **Déclaration Pajemploi** est désormais **par enfant gardé** (heures, salaire net, entretien, repas, montant total de chaque enfant), conformément au remplissage enfant par enfant du site Pajemploi. |
| 07/09/2026 | 8 | Session de scan : retouche de la nature d'un article scanné possible (colonne Nature). La nature saisie manuellement est **conservée pendant la session** (l'enrichissement OFF ne l'écrase plus) et **appliquée au produit à la validation**, en priorité sur la catégorie OpenFoodFacts. Nouvelles natures par défaut : « Compote », « Goûter (biscuit…) », « Produits transformés ». |
| 07/09/2026 | 7.6 | Fiche produit : documentation de la **saisie manuelle** des valeurs nutritionnelles / Nutri-Score / labels / allergènes / régimes / nature + bouton « Rechercher » (re-questionne OpenFoodFacts) pour les produits scannés sans donnée OFF. |
| 07/09/2026 | 9 | Devis : **un devis par enfant** — après sauvegarde, le formulaire repart à neuf (enregistrer un 2e enfant crée un nouveau devis, sans écraser le 1er) ; modification d'un devis existant via le bouton « Modifier ». Rappel : la CMG est estimée sur **chaque** devis.
| 07/09/2026 | menus | Stock : « Appliquer le menu » consomme désormais **au moins 1 unité** par ingrédient dès qu'un enfant est présent (avec les proportions par âge < 100 %, une portion « 1 pot » ne déduisait RIEN du stock). Redémarrer l'outil (main.py modifié).

*Pour compléter ce document lors d'une évolution : ajouter une ligne ci-dessus et détailler
la section concernée.*





