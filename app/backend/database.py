import datetime
import uuid
from sqlalchemy import create_engine, Column, String, Integer, Float, Boolean, Date, Time, DateTime, ForeignKey, JSON, Text, UniqueConstraint
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from config import get_sqlite_db_url

Base = declarative_base()

def get_uuid():
    return str(uuid.uuid4())

# --- MODULE IDENTITY & AUTHENTICATION ---

class Workspace(Base):
    __tablename__ = 'workspaces'
    id = Column(String, primary_key=True, default=get_uuid)
    name = Column(String, nullable=False)
    capacity = Column(Integer, nullable=False, default=4)
    # Paramétrage hors famille (assmat) : tarif repas par défaut si la famille
    # n'a pas renseigné de repas dans sa période tarifaire. Cents d'euros.
    default_meal_fee_cents = Column(Integer, nullable=True)
    # Barème CMG (Complément de libre choix du mode de garde) pour l'estimateur
    # de devis. Mis à jour chaque année (sources : barème CAF / Urssaf).
    # Ex: {"year": 2026, "cout_median_cents": 491, "plafond_horaire_cents": 809,
    #      "revenu_plancher_cents": 81402, "revenu_plafond_cents": 850000,
    #      "taux_effort": {"1": 0.0619, "2": 0.0516, "3": 0.0413, "4": 0.0310, "8": 0.0206}}
    cmg_bareme_json = Column(JSON, nullable=True)
    # Congés payés : jours déjà pris dans l'année (assmat = 30 jours ouvrables/an,
    # soit 5 semaines). Récapitulatif annuel : CP restants = 30 - cp_pris_days.
    cp_pris_days = Column(Integer, nullable=True)
    # Périodes de congés déclarées (listes de {start, end}) pour le calcul légal :
    # période de référence 1er juin — 31 mai, 2,5 j ouvrables / 4 semaines d'accueil,
    # arrondi supérieur, plafond 30 j, +2 j par enfant à charge (<15 ans) plafonné à 30.
    conges_periods = Column(JSON, nullable=True)
    # Semaines d'accueil travaillées par an (base du calcul des jours acquis).
    work_weeks = Column(Integer, nullable=True)
    # Enfants de la nounou à charge de moins de 15 ans (bonus +2 j de CP chacun).
    children_in_charge = Column(Integer, nullable=True)
    # Mode de versement des congés payés : june (en juin) | principal (à la prise
    # principale) | monthly (au fil de l'eau, 10 % chaque mois). Maintien de salaire
    # comparé à la règle des 10 % (le plus favorable retenu).
    cp_payment_mode = Column(String, nullable=True)
    # Apports nutritionnels de référence (jauges des menus). Rien n'est codé en dur
    # dans le logiciel : ces cibles sont configurables (ex: kcal, proteins_g—).
    nutrition_targets = Column(JSON, nullable=True)
    # Table de correspondance des unités (stock — menus — saisies) : liste
    # configurable [{unit, base, factor}]. « g » base grammes, « ml » base millilitres,
    # « unit » base pièces. Ex: {"unit": "kg", "base": "g", "factor": 1000}.
    unit_conversions = Column(JSON, nullable=True)
    # Barème d'entretien par tranche horaire journalière : liste configurable
    # [{heures_min, montant_cents}]. Le montant du jour est le forfait de la tranche
    # contenant les heures réelles (montant NULL = entretien tarifaire du contrat).
    # Le surplus au-dessus de l'entretien du contrat = « surtaxe heures sup », préremplie
    # dans la ligne « Frais indirects » mensuelle des familles (Familles — Règlements).
    entretien_bareme = Column(JSON, nullable=True)
    # Table de correspondance tags OpenFoodFacts — allergènes/nutriments de l'outil.
    # {"allergen_tags": {"gluten": "Gluten", "peanuts": "Arachides", ...},
    #  "label_tags": {"organic": "Bio", "en:fair-trade": "Commerce équitable", ...}}
    allergen_tag_map = Column(JSON, nullable=True)
    # Tags OFF non mappés collectés lors des lookups/scan, en attente de mapping :
    # liste de {barcode, tag} sans doublons.
    product_with_unmapped_off_tags = Column(JSON, nullable=True)
    # Ensemble des tags non mappés collectés (distinct).
    unmapped_off_tags = Column(JSON, nullable=True)
    # Liste configurable des natures de produits (regroupement dans Achat rapide).
    # ["Viande porc", "Légumes", "Fruits", ...] — les valeurs par défaut sont dans main.py.
    product_natures = Column(JSON, nullable=True)
    # Table de correspondance catégories OpenFoodFacts — natures de l'outil.
    # [{"off_tag": "vegetables", "target": "Légumes"}, ...]
    product_nature_map = Column(JSON, nullable=True)
    # Table de correspondance unique OFF — outil (remplace allergen_tag_map + product_nature_map)
    # [{"off_tag": "fruits", "target": "Fruits", "category": "nature"}, ...]
    # category = label, allergene, regime, nature
    off_tag_map = Column(JSON, nullable=True)
    # Règles de propagation : quand une cible est appliquée, ajouter aussi d'autres cibles.
    # [{"source": "Lait", "add_nature": "Produit laitier"}, {"source": "Fruits", "add_regime": ["Végan", "Végétarien"]}]
    off_target_rules = Column(JSON, nullable=True)
    # Nom personnalisé de l'outil (affiché dans la navbar, la page de connexion—).
    tool_name = Column(String, nullable=True)
    # Icône personnalisée de l'outil (data-URL PNG 64x64, redimensionnée côté client).
    # Sert de favicon et de badge dans la navbar / page de connexion.
    tool_icon = Column(Text, nullable=True)
    # Initiales affichées quand aucune icône n'est définie (2-3 caractères max).
    tool_initials = Column(String, nullable=True)
    # Proportions repas : % d'un repas adulte par rapport à un enfant (ex: 1.5 = 150%)
    meal_adult_ratio = Column(Float, nullable=False, default=1.5)
    # Nombre d'adultes de l'assmat (pour calcul liste de courses perso)
    meal_adult_count = Column(Integer, nullable=False, default=2)
    # Nombre d'enfants de l'assmat (pour calcul liste de courses perso)
    meal_assmat_children_count = Column(Integer, nullable=False, default=1)
    # Proportions de l'assiette adulte selon l'âge de l'enfant (liste de courses perso) :
    # {"0-3m": 40, "3-6m": 50, "6-12m": 65, "12-24m": 80, "24m+": 100} — % par tranche.
    meal_age_targets = Column(JSON, nullable=True)
    # Configuration SMTP pour les envois d'emails (documents, alertes—).
    smtp_host = Column(String, nullable=True)
    smtp_port = Column(Integer, nullable=True)
    smtp_user = Column(String, nullable=True)
    smtp_password = Column(String, nullable=True)
    smtp_from = Column(String, nullable=True)
    smtp_use_tls = Column(Boolean, nullable=False, default=True)

    # --- Vitrine / page parent (hero, missions, services, projet d'accueil) ---
    # Phrase d'accroche affichee en hero (ex: "Un accueil chaleureux et bienveillant").
    showcase_slogan = Column(String, nullable=True)
    # Description courte (2-3 phrases) sous le slogan.
    showcase_description = Column(String, nullable=True)
    # Plages horaires d'accueil (texte libre : "Lundi au vendredi, 7h30 - 18h30").
    showcase_horaires = Column(String, nullable=True)
    # Liste des grandes missions de l'assmat (JSON liste[str], ex: ["Accompagner l'autonomie"]).
    showcase_missions = Column(JSON, nullable=True)
    # Liste des services proposes (JSON liste[str], ex: ["Repas bio", "Sorties au parc"]).
    showcase_services = Column(JSON, nullable=True)
    # Paragraphe "Pourquoi moi / pas quelqu'un d'autre".
    showcase_pourquoi_moi = Column(String, nullable=True)
    # Image de hero (data-URL PNG/JPEG, max 2 Mo).
    showcase_hero_image = Column(Text, nullable=True)
    # Chemin ou nom du fichier PDF du projet d'accueil (depose dans documents du workspace).
    showcase_projet_accueil_pdf = Column(String, nullable=True)

    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    users = relationship("User", back_populates="workspace", cascade="all, delete-orphan")
    families = relationship("Family", back_populates="workspace", cascade="all, delete-orphan")

