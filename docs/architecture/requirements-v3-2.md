# Cahier des charges fonctionnel âââ€š¬ââ‚¬Å“ Mon outil d'accueil (v3.2, version locale-first)

## 1. Objectif du produit

L'outil est une application de gestion locale pour assistante maternelle, pensÃ©e pour fonctionner sans hÃ©bergement ni dÃ©pendance internet au dÃ©marrage.

Le produit doit couvrir la gestion quotidienne dâââ€š¬ââ€¢une micro-crÃ¨che / assistante maternelle :
- familles et enfants,
- prÃ©sence / pointage quotidien,
- planning hebdomadaire,
- repas, allergies et prÃ©fÃ©rences,
- stock des ingrÃ©dients,
- coÃ»ts et rentabilitÃ©,
- relevÃ©s mensuels et suivi de paiement.

Le principe gÃ©nÃ©ral est : local-first, offline, simple, fiable, sÃ©curisÃ©, sans frais tant que le produit nâââ€š¬ââ€¢est pas validÃ©.

---

## 2. Contraintes mÃ©tier et stratÃ©gie de mise en Åââ‚¬Å“uvre

### 2.1. Vision produit
- Lâââ€š¬ââ€¢application doit Ãªtre utilisable sur un PC local, sans serveur distant.
- Les donnÃ©es sont stockÃ©es localement dans un fichier SQLite dans le dossier OneDrive de lâââ€š¬ââ€¢utilisateur, avec un chemin configurable.
- Lâââ€š¬ââ€¢interface doit Ãªtre ergonomique, mobile-first, et proche dâââ€š¬ââ€¢une application native (PWA ou frontend simple servi localement).
- Lâââ€š¬ââ€¢assistante maternelle est lâââ€š¬ââ€¢administratrice principale du systÃ¨me.
- Les parents ne doivent pas Ãªtre exposÃ©s dans le MVP local ; leur accÃ¨s est une Ã©tape future, avec sÃ©curitÃ© renforcÃ©e.

### 2.2. PrioritÃ©s fonctionnelles
1. Gestion de base des familles et enfants.
2. Pointage quotidien et absences.
3. Planning rÃ©current hebdomadaire.
4. Suivi des repas et du stock.
5. ContrÃ´le de gestion et KPI.
6. RelevÃ©s et rapprochement financier.
7. SÃ©curisation des fichiers et protection de la vie privÃ©e.

---

## 3. Modules fonctionnels

### 3.1. IdentitÃ© et familles

#### FonctionnalitÃ©s
- CrÃ©er un espace de travail local.
- Ajouter une famille avec nom et statut.
- Ajouter les responsables lÃ©gaux.
- Ajouter plusieurs enfants par famille.
- GÃ©rer les enfants actifs / inactifs.
- Renseigner des mots-clÃ©s de rapprochement bancaire pour les paiements.

#### RÃ¨gles de gestion
- Une famille peut avoir plusieurs enfants.
- Un enfant appartient Ã  une famille unique.
- Les enfants actifs sont ceux pris en charge dans le planning courant.

---

### 3.2. Enfants et fiches individuelles

#### DonnÃ©es Ã  enregistrer
- prÃ©nom, nom
- date de naissance
- famille dâââ€š¬ââ€¢appartenance
- allergies bloquantes
- prÃ©fÃ©rences / âââ€š¬Åâ€œnâââ€š¬ââ€¢aime pasâââ€š¬
- restrictions alimentaires ou mÃ©dicales
- historique de prÃ©sence

#### RÃ¨gles de gestion
- Les allergies sont bloquantes et doivent Ãªtre clairement sÃ©parÃ©es des prÃ©fÃ©rences.
- Les prÃ©fÃ©rences ne doivent pas Ãªtre traitÃ©es comme des allergies.
- Les saisies doivent se faire par liste, avec ajout dâââ€š¬ââ€¢Ã©lÃ©ments individuels, sans virgules dans un mÃªme champ.
- Un enfant doit pouvoir Ãªtre ajoutÃ©, modifiÃ© et dÃ©sactivÃ© sans suppression brutale.

---

### 3.3. Planning hebdomadaire et prÃ©sence

#### FonctionnalitÃ©s
- DÃ©finir un planning hebdomadaire rÃ©current par enfant.
- DÃ©finir lâââ€š¬ââ€¢heure dâââ€š¬ââ€¢arrivÃ©e et de dÃ©part prÃ©vue par jour.
- Faire un pointage rÃ©el du jour : arrivÃ©e, dÃ©part, absence.
- Afficher les enfants attendus aujourdâââ€š¬ââ€¢hui et ceux prÃ©sents.

