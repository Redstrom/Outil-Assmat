"""Version unique de l'outil.

Source de vérité pour :
- la version exposée dans l'UI (admin + login)
- l'endpoint public /api/public/version
- le changelog

Format : semver court (MAJOR.MINOR). Le compteur de tests sert d'indicateur
de santé mais n'est pas inclus dans la version.

Historique :
- 1.0 : première release Gertrude
- 1.22.39 : version d'origine du dossier gertrude-1.22.39 (conservée pour
  compatibilité des notes de release)
- 2.0 : refonte majeure (PIPELINE_DEVIS, propagation OFF, scan corrigé,
  cycle de vie familles corrigé, syntaxe admin.html corrigée, etc.)
- 2.1 : alignement de la version FastAPI sur ce fichier
"""
VERSION = "2.1"
VERSION_NAME = "Mon outil d'accueil"