class User(Base):
    """
    Modèle utilisateur pour Admin et Parents
    - Admin : email=admin@creche.fr, role='admin', family_id=NULL
    - Parent : email=parent@email.fr, role='parent', family_id=<family_id>
    """
    __tablename__ = 'users'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    email = Column(String, unique=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    
    # Gestion de compte
    role = Column(String, nullable=False, default="parent")  # 'admin', 'parent'
    status = Column(String, nullable=False, default="pending")  # 'pending', 'active', 'blocked', 'password_expired'
    is_active = Column(Boolean, nullable=False, default=True)
    
    # Lien parent -> enfant (NULL pour admin)
    family_id = Column(String, ForeignKey('families.id', ondelete='CASCADE'), nullable=True)
    
    # Dates importantes
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    last_login = Column(DateTime, nullable=True)
    password_change_deadline = Column(DateTime, nullable=True)  # Null = pas de deadline, sinon date limite pour changer PW
    
    # Sécurité
    failed_login_attempts = Column(Integer, default=0)
    last_failed_login = Column(DateTime, nullable=True)

    # Contact
    phone = Column(String, nullable=True)

    # 2FA (TOTP) — colonnes prévues pour le lot « sécurité avant publication ».
    # Ne pas implémenter la logique 2FA maintenant, le schéma est prêt.
    totp_secret = Column(String, nullable=True)   # Secret TOTP (base32), NULL si 2FA inactif
    totp_enabled = Column(Boolean, nullable=False, default=False)
    
    workspace = relationship("Workspace", back_populates="users")
    family = relationship("Family", back_populates="parent_accounts")

# --- MODULE FAMILIES & CHILDREN ---

class Family(Base):
    __tablename__ = 'families'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    name = Column(String, nullable=False)
    status = Column(String, nullable=False, default="draft") # 'draft', 'pending', 'active', 'closed'
    
    # àléments contractuels
    contract_start_date = Column(Date, nullable=True)
    contract_end_date = Column(Date, nullable=True)  # fin de contrat / renouvellement (alertes)
    weekly_schedule = Column(JSON, nullable=True)  # {"lundi": "08:00-18:00", "mardi": "08:00-18:00", ...}
    special_requests = Column(JSON, nullable=True, default=list)  # ["Régime végan", "Pas de cacahuètes"]
    
    # Facturation contractualisée
    hourly_rate = Column(Integer, nullable=True)  # cents d'euros
    maintenance_fee = Column(Integer, nullable=True)  # cents d'euros/jour (entretien journalier)
    max_additional_fees = Column(Integer, nullable=True)  # cents d'euros/mois
    payment_mode = Column(String, nullable=True)  # 'virement', 'liquide', 'Pajemploi+'
    payment_delay_days = Column(Integer, nullable=True)  # jour de paiement dans le mois (ex: 5 = le 5 du mois)
    absence_policy = Column(String, nullable=True)  # Texte détaillé
    revenus_caf_mensuel_cents = Column(Integer, nullable=True)  # revenus CAF mensuels des parents, en cents (estimation CMG)
    revenu_fiscal_n2_cents = Column(Integer, nullable=True)  # revenu fiscal N-2 annuel, en cents
    parent_isole = Column(Boolean, nullable=False, default=False)  # parent isolé (taux CMG réduit)
    garde_alternée = Column(Boolean, nullable=False, default=False)  # garde alternée (crédit d'impôt divisé par 2)
    
    # Metadata
    reconciliation_keywords = Column(JSON, nullable=True, default=list)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    workspace = relationship("Workspace", back_populates="families")
    guardians = relationship("Guardian", back_populates="family", cascade="all, delete-orphan")
    children = relationship("Child", back_populates="family", cascade="all, delete-orphan")
    parent_accounts = relationship("User", back_populates="family", cascade="all, delete-orphan")
    payments = relationship("FamilyPayment", back_populates="family", cascade="all, delete-orphan")
    indirect_costs = relationship("FamilyIndirectCost", back_populates="family", cascade="all, delete-orphan")
    cp_settlements = relationship("FamilyCPSettlement", back_populates="family", cascade="all, delete-orphan")
    tariffs = relationship("FamilyTariff", back_populates="family", cascade="all, delete-orphan", order_by="FamilyTariff.start_date")
    documents = relationship("FamilyDocument", back_populates="family", cascade="all, delete-orphan")
    activity_plans = relationship("ActivityPlan", back_populates="family", cascade="all, delete-orphan")
    devis = relationship("Devis", back_populates="family", cascade="all, delete-orphan")

class FamilyTariff(Base):
    """Période tarifaire : taux horaire + entretien + tarif repas applicables à partir d'une date.
    La période avec la start_date la plus récente (<= aujourd'hui) est la période courante.
    meal_fee NULL = tarif repas par défaut du workspace (paramétrage hors famille)."""
    __tablename__ = 'family_tariffs'
    id = Column(String, primary_key=True, default=get_uuid)
    family_id = Column(String, ForeignKey('families.id', ondelete='CASCADE'), nullable=False)
    start_date = Column(Date, nullable=False)
    hourly_rate = Column(Integer, nullable=False)  # cents d'euros/heure
    maintenance_fee = Column(Integer, nullable=False)  # cents d'euros/jour (entretien journalier)
    meal_fee = Column(Integer, nullable=True)  # cents d'euros/repas ; NULL = défaut workspace
    comment = Column(String, nullable=True)  # ex: "Avenant du 15/08 : revalorisation", "Période initiale (contrat)"
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    family = relationship("Family", back_populates="tariffs")

class FamilyDocument(Base):
    """Document du dossier famille (contrat, pièces partagées). Stocké sur disque.
    shared=False : visible admin uniquement (Éœil fermé) ; True : partagé aux parents."""
    __tablename__ = 'family_documents'
    id = Column(String, primary_key=True, default=get_uuid)
    family_id = Column(String, ForeignKey('families.id', ondelete='CASCADE'), nullable=False)
    filename = Column(String, nullable=False)       # nom original
    stored_name = Column(String, nullable=False)     # nom unique sur disque
    description = Column(String, nullable=True)
    content_type = Column(String, nullable=True)
    size_bytes = Column(Integer, nullable=False, default=0)
    shared = Column(Boolean, nullable=False, default=False)  # visible par les parents
    uploaded_at = Column(DateTime, default=datetime.datetime.utcnow)
    # Document rattaché à un enfant (ex: PAI). child_id=NULL = document famille générique.
    child_id = Column(String, ForeignKey('children.id', ondelete='CASCADE'), nullable=True)
    # 'doc' = document générique, 'pai' = protocole d'accueil individualisé
    document_type = Column(String, nullable=False, default='doc')

    family = relationship("Family", back_populates="documents")

class ActivityPlan(Base):
    """Activité prévue pour une famille à une date (préremplissage du carnet)."""
    __tablename__ = 'activity_plans'
    id = Column(String, primary_key=True, default=get_uuid)
    family_id = Column(String, ForeignKey('families.id', ondelete='CASCADE'), nullable=False)
    date = Column(Date, nullable=False)
    description = Column(String, nullable=False)
    start_time = Column(String, nullable=True)
    end_time = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    family = relationship("Family", back_populates="activity_plans")

class GeneralActivity(Base):
    """Activité générale de la structure (vaut pour tous les enfants), multi-jours.
    recurrence : "once" (un seul jour), "daily" (chaque jour de start_date à end_date),
    "weekly" (même jour de semaine que start_date, entre start_date et end_date)."""
    __tablename__ = 'general_activities'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    theme_id = Column(String, ForeignKey('themes.id', ondelete='SET NULL'), nullable=True)
    title = Column(String, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    recurrence = Column(String, nullable=False, default='once')   # once | daily | weekly
    start_time = Column(String, nullable=True)                    # "HH:MM"
    end_time = Column(String, nullable=True)
    color = Column(String, nullable=True)                         # hex ou nom CSS
    notes = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    theme = relationship("Theme", back_populates="applied_instances")

class Theme(Base):
    """Thème d'activités (template réutilisable). Contient des activités
    prédéfinies par jour de la semaine ; positionner un thème sur le calendrier
    crée des GeneralActivity et/ou des WeeklyMenu à partir de ce template."""
    __tablename__ = 'themes'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    name = Column(String, nullable=False)
    description = Column(String, nullable=True)
    color = Column(String, nullable=True)
    repeat_yearly = Column(Boolean, default=False)
    repeat_week_start = Column(Integer, nullable=True)
    repeat_week_end = Column(Integer, nullable=True)
    favorite_menu_ids = Column(JSON, nullable=True, default=list)  # [menu_id, ...]
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    activities = relationship("ThemeActivity", back_populates="theme", cascade="all, delete-orphan")
    theme_menus = relationship("ThemeMenu", back_populates="theme", cascade="all, delete-orphan")
    applied_instances = relationship("GeneralActivity", back_populates="theme")

class ThemeActivity(Base):
    """Activité prédéfinie d'un thème. day_of_week : 1=Lundi — 7=Dimanche."""
    __tablename__ = 'theme_activities'
    id = Column(String, primary_key=True, default=get_uuid)
    theme_id = Column(String, ForeignKey('themes.id', ondelete='CASCADE'), nullable=False)
    day_of_week = Column(Integer, nullable=False)
    title = Column(String, nullable=False)
    start_time = Column(String, nullable=True)
    end_time = Column(String, nullable=True)
    notes = Column(String, nullable=True)

    theme = relationship("Theme", back_populates="activities")


class ThemeMenu(Base):
    """Menu prédéfini d'un thème. day_of_week : 1=Lundi — 7=Dimanche."""
    __tablename__ = 'theme_menus'
    id = Column(String, primary_key=True, default=get_uuid)
    theme_id = Column(String, ForeignKey('themes.id', ondelete='CASCADE'), nullable=False)
    day_of_week = Column(Integer, nullable=False)
    meal_type = Column(String, nullable=False, default='Déjeuner')
    name = Column(String, nullable=True)
    ingredients = Column(JSON, nullable=True, default=list)
    replace_for = Column(JSON, nullable=True, default=list)

    theme = relationship("Theme", back_populates="theme_menus")


class Guardian(Base):
    __tablename__ = 'guardians'
    id = Column(String, primary_key=True, default=get_uuid)
    family_id = Column(String, ForeignKey('families.id', ondelete='CASCADE'), nullable=False)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    family_link = Column(String, nullable=True)
    phone = Column(String, nullable=True)
    phone_pro = Column(String, nullable=True)
    phone_perso = Column(String, nullable=True)
    email = Column(String, nullable=False)
    is_primary = Column(Boolean, nullable=False, default=True)
    
    family = relationship("Family", back_populates="guardians")

class Child(Base):
    __tablename__ = 'children'
    id = Column(String, primary_key=True, default=get_uuid)
    family_id = Column(String, ForeignKey('families.id', ondelete='CASCADE'), nullable=False)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    birth_date = Column(Date, nullable=False)
    situation_handicap = Column(Boolean, nullable=False, default=False)
    allergies = Column(JSON, nullable=True, default=list)
    restrictions = Column(JSON, nullable=True, default=list)
    preferences = Column(JSON, nullable=True, default=list)
    profile = Column(JSON, nullable=True, default=dict)
    is_active = Column(Boolean, nullable=False, default=True)
    work_weeks = Column(Integer, nullable=True)
    weekly_schedule = Column(JSON, nullable=True)
    photo = Column(String, nullable=True)
    weight_kg = Column(Float, nullable=True)  # poids en kg (suivi médical)

    family = relationship("Family", back_populates="children")
    schedules = relationship("Schedule", back_populates="child", cascade="all, delete-orphan")
    attendances = relationship("Attendance", back_populates="child", cascade="all, delete-orphan")
    daily_logs = relationship("DailyLog", back_populates="child", cascade="all, delete-orphan")
    tariffs = relationship("ChildTariff", back_populates="child", cascade="all, delete-orphan", order_by="ChildTariff.start_date")
    medications = relationship("Medication", back_populates="child", cascade="all, delete-orphan")

class ChildTariff(Base):
    """Période tarifaire par enfant : taux horaire + entretien + tarif repas applicables à partir d'une date.
    Si aucun tarif enfant n'est défini, on replie sur le tarif de la famille."""
    __tablename__ = 'child_tariffs'
    id = Column(String, primary_key=True, default=get_uuid)
    child_id = Column(String, ForeignKey('children.id', ondelete='CASCADE'), nullable=False)
    start_date = Column(Date, nullable=False)
    hourly_rate = Column(Integer, nullable=False)  # cents d'euros/heure
    maintenance_fee = Column(Integer, nullable=False)  # cents d'euros/jour (entretien journalier)
    meal_fee = Column(Integer, nullable=True)  # cents d'euros/repas ; NULL = défaut workspace
    comment = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

    child = relationship("Child", back_populates="tariffs")

# --- MODULE ATTENDANCE ---

class Schedule(Base):
    __tablename__ = 'schedules'
    id = Column(String, primary_key=True, default=get_uuid)
    child_id = Column(String, ForeignKey('children.id', ondelete='CASCADE'), nullable=False)
    day_of_week = Column(Integer, nullable=False) # 1: Lundi, 5: Vendredi
    planned_arrival = Column(String, nullable=False) # "08:30"
    planned_departure = Column(String, nullable=False) # "17:30"
    
    child = relationship("Child", back_populates="schedules")

# --- MODULE MEALS & STOCK (Lot 5 & 6) ---

class Product(Base):
    __tablename__ = 'products'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    name = Column(String, nullable=False)
    unit = Column(String, nullable=False, default="g") # 'g', 'ml', 'unit'
    quantity_in_stock = Column(Float, nullable=False, default=0)
    cmp = Column(Float, nullable=False, default=0) # Coût Moyen Pondéré en centimes d'euros pour la précision décimale (CMP-01)
    labels = Column(JSON, nullable=True, default=list) # ['Bio', 'Local']
    allergens = Column(JSON, nullable=True, default=list) # Allergènes présents
    restrictions = Column(JSON, nullable=True, default=list) # Régimes compatibles : ['Végétarien', 'Halal', 'Sans porc'] — vide = non renseigné (compatible avec tout)
    # Valeurs nutritionnelles pour 100 g (ou 100 ml) : {"energy_kcal": 54, "proteins_g": 3.2, ...}
    nutrition = Column(JSON, nullable=True)
    nutriscore = Column(String, nullable=True)   # 'a'..'e'
    nova_group = Column(Integer, nullable=True)  # 1..4
    ecoscore = Column(String, nullable=True)     # 'a'..'e' (impact environnemental)
    barcode = Column(String, nullable=True)      # code-barres EAN (source OpenFoodFacts)
    nature = Column(String, nullable=True)  # 'Viande porc', 'Viande autre', 'Poisson', 'Fruits de mer', 'əuf', 'Produit laitier', 'Miel', 'Autre'
    off_raw = Column(JSON, nullable=True)     # données brutes OpenFoodFacts pour propagation mapping
    archived = Column(Boolean, nullable=False, default=False)  # archivé = hors stock actif (pas de réappro, pas de propagation)
    safety_stock = Column(Float, nullable=True)  # seuil de sécurité pour la liste de courses (quantité dans l'unité du produit ; NULL = pas de seuil)

class Recipe(Base):
    __tablename__ = 'recipes'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    name = Column(String, nullable=False)
    ingredients = Column(JSON, nullable=False) # ex: [{"product_id": "...", "amount": 100}]
    base_cost = Column(Integer, nullable=False, default=0) # Coût théorique calculé en centimes

class Attendance(Base):
    __tablename__ = 'attendances'
    id = Column(String, primary_key=True, default=get_uuid)
    child_id = Column(String, ForeignKey('children.id', ondelete='CASCADE'), nullable=False)
    date = Column(Date, nullable=False)
    check_in = Column(String, nullable=True) # Heure d'arrivée réelle "08:24" (enveloppe des plages)
    check_out = Column(String, nullable=True) # Heure de départ réelle "17:35"
    # Plages de présence surlignées : [{"start": "08:00", "end": "12:00"}, ...]
    presence_ranges = Column(JSON, nullable=True, default=list)
    # Frais d'entretien particuliers pour CE jour (override) : cents d'euros ; NULL = entretien tarifaire normal.
    maintenance_fee_cents = Column(Integer, nullable=True)
    absence_reason = Column(String, nullable=True) # 'maladie', 'congé', etc.
    # Heures RETENUES (facturées) pendant une absence : pour un jour d'absence, l'assmat peut
    # indiquer combien d'heures restent facturées à la famille (ex: part conventionnelle).
    absence_billed_hours = Column(Float, nullable=False, default=0)
    correction_reason = Column(String, nullable=True) # Justification si correction manuelle
    
    child = relationship("Child", back_populates="attendances")

class StockConsumption(Base):
    """Trace de la consommation de stock (menus appliqués) : sert au suivi « repas servis
    depuis le stock vs repas facturés » dans la rentabilité. `cmp_cents` = CMP du produit
    au moment de la consommation (valeur du stock consommé)."""
    __tablename__ = 'stock_consumptions'
    id = Column(String, primary_key=True, default=get_uuid)
    product_id = Column(String, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    product_name = Column(String, nullable=False)
    quantity = Column(Float, nullable=False, default=0)   # dans l'unité du produit
    unit = Column(String, nullable=False, default="g")
    cmp_cents = Column(Float, nullable=False, default=0)  # CMP au moment de la consommation
    date = Column(Date, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class StockMovement(Base):
    """Journal des entrées/sorties de stock : chaque ligne est une entrée (achat),
    une sortie (consommation) ou un ajustement (inventaire / régularisation).
    `quantity` est la variation SIGNàE dans l'unité de base du produit, `balance_after`
    le stock après l'opération, `cmp_cents` le coût moyen figé au moment du mouvement
    (la valeur du stock consommé ne change jamais)."""
    __tablename__ = 'stock_movements'
    id = Column(String, primary_key=True, default=get_uuid)
    product_id = Column(String, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    product_name = Column(String, nullable=False)
    type = Column(String, nullable=False)        # 'purchase' | 'consume' | 'adjust' | 'create'
    quantity = Column(Float, nullable=False, default=0)   # variation signée (unité de base)
    unit = Column(String, nullable=False, default="g")
    price_cents = Column(Integer, nullable=True)  # prix total payé (entrées uniquement)
    cmp_cents = Column(Float, nullable=False, default=0)  # CMP figé au moment du mouvement
    balance_after = Column(Float, nullable=False, default=0)
    note = Column(String, nullable=True)
    date = Column(Date, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class ScanSession(Base):
    __tablename__ = 'scan_sessions'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    status = Column(String, nullable=False, default="pending")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    validated_at = Column(DateTime, nullable=True)

class ScanItem(Base):
    __tablename__ = 'scan_items'
    id = Column(String, primary_key=True, default=get_uuid)
    session_id = Column(String, ForeignKey('scan_sessions.id', ondelete='CASCADE'), nullable=False)
    barcode = Column(String, nullable=True)
    name = Column(String, nullable=True)
    unit = Column(String, nullable=False, default="g")
    quantity = Column(Float, nullable=False, default=0)
    price_cents = Column(Integer, nullable=False, default=0)
    product_id = Column(String, nullable=True)
    nature = Column(String, nullable=True)

class DailyLog(Base):
    """Carnet de correspondance quotidien d'un enfant, découpé en 5 parties."""
    __tablename__ = 'daily_logs'
    __table_args__ = (
        UniqueConstraint('child_id', 'date', name='uq_daily_log'),
    )
    id = Column(String, primary_key=True, default=get_uuid)
    child_id = Column(String, ForeignKey('children.id', ondelete='CASCADE'), nullable=False)
    date = Column(Date, nullable=False)
    sleep = Column(Text, nullable=True)      # Sommeil
    activity = Column(Text, nullable=True)   # Activité
    meals = Column(Text, nullable=True)      # Repas
    hygiene = Column(Text, nullable=True)    # Hygiène
    behavior = Column(Text, nullable=True)   # Comportement
    note = Column(Text, nullable=True)       # Commentaire libre du jour
    # Couches/change structuré : [{"time": "09:15", "kind": "urine"|"selles",
    #   "texture": "liquide"|"molles"|"normales"|"pâteuses"|"dures", "irritation": bool, "note": ""}]
    diapers = Column(JSON, nullable=True, default=list)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    child = relationship("Child", back_populates="daily_logs")

class ChildPhoto(Base):
    """Photo / dessin du jour d'un enfant (carnet de vie). Fichier stocké sur disque."""
    __tablename__ = 'child_photos'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    child_id = Column(String, ForeignKey('children.id', ondelete='CASCADE'), nullable=False)
    date = Column(Date, nullable=False)
    filename = Column(String, nullable=False)       # nom original
    stored_name = Column(String, nullable=False)     # nom unique sur disque
    content_type = Column(String, nullable=True)
    size_bytes = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class Medication(Base):
    """Médicament administré / prévu pour un enfant (registre des médicaments).
    given=False : prévu mais non encore administré. parent_validated : accord des parents."""
    __tablename__ = 'medications'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    child_id = Column(String, ForeignKey('children.id', ondelete='CASCADE'), nullable=False)
    date = Column(Date, nullable=False)
    time = Column(String, nullable=False)      # "09:00"
    name = Column(String, nullable=False)      # nom du médicament
    dosage = Column(String, nullable=True)     # posologie (ex: "1 dose")
    reason = Column(String, nullable=True)     # motif
    notes = Column(String, nullable=True)
    given = Column(Boolean, nullable=False, default=False)
    parent_validated = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    child = relationship("Child", back_populates="medications")


class WeeklyMenu(Base):
    """Menu de la semaine : recettes planifiées par jour (consomme le stock)."""
    __tablename__ = 'weekly_menus'
    __table_args__ = (
        UniqueConstraint('year', 'week', name='uq_weekly_menu'),
    )
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    year = Column(Integer, nullable=False)  # année ISO
    week = Column(Integer, nullable=False)  # numéro ISO
    entries = Column(JSON, nullable=False, default=list)  # [{"day_of_week": 1, "recipe_ids": ["..."]}, ...]
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class FavoriteMenu(Base):
    """Menu favori (assmat) : sauvegarde réutilisable avec lien recette."""
    __tablename__ = 'favorite_menus'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    name = Column(String, nullable=False)
    dishes = Column(JSON, nullable=False, default=list)
    recipe_url = Column(String, nullable=True)
    image = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

# --- MODULE SUIVI DES RèGLEMENTS (porté de la version legacy) ---
# Pas de facturation : simple suivi par famille et par mois.
# Une case par dossier : impayé / partiel / payé / exonéré + zone commentaire.

class FamilyPayment(Base):
    """Suivi de règlement mensuel d'une famille."""
    __tablename__ = 'family_payments'
    __table_args__ = (
        # Une seule ligne par famille et par mois
        UniqueConstraint('family_id', 'year', 'month', name='uq_family_payment'),
    )
    id = Column(String, primary_key=True, default=get_uuid)
    family_id = Column(String, ForeignKey('families.id', ondelete='CASCADE'), nullable=False)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    status = Column(String, nullable=False, default="impayé")  # impayé / partiel / payé / exonéré
    comment = Column(String, nullable=True)
    paid_late = Column(Boolean, nullable=False, default=False)  # payé avec retard (compté dans le récap)
    payment_date = Column(String, nullable=True)  # date effective de règlement (YYYY-MM-DD)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    family = relationship("Family", back_populates="payments")

class FamilyIndirectCost(Base):
    """Frais indirects mensuels d'une famille (ex. supplément d'entretien des heures sup).
    Plusieurs lignes par famille et par mois possibles (label différents).
    Le montant est prérempli depuis la surtaxe du barème d'entretien puis modifiable,
    et il est agrégé dans la rentabilité (colonne « Frais indirects »)."""
    __tablename__ = 'family_indirect_costs'
    id = Column(String, primary_key=True, default=get_uuid)
    family_id = Column(String, ForeignKey('families.id', ondelete='CASCADE'), nullable=False)
    year = Column(Integer, nullable=False)
    month = Column(Integer, nullable=False)
    label = Column(String, nullable=True)        # libellé (défaut « Frais indirects »)
    amount_cents = Column(Integer, nullable=False, default=0)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    family = relationship("Family", back_populates="indirect_costs")

class FamilyCPSettlement(Base):
    """Solde de CP d'une famille pour un exercice donné.

    Quand l'assmat a versé les CP d'une famille à la fin du contrat (ou en cours
    d'exercice), elle enregistre le règlement ici : la famille disparaît du compteur
    "CP restants" du Dashboard/Récap annuel et un badge "CP soldés le JJ/MM/AAAA"
    est affiché dans l'onglet Congés.

    - `family_id` + `period_year` (année de fin d'exercice) = identifiant unique.
    - `paid_at` = date du versement (par défaut aujourd'hui à la création).
    - `amount_cents` = montant versé (optionnel, informatif).
    - `paid_late` = True si versement hors délai (compté dans le KPI retard).
    - `comment` = note libre (mode de paiement, etc.).
    """
    __tablename__ = 'family_cp_settlements'
    __table_args__ = (
        UniqueConstraint('family_id', 'period_year', name='uq_family_cp_settlement'),
    )
    id = Column(String, primary_key=True, default=get_uuid)
    family_id = Column(String, ForeignKey('families.id', ondelete='CASCADE'), nullable=False)
    period_year = Column(Integer, nullable=False)  # année de FIN d'exercice (ex: 2026 pour juin 2025 — mai 2026)
    amount_cents = Column(Integer, nullable=True)
    paid_at = Column(Date, nullable=False, default=datetime.date.today)
    paid_late = Column(Boolean, nullable=False, default=False)
    comment = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    family = relationship("Family", back_populates="cp_settlements")


class BankTransaction(Base):
    """Transaction bancaire importée (CSV/OFX) pour le rapprochement."""
    __tablename__ = 'bank_transactions'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    date = Column(Date, nullable=False)
    amount_cents = Column(Integer, nullable=False)
    label = Column(String, nullable=True)
    matched_payment_id = Column(String, ForeignKey('family_payments.id', ondelete='SET NULL'), nullable=True)
    matched = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class FixedAsset(Base):
    """Immobilisation : bien amortissable (amortissement linéaire mensuel/annuel/hebdomadaire).
    `useful_life_months` est la durée de référence (60 = 5 ans) ; `useful_life_years` reste
    pour rétrocompatibilité (les anciens enregistrements ont `useful_life_months` = NULL)."""
    __tablename__ = 'fixed_assets'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    name = Column(String, nullable=False)
    cost_cents = Column(Integer, nullable=False, default=0)          # prix d'acquisition (cents)
    residual_value_cents = Column(Integer, nullable=False, default=0)  # conservée mais NON utilisée (amortissement sur coût seul)
    acquisition_date = Column(Date, nullable=False)
    useful_life_years = Column(Integer, nullable=True)               # legacy (durée en années)
    useful_life_months = Column(Integer, nullable=True)              # durée d'amortissement en mois
    archived = Column(Boolean, nullable=False, default=False)        # archivée manuellement
    notes = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

# --- DEVIS (pré-inscription) ---
# Statuts du pipeline de pré-inscription :
#   contact — entretien — devis_envoye — accord | refuse
DEVIS_STATUTS = ["contact", "entretien", "devis_envoye", "accord", "refuse"]

class Devis(Base):
    """Devis de pré-inscription : estimation mensuelle (accueil + entretien + repas)
    et estimation CMG (Complément de libre choix du mode de garde) si les revenus
    CAF des parents sont renseignés. Calcul = montant plafonné — participation."""
    __tablename__ = 'devis'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    family_id = Column(String, ForeignKey('families.id', ondelete='CASCADE'), nullable=True)
    enfant_prenom = Column(String, nullable=False, default="")
    enfant_naissance = Column(Date, nullable=True)
    enfant_handicap = Column(Boolean, nullable=False, default=False)
    parent_isole = Column(Boolean, nullable=False, default=False)

    # Pipeline de pré-inscription
    statut = Column(String, nullable=False, default="contact")
    date_premier_contact = Column(Date, nullable=True)
    date_entretien = Column(Date, nullable=True)
    date_envoi_devis = Column(Date, nullable=True)
    date_reponse_parents = Column(Date, nullable=True)

    # Hypothèses de calcul (instantané au moment de la génération)
    nb_heures_semaine = Column(Float, nullable=False, default=0)
    nb_jours_semaine = Column(Integer, nullable=False, default=0)
    tarif_horaire_cents = Column(Integer, nullable=False, default=0)
    entretien_jour_cents = Column(Integer, nullable=False, default=0)
    repas_jour_cents = Column(Integer, nullable=False, default=0)
    revenu_caf_mensuel_cents = Column(Integer, nullable=True)  # NULL = estimation CMG indisponible
    revenu_fiscal_n2_cents = Column(Integer, nullable=True)  # revenu fiscal N-2 annuel, en cents
    nb_enfants_charge = Column(Integer, nullable=False, default=1)

    # Résultats calculés
    montant_mensuel_cents = Column(Integer, nullable=False, default=0)
    cmg_estime_cents = Column(Integer, nullable=True)  # NULL si revenus non renseignés
    participation_cents = Column(Integer, nullable=True)
    reste_a_charge_cents = Column(Integer, nullable=True)
    credit_impot_cents = Column(Integer, nullable=True)  # 50% du reste à charge (crédit d'impôt)

    notes = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

    family = relationship("Family", back_populates="devis")

# --- SUIVI RàGLEMENTAIRE ---
# Agréments (agrément / autorisation / renouvellement) et contrôles (inspections,
# ex. PMI) avec compte rendu. Rappel alerte dans les 3 derniers mois de validité.

class Agrement(Base):
    """Agrément de la structure : période de validité avec date d'applicabilité
    (prise d'effet) et date d'échéance. Historique = plusieurs lignes successives."""
    __tablename__ = 'agrements'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    titre = Column(String, nullable=False, default="Agrément")
    date_applicabilite = Column(Date, nullable=True)
    date_expiration = Column(Date, nullable=True)
    notes = Column(String, nullable=True)
    attachments = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class Controle(Base):
    """Contrôle / inspection de la structure (ex. PMI) avec compte rendu libre."""
    __tablename__ = 'controles'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    date_controle = Column(Date, nullable=False)
    organisme = Column(String, nullable=True)
    resultat = Column(String, nullable=True)
    compte_rendu = Column(Text, nullable=True)
    notes = Column(String, nullable=True)
    attachments = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

class AuthorizedContact(Base):
    """Contact autorisé / urgence pour un enfant (personne pouvant venir le chercher)."""
    __tablename__ = 'authorized_contacts'
    id = Column(String, primary_key=True, default=get_uuid)
    workspace_id = Column(String, ForeignKey('workspaces.id', ondelete='CASCADE'), nullable=False)
    child_id = Column(String, ForeignKey('children.id', ondelete='CASCADE'), nullable=False)
    first_name = Column(String, nullable=False, default="")
    last_name = Column(String, nullable=False, default="")
    phone = Column(String, nullable=True)
    relationship = Column(String, nullable=True)  # ex: parent, grand-parent, voisin...
    notes = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)

# --- INITIALISATION DE LA BASE ---

_engine = None
_SessionLocal = None

def get_engine():
    global _engine
    if _engine is None:
        url = get_sqlite_db_url()
        _engine = create_engine(url, connect_args={"check_same_thread": False})
    return _engine

def init_db(force_reset: bool = False):
    """
    Initialise la base de données SQLite.
    Si force_reset est vrai, toutes les tables existantes sont écrasées.
    """
    engine = get_engine()
    if force_reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    _apply_column_migrations(engine)
    _apply_constraint_migrations(engine)

# Migrations légères : ajout automatique des colonnes manquantes sur une base
# existante (SQLite via create_all n'ajoute pas les nouvelles colonnes).
# Compare le schéma ORM aux tables réelles et fait des ALTER TABLE ADD COLUMN.
def _apply_column_migrations(engine):
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    for table_name, table in Base.metadata.tables.items():
        if not inspector.has_table(table_name):
            continue
        existing = {col["name"] for col in inspector.get_columns(table_name)}
        for column in table.columns:
            if column.name in existing:
                continue
            col_type = column.type.compile(dialect=engine.dialect)
            ddl = f"ALTER TABLE {table_name} ADD COLUMN {column.name} {col_type}"
            default = column.default
            if default is not None and hasattr(default, "arg"):
                arg = default.arg
                if isinstance(arg, bool):
                    ddl += f" DEFAULT {int(arg)}"
                elif isinstance(arg, (int, float)):
                    ddl += f" DEFAULT {arg}"
                elif isinstance(arg, str):
                    ddl += f" DEFAULT '{arg.replace(chr(39), chr(39)*2)}'"
                # les callables (ex: datetime.utcnow) ne produisent pas de DEFAULT
            try:
                with engine.connect() as conn:
                    conn.execute(text(ddl))
                    conn.commit()
                print(f"Migration OK : colonne {table_name}.{column.name} ajoutee")
            except Exception as exc:
                print(f"Migration ignoree ({table_name}.{column.name}) : {exc}")

# Migrations de contraintes : suppression de contraintes uniques dépréciées sur SQLite
# (SQLite ne supporte pas ALTER TABLE DROP CONSTRAINT, il faut recréer la table).
CONSTRAINT_DROPS = [
    # (table, constraint_name) — contraintes à supprimer si elles existent
    ('family_indirect_costs', 'uq_family_indirect_cost'),
]

def _apply_constraint_migrations(engine):
    from sqlalchemy import inspect, text
    inspector = inspect(engine)
    for table_name, constraint_name in CONSTRAINT_DROPS:
        if not inspector.has_table(table_name):
            continue
        existing_constraints = {c["name"] for c in inspector.get_unique_constraints(table_name)}
        if constraint_name not in existing_constraints:
            continue
        # Récupérer les colonnes de la table
        columns = inspector.get_columns(table_name)
        col_defs = ", ".join(
            f'"{col["name"]}" {col["type"].compile(dialect=engine.dialect)}'
            + (" PRIMARY KEY" if col.get("primary_key") else "")
            + (" NOT NULL" if col.get("nullable") is False else "")
            for col in columns
        )
        # Récupérer les clés étrangères
        fks = inspector.get_foreign_keys(table_name)
        fk_clauses = []
        for fk in fks:
            ref_cols = ", ".join(f'"{c}"' for c in fk["referred_columns"])
            local_cols = ", ".join(f'"{c}"' for c in fk["constrained_columns"])
            ref_table = fk["referred_table"]
            fk_clauses.append(f'FOREIGN KEY ({local_cols}) REFERENCES "{ref_table}"({ref_cols}) ON DELETE CASCADE')
        all_cols = col_defs + (", " + ", ".join(fk_clauses) if fk_clauses else "")
        try:
            with engine.connect() as conn:
                conn.execute(text(f'ALTER TABLE "{table_name}" RENAME TO "{table_name}_old"'))
                conn.execute(text(f'CREATE TABLE "{table_name}" ({all_cols})'))
                conn.execute(text(f'INSERT INTO "{table_name}" SELECT * FROM "{table_name}_old"'))
                conn.execute(text(f'DROP TABLE "{table_name}_old"'))
                conn.commit()
            print(f"Migration OK : contrainte {constraint_name} supprimee de {table_name}")
        except Exception as exc:
            print(f"Migration ignoree ({table_name}.{constraint_name}) : {exc}")
            try:
                with engine.connect() as conn:
                    conn.execute(text(f'DROP TABLE IF EXISTS "{table_name}_old"'))
                    conn.commit()
            except Exception:
                pass

def reset_engine():
    """
    Réinitialise les connexions SQLAlchemy globales.
    Utilisé par les tests pour basculer sur une base de test isolée.
    """
    global _engine, _SessionLocal
    _engine = None
    _SessionLocal = None

def get_session():
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=get_engine())
    return _SessionLocal()