#### RÃ¨gles de gestion
- Un planning est dÃ©fini par enfant et par jour de la semaine.
- Les heures rÃ©elles sont enregistrÃ©es dans un journal de prÃ©sence.
- Lâââ€š¬ââ€¢absence doit Ãªtre explicitable par une raison claire (maladie, congÃ©, etc.).
- Le pointage aide au calcul du temps dâââ€š¬ââ€¢accueil rÃ©el.

---

### 3.4. Repas, aliments et stock

#### FonctionnalitÃ©s
- GÃ©rer les produits alimentaires et les ingrÃ©dients.
- Enregistrer les achats et recalculer automatiquement le coÃ»t moyen pondÃ©rÃ© (CMP).
- Suivre les quantitÃ©s en stock.
- Associer des labels et des allergÃ¨nes Ã  chaque produit.
- DÃ©finir des recettes / menus.

#### RÃ¨gles de gestion
- Le CMP est calculÃ© sur le coÃ»t total consommÃ© et la quantitÃ© totale stockÃ©e.
- Les allergies et labels doivent Ãªtre renseignÃ©s explicitement et lisiblement.
- Les recettes doivent pouvoir faire rÃ©fÃ©rence Ã  plusieurs produits avec quantitÃ©s.
- Le stock doit Ãªtre visible facilement dans lâââ€š¬ââ€¢interface.

---

### 3.5. ContrÃ´le de gestion / rentabilitÃ©

#### KPI attendus
- heures dâââ€š¬ââ€¢accueil cumulÃ©es
- valeur du stock
- coÃ»t moyen dâââ€š¬ââ€¢une recette
- revenu estimÃ© selon le modÃ¨le de facturation ou de forfait
- Ã©cart de couverture / marge indicative

#### RÃ¨gles de gestion
- Les KPI doivent reposer sur les donnÃ©es rÃ©elles enregistrÃ©es dans lâââ€š¬ââ€¢application.
- Les calculs doivent rester lisibles et comprÃ©hensibles par lâââ€š¬ââ€¢assistante maternelle.
- Les indicateurs ne doivent pas Ãªtre âââ€š¬Åâ€œcachÃ©sâââ€š¬ dans des mathÃ©matiques opaques.

---

### 3.6. RelevÃ©s mensuels et paiements

#### FonctionnalitÃ©s
- Suivre les frais et prestations pour la famille.
- GÃ©rer le statut de paiement : payÃ© / partiellement payÃ© / impayÃ©.
- Produire un relevÃ© mensuel dâââ€š¬ââ€¢heures rÃ©elles / frais.
- Importer des donnÃ©es bancaires (CSV, OFX ou Ã©quivalent) dans une logique de rapprochement.

#### RÃ¨gles de gestion
- Le logiciel nâââ€š¬ââ€¢est pas un logiciel de paie officiel ; il garde une logique de relevÃ© simplifiÃ©.
- Le rapprochement bancaire est une aide de gestion, pas un moteur de facturation lourd.
- Les donnÃ©es bancaires doivent Ãªtre minimisÃ©es et protÃ©gÃ©es.

---

### 3.7. SÃ©curitÃ© et chiffrement local

#### Objectifs
- ProtÃ©ger les donnÃ©es des enfants et le contenu de leur dossier.
- Garder les donnÃ©es locales, sans exposition immÃ©diate au web.
- PrÃ©parer lâââ€š¬ââ€¢avenir avec une sÃ©curitÃ© renforcÃ©e pour le mode parent.

#### Exigences
- Base SQLite locale, avec stockage dans un dossier OneDrive ou un dossier choisi par lâââ€š¬ââ€¢utilisateur.
- Sauvegarde automatique dans un environnement utilisateur dotÃ© dâââ€š¬ââ€¢une synchronisation fiable.
- Chiffrement local des documents sensibles avant stockage.
- Aucune transmission de donnÃ©es parents Ã  parents.
- SÃ©paration stricte des familles et de leurs donnÃ©es.

---

## 4. UX / Interface

### Exigences de conception
- Interface claire, fiable, agrÃ©able.
- Mobile-first, avec dimensions adaptÃ©es aux tablettes et smartphones.
- Gestion des listes par âââ€š¬Åâ€œajout dâââ€š¬ââ€¢Ã©lÃ©mentsâââ€š¬ plutÃ´t que champs CSV.
- Visualisation rapide des enfants du jour et de leurs statuts.
- Ãââ‚¬°cran dâââ€š¬ââ€¢accueil dÃ©diÃ© Ã  la journÃ©e : prÃ©sent / attendu / absent / allergie.
- Ãââ‚¬°cran de planning facilement modifiable.
- Ãââ‚¬°cran de stock et de menus lisible pour la gestion quotidienne.

### RÃ¨gles UX importantes
- Les allergies doivent apparaÃ®tre sous forme de checklist ou de tags lisibles.
- Les prÃ©fÃ©rences doivent Ãªtre saisies dans une liste qui permet dâââ€š¬ââ€¢ajouter, retirer et rÃ©ordonner Ã©ventuellement.
- Les champs de type âââ€š¬Åâ€œCSVâââ€š¬ doivent Ãªtre Ã©vitÃ©s dans le produit local.

---

## 5. Exigences non fonctionnelles

### 5.1. Performance
- Le logiciel doit Ãªtre rÃ©actif, mÃªme en local, sur un PC standard.
- Lâââ€š¬ââ€¢interface doit se rafraÃ®chir sans lourdeur.

### 5.2. FiabilitÃ©
- Les donnÃ©es doivent rester cohÃ©rentes et lisibles lors dâââ€š¬ââ€¢un redÃ©marrage.
- Les actions critiques doivent Ãªtre journalisÃ©es au minimum localement.

### 5.3. ConfidentialitÃ©
- Les donnÃ©es sensibles ne doivent Ãªtre accessibles quâââ€š¬ââ€¢au compte administrateur local.
- Les accÃ¨s parents sont Ã  traiter comme une phase distincte.

### 5.4. ExtensibilitÃ©
- Le code doit Ãªtre compatible avec une future migration vers PostgreSQL / web.
- Le backend doit rester compatible avec une architecture API.

---

## 6. MVP Ã  dÃ©livrer en prioritÃ©

### PrioritÃ© 1 âââ€š¬ââ‚¬Å“ Must have
- crÃ©ation de familles et enfants
- allergies, prÃ©fÃ©rences et restrictions
- pointage prÃ©sent / absent / dÃ©part
- planning hebdomadaire
- stock et CMP
- repas / menus / recettes
- KPI de rentabilitÃ© basique
- stockage SQLite local dans OneDrive
- lancement local via script .bat

### PrioritÃ© 2 âââ€š¬ââ‚¬Å“ Should have
- historique de prÃ©sence
- relevÃ©s mensuels
- rapprochement bancaire simple (CSV)
- export simple des donnÃ©es

### PrioritÃ© 3 âââ€š¬ââ‚¬Å“ Could have
- mode parent sÃ©curisÃ©
- synchronisation cloud
- MFA et accÃ¨s distant
- chiffrement avancÃ© des documents

---

## 7. CritÃ¨res dâââ€š¬ââ€¢acceptation du MVP

Le MVP est validÃ© si :
1. lâââ€š¬ââ€¢application dÃ©marre localement sans installation lourde ;
2. un administrateur peut gÃ©rer les familles et enfants ;
3. lâââ€š¬ââ€¢assistante maternelle peut faire un pointage quotidien ;
4. le logiciel affiche les enfants attendus et prÃ©sents ;
5. les allergies et prÃ©fÃ©rences sont gÃ©rÃ©es sÃ©parÃ©ment comme listes lisibles ;
6. le stock et le CMP fonctionnent ;
7. les KPI de rentabilitÃ© basiques sont visibles ;
8. la base est sauvegardÃ©e dans un dossier local configurable (OneDrive par dÃ©faut).

---

## 8. Prochaine Ã©tape de dÃ©veloppement

La suite doit Ãªtre dÃ©coupÃ©e en lots de travail testables :
- Lot 1 : familles, enfants, accueil quotidien
- Lot 2 : planning rÃ©current et pointages
- Lot 3 : repas, stock et CMP
- Lot 4 : KPI et rentabilitÃ©
- Lot 5 : relevÃ©s, paiements et rapprochement bancaire
- Lot 6 : sÃ©curisation locale / prÃ©paration de la phase parent

Cette structure correspond aux besoins rÃ©ellement exprimÃ©s dans le projet et fournit une base solide pour le dÃ©veloppement sans retomber dans un prototype trop gÃ©nÃ©rique.
