"""
Outil d'accueil - Backend FastAPI
- Authentification JWT obligatoire sur tous les endpoints /api/*
- Séparation stricte Admin / Parent (cahier des charges : AUTH-02, PUB-03, COST-04, FOOD-04)
- Sécurité headers + rate limiting
- Fichier unique : remplace main.py et main_v2.py
"""

import os
import re
import base64
import math
import subprocess
import unicodedata
import tempfile
import datetime
import json
import urllib.request
import urllib.error
import zipfile
import io
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, status, Header, Query, Request, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse, FileResponse, JSONResponse, Response, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from collections import defaultdict
import time
from pydantic import BaseModel
from sqlalchemy import and_, or_, func
import pyotp

from database import init_db, get_session, get_uuid, Child, ChildTariff, Family, Guardian, Attendance, Schedule, Workspace, User, Product, Recipe, FamilyPayment, FamilyIndirectCost, FamilyTariff, FamilyDocument, DailyLog, WeeklyMenu, FavoriteMenu, ActivityPlan, GeneralActivity, Theme, ThemeActivity, ThemeMenu, FixedAsset, Devis, Agrement, Controle, ChildPhoto, Medication, StockConsumption, StockMovement, ScanSession, ScanItem, DEVIS_STATUTS, AuthorizedContact, BankTransaction
from config import get_base_dir, get_sqlite_db_url
from auth import (
    LoginRequest, LoginResponse, ChangePasswordRequest, ResetPasswordResponse,
    hash_password, verify_password, generate_temp_password, create_access_token,
    verify_token, is_password_expired, is_account_locked, increment_failed_login,
    reset_failed_login, PASSWORD_MIN_LENGTH
)
from notifications import send_email, send_sms, send_whatsapp
from holidays import jours_feries, est_ferie

# Configuration FastAPI sécurisée
from __version__ import VERSION
app = FastAPI(
    title="Outil d'accueil - API",
    description="Backend local hors-ligne pour assistantes maternelles",
    version=VERSION,
    docs_url=None,  # Swagger UI désactivé
    redoc_url=None,
    openapi_url=None
)

# ============================================================================
# TABLE DE CONVERSION D'UNITâS (stock — menus — tickets de caisse)
# Un produit est stocké dans une unité de base (g / ml / unit). Les saisies en
# kg, l, cl, cuillères, verres— sont converties vers la base AVANT tout calcul :
# « j'achète 1 kg de riz, j'en cuis 100 g/jour » — 1 kg = 1000 g en stock.
# La table est configurable dans Paramètres (workspace.unit_conversions) ;
# ces valeurs ne sont que les valeurs par défaut (estimations pour les ustensiles).
# ============================================================================

DEFAULT_UNIT_CONVERSIONS = [
    {"unit": "g", "base": "g", "factor": 1},
    {"unit": "kg", "base": "g", "factor": 1000},
    {"unit": "mg", "base": "g", "factor": 0.001},
    {"unit": "ml", "base": "ml", "factor": 1},
    {"unit": "l", "base": "ml", "factor": 1000},
    {"unit": "cl", "base": "ml", "factor": 10},
    {"unit": "unité", "base": "unit", "factor": 1},
    {"unit": "piece", "base": "unit", "factor": 1},
    {"unit": "boîte", "base": "unit", "factor": 1},
    {"unit": "sachet", "base": "unit", "factor": 1},
    {"unit": "pot", "base": "unit", "factor": 1},
    {"unit": "portion", "base": "unit", "factor": 1},
    {"unit": "cuillère à café", "base": "g", "factor": 5},
    {"unit": "cuillère à soupe", "base": "g", "factor": 15},
    {"unit": "pincée", "base": "g", "factor": 0.5},
    {"unit": "verre", "base": "ml", "factor": 200},
    {"unit": "tasse", "base": "ml", "factor": 250},
]

# --- Correspondance tags OpenFoodFacts — labels / allergènes de l'outil ---
# Les tags OFF arrivent en anglais (en:gluten, en:peanuts—) ; cette table
# les traduit en français pour les listes de l'outil.  Configurable via
# Paramètres — Stock (workspace.allergen_tag_map).
DEFAULT_ALLERGEN_TAG_MAP = [
    {"off_tag": "organic", "target": "Bio"},
    {"off_tag": "en:organic", "target": "Bio"},
    {"off_tag": "en:eu-organic", "target": "Bio"},
    {"off_tag": "en:ab-agriculture-biologique", "target": "Bio"},
    {"off_tag": "en:fr-bio-01", "target": "Bio"},
    {"off_tag": "en:local", "target": "Local"},
    {"off_tag": "en:france", "target": "Origine France"},
    {"off_tag": "en:protected-designation-of-origin", "target": "Origine France"},
    {"off_tag": "en:protected-geographical-indication", "target": "Origine France"},
    {"off_tag": "en:aop", "target": "Origine France"},
    {"off_tag": "en:igp", "target": "Origine France"},
    {"off_tag": "en:label-rouge", "target": "Label Rouge"},
    {"off_tag": "en:fair-trade", "target": "Commerce équitable"},
    {"off_tag": "en:fairtrade-international", "target": "Commerce équitable"},
    {"off_tag": "en:max-havelaar", "target": "Commerce équitable"},
    {"off_tag": "en:no-added-sugar", "target": "Sans sucres ajoutés"},
    {"off_tag": "en:no-preservatives", "target": "Sans conservateur"},
    {"off_tag": "en:no-additives", "target": "Sans additif"},
    {"off_tag": "en:no-nitrites", "target": "Sans nitrite"},
    {"off_tag": "en:no-nitrites-or-nitrates", "target": "Sans nitrite"},
    {"off_tag": "gluten", "target": "Sans gluten"},
    {"off_tag": "en:free-range", "target": "Plein air"},
    {"off_tag": "en:no-gmos", "target": "Sans OGM"},
    {"off_tag": "en:non-gmo", "target": "Sans OGM"},
    {"off_tag": "peanuts", "target": "Arachides"},
    {"off_tag": "nuts", "target": "Fruits à coque"},
    {"off_tag": "tree-nuts", "target": "Fruits à coque"},
    {"off_tag": "hazelnuts", "target": "Fruits à coque"},
    {"off_tag": "almonds", "target": "Fruits à coque"},
    {"off_tag": "walnuts", "target": "Fruits à coque"},
    {"off_tag": "cashew-nuts", "target": "Fruits à coque"},
    {"off_tag": "milk", "target": "Lait"},
    {"off_tag": "eggs", "target": "œuf"},
    {"off_tag": "fish", "target": "Poisson"},
    {"off_tag": "fishes", "target": "Poisson"},
    {"off_tag": "crustaceans", "target": "Crustacés"},
    {"off_tag": "soybeans", "target": "Soja"},
    {"off_tag": "sesame-seeds", "target": "Sésame"},
    {"off_tag": "mustard", "target": "Moutarde"},
    {"off_tag": "celery", "target": "Céleri"},
    {"off_tag": "molluscs", "target": "Mollusques"},
    {"off_tag": "lupin", "target": "Lupin"},
    {"off_tag": "sulphur-dioxide-and-sulphites", "target": "Sulfites"},
    {"off_tag": "lactose", "target": "Lactose"},
    {"off_tag": "en:egg-free", "target": "Sans œuf"},
    {"off_tag": "en:fish-free", "target": "Sans poisson"},
    {"off_tag": "en:crustacean-free", "target": "Sans crustacés"},
    {"off_tag": "en:soy-free", "target": "Sans soja"},
    {"off_tag": "en:peanut-free", "target": "Sans arachides"},
    {"off_tag": "en:nut-free", "target": "Sans fruits à coque"},
    {"off_tag": "en:milk-free", "target": "Sans lait"},
    {"off_tag": "en:gluten-free", "target": "Sans gluten"},
    {"off_tag": "en:celery-free", "target": "Sans céleri"},
    {"off_tag": "en:mustard-free", "target": "Sans moutarde"},
    {"off_tag": "en:sesame-free", "target": "Sans sésame"},
    {"off_tag": "en:sulphite-free", "target": "Sans sulfites"},
    {"off_tag": "en:lupin-free", "target": "Sans lupin"},
    {"off_tag": "en:mollusc-free", "target": "Sans mollusques"},
    {"off_tag": "en:halal", "target": "Halal"},
    {"off_tag": "en:halal-food-authority", "target": "Halal"},
    {"off_tag": "en:halal-food-council-of-europe", "target": "Halal"},
    {"off_tag": "en:halal-monitoring-committee", "target": "Halal"},
    {"off_tag": "en:islamic-food-and-nutrition-council-of-america", "target": "Halal"},
    {"off_tag": "en:islamic-food-and-nutrition-council-of-canada", "target": "Halal"},
    {"off_tag": "en:eurohalal", "target": "Halal"},
    {"off_tag": "en:halal-quality-control", "target": "Halal"},
    {"off_tag": "en:central-islamic-committee-of-thailand", "target": "Halal"},
    {"off_tag": "en:kosher", "target": "Casher"},
    {"off_tag": "en:kosher-lbd", "target": "Casher"},
    {"off_tag": "en:mk-kosher", "target": "Casher"},
    {"off_tag": "en:kosher-supervision-of-america", "target": "Casher"},
    {"off_tag": "en:ok-kosher", "target": "Casher"},
    {"off_tag": "en:orthodox-union", "target": "Casher"},
    {"off_tag": "en:star-k", "target": "Casher"},
    {"off_tag": "en:kashrut-authority", "target": "Casher"},
]

DEFAULT_PRODUCT_NATURES = [
    "Viande porc", "Viande autre", "Poisson", "Fruits de mer", "œuf",
    "Produit laitier", "Miel",
    "Légumes", "Fruits", "Compote", "Goûter (biscuit—)", "Céréales & Féculents", "Conserves & Surgelés",
    "Produits transformés", "Boissons", "âpices & Condiments", "Huiles & Vinaigres", "Sucreries",
    "Hygiène & Entretien", "Autre",
]

# Listes autorisées (miroir des constantes frontend admin.html).
# Une valeur OFF traduite qui n'est PAS dans cette liste est écartée
# pour ne pas polluer les fiches produit (cases à cocher / liste).
PRODUCT_LABELS_ALLOWED = {
    "Bio", "Local", "Origine France", "Label Rouge", "Commerce équitable",
    "Sans sucres ajoutés", "Sans gluten", "Sans conservateur",
    "Sans nitrite", "Sans additif", "Clean label", "Plein air",
    "Sans OGM", "Emballage recyclable",
}
CHILD_ALLERGENS_ALLOWED = {
    "Arachides", "Fruits à coque", "Lait", "œuf", "Gluten", "Poisson",
    "Crustacés", "Soja", "Sésame", "Moutarde", "Céleri", "Mollusques",
    "Lupin", "Sulfites",
}
CHILD_RESTRICTIONS_ALLOWED = {
    "Végétarien", "Végan", "Halal", "Casher", "Sans porc",
    "Sans gluten", "Bio",
}

OFF_TAG_CATEGORIES = ["label", "allergene", "regime", "nature"]
OFF_TAG_CATEGORY_LABELS = {"label": "Label", "allergene": "Allergène", "regime": "Régime", "nature": "Nature"}

def _get_off_tag_map(workspace):
    """Retourne la table de correspondance OFF unifiée (off_tag_map ou fusion des anciens)."""
    if workspace and workspace.off_tag_map is not None:
        return workspace.off_tag_map
    # Rétrocompatibilité : fusionner allergen_tag_map + product_nature_map existants
    merged = []
    seen = set()
    if workspace and workspace.allergen_tag_map:
        for e in workspace.allergen_tag_map:
            if isinstance(e, dict) and e.get("off_tag") and e.get("target"):
                key = e["off_tag"].lower().strip()
                if key not in seen:
                    seen.add(key)
                    merged.append({"off_tag": key, "target": e["target"], "category": "label"})
    if workspace and workspace.product_nature_map:
        for e in workspace.product_nature_map:
            if isinstance(e, dict) and e.get("off_tag") and e.get("target"):
                key = e["off_tag"].lower().strip()
                if key not in seen:
                    seen.add(key)
                    merged.append({"off_tag": key, "target": e["target"], "category": "nature"})
    return merged if merged else DEFAULT_OFF_TAG_MAP

# Table de correspondance OFF unique : catégorie = label, allergene, regime, nature
# Vide par défaut : l'admin choisit ce qu'il y met.
DEFAULT_OFF_TAG_MAP = []

def _conversion_map(workspace=None):
    """Retourne {unité(sans casse): (base, facteur)} depuis le paramétrage (ou défauts)."""
    conv = (workspace.unit_conversions if workspace else None) or DEFAULT_UNIT_CONVERSIONS
    table = {}
    for c in conv:
        u = str(c.get("unit", "") or "").strip().lower()
        if u:
            table[u] = (c.get("base") or "unit", float(c.get("factor") or 1))
    if not table:
        for c in DEFAULT_UNIT_CONVERSIONS:
            table[str(c["unit"]).lower()] = (c["base"], c["factor"])
    return table

def _normalize_unit(unit, workspace=None):
    """Ramène l'unité saisie à sa base (g|ml|unit), sinon renvoie 'unit'."""
    u = (unit or "").strip().lower()
    cmap = _conversion_map(workspace)
    if u in cmap:
        base, _ = cmap[u]
        return base
    return "unit"

def _to_base_qty(quantity, unit, workspace=None):
    """Convertit une quantité saisie dans l'unité affichée vers la base du produit."""
    u = (unit or "").strip().lower()
    cmap = _conversion_map(workspace)
    if u in cmap:
        _, factor = cmap[u]
        return round(float(quantity) * factor, 2)
    return round(float(quantity), 2)

def _display_units(base_unit, workspace=None):
    """Unités proposées à la saisie selon l'unité de base du produit."""
    cmap = _conversion_map(workspace)
    groups = {"g": [], "ml": [], "unit": []}
    for u, (base, _) in cmap.items():
        groups.setdefault(base, []).append(u)
    base = (base_unit or "").strip().lower()
    if base in groups and groups[base]:
        return groups[base]
    return [base_unit or "g"]

def _format_qty_display(quantity, base_unit):
    """Choisit une unité de lecture confortable pour la quantité en base (g|ml|unit)."""
    q = float(quantity or 0)
    base = (base_unit or "").strip().lower()
    if base == "g":
        if abs(q) >= 1000:
            return round(q / 1000, 2), "kg"
        return (int(q) if q == int(q) else round(q, 1)), "g"
    if base == "ml":
        if abs(q) >= 1000:
            return round(q / 1000, 2), "l"
        if abs(q) >= 10:
            return round(q / 10, 1), "cl"
        return (int(q) if q == int(q) else round(q, 1)), "ml"
    return (int(q) if q == int(q) else round(q, 1)), "unité"

# ============================================================================
# MIDDLEWARE DE SâCURITâ
# ============================================================================

class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Middleware pour ajouter les headers de sécurité"""
    async def dispatch(self, request, call_next):
        response = await call_next(request)
        # Anti-cache : les pages frontend évoluent sans versioning ; on force
        # toujours le rechargement (sinon le navigateur garde l'ancien HTML).
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline' https://unpkg.com https://cdn.tailwindcss.com https://cdnjs.cloudflare.com; style-src 'self' 'unsafe-inline' https://cdnjs.cloudflare.com https://cdn.tailwindcss.com; img-src 'self' data: https://cdnjs.cloudflare.com; font-src 'self' data: https://cdnjs.cloudflare.com; connect-src 'self' https://*.openfoodfacts.org; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=()"
        return response

class RateLimiter:
    """Rate limiting simple en mémoire (par clé)"""
    def __init__(self, max_attempts=5, window_seconds=300):
        self.max_attempts = max_attempts
        self.window_seconds = window_seconds
        self.attempts = defaultdict(list)

    def is_allowed(self, key: str) -> bool:
        now = time.time()
        self.attempts[key] = [t for t in self.attempts[key] if now - t < self.window_seconds]
        if len(self.attempts[key]) >= self.max_attempts:
            return False
        self.attempts[key].append(now)
        return True

rate_limiter = RateLimiter(max_attempts=5, window_seconds=300)

app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8000", "http://127.0.0.1:8000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Content-Type", "Authorization"],
)

# ============================================================================
# INITIALISATION & DONNâES DE DâMO
# ============================================================================

def seed_demo_data(db):
    """Jeu de données de démonstration : admin + familles + comptes parents."""
    workspace = Workspace(name="Mon Espace Assistante Maternelle", capacity=4)
    db.add(workspace)
    db.flush()

    admin_user = User(
        workspace_id=workspace.id,
        email="assistante@outil.local",
        hashed_password=hash_password("admin123"),
        role="admin",
        status="active"
    )
    db.add(admin_user)

    fam1 = Family(
        workspace_id=workspace.id,
        name="Famille Martin",
        status="active",
        reconciliation_keywords=["Martin", "Léo"],
        contract_start_date=datetime.date(2024, 9, 1),
        hourly_rate=450,
        maintenance_fee=500,
        max_additional_fees=2000,
        payment_mode="virement",
        payment_delay_days=5,
    )
    fam2 = Family(
        workspace_id=workspace.id,
        name="Famille Dubois",
        status="active",
        reconciliation_keywords=["Dubois", "Chloé"],
        contract_start_date=datetime.date(2024, 9, 1),
        hourly_rate=450,
        maintenance_fee=500,
        max_additional_fees=2000,
        payment_mode="virement",
        payment_delay_days=5,
    )
    fam3 = Family(
        workspace_id=workspace.id,
        name="Famille Lefebvre",
        status="active",
        reconciliation_keywords=["Lefebvre", "Alice", "Thomas"],
        contract_start_date=datetime.date(2024, 9, 1),
        hourly_rate=450,
        maintenance_fee=500,
        max_additional_fees=2000,
        payment_mode="virement",
        payment_delay_days=5,
    )
    db.add_all([fam1, fam2, fam3])
    db.flush()

    db.add(Guardian(family_id=fam1.id, first_name="Jean", last_name="Martin", email="jean.martin@example.com", is_primary=True))
    db.add(Guardian(family_id=fam2.id, first_name="Sarah", last_name="Dubois", email="sarah.dubois@example.com", is_primary=True))
    db.add(Guardian(family_id=fam3.id, first_name="Marc", last_name="Lefebvre", email="marc.lefebvre@example.com", is_primary=True))

    child1 = Child(
        family_id=fam1.id, first_name="Léo", last_name="Martin",
        birth_date=datetime.date(2024, 5, 12),
        allergies=["Lactose", "Arachides"], preferences=["âpinards"], is_active=True
    )
    child2 = Child(
        family_id=fam2.id, first_name="Chloé", last_name="Dubois",
        birth_date=datetime.date(2025, 2, 28),
        allergies=[], preferences=["Poisson"], is_active=True
    )
    child3a = Child(
        family_id=fam3.id, first_name="Alice", last_name="Lefebvre",
        birth_date=datetime.date(2023, 9, 15),
        allergies=["Gluten"], preferences=[], is_active=True
    )
    child3b = Child(
        family_id=fam3.id, first_name="Thomas", last_name="Lefebvre",
        birth_date=datetime.date(2025, 6, 1),
        allergies=[], preferences=[], is_active=True
    )
    db.add_all([child1, child2, child3a, child3b])
    db.flush()

    for day in range(1, 6):
        db.add(Schedule(child_id=child1.id, day_of_week=day, planned_arrival="08:00", planned_departure="17:30"))
        db.add(Schedule(child_id=child2.id, day_of_week=day, planned_arrival="08:30", planned_departure="17:00"))
        db.add(Schedule(child_id=child3a.id, day_of_week=day, planned_arrival="08:00", planned_departure="17:30"))
        db.add(Schedule(child_id=child3b.id, day_of_week=day, planned_arrival="08:00", planned_departure="17:30"))

    # Comptes parents (password temporaires, à changer)
    parent1 = User(
        workspace_id=workspace.id,
        email="jean.martin@example.com",
        hashed_password=hash_password("TempPass123!"),
        role="parent", status="pending", family_id=fam1.id,
        password_change_deadline=datetime.datetime.utcnow() + datetime.timedelta(days=7)
    )
    parent2 = User(
        workspace_id=workspace.id,
        email="sarah.dubois@example.com",
        hashed_password=hash_password("TempPass456!"),
        role="parent", status="pending", family_id=fam2.id,
        password_change_deadline=datetime.datetime.utcnow() + datetime.timedelta(days=7)
    )
    parent3 = User(
        workspace_id=workspace.id,
        email="marc.lefebvre@example.com",
        hashed_password=hash_password("TempPass789!"),
        role="parent", status="pending", family_id=fam3.id,
        password_change_deadline=datetime.datetime.utcnow() + datetime.timedelta(days=7)
    )
    db.add_all([parent1, parent2, parent3])

    # Historique de présence du mois (pour les relevés mensuels)
    today = datetime.date.today()
    start_of_month = today.replace(day=1)
    for i in range(25):
        demo_date = start_of_month + datetime.timedelta(days=i)
        if demo_date.weekday() < 5:
            db.add(Attendance(child_id=child1.id, date=demo_date, check_in="08:05", check_out="17:35"))
            db.add(Attendance(child_id=child2.id, date=demo_date, check_in="08:35", check_out="16:55"))

    # Présence du lundi de la semaine ISO courante (Léo + Chloé) : garantit une base stable
    # pour les menus appliqués et le Dashboard quel que soit le jour (le cycle du mois ci-dessus
    # peut exclure le lundi courant, ex. en fin de mois).
    _iso_now = datetime.date.today().isocalendar()
    _cur_monday = datetime.date.fromisocalendar(_iso_now[0], _iso_now[1], 1)
    _seeded_ids = {(a.child_id, a.date.isoformat()) for a in db.query(Attendance).all()}
    if _cur_monday >= start_of_month and (child1.id, _cur_monday.isoformat()) not in _seeded_ids:
        db.add(Attendance(child_id=child1.id, date=_cur_monday, check_in="08:05", check_out="17:35"))
    if _cur_monday >= start_of_month and (child2.id, _cur_monday.isoformat()) not in _seeded_ids:
        db.add(Attendance(child_id=child2.id, date=_cur_monday, check_in="08:35", check_out="16:55"))

    # Absences (1 jour enfant 1, 2 jours enfant 2) — bug fix suite 43 : on UPDATE si une
    # présence existe déjà (sinon on crée 2 Attendance pour le même (enfant, date) et
    # rentabilite/daily prend la mauvaise).
    db.flush()  # force les ajouts précédents à être visibles pour les queries ci-dessous
    absence_date1 = start_of_month + datetime.timedelta(days=3)
    if absence_date1.weekday() < 5:
        _existing = db.query(Attendance).filter(
            Attendance.child_id == child1.id, Attendance.date == absence_date1
        ).first()
        if _existing:
            _existing.absence_reason = "Maladie"
            _existing.absence_billed_hours = 9.5
            _existing.check_in = None
            _existing.check_out = None
        else:
            db.add(Attendance(child_id=child1.id, date=absence_date1, absence_reason="Maladie", absence_billed_hours=9.5))
    absence_date2 = start_of_month + datetime.timedelta(days=7)
    if absence_date2.weekday() < 5:
        _existing = db.query(Attendance).filter(
            Attendance.child_id == child2.id, Attendance.date == absence_date2
        ).first()
        if _existing:
            _existing.absence_reason = "RDV médical"
            _existing.absence_billed_hours = 8.0
            _existing.check_in = None
            _existing.check_out = None
        else:
            db.add(Attendance(child_id=child2.id, date=absence_date2, absence_reason="RDV médical", absence_billed_hours=8.0))
    absence_date3 = start_of_month + datetime.timedelta(days=8)
    if absence_date3.weekday() < 5:
        db.add(Attendance(child_id=child2.id, date=absence_date3, absence_reason="Maladie", absence_billed_hours=8.0))

    # Heures supplémentaires (semaine chargée) pour enfant 1 : 50h
    overtime_date = start_of_month + datetime.timedelta(days=1)
    if overtime_date.weekday() < 5:
        db.add(Attendance(child_id=child1.id, date=overtime_date, check_in="07:30", check_out="19:35"))  # 12h

    # Frais indirects pour août (préremplis)
    db.add(FamilyIndirectCost(family_id=fam1.id, year=today.year, month=today.month, label="Entretien", amount_cents=350))
    db.add(FamilyIndirectCost(family_id=fam2.id, year=today.year, month=today.month, label="Entretien", amount_cents=280))
    db.add(FamilyIndirectCost(family_id=fam3.id, year=today.year, month=today.month, label="Entretien", amount_cents=420))

    # Règlements (quelques mois payés, un payé en retard)
    if today.month >= 2:
        db.add(FamilyPayment(family_id=fam2.id, year=today.year, month=today.month-1, status="payé", payment_date=datetime.date(today.year, today.month-1, 20), paid_late=True, comment="Payé avec retard"))

    # Carnets de correspondance (DailyLog)
    log_date = start_of_month + datetime.timedelta(days=2)
    if log_date.weekday() < 5:
        db.add(DailyLog(child_id=child1.id, date=log_date, sleep="12h30 - 14h00", meals="Purée épinards, compote pommes", hygiene="Change 9h, 14h", activity="Peinture, parc", note="Bonne journée, a beaucoup peint."))
    log_date2 = start_of_month + datetime.timedelta(days=5)
    if log_date2.weekday() < 5:
        db.add(DailyLog(child_id=child2.id, date=log_date2, sleep="13h00 - 14h30", meals="Risotto poisson, yaourt", hygiene="Change 10h, 15h", activity="Puzzle, sieste", note="Réveil difficile, journée calme."))

    # Produits & stock (CMP en centimes, quantités réalistes pour une assmat)
    p1 = Product(workspace_id=workspace.id, name="Lait infantile", unit="g", quantity_in_stock=200, cmp=15, labels=["Bio"], allergens=["Lactose"])
    p2 = Product(workspace_id=workspace.id, name="Purée d'épinards", unit="g", quantity_in_stock=150, cmp=8, labels=["Local"], allergens=[])
    p3 = Product(workspace_id=workspace.id, name="Poisson mixé", unit="g", quantity_in_stock=100, cmp=20, labels=[], allergens=["Poissons"])
    p4 = Product(workspace_id=workspace.id, name="Pommes de terre", unit="g", quantity_in_stock=500, cmp=3, labels=["Bio", "Local"], allergens=[])
    db.add_all([p1, p2, p3, p4])
    db.flush()

    db.add(Recipe(
        workspace_id=workspace.id,
        name="Purée d'âpinards douce au lait",
        ingredients=[{"product_id": p2.id, "amount": 150}, {"product_id": p1.id, "amount": 50}],
        base_cost=2450
    ))
    db.add(Recipe(
        workspace_id=workspace.id,
        name="Parmentier de Poisson",
        ingredients=[{"product_id": p3.id, "amount": 100}, {"product_id": p4.id, "amount": 200}],
        base_cost=2100
    ))

    # --- Réglementaire (agrément + contrôle) ---
    db.add(Agrement(
        workspace_id=workspace.id,
        titre="Agrément initial",
        date_applicabilite=datetime.date(2023, 9, 1),
        date_expiration=datetime.date(2026, 8, 31),
        notes="Agrément pour 4 enfants, renouvellement prévu en 2026.",
        attachments=None
    ))
    db.add(Controle(
        workspace_id=workspace.id,
        date_controle=datetime.date(2025, 3, 15),
        organisme="PMI",
        resultat="Conforme",
        compte_rendu="Contrôle annuel : aucun écart constaté.",
        notes="Prochain contrôle prévu en 2026.",
        attachments=None
    ))

    # --- Immobilisations ---
    db.add(FixedAsset(
        workspace_id=workspace.id,
        name="Réfrigérateur",
        cost_cents=45000,
        residual_value_cents=0,
        acquisition_date=datetime.date(2022, 1, 15),
        useful_life_months=120,
        notes="Utilisé pour le stock des repas.",
        archived=False
    ))
    db.add(FixedAsset(
        workspace_id=workspace.id,
        name="Micro-ondes",
        cost_cents=18000,
        residual_value_cents=0,
        acquisition_date=datetime.date(2023, 6, 10),
        useful_life_months=84,
        notes="Réchauffage des petits pots.",
        archived=False
    ))

    # --- Menus de la semaine (semaine ISO courante) ---
    iso = datetime.date.today().isocalendar()
    db.add(WeeklyMenu(
        workspace_id=workspace.id,
        year=iso[0],
        week=iso[1],
        entries=[
            {"day_of_week": 1, "meals": [
                {"type": "petit_dejeuner", "ingredients": [{"product_id": p1.id, "amount": 100}]},
                {"type": "dejeuner", "ingredients": [{"product_id": p2.id, "amount": 150}, {"product_id": p1.id, "amount": 50}]},
                {"type": "gouter", "ingredients": [{"product_id": p4.id, "amount": 100}]}
            ]},
            {"day_of_week": 2, "meals": [
                {"type": "petit_dejeuner", "ingredients": [{"product_id": p1.id, "amount": 100}]},
                {"type": "dejeuner", "ingredients": [{"product_id": p3.id, "amount": 100}, {"product_id": p4.id, "amount": 200}]},
                {"type": "gouter", "ingredients": [{"product_id": p4.id, "amount": 100}]}
            ]},
            {"day_of_week": 3, "meals": [
                {"type": "petit_dejeuner", "ingredients": [{"product_id": p1.id, "amount": 100}]},
                {"type": "dejeuner", "ingredients": [{"product_id": p2.id, "amount": 150}]},
                {"type": "gouter", "ingredients": [{"product_id": p4.id, "amount": 100}]}
            ]},
            {"day_of_week": 4, "meals": [
                {"type": "petit_dejeuner", "ingredients": [{"product_id": p1.id, "amount": 100}]},
                {"type": "dejeuner", "ingredients": [{"product_id": p3.id, "amount": 100}]},
                {"type": "gouter", "ingredients": [{"product_id": p4.id, "amount": 100}]}
            ]},
            {"day_of_week": 5, "meals": [
                {"type": "petit_dejeuner", "ingredients": [{"product_id": p1.id, "amount": 100}]},
                {"type": "dejeuner", "ingredients": [{"product_id": p2.id, "amount": 150}, {"product_id": p3.id, "amount": 100}]},
                {"type": "gouter", "ingredients": [{"product_id": p4.id, "amount": 100}]}
            ]}
        ]
    ))

    # --- Thème d'activités ---
    theme = Theme(
        workspace_id=workspace.id,
        name="Semaine nature",
        description="Activités autour de la nature et du jardinage.",
        color="#4ade80",
        repeat_yearly=False
    )
    db.add(theme)
    db.flush()
    db.add_all([
        ThemeActivity(theme_id=theme.id, day_of_week=1, title="Promenade dans le parc", start_time="09:00", end_time="11:00", notes="Prévoir des bottes."),
        ThemeActivity(theme_id=theme.id, day_of_week=2, title="Atelier peinture végétale", start_time="10:00", end_time="12:00", notes="Feuilles, terre et pinceaux."),
        ThemeActivity(theme_id=theme.id, day_of_week=3, title="Jardinage", start_time="09:30", end_time="11:30", notes="Semer des graines."),
        ThemeActivity(theme_id=theme.id, day_of_week=4, title="Chasse au trésor nature", start_time="10:00", end_time="12:00", notes="Liste d'objets à trouver."),
        ThemeActivity(theme_id=theme.id, day_of_week=5, title="Sortie à la ferme", start_time="09:00", end_time="11:00", notes="Visite des animaux."),
    ])

    db.commit()

@app.on_event("startup")
def startup_event():
    """Initialise la base de données et répare les anciennes données incohérentes."""
    init_db(force_reset=False)
    db = get_session()
    try:
        if db.query(Workspace).count() == 0:
            seed_demo_data(db)
            print("[startup] Base de donnees initialisee avec donnees de demo")

        # Migration : corriger le hash admin incohérent des anciennes versions
        # (anciennement "pbkdf2:sha256:password_de_test_local", pas un bcrypt)
        admins = db.query(User).filter(User.role == "admin").all()
        for admin in admins:
            if not admin.hashed_password.startswith("$2"):
                admin.hashed_password = hash_password("admin123")
                admin.status = "active"
                print("[startup] Hash admin corrompu detecte : reinitalise sur admin123")
        db.commit()
        migrated = _migrate_menu_per_portion(db)
        if migrated:
            print(f"[startup] Migration menus : {migrated} semaine(s) convertie(s) au format par portion")
        migrated_movements = _migrate_stock_movements(db)
        if migrated_movements:
            print(f"[startup] Journal de stock : {migrated_movements} ligne(s) d'historique rejouée(s)")
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()


# ============================================================================
# SCHâMAS PYDANTIC
# ============================================================================

class ChildCreate(BaseModel):
    family_id: str
    first_name: str
    last_name: str
    birth_date: str  # YYYY-MM-DD
    situation_handicap: bool = False
    allergies: List[str] = []
    restrictions: List[str] = []
    preferences: List[str] = []
    profile: Optional[dict] = None
    photo: Optional[str] = None
    weight_kg: Optional[float] = None

class ChildUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    birth_date: Optional[str] = None  # YYYY-MM-DD
    situation_handicap: Optional[bool] = None
    is_active: Optional[bool] = None
    allergies: Optional[List[str]] = None
    restrictions: Optional[List[str]] = None
    preferences: Optional[List[str]] = None
    profile: Optional[dict] = None
    photo: Optional[str] = None
    hourly_rate: Optional[int] = None
    maintenance_fee: Optional[int] = None
    meal_fee: Optional[int] = None
    work_weeks: Optional[int] = None
    weekly_schedule: Optional[dict] = None
    weight_kg: Optional[float] = None


# Les 5 repas d'une journée de menu (dans l'ordre d'affichage).
MEAL_TYPES = ["petit_dejeuner", "collation", "dejeuner", "gouter", "diner"]
# Poids de chaque repas dans l'apport énergétique/ nutritionnel de la journée (fraction de la
# journée 0..1, somme = 100%). Répartition réaliste : petit-déj 20%, collation 7,5%, déjeuner
# 37,5%, goûter 10%, dîner 25%. Utilisé pour proportionner les cibles nutritionnelles
# journalières à la part de la journée réellement prise chez l'assistante maternelle
# (ex. déjeuner + goûter = 50%).
MEAL_DAY_WEIGHTS = {
    "petit_dejeuner": 0.20,
    "collation": 0.075,
    "dejeuner": 0.375,
    "gouter": 0.10,
    "diner": 0.25,
}
# Unités de stock proposées dans les listes déroulantes (saisie = liste, jamais de texte libre).
STOCK_UNITS = ["g", "kg", "ml", "L", "unité", "pièce", "boîte", "sachet", "pot", "portion"]

class FamilyCreate(BaseModel):
    name: str
    contract_start_date: Optional[str] = None
    contract_end_date: Optional[str] = None
    status: str = "active"
    hourly_rate: Optional[int] = None
    maintenance_fee: Optional[int] = None
    payment_mode: Optional[str] = None
    payment_delay_days: Optional[int] = None
    absence_policy: Optional[str] = None
    revenus_caf_mensuel_cents: Optional[int] = None
    revenu_fiscal_n2_cents: Optional[int] = None
    parent_isole: bool = False
    garde_alternée: bool = False

class FamilyUpdate(BaseModel):
    name: Optional[str] = None
    contract_start_date: Optional[str] = None
    contract_end_date: Optional[str] = None
    status: Optional[str] = None
    hourly_rate: Optional[int] = None
    maintenance_fee: Optional[int] = None
    payment_mode: Optional[str] = None
    payment_delay_days: Optional[int] = None
    absence_policy: Optional[str] = None
    revenus_caf_mensuel_cents: Optional[int] = None
    revenu_fiscal_n2_cents: Optional[int] = None
    parent_isole: Optional[bool] = None
    garde_alternée: Optional[bool] = None

class UserCreate(BaseModel):
    email: str
    password: str
    role: str = "parent"  # 'admin', 'parent'
    family_id: Optional[str] = None  # obligatoire si role='parent'

class SendCredentialsRequest(BaseModel):
    email: str
    channel: str = "email"  # email | sms | whatsapp
    generate_password: bool = True
    totp_secret: Optional[str] = None
    to_number: Optional[str] = None  # destinataire explicite ; sinon numéro du profil utilisateur

class TariffCreate(BaseModel):
    start_date: str  # YYYY-MM-DD
    hourly_rate: int  # cents d'euros/heure
    maintenance_fee: int  # cents d'euros/jour (entretien journalier)
    meal_fee: Optional[int] = None  # cents d'euros/repas ; None = défaut workspace
    comment: Optional[str] = None  # ex: "Avenant", "Revalorisation"

class WorkspaceSettingsUpdate(BaseModel):
    capacity: Optional[int] = None  # capacité d'accueil (nombre d'enfants)
    default_meal_fee_cents: Optional[int] = None  # paramétrage assmat hors famille
    cmg_bareme: Optional[dict] = None  # barème CMG configurable (voir DEFAULT_CMG_BAREME)
    cp_pris_days: Optional[int] = None  # jours de congés payés déjà pris cette année (récap annuel)
    nutrition_targets: Optional[dict] = None  # apports de référence des jauges nutritionnelles
    unit_conversions: Optional[list] = None  # table de correspondance des unités (stock — menus)
    conges_periods: Optional[list] = None  # périodes de congés {start, end}
    work_weeks: Optional[int] = None  # semaines d'accueil travaillées par an
    children_in_charge: Optional[int] = None  # enfants de la nounou à charge (<15 ans)
    cp_payment_mode: Optional[str] = None  # june | principal | monthly
    entretien_bareme: Optional[list] = None  # barème d'entretien [{heures_min, montant_cents}]
    off_tag_map: Optional[list] = None  # table de correspondance OFF unifiée [{off_tag, target, category}]
    off_target_rules: Optional[list] = None  # règles de propagation [{source, add_nature, add_regime, add_label, add_allergen}]
    product_natures: Optional[list] = None  # liste configurable des natures de produits (Achat rapide)
    tool_name: Optional[str] = None  # nom personnalisé de l'outil
    tool_icon: Optional[str] = None  # icône data-URL (PNG/JPEG, redimensionnée côté client)
    tool_initials: Optional[str] = None  # initiales affichées sans icône (2-3 car.)
    meal_adult_count: Optional[int] = None  # nombre d'adultes de l'assmat
    meal_assmat_children_count: Optional[int] = None  # nombre d'enfants de l'assmat
    meal_age_targets: Optional[dict] = None  # proportions assiette adulte par tranche d'âge {"0-3m": 40, ...}
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_from: Optional[str] = None
    smtp_use_tls: Optional[bool] = None
    # Vitrine / page parent (hero, missions, services, projet d'accueil)
    showcase_slogan: Optional[str] = None
    showcase_description: Optional[str] = None
    showcase_horaires: Optional[str] = None
    showcase_missions: Optional[list] = None
    showcase_services: Optional[list] = None
    showcase_pourquoi_moi: Optional[str] = None
    showcase_hero_image: Optional[str] = None
    showcase_projet_accueil_pdf: Optional[str] = None

# --- DEVIS (pré-inscription) ---
class DevisInput(BaseModel):
    family_id: Optional[str] = None
    family_name: Optional[str] = None
    enfant_prenom: str = ""
    enfant_naissance: Optional[str] = None  # YYYY-MM-DD
    enfant_handicap: bool = False
    parent_isole: bool = False
    nb_heures_semaine: float = 0
    nb_jours_semaine: int = 0
    tarif_horaire_cents: int = 0
    entretien_jour_cents: int = 0
    repas_jour_cents: int = 0
    revenu_caf_mensuel_cents: Optional[int] = None  # None = pas d'estimation CMG
    revenu_fiscal_n2_cents: Optional[int] = None
    nb_enfants_charge: int = 1
    notes: str = ""

class DevisCreate(DevisInput):
    statut: str = "contact"
    date_premier_contact: Optional[str] = None
    date_entretien: Optional[str] = None
    date_envoi_devis: Optional[str] = None
    date_reponse_parents: Optional[str] = None

class DevisUpdate(BaseModel):
    family_id: Optional[str] = None
    enfant_prenom: Optional[str] = None
    enfant_naissance: Optional[str] = None
    enfant_handicap: Optional[bool] = None
    parent_isole: Optional[bool] = None
    nb_heures_semaine: Optional[float] = None
    nb_jours_semaine: Optional[int] = None
    tarif_horaire_cents: Optional[int] = None
    entretien_jour_cents: Optional[int] = None
    repas_jour_cents: Optional[int] = None
    revenu_caf_mensuel_cents: Optional[int] = None
    revenu_fiscal_n2_cents: Optional[int] = None
    nb_enfants_charge: Optional[int] = None
    notes: Optional[str] = None
    statut: Optional[str] = None
    date_premier_contact: Optional[str] = None
    date_entretien: Optional[str] = None
    date_envoi_devis: Optional[str] = None
    date_reponse_parents: Optional[str] = None

class DevisCalculeInput(BaseModel):
    nb_heures_semaine: float = 0
    nb_jours_semaine: int = 0
    tarif_horaire_cents: int = 0
    entretien_jour_cents: int = 0
    repas_jour_cents: int = 0
    revenu_caf_mensuel_cents: Optional[int] = None
    revenu_fiscal_n2_cents: Optional[int] = None
    nb_enfants_charge: int = 1
    enfant_naissance: Optional[str] = None
    enfant_handicap: bool = False
    parent_isole: bool = False
    garde_alternée: bool = False

class DailyLogData(BaseModel):
    child_id: str
    date: str  # YYYY-MM-DD
    sleep: Optional[str] = None
    activity: Optional[str] = None
    meals: Optional[str] = None
    hygiene: Optional[str] = None
    behavior: Optional[str] = None
    note: Optional[str] = None
    diapers: Optional[list] = None  # couches structurées du jour

class MedicationCreate(BaseModel):
    child_id: str
    date: str  # YYYY-MM-DD
    time: str
    name: str
    dosage: Optional[str] = None
    reason: Optional[str] = None
    notes: Optional[str] = None
    given: bool = False

class MedicationUpdate(BaseModel):
    time: Optional[str] = None
    name: Optional[str] = None
    dosage: Optional[str] = None
    reason: Optional[str] = None
    notes: Optional[str] = None
    given: Optional[bool] = None

class ProductInfoUpdate(BaseModel):
    name: Optional[str] = None
    barcode: Optional[str] = None
    nutrition: Optional[dict] = None  # pour 100 g
    nutriscore: Optional[str] = None
    nova_group: Optional[int] = None
    ecoscore: Optional[str] = None
    labels: Optional[list] = None
    allergens: Optional[list] = None
    restrictions: Optional[list] = None  # régimes compatibles : ['Végétarien', 'Halal', 'Sans porc']
    nature: Optional[str] = None
    unit: Optional[str] = None  # changement d'unité — stock re-calculé via la matrice de conversion
    archived: Optional[bool] = None  # archiver / désarchiver l'article
    safety_stock: Optional[float] = None  # A.9 : seuil de sécurité pour la liste de courses (quantité dans l'unité du produit)

class BarcodeLookup(BaseModel):
    barcode: str

class ProductBarcodeCreate(BaseModel):
    """Création/enrichissement d'un produit à partir d'un scan de code-barres (mobile)."""
    barcode: str
    name: Optional[str] = None        # surcharge éventuelle du nom (sinon nom OFF)
    unit: Optional[str] = None        # 'g' (défaut), 'ml', 'unit' — unité de base
    quantity_in_stock: Optional[int] = 0
    purchase_price_cents: Optional[int] = 0

class MedicationValidate(BaseModel):
    validated: bool

class ActivityCreate(BaseModel):
    family_id: str
    date: str  # YYYY-MM-DD
    description: str

GA_RECURRENCES = {"once", "daily", "weekly"}

class GeneralActivityCreate(BaseModel):
    title: str
    start_date: str  # YYYY-MM-DD
    end_date: str    # YYYY-MM-DD
    recurrence: str = "once"
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    color: Optional[str] = None
    notes: Optional[str] = None

class GeneralActivityUpdate(BaseModel):
    title: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    recurrence: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    color: Optional[str] = None
    notes: Optional[str] = None

class ThemeCreate(BaseModel):
    name: str
    description: Optional[str] = None
    color: Optional[str] = None

class ThemeUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    color: Optional[str] = None
    repeat_yearly: Optional[bool] = None
    repeat_week_start: Optional[int] = None
    repeat_week_end: Optional[int] = None
    favorite_menu_ids: Optional[list] = None
class ThemeActivityCreate(BaseModel):
    day_of_week: int
    title: str
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    notes: Optional[str] = None


class ThemeActivityUpdate(BaseModel):
    day_of_week: Optional[int] = None
    title: Optional[str] = None
    start_time: Optional[str] = None
    end_time: Optional[str] = None
    notes: Optional[str] = None


class ThemeMenuCreate(BaseModel):
    day_of_week: int
    meal_type: str = "Déjeuner"
    name: Optional[str] = None
    ingredients: Optional[list] = None
    replace_for: Optional[list] = None


class ThemeMenuUpdate(BaseModel):
    day_of_week: Optional[int] = None
    meal_type: Optional[str] = None
    name: Optional[str] = None
    ingredients: Optional[list] = None
    replace_for: Optional[list] = None


class ThemeApply(BaseModel):
    week_start: int  # numéro de semaine ISO
    week_end: int    # numéro de semaine ISO
    year: int        # année ISO
    repeat_yearly: bool = False

class ThemeDuplicate(BaseModel):
    name: Optional[str] = None

def _parse_ga_dates(start_date, end_date, recurrence="once", start_time=None, end_time=None):
    """Valide et retourne (start, end, recurrence, start_time, end_time)."""
    def _d(s):
        try:
            return datetime.datetime.strptime(s, "%Y-%m-%d").date()
        except (ValueError, TypeError):
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
    def _t(s):
        if s in (None, ""):
            return None
        try:
            return datetime.datetime.strptime(s, "%H:%M").strftime("%H:%M")
        except (ValueError, TypeError):
            raise HTTPException(status_code=400, detail="Heure invalide (format HH:MM)")
    start = _d(start_date)
    end = _d(end_date)
    if end < start:
        raise HTTPException(status_code=400, detail="La date de fin est antérieure à la date de début")
    recurrence = (recurrence or "once").lower()
    if recurrence not in GA_RECURRENCES:
        raise HTTPException(status_code=400, detail="Récurrence invalide. Valeurs acceptées : once (une fois), daily (quotidienne), weekly (hebdomadaire). Corrigez la valeur puis réessayez.")
    if recurrence == "once" and end != start:
        recurrence = "daily"
    return start, end, recurrence, _t(start_time), _t(end_time)

def _ga_occurrences(ga, start, end):
    """Occurrences d'une activité générale dans la fenêtre [start, end]."""
    days = []
    d = max(ga.start_date, start)
    while d <= min(ga.end_date, end):
        if ga.recurrence != "weekly" or d.isoweekday() == ga.start_date.isoweekday():
            days.append(d)
        d += datetime.timedelta(days=1)
    return days

class MenuData(BaseModel):
    year: int
    week: int
    entries: list  # [{"day_of_week": 1, "recipe_ids": ["..."]}, ...]

class AttendanceCheckIn(BaseModel):
    child_id: str
    check_in: str

class AttendanceCheckOut(BaseModel):
    child_id: str
    check_out: str

class AttendanceAbsence(BaseModel):
    child_id: str
    absence_reason: str

class AttendanceRegularize(BaseModel):
    child_id: str
    date: Optional[str] = None  # YYYY-MM-DD ; défaut : aujourd'hui
    check_in: Optional[str] = None
    check_out: Optional[str] = None
    presence_ranges: Optional[list] = None  # [{"start": "HH:MM", "end": "HH:MM"}, ...]
    absence_reason: Optional[str] = None
    maintenance_fee_cents: Optional[int] = None  # frais d'entretien particuliers du jour
    absence_billed_hours: Optional[float] = None  # heures retenues (facturées) lors d'une absence

class ScheduleUpdate(BaseModel):
    child_id: str
    day_of_week: int
    planned_arrival: str
    planned_departure: str

class ProductPurchase(BaseModel):
    name: str
    unit: str
    quantity: float
    purchase_price_cents: int
    labels: List[str] = []
    allergens: List[str] = []

class ProductCreate(BaseModel):
    """Création manuelle d'un article (sans achat) — admin only.
    Le stock commence à 0 ; on l'approvisionne ensuite via l'achat/le « + » de la ligne."""
    name: str
    unit: Optional[str] = "g"      # g, ml, unit (normalisé à la base)
    barcode: Optional[str] = None
    nutrition: Optional[dict] = None
    nutriscore: Optional[str] = None
    nova_group: Optional[int] = None
    ecoscore: Optional[str] = None
    labels: List[str] = []
    allergens: List[str] = []
    restrictions: List[str] = []  # régimes compatibles (vide = non renseigné)
    nature: Optional[str] = None
    safety_stock: Optional[float] = None  # A.9 : seuil de sécurité (quantité dans l'unité du produit)

MOVEMENT_TYPES = ("purchase", "consume", "adjust")

class StockMovementInput(BaseModel):
    """Ligne d'entrée/sortie du journal de stock (ajout ou correction).
    En POST, type vide = 'purchase' ; en PUT, un type absent laisse le type inchangé."""
    type: Optional[str] = None    # 'purchase' (entrée) | 'consume' (sortie) | 'adjust' (inventaire)
    quantity: Optional[float] = None  # quantité dans l'unité saisie (réelle comptée pour 'adjust')
    unit: Optional[str] = None        # unité saisie, convertie dans l'unité de base du produit
    price_cents: Optional[int] = None # prix total payé (entrée uniquement) — met à jour le CMP
    date: Optional[str] = None        # YYYY-MM-DD (défaut : aujourd'hui)
    note: Optional[str] = None        # motif (régularisation, casse, inventaire—)

# Statuts possibles du suivi de règlement
PAYMENT_STATUSES = ("impayé", "partiel", "payé", "exonéré")

class PaymentStatusCreate(BaseModel):
    family_id: str
    year: int
    month: int
    status: str
    comment: Optional[str] = None
    paid_late: Optional[bool] = None
    payment_date: Optional[str] = None

class PaymentStatusUpdate(BaseModel):
    status: Optional[str] = None
    comment: Optional[str] = None
    paid_late: Optional[bool] = None
    payment_date: Optional[str] = None

class IndirectCostUpdate(BaseModel):
    """Ligne « Frais indirects » mensuelle d'une famille (Familles — Règlements)."""
    label: Optional[str] = None
    amount_cents: int = 0

class BankTransactionImport(BaseModel):
    """Import de transactions bancaires (CSV simple)."""
    csv_text: str

class BankMatch(BaseModel):
    """Association d'une transaction bancaire à un règlement."""
    transaction_id: str
    payment_id: str

# ============================================================================
# DâPENDANCES D'AUTHENTIFICATION
# ============================================================================

def _token_from_request(authorization, token) -> Optional[str]:
    """Token JWT : header Authorization (Bearer) ou paramètre query ?token=
    (nécessaire pour les <img> et liens qui ne peuvent pas poser de header)."""
    if authorization:
        try:
            scheme, tok = authorization.split()
            if scheme.lower() != "bearer":
                return None
            return tok
        except ValueError:
            return None
    return token if token else None


def get_current_user(authorization: Optional[str] = Header(None), token: Optional[str] = Query(None)) -> User:
    """Extrait et vérifie le token JWT du header Authorization, ou du paramètre query ?token=."""
    tok = _token_from_request(authorization, token)
    if not tok:
        raise HTTPException(status_code=401, detail="Connexion non transmise : le jeton d'authentification est absent de la requête. Reconnectez-vous puis réessayez. (Problème technique si cela persiste)")

    token_data = verify_token(tok)
    if not token_data:
        raise HTTPException(status_code=401, detail="Connexion expirée ou jeton invalide. Votre session a peut-être dépassé sa durée de validité. Reconnectez-vous puis réessayez.")

    db = get_session()
    try:
        user = db.query(User).filter(User.id == token_data.user_id).first()
        if not user:
            # Token « Vision parent » : compte virtuel sans ligne en base (émis par /api/preview/token).
            if (
                token_data.role == "parent"
                and token_data.family_id
                and token_data.user_id.startswith("preview:")
            ):
                family = db.query(Family).filter(Family.id == token_data.family_id).first()
                if not family:
                    raise HTTPException(status_code=401, detail="Session de consultation invalide : la famille liée à ce lien de prévisualisation est introuvable. Le lien est peut-être obsolète ou a été supprimé.")
                return User(
                    id=token_data.user_id,
                    workspace_id=family.workspace_id,
                    email=token_data.email,
                    hashed_password="!preview!",
                    role="parent",
                    status="active",
                    is_active=True,
                    family_id=token_data.family_id,
                )
            raise HTTPException(status_code=401, detail="Compte utilisateur introuvable. L'identifiant du jeton ne correspond à aucun compte enregistré. Reconnectez-vous ou contactez l'administrateur.")
        # Détacher l'instance pour pouvoir accéder aux attributs après fermeture
        db.expunge(user)
        return user
    finally:
        db.close()

def get_admin_user(current_user: User = Depends(get_current_user)) -> User:
    """Vérifie que l'utilisateur connecté a le rôle admin."""
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Cette action nécessite le compte administrateur. Votre compte n'a pas les droits suffisants (volet du parent). Connectez-vous avec le compte admin.")
    return current_user

def ensure_parent_owns_child(db, current_user: User, child_id: str) -> Child:
    """Vérifie qu'un parent n'accède qu'aux enfants de sa propre famille (AUTH-02)."""
    child = db.query(Child).filter(Child.id == child_id).first()
    if not child:
        raise HTTPException(status_code=404, detail="Enfant introuvable. Vérifiez que cet enfant existe toujours dans l'outil.")
    if current_user.role == "parent" and child.family_id != current_user.family_id:
        raise HTTPException(status_code=403, detail="Accès refusé : cet enfant n'appartient pas à votre famille. Vous ne pouvez consulter que les enfants de votre foyer.")
    return child

def get_family_scope(db, current_user: User):
    """Retourne le filtre famille selon le rôle (None pour l'admin)."""
    if current_user.role == "parent":
        return current_user.family_id
    return None

# ============================================================================
# AUTHENTIFICATION
# ============================================================================

class TotpVerifyRequest(BaseModel):
    code: str

class TotpDisableRequest(BaseModel):
    password: str

class PreviewTokenRequest(BaseModel):
    family_id: str

@app.post("/api/preview/token")
def create_preview_token(
    data: PreviewTokenRequest,
    admin_user: User = Depends(get_admin_user)
):
    """âmet un jeton « Vision parent » : accès parent limité à la famille indiquée.
    Utilisé par l'admin pour vérifier les données visibles par un parent depuis sa
    propre interface (le token ne correspond à aucune ligne en base, lecture seule
    des droits parent, expiré après 2h)."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == data.family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        token = create_access_token(
            user_id=f"preview:{data.family_id}",
            email=f"apercu-{data.family_id[:8]}@outil.local",
            role="parent",
            family_id=data.family_id,
            expires_hours=2,
        )
        return {
            "access_token": token,
            "token_type": "bearer",
            "role": "parent",
            "family_id": data.family_id,
            "family_name": family.name,
        }
    finally:
        db.close()

@app.get("/api/public/config")
def public_config():
    """Configuration publique (sans auth) : nom + icône de l'outil pour la page de connexion."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        if not ws:
            return {"tool_name": "Mon outil d'accueil", "tool_icon": None, "tool_initials": None}
        return {"tool_name": ws.tool_name or "Mon outil d'accueil", "tool_icon": ws.tool_icon or None, "tool_initials": ws.tool_initials or None}
    finally:
        db.close()


@app.get("/api/public/version")
def public_version():
    """Version publique (sans auth) : exposée à la page de connexion et au footer admin."""
    from __version__ import VERSION, VERSION_NAME
    return {"version": VERSION, "name": VERSION_NAME}


@app.get("/api/holidays")
def get_holidays(year: int, calendar: str = "metropole"):
    """Retourne les jours fériés pour une année et un calendrier donnés (metropole/alsace)."""
    return [d.isoformat() for d in jours_feries(year, calendar)]


@app.post("/auth/login", response_model=LoginResponse)
def login(request: LoginRequest, http_request: Request):
    """Connexion : vérifie email/password, gère le blocage après échecs répétés."""
    # Rate limiting par IP + email
    ip = http_request.client.host if http_request.client else "unknown"
    key = f"login:{ip}:{request.email.lower()}"
    if not rate_limiter.is_allowed(key):
        raise HTTPException(status_code=429, detail="Trop de tentatives de connexion. Réessayez plus tard.")

    db = get_session()
    try:
        user = db.query(User).filter(User.email == request.email).first()
        if not user:
            raise HTTPException(status_code=401, detail="Email ou mot de passe invalide")

        if is_account_locked(user):
            raise HTTPException(status_code=403, detail="Compte verrouillé. Réessayez plus tard ou contactez l'administrateur.")

        try:
            password_ok = verify_password(request.password, user.hashed_password)
        except ValueError:
            password_ok = False  # Hash legacy invalide = mauvais identifiants

        if not password_ok:
            increment_failed_login(user)
            db.commit()
            raise HTTPException(status_code=401, detail="Email ou mot de passe invalide")

        if not user.is_active:
            raise HTTPException(status_code=403, detail="Compte inactif")

        if is_password_expired(user):
            raise HTTPException(status_code=403, detail="Mot de passe expiré. Merci de réinitialiser votre mot de passe.")

        if user.totp_enabled and user.totp_secret:
            if not request.totp_code:
                raise HTTPException(status_code=403, detail="Code TOTP requis")
            if not _verify_totp_code(user.totp_secret, request.totp_code):
                raise HTTPException(status_code=401, detail="Code TOTP invalide")

        reset_failed_login(user)
        user.status = "active"
        db.commit()

        token = create_access_token(user.id, user.email, user.role)
        return LoginResponse(
            access_token=token,
            user_id=user.id,
            email=user.email,
            role=user.role,
            family_id=user.family_id
        )
    finally:
        db.close()

@app.post("/auth/logout")
def logout(current_user: User = Depends(get_current_user)):
    """Déconnexion (JWT sans état : le client supprime le token)."""
    return {"message": "Vous êtes déconnecté"}

@app.get("/health")
def health_check():
    return {"status": "ok", "version": "2.1", "database": "connected"}

# ============================================================================
# GESTION DES COMPTES
# ============================================================================

@app.get("/api/account/me")
def get_current_account(current_user: User = Depends(get_current_user)):
    """Infos du compte connecté (admin et parent)."""
    return {
        "id": current_user.id,
        "email": current_user.email,
        "role": current_user.role,
        "family_id": current_user.family_id,
        "status": current_user.status,
        "created_at": current_user.created_at.isoformat() if current_user.created_at else None,
        "last_login": current_user.last_login.isoformat() if current_user.last_login else None,
        "password_change_deadline": current_user.password_change_deadline.isoformat() if current_user.password_change_deadline else None,
        "totp_enabled": bool(current_user.totp_enabled)
    }

@app.post("/api/account/change-password")
def change_password(
    request: ChangePasswordRequest,
    current_user: User = Depends(get_current_user)
):
    """Change le password du compte connecté."""
    db = get_session()
    try:
        user = db.query(User).filter(User.id == current_user.id).first()
        if not verify_password(request.old_password, user.hashed_password):
            raise HTTPException(status_code=401, detail="L'ancien mot de passe est incorrect. Vérifiez votre saisie (majuscules, chiffres) puis réessayez.")
        user.hashed_password = hash_password(request.new_password)
        user.status = "active"
        user.password_change_deadline = None
        db.commit()
        return {"message": "Mot de passe modifié avec succès"}
    except ValueError:
        raise HTTPException(status_code=400, detail="Le nouveau mot de passe ne respecte pas les règles de sécurité (au moins 8 caractères). Corrigez-le puis réessayez.")
    finally:
        db.close()

@app.post("/api/account/reset-password", response_model=ResetPasswordResponse)
def reset_password_request(email: str, admin_user: User = Depends(get_admin_user)):
    """Réinitialise le mot de passe d'un utilisateur (admin only)."""
    db = get_session()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            raise HTTPException(status_code=404, detail="Aucun compte ne correspond à cet email. Vérifiez l'adresse saisie.")
        temp_password = generate_temp_password()
        user.hashed_password = hash_password(temp_password)
        user.status = "pending"
        user.password_change_deadline = datetime.datetime.utcnow() + datetime.timedelta(days=7)
        user.failed_login_attempts = 0
        user.last_failed_login = None
        db.commit()
        return ResetPasswordResponse(
            message=f"Réinitialisation du mot de passe lancée pour {email}",
            temp_password=temp_password
        )
    finally:
        db.close()


@app.post("/api/account/totp/enable")
def enable_totp_setup(current_user: User = Depends(get_current_user)):
    """Génère un secret TOTP pour l'utilisateur (non encore activé).

    Par défaut, réutilise le secret déjà en attente s'il existe (éviter qu'un re-clic
    « Activer la 2FA » invalide le secret déjà scanné par l'utilisateur).
    """
    db = get_session()
    try:
        user = db.query(User).filter(User.id == current_user.id).first()
        if user.totp_secret:
            secret = user.totp_secret
        else:
            import base64
            secret = base64.b32encode(os.urandom(20)).decode()
            user.totp_secret = secret
            user.totp_enabled = False
            db.commit()
        totp = pyotp.TOTP(secret)
        uri = totp.provisioning_uri(name=user.email, issuer_name="Mon outil d'accueil")
        return {"secret": secret, "uri": uri}
    finally:
        db.close()


def _verify_totp_code(secret: str, code: str) -> bool:
    """Vérifie un code TOTP avec tolérance d'horloge (± 1 pas de 30 s) pour éviter
    les rejets dus à une petite dérive d'horloge du téléphone ou du serveur."""
    try:
        totp = pyotp.TOTP(secret)
        # valid_window=1 accepte le pas courant + le précédent + le suivant
        return totp.verify(code, valid_window=1)
    except Exception:
        return False


@app.post("/api/account/totp/verify")
def verify_totp_setup(request: TotpVerifyRequest, current_user: User = Depends(get_current_user)):
    """Vérifie le code TOTP et active la 2FA pour l'utilisateur."""
    db = get_session()
    try:
        user = db.query(User).filter(User.id == current_user.id).first()
        if not user.totp_secret:
            raise HTTPException(status_code=400, detail="Secret TOTP non généré")
        if not _verify_totp_code(user.totp_secret, request.code):
            raise HTTPException(status_code=400, detail="Code TOTP invalide")
        user.totp_enabled = True
        db.commit()
        return {"message": "2FA activée"}
    finally:
        db.close()


@app.post("/api/account/totp/disable")
def disable_totp(request: TotpDisableRequest, current_user: User = Depends(get_current_user)):
    """Désactive la 2FA (nécessite le password)."""
    db = get_session()
    try:
        user = db.query(User).filter(User.id == current_user.id).first()
        if not verify_password(request.password, user.hashed_password):
            raise HTTPException(status_code=401, detail="Mot de passe incorrect")
        user.totp_enabled = False
        user.totp_secret = None
        db.commit()
        return {"message": "2FA désactivée"}
    finally:
        db.close()


@app.post("/api/admin/send-credentials")
def send_credentials(data: SendCredentialsRequest, admin_user: User = Depends(get_admin_user)):
    """Envoie les identifiants de connexion par mail, SMS ou WhatsApp (admin only)."""
    db = get_session()
    try:
        user = db.query(User).filter(User.email == data.email).first()
        if not user:
            raise HTTPException(status_code=404, detail="Utilisateur introuvable")

        temp_password = None
        if data.generate_password:
            temp_password = generate_temp_password()
            user.hashed_password = hash_password(temp_password)
            user.status = "pending"
            user.password_change_deadline = datetime.datetime.utcnow() + datetime.timedelta(days=7)
            user.failed_login_attempts = 0
            user.last_failed_login = None
            db.commit()

        totp_secret = data.totp_secret or user.totp_secret

        subject = "Vos identifiants de connexion - Outil d'accueil"
        text_body = (
            f"Bonjour,\n\n"
            f"Votre compte administrateur a été créé / réinitialisé.\n"
            f"Email : {user.email}\n"
        )
        if temp_password:
            text_body += f"Mot de passe temporaire : {temp_password}\n"
        if totp_secret:
            text_body += (
                f"\nPour activer l'authentification à deux facteurs, "
                f"scannez ce code secret dans Google Authenticator : {totp_secret}\n"
            )
        text_body += (
            f"\nChangez ce mot de passe dès votre première connexion.\n"
            f"Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.\n"
        )

        html_body = f"""
        <html><body style="font-family: Arial, sans-serif; color: #333;">
            <p>Bonjour,</p>
            <p>Votre compte a été créé / réinitialisé sur <strong>Outil d'accueil</strong>.</p>
            <ul>
                <li><strong>Email :</strong> {user.email}</li>
                {f'<li><strong>Mot de passe temporaire :</strong> {temp_password}</li>' if temp_password else ''}
                {f'<li><strong>Code secret TOTP :</strong> {totp_secret}</li>' if totp_secret else ''}
            </ul>
            <p>Changez ce mot de passe dès votre première connexion.</p>
            <p>Si vous n'êtes pas à l'origine de cette demande, ignorez ce message.</p>
        </body></html>
        """

        results = {}
        channel = (data.channel or "email").lower()

        if channel == "email":
            workspace = db.query(Workspace).first()
            results["email"] = send_email(
                user.email, subject, html_body, text_body,
                smtp_host=workspace.smtp_host,
                smtp_port=workspace.smtp_port,
                smtp_user=workspace.smtp_user,
                smtp_password=workspace.smtp_password,
                smtp_from=workspace.smtp_from,
                smtp_use_tls=workspace.smtp_use_tls,
            )
        elif channel in ("sms", "whatsapp"):
            to_number = data.to_number or user.phone
            if not to_number:
                raise HTTPException(status_code=400, detail="Numéro de téléphone manquant pour ce canal")
            message = text_body
            if channel == "sms":
                results["sms"] = send_sms(to_number, message)
            else:
                results["whatsapp"] = send_whatsapp(to_number, message)
        else:
            raise HTTPException(status_code=400, detail="Canal invalide (email, sms, whatsapp)")

        sent = any(results.values())
        return {
            "status": "success" if sent else "demo",
            "channel": channel,
            "results": results,
            "temp_password": temp_password,
            "totp_secret": totp_secret,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        db.close()


@app.get("/api/users")
def list_users(admin_user: User = Depends(get_admin_user)):
    """Liste tous les utilisateurs (admin only)."""
    db = get_session()
    try:
        users = db.query(User).all()
        return [
            {
                "id": u.id,
                "email": u.email,
                "role": u.role,
                "status": u.status,
                "family_id": u.family_id,
                "created_at": u.created_at.isoformat() if u.created_at else None,
                "last_login": u.last_login.isoformat() if u.last_login else None,
                "is_active": u.is_active,
                "failed_login_attempts": u.failed_login_attempts
            }
            for u in users
        ]
    finally:
        db.close()

@app.post("/api/users")
def create_user(data: UserCreate, admin_user: User = Depends(get_admin_user)):
    """Crée un compte utilisateur (admin only) — parent rattaché à une famille."""
    db = get_session()
    try:
        email = (data.email or "").strip().lower()
        if not email or "@" not in email or "." not in email:
            raise HTTPException(status_code=400, detail="Email invalide")
        if data.role not in ("admin", "parent"):
            raise HTTPException(status_code=400, detail="Rôle invalide (valeurs : admin, parent)")
        if not data.password or len(data.password) < PASSWORD_MIN_LENGTH:
            raise HTTPException(status_code=400, detail=f"Le mot de passe doit contenir au moins {PASSWORD_MIN_LENGTH} caractères")
        if data.role == "parent":
            if not data.family_id:
                raise HTTPException(status_code=400, detail="Une famille est requise pour un compte parent")
            family = db.query(Family).filter(Family.id == data.family_id).first()
            if not family:
                raise HTTPException(status_code=404, detail="Famille introuvable")
        existing = db.query(User).filter(User.email == email).first()
        if existing:
            raise HTTPException(status_code=400, detail="Un compte existe déjà avec cet email")

        workspace = db.query(Workspace).first()
        user = User(
            workspace_id=workspace.id,
            email=email,
            hashed_password=hash_password(data.password),
            role=data.role,
            status="active",
            family_id=data.family_id if data.role == "parent" else None
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return {"status": "success", "user_id": user.id, "email": user.email, "role": user.role}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.post("/api/users/{user_id}/block")
def block_user(user_id: str, admin_user: User = Depends(get_admin_user)):
    """Bloque un compte (admin only)."""
    db = get_session()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="Aucun compte ne correspond à cet identifiant. Vérifiez que l'utilisateur existe toujours.")
        if user.id == admin_user.id:
            raise HTTPException(status_code=400, detail="Impossible de bloquer son propre compte")
        user.status = "blocked"
        user.is_active = False
        db.commit()
        return {"message": f"Le compte de {user.email} a été bloqué"}
    finally:
        db.close()

@app.post("/api/users/{user_id}/unblock")
def unblock_user(user_id: str, admin_user: User = Depends(get_admin_user)):
    """Débloque un compte (admin only)."""
    db = get_session()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="Aucun compte ne correspond à cet identifiant. Vérifiez que l'utilisateur existe toujours.")
        user.status = "active"
        user.is_active = True
        user.failed_login_attempts = 0
        user.last_failed_login = None
        db.commit()
        return {"message": f"Le compte de {user.email} a été débloqué"}
    finally:
        db.close()

# ============================================================================
# CONFIGURATION (ADMIN ONLY : expose des chemins internes)
# ============================================================================

@app.get("/api/config")
def get_app_config(admin_user: User = Depends(get_admin_user)):
    return {
        "app_version": "2.1",
        "onedrive_dir": str(get_base_dir().absolute()),
        "sqlite_db": get_sqlite_db_url(),
        "database_exists": os.path.exists(get_base_dir() / "tool.db")
    }

# ============================================================================
# TABLEAU DE BORD & FAMILLES (vue selon le rôle)
# ============================================================================

@app.get("/api/dashboard")
def get_dashboard_metrics(current_user: User = Depends(get_current_user)):
    """Tableau de bord : vue admin (toutes familles) ou parent (sa famille)."""
    db = get_session()
    today = datetime.date.today()
    try:
        if current_user.role == "admin":
            total_children = db.query(Child).filter(Child.is_active == True).count()
            total_families = db.query(Family).count()
            day_of_week = today.isoweekday()
            expected_today = db.query(Child).join(Schedule).filter(
                Child.is_active == True,
                Schedule.day_of_week == day_of_week
            ).distinct().count()
            present_today = db.query(Attendance).filter(
                Attendance.date == today,
                Attendance.check_in != None,
                Attendance.check_out == None
            ).count()
            allergies_count = db.query(Child).filter(Child.allergies != None, Child.is_active == True).count()
        else:
            family = db.query(Family).filter(Family.id == current_user.family_id).first()
            if not family:
                raise HTTPException(status_code=404, detail="Votre famille est introuvable dans l'outil. Vérifiez votre compte ou contactez l'administrateur.")
            family_ids = [current_user.family_id]
            total_children = len([c for c in family.children if c.is_active])
            total_families = 1
            day_of_week = today.isoweekday()
            expected_today = len([c for c in family.children if c.is_active for s in c.schedules if s.day_of_week == day_of_week])
            present_today = db.query(Attendance).filter(
                Attendance.date == today,
                Attendance.check_in != None,
                Attendance.check_out == None,
                Attendance.child_id.in_(family_ids)
            ).count()
            allergies_count = len([c for c in family.children if c.is_active and c.allergies])

        return {
            "total_children": total_children,
            "total_families": total_families,
            "expected_today": expected_today,
            "present_today": present_today,
            "allergies_count": allergies_count,
            "date": today.strftime("%d/%m/%Y")
        }
    finally:
        db.close()

def _current_tariff(family, today=None):
    """Renvoie la période tarifaire applicable aujourd'hui (ou la plus récente).
    Sinon None si la famille n'a pas encore de période définie."""
    today = today or datetime.date.today()
    tariffs = sorted(family.tariffs, key=lambda t: t.start_date, reverse=True)
    if not tariffs:
        return None
    for t in tariffs:
        if t.start_date <= today:
            return t
    return tariffs[-1]


def _current_child_tariff(child, family, today=None):
    """Renvoie la période tarifaire enfant si elle existe, sinon le tarif famille.
    Priorité au tarif individuel de l'enfant pour les calculs qui le peuvent."""
    today = today or datetime.date.today()
    child_tariffs = sorted(getattr(child, 'tariffs', []) or [], key=lambda t: t.start_date, reverse=True)
    if child_tariffs:
        for t in child_tariffs:
            if t.start_date <= today:
                return t
        return child_tariffs[-1]
    return _current_tariff(family, today=today)


def _effective_meal_fee(workspace, tariff):
    """Tarif repas applicable : celui de la période tarifaire sinon le défaut workspace."""
    if tariff is not None and tariff.meal_fee is not None:
        return tariff.meal_fee
    if workspace is not None and workspace.default_meal_fee_cents is not None:
        return workspace.default_meal_fee_cents
    return None

def _real_meal_fee(tariff):
    """Tarif repas RâEL de la famille : celui de sa période tarifaire, sinon 0.
    SANS repli sur le défaut workspace — réservé aux calculs rentabilité/bulletin,
    qui ne doivent reposer que sur les vraies valeurs d'entrée de chaque famille."""
    if tariff is not None and tariff.meal_fee is not None:
        return tariff.meal_fee
    return 0

def _sched_hours(s):
    """Durée planifiée d'un créneau (heures)."""
    try:
        t1 = datetime.datetime.strptime(s.planned_arrival, "%H:%M")
        t2 = datetime.datetime.strptime(s.planned_departure, "%H:%M")
        return (t2 - t1).seconds / 3600
    except Exception:
        return 0.0

def _weekly_plage_hours(schedules):
    """Plage horaire hebdomadaire d'accueil (union des présences par jour) :
    les enfants présents en même temps ne comptent qu'une seule fois
    (on « soustrait » les chevauchements entre enfants)."""
    intervals = defaultdict(list)
    for s in schedules:
        try:
            a = datetime.datetime.strptime(s.planned_arrival, "%H:%M")
            b = datetime.datetime.strptime(s.planned_departure, "%H:%M")
        except Exception:
            continue
        if b <= a:
            continue
        start_min = a.hour * 60 + a.minute
        end_min = b.hour * 60 + b.minute
        intervals[s.day_of_week].append((start_min, end_min))
    total = 0.0
    for day, ivs in intervals.items():
        ivs.sort()
        merged = []
        for start, end in ivs:
            if merged and start <= merged[-1][1]:
                if end > merged[-1][1]:
                    merged[-1] = (merged[-1][0], end)
            else:
                merged.append((start, end))
        for start, end in merged:
            total += (end - start) / 60.0
    return round(total, 2)

# ============================================================================
# ALERTES DU JOUR (tableau de bord) & RâCAPITULATIF ANNUEL
# ============================================================================

@app.get("/api/alerts")
def get_dashboard_alerts(current_user: User = Depends(get_current_user)):
    """Alertes du jour pour le tableau de bord (admin).
    Pointages à faire, menu du jour, règlements attendus, impayés,
    arrivées de la semaine, fin de contrat proche, familles en attente."""
    db = get_session()
    try:
        if current_user.role != "admin":
            return {"alerts": []}
        today = datetime.date.today()
        alerts = []

        # 1. Pointages à réaliser aujourd'hui (enfant attendu sans arrivée pointée)
        day = today.isoweekday()
        expected = db.query(Child).join(Schedule).filter(
            Child.is_active == True, Schedule.day_of_week == day).distinct().all()
        present_ids = {a.child_id for a in db.query(Attendance).filter(
            Attendance.date == today, Attendance.check_in != None).all()}
        missing = [c for c in expected if c.id not in present_ids]
        if missing:
            alerts.append({
                "id": "pointages",
                "severity": "info",
                "title": f"Pointages à réaliser ({len(missing)})",
                "message": "Enfants attendus sans arrivée pointée : " +
                           ", ".join(c.first_name for c in missing) + ".",
                "tab": "pointage"
            })

        # 2. Menu du jour non défini (semaine ISO courante)
        iso_year, iso_week, _ = today.isocalendar()
        menu = db.query(WeeklyMenu).filter(
            WeeklyMenu.year == iso_year, WeeklyMenu.week == iso_week).first()
        defined_days = {e.get("day_of_week") for e in (menu.entries if menu else [])}
        if day not in defined_days:
            alerts.append({
                "id": "menus",
                "severity": "warning",
                "title": "Menu du jour non défini",
                "message": "Aucun repas planifié pour aujourd'hui.",
                "tab": "menus"
            })

        # 3. Règlements attendus aujourd'hui (jour de paiement = jour courant, mois non payé)
        pay_missing = []
        for fam in db.query(Family).filter(Family.payment_delay_days == today.day).all():
            # Vérifier que le contrat est actif ce mois-ci
            if fam.contract_start_date and fam.contract_start_date.replace(day=1) > today.replace(day=1):
                continue
            if fam.contract_end_date and fam.contract_end_date.replace(day=1) < today.replace(day=1):
                continue
            exists = db.query(FamilyPayment).filter(
                FamilyPayment.family_id == fam.id,
                FamilyPayment.year == today.year,
                FamilyPayment.month == today.month).first()
            if not exists:
                pay_missing.append(fam.name)
        if pay_missing:
            alerts.append({
                "id": "reglements",
                "severity": "warning",
                "title": f"Règlements attendus aujourd'hui ({len(pay_missing)})",
                "message": "Le règlement du mois est attendu : " + ", ".join(pay_missing) + ".",
                "tab": "reglements"
            })

        # 4. Impayés à récupérer (règlements antérieurs au mois courant non soldés,
        #    uniquement pour les familles dont le contrat était actif ce mois-là)
        overdue = []
        for p in db.query(FamilyPayment).filter(
                FamilyPayment.status.in_(["impayé", "partiel"])).all():
            if (p.year, p.month) < (today.year, today.month):
                fam = db.query(Family).filter(Family.id == p.family_id).first()
                if not fam:
                    continue
                # Vérifier que le contrat était actif ce mois-là
                month_start = datetime.date(p.year, p.month, 1)
                month_end = (month_start + datetime.timedelta(days=32)).replace(day=1) - datetime.timedelta(days=1)
                if fam.contract_start_date and fam.contract_start_date > month_end:
                    continue
                if fam.contract_end_date and fam.contract_end_date < month_start:
                    continue
                overdue.append((fam.name, p.year, p.month, p.status))
        if overdue:
            label = ", ".join(f"{n} ({m:02d}/{y}, {s})" for n, y, m, s in overdue)
            alerts.append({
                "id": "impayes",
                "severity": "danger",
                "title": f"Impayés à récupérer ({len(overdue)})",
                "message": label,
                "tab": "reglements"
            })

        # 5. Arrivées de la semaine (contrat qui démarre sous 7 jours)
        week_end = today + datetime.timedelta(days=7)
        arrivals = [f for f in db.query(Family).all()
                    if f.contract_start_date and today <= f.contract_start_date <= week_end]
        if arrivals:
            alerts.append({
                "id": "arrivees",
                "severity": "info",
                "title": f"Nouveaux enfants de la semaine ({len(arrivals)})",
                "message": ", ".join(f.name for f in arrivals) + " commence(nt) bientôt.",
                "tab": "familles"
            })

        # 6. Fin de contrat dans les 30 jours
        end_limit = today + datetime.timedelta(days=30)
        ends = [f for f in db.query(Family).all()
                if f.contract_end_date and today <= f.contract_end_date <= end_limit]
        if ends:
            alerts.append({
                "id": "fin_contrat",
                "severity": "warning",
                "title": f"Fin de contrat proche ({len(ends)})",
                "message": ", ".join(f"{f.name} (le {f.contract_end_date.strftime('%d/%m/%Y')})"
                                     for f in ends) + ".",
                "tab": "familles"
            })

        # 7. Familles en attente (pré-inscription)
        pending = db.query(Family).filter(Family.status == "pending").count()
        if pending:
            alerts.append({
                "id": "attente",
                "severity": "info",
                "title": f"{pending} famille(s) en attente",
                "message": "Demandes de garde en attente d'une réponse.",
                "tab": "familles"
            })

        # 8. Agrément arrivant à échéance (3 derniers mois de validité)
        agr_limit = today + datetime.timedelta(days=90)
        agrs = [a for a in db.query(Agrement).all()
                if a.date_expiration and today <= a.date_expiration <= agr_limit]
        if agrs:
            alerts.append({
                "id": "agrement",
                "severity": "warning",
                "title": f"Agrément arrive à échéance ({len(agrs)})",
                "message": ", ".join(
                    f"{a.titre} (le {a.date_expiration.strftime('%d/%m/%Y')}, dans {(a.date_expiration - today).days} j)"
                    for a in agrs) + ".",
                "tab": "reglementaire"
            })

        # 9. Agrément expiré
        expired = [a for a in db.query(Agrement).all()
                   if a.date_expiration and a.date_expiration < today]
        if expired:
            alerts.append({
                "id": "agrement_expire",
                "severity": "danger",
                "title": f"Agrément expiré ({len(expired)})",
                "message": ", ".join(
                    f"{a.titre} (expiré depuis le {a.date_expiration.strftime('%d/%m/%Y')})"
                    for a in expired) + ".",
                "tab": "reglementaire"
            })

        # 10. Heures hebdomadaires > 45h (détection automatique)
        overtime_fams = []
        for fam in db.query(Family).filter(Family.status.in_(["active", "pending"])).all():
            kids = [c for c in fam.children if c.is_active]
            if not kids:
                continue
            all_schedules = [s for c in kids for s in c.schedules]
            week_hours = _weekly_plage_hours(all_schedules)
            if _overtime_hours(week_hours) > 0:
                overtime_fams.append((fam.name, round(week_hours, 1)))
        if overtime_fams:
            msg = "; ".join(f"{n} ({h} h/semaine)" for n, h in overtime_fams)
            alerts.append({
                "id": "heures_supp",
                "severity": "warning",
                "title": f"Heures supplémentaires ({len(overtime_fams)})",
                "message": "Plage hebdomadaire > 45 h : " + msg + ".",
                "tab": "rentabilite"
            })

        # 11. Menus non couverts cette semaine
        today = datetime.date.today()
        iso = today.isocalendar()
        week_year, week = iso[0], iso[1]
        menu_days = db.query(WeeklyMenu).filter(
            WeeklyMenu.year == week_year,
            WeeklyMenu.week == week
        ).count()
        work_days = 0
        for i in range(1, 6):
            d = today - datetime.timedelta(days=today.weekday()) + datetime.timedelta(days=i-1)
            if d.weekday() < 5:
                work_days += 1
        if work_days > 0 and menu_days < work_days:
            alerts.append({
                "id": "menus_manquants",
                "severity": "warning",
                "title": f"Menus incomplets ({menu_days}/{work_days} jours)",
                "message": f"La semaine {week} compte seulement {menu_days} jour(s) de menu planifié(s) sur {work_days} jours ouvrés.",
                "tab": "menus"
            })

        # 12. Stock bas (produits en rupture ou quantité faible)
        low_stock = db.query(Product).filter(Product.quantity_in_stock <= 0).all()
        if low_stock:
            alerts.append({
                "id": "stock_bas",
                "severity": "danger",
                "title": f"Stock en rupture ({len(low_stock)} produit(s))",
                "message": "Produits à reconstituer : " + ", ".join(p.name for p in low_stock) + ".",
                "tab": "stock"
            })

        return {"alerts": alerts}
    finally:
        db.close()

@app.get("/api/annual-recap")
def get_annual_recap(admin_user: User = Depends(get_admin_user)):
    """Récapitulatif annuel (admin) : heures facturées (addition des enfants) vs
    plage d'accueil (union des présences, chevauchements soustraits) vs plafond
    réglementaire assmat (2 250 h/an sur la plage), congés payés restants,
    marge heures supplémentaires, et suivi des règlements en retard par contrat."""
    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        today = datetime.date.today()
        year_start = datetime.date(today.year, 1, 1)
        year_end = datetime.date(today.year, 12, 31)

        def _active_window(fam):
            # Seules les familles actives (ou en attente de démarrage, avec contrat
            # daté) entrent dans les calculs annuels. Le contrat est compté au prorata
            # des semaines réellement actives dans l'année (début/fin de contrat).
            if fam.status not in ("active", "pending"):
                return None
            if not fam.contract_start_date:
                return None
            if fam.status == "pending" and fam.contract_start_date <= today:
                return None
            s = max(fam.contract_start_date, year_start)
            e = min(fam.contract_end_date or year_end, year_end)
            if s > e:
                return None
            return (s, e)

        eligible = []
        for fam in db.query(Family).order_by(Family.name).all():
            w = _active_window(fam)
            if not w:
                continue
            kids = [c for c in fam.children if c.is_active]
            if not kids:
                continue
            eligible.append((fam, w, kids))
        total_children = sum(len(kids) for _, _, kids in eligible)

        # Heures FACTURâES : addition des plannings de chaque enfant (les chevauchements
        # comptent autant de fois qu'il y a d'enfants présents), au prorata des semaines
        # d'activité de chaque contrat dans l'année.
        total_hours_year = round(sum(
            sum(_sched_hours(s) for c in kids for s in c.schedules) * ((e - s).days / 7.0)
            for fam, (s, e), kids in eligible
        ), 1)
        # PLAGE D'ACCUEIL : union des présences par jour — les enfants présents en même
        # temps ne comptent qu'une fois (on soustrait les chevauchements), pondérée par
        # les fenêtres d'activité des contrats (prorata).
        windows = defaultdict(list)
        for fam, (s, e), kids in eligible:
            windows[(s, e)].append([sch for c in kids for sch in c.schedules])
        total_plage_year = 0.0
        for (s, e), sch_lists in windows.items():
            wp = _weekly_plage_hours([sch for lst in sch_lists for sch in lst])
            total_plage_year += wp * ((e - s).days / 7.0)
        total_plage_year = round(total_plage_year, 1)
        weekly_plage = round(total_plage_year / 52.0, 1)
        max_hours_reglementaire = 2250.0  # plafond annuel assmat (convention)
        # Le plafond réglementaire (2 250 h/an) compare le temps réellement travaillé,
        # donc la PLAGE D'ACCUEIL, pas la somme des heures facturées.
        overtime_hours = max(round(total_plage_year - max_hours_reglementaire, 1), 0.0)
        hours_remaining = max(round(max_hours_reglementaire - total_plage_year, 1), 0.0)

        try:
            cp = _conges_legal(workspace, db=db)
        except Exception as e:
            print(f"[annual-recap] Erreur _conges_legal: {e}")
            cp = {"jours_acquis": 0, "jours_pris": 0, "jours_restants": 0}

        from sqlalchemy import or_
        late_payments = db.query(FamilyPayment).filter(
            or_(FamilyPayment.paid_late == True,
                FamilyPayment.status.in_(["impayé", "partiel"]))).all()
        late_by_family = {}
        for p in late_payments:
            # Vérifier que le contrat était actif ce mois-là
            fam_check = db.query(Family).filter(Family.id == p.family_id).first()
            if fam_check:
                month_start = datetime.date(p.year, p.month, 1)
                month_end = (month_start + datetime.timedelta(days=32)).replace(day=1) - datetime.timedelta(days=1)
                if fam_check.contract_start_date and fam_check.contract_start_date > month_end:
                    continue
                if fam_check.contract_end_date and fam_check.contract_end_date < month_start:
                    continue
            if p.paid_late:
                label = f"{p.year}-{p.month:02d} (payé en retard)"
            else:
                label = f"{p.year}-{p.month:02d} ({p.status})"
            late_by_family.setdefault(p.family_id, []).append(label)

        contracts = []
        for fam, (s, e), kids in eligible:
            tariff = _current_tariff(fam)
            weeks_active = (e - s).days / 7.0
            children = []
            for c in kids:
                weekly = round(sum(_sched_hours(sch) for sch in c.schedules), 2)
                children.append({
                    "child_id": c.id,
                    "child_name": c.first_name or c.last_name or f"Enfant #{str(c.id)[:8]}",
                    "weekly_hours": weekly,
                    "annual_hours": round(weekly * weeks_active, 1),
                })
            weekly_hours = round(sum(ch["weekly_hours"] for ch in children), 2)
            annual_hours = round(weekly_hours * weeks_active, 1)
            monthly_due_cents = None
            if tariff and tariff.hourly_rate:
                monthly_due_cents = round(weekly_hours * tariff.hourly_rate * 52 / 12
                                          + (tariff.maintenance_fee or 0) * 20)
            contracts.append({
                "family_id": fam.id,
                "family_name": fam.name,
                "status": fam.status,
                "payment_mode": fam.payment_mode,
                "payment_delay_days": fam.payment_delay_days,
                "contract_start_date": fam.contract_start_date.isoformat() if fam.contract_start_date else None,
                "contract_end_date": fam.contract_end_date.isoformat() if fam.contract_end_date else None,
                "monthly_due_cents": monthly_due_cents,
                "weekly_hours": weekly_hours,
                "annual_hours": annual_hours,
                "children": children,
                "late_payments": late_by_family.get(fam.id, []),
            })

        return {
            "capacity": workspace.capacity or 0,
            "total_children": total_children,
            "total_hours_year": total_hours_year,
            "weekly_plage_hours": weekly_plage,
            "total_plage_hours_year": total_plage_year,
            "max_hours_reglementaire": max_hours_reglementaire,
            "hours_remaining": hours_remaining,
            "overtime_hours": overtime_hours,
            "cp_total_days": cp["jours_acquis"],
            "cp_pris_days": cp["jours_pris"],
            "cp_restants": cp["jours_restants"],
            "late_payments_total": sum(len(v) for v in late_by_family.values()),
            "late_families_count": len(late_by_family),
            "contracts": contracts,
        }
    finally:
        db.close()

@app.get("/api/annual-recap/export-pdf")
def export_annual_recap_pdf(admin_user: User = Depends(get_admin_user)):
    """Export du récapitulatif annuel en PDF (admin only)."""
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer

    db = get_session()
    try:
        recap = get_annual_recap(admin_user)
    finally:
        db.close()

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="Récapitulatif annuel")
    styles = getSampleStyleSheet()
    story = [Paragraph("Récapitulatif annuel", styles["Title"]), Spacer(1, 12)]
    data = [
        ["Indicateur", "Valeur"],
        ["Capacité d'accueil", str(recap.get("capacity", ""))],
        ["Enfants accueillis", str(recap.get("total_children", ""))],
        ["Heures facturées / an", str(recap.get("total_hours_year", ""))],
        ["Plage d'accueil / an", str(recap.get("total_plage_hours_year", ""))],
        ["Plafond réglementaire", str(recap.get("max_hours_reglementaire", ""))],
        ["Marge heures", str(recap.get("hours_remaining", ""))],
        ["Heures supplémentaires", str(recap.get("overtime_hours", ""))],
        ["CP acquis", str(recap.get("cp_total_days", ""))],
        ["CP pris", str(recap.get("cp_pris_days", ""))],
        ["CP restants", str(recap.get("cp_restants", ""))],
        ["Règlements en retard", f"{recap.get('late_families_count', 0)} famille(s) / {recap.get('late_payments_total', 0)} règlement(s)"],
    ]
    t = Table(data, colWidths=[240, 240])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#4f46e5")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, 0), 12),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
    ]))
    story += [t, Spacer(1, 18)]
    if recap.get("contracts"):
        story.append(Paragraph("Détail par contrat", styles["Heading2"]))
        cdata = [["Famille", "Enfant(s)", "h/sem", "h/an", "Début", "Fin", "Retard"]]
        for c in recap["contracts"]:
            cdata.append([
                c["family_name"],
                ", ".join(ch["child_name"] for ch in (c.get("children") or [])),
                str(c.get("weekly_hours", "")),
                str(c.get("annual_hours", "")),
                c.get("contract_start_date", "") or "",
                c.get("contract_end_date", "") or "",
                ", ".join(c.get("late_payments", [])) or "—",
            ])
        ct = Table(cdata, colWidths=[80, 100, 50, 50, 70, 70, 80])
        ct.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#6366f1")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, 0), 10),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f9fafb")]),
            ("FONTSIZE", (0, 1), (-1, -1), 9),
        ]))
        story += [ct]
    doc.build(story)
    buf.seek(0)
    return StreamingResponse(buf, media_type="application/pdf",
                             headers={"Content-Disposition": 'attachment; filename="recap_annuel.pdf"'})

def _auto_update_family_status(db):
    """Synchronise le statut des familles avec leurs dates de contrat :
    - pending/draft avec contract_start_date atteinte — active
    - active avec contract_end_date dépassée — closed
    â' appeler à chaque endpoint qui touche aux familles (liste, pointages,
    mensualisation—) pour garantir la cohérence.
    """
    today = datetime.date.today()
    changed = False
    for fam in db.query(Family).filter(Family.status.in_(("pending", "draft"))).all():
        if fam.contract_start_date and fam.contract_start_date <= today:
            fam.status = "active"
            changed = True
    for fam in db.query(Family).filter(Family.status == "active").all():
        if fam.contract_end_date and fam.contract_end_date < today:
            fam.status = "closed"
            changed = True
    if changed:
        db.commit()


@app.get("/api/families")
def list_families(current_user: User = Depends(get_current_user)):
    """Liste les familles (admin) ou la famille du parent uniquement.
    Bascule automatique : une famille « pending » dont la date de début de
    contrat est atteinte passe en « active » (flux devis — contrat)."""
    db = get_session()
    try:
        _auto_update_family_status(db)
        if current_user.role == "admin":
            families = db.query(Family).all()
        else:
            families = [db.query(Family).filter(Family.id == current_user.family_id).first()]

        result = []
        for fam in families:
            if fam:
                tariff = _current_tariff(fam)
                hourly_rate = tariff.hourly_rate if tariff else fam.hourly_rate
                maintenance_fee = tariff.maintenance_fee if tariff else fam.maintenance_fee
                result.append({
                    "id": fam.id,
                    "name": fam.name,
                    "status": fam.status,
                    "contract_start_date": fam.contract_start_date.isoformat() if fam.contract_start_date else None,
                    "contract_end_date": fam.contract_end_date.isoformat() if fam.contract_end_date else None,
                    "hourly_rate": hourly_rate,
                    "maintenance_fee": maintenance_fee,
                    "meal_fee": _effective_meal_fee(fam.workspace, tariff),
                     "payment_mode": fam.payment_mode,
                     "payment_delay_days": fam.payment_delay_days,
                     "absence_policy": fam.absence_policy,
                    "revenus_caf_mensuel_cents": fam.revenus_caf_mensuel_cents,
                    "revenu_fiscal_n2_cents": fam.revenu_fiscal_n2_cents,
                    "parent_isole": fam.parent_isole,
                    "has_tariffs": bool(fam.tariffs),
                    "children_count": len([c for c in fam.children if c.is_active])
                })
        return result
    finally:
        db.close()

@app.post("/api/families")
def create_family(data: FamilyCreate, admin_user: User = Depends(get_admin_user)):
    """Crée une famille (admin only)."""
    db = get_session()
    try:
        name = data.name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="Nom de famille requis")
        start = None
        if data.contract_start_date:
            try:
                start = datetime.datetime.strptime(data.contract_start_date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date de contrat invalide (format YYYY-MM-DD)")
        end = None
        if data.contract_end_date:
            try:
                end = datetime.datetime.strptime(data.contract_end_date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date de fin de contrat invalide (format YYYY-MM-DD)")
        workspace = db.query(Workspace).first()
        family = Family(
            workspace_id=workspace.id,
            name=name,
            status=data.status,
            contract_start_date=start,
            contract_end_date=end,
            hourly_rate=data.hourly_rate,
            maintenance_fee=data.maintenance_fee,
            payment_mode=data.payment_mode,
            payment_delay_days=data.payment_delay_days,
            absence_policy=data.absence_policy,
            revenus_caf_mensuel_cents=data.revenus_caf_mensuel_cents,
            revenu_fiscal_n2_cents=data.revenu_fiscal_n2_cents,
            parent_isole=data.parent_isole,
        )
        db.add(family)
        db.commit()
        db.refresh(family)
        # Période tarifaire initiale issue du contrat : la ligne « par défaut » existe dès la création.
        if data.hourly_rate is not None or data.maintenance_fee is not None:
            db.add(FamilyTariff(
                family_id=family.id,
                start_date=start or datetime.date.today(),
                hourly_rate=data.hourly_rate or 0,
                maintenance_fee=data.maintenance_fee or 0,
                meal_fee=None,
                comment="Période initiale (contrat)"
            ))
            db.commit()
        return {"status": "success", "family_id": family.id}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.delete("/api/families/{family_id}")
def delete_family(family_id: str, admin_user: User = Depends(get_admin_user)):
    """Supprime définitivement une famille et tout ce qui s'y rattache
    (enfants, contrats, paiements, devis, dépenses, activités, tuteurs).
    Les comptes parents liés sont également supprimés (cascade FK).
    Action irréversible : confirmation côté frontend avant appel."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        # Préparer un résumé avant suppression pour le retour
        children_count = db.query(Child).filter(Child.family_id == family_id).count()
        devis_count = db.query(Devis).filter(Devis.family_id == family_id).count()
        payments_count = db.query(FamilyPayment).filter(FamilyPayment.family_id == family_id).count()
        users_count = db.query(User).filter(User.family_id == family_id).count()
        family_name = family.name
        db.delete(family)
        db.commit()
        return {
            "status": "deleted",
            "family_name": family_name,
            "deleted": {
                "children": children_count,
                "devis": devis_count,
                "payments": payments_count,
                "users": users_count,
            },
        }
    finally:
        db.close()

@app.patch("/api/families/{family_id}")
def update_family(family_id: str, data: FamilyUpdate, admin_user: User = Depends(get_admin_user)):
    """Met à jour la fiche famille / le contrat (admin only)."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        if data.name is not None:
            if not data.name.strip():
                raise HTTPException(status_code=400, detail="Nom de famille requis")
            family.name = data.name.strip()
        if data.contract_start_date is not None:
            try:
                family.contract_start_date = datetime.datetime.strptime(data.contract_start_date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date de contrat invalide (format YYYY-MM-DD)")
        if data.contract_end_date is not None:
            try:
                family.contract_end_date = datetime.datetime.strptime(data.contract_end_date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date de fin de contrat invalide (format YYYY-MM-DD)")
        if data.status is not None:
            family.status = data.status
            if data.status == "closed":
                family_users = db.query(User).filter(User.family_id == family_id).all()
                for u in family_users:
                    u.is_active = False
                    u.status = "blocked"
        if data.hourly_rate is not None:
            family.hourly_rate = data.hourly_rate
        if data.maintenance_fee is not None:
            family.maintenance_fee = data.maintenance_fee
        if data.payment_mode is not None:
            family.payment_mode = data.payment_mode
        if data.payment_delay_days is not None:
            family.payment_delay_days = data.payment_delay_days
        if data.absence_policy is not None:
            family.absence_policy = data.absence_policy
        if "revenus_caf_mensuel_cents" in data.model_dump(exclude_unset=True):
            family.revenus_caf_mensuel_cents = data.revenus_caf_mensuel_cents
        if "revenu_fiscal_n2_cents" in data.model_dump(exclude_unset=True):
            family.revenu_fiscal_n2_cents = data.revenu_fiscal_n2_cents
        if data.parent_isole is not None:
            family.parent_isole = data.parent_isole
        db.commit()
        # Tout avenant au contrat (modification du taux horaire ou de l'entretien)
        # doit se répercuter dans une nouvelle période tarifaire (historique).
        current = _current_tariff(family)
        rate_changed = (data.hourly_rate is not None
                        and (current is None or data.hourly_rate != current.hourly_rate))
        maint_changed = (data.maintenance_fee is not None
                         and (current is None or data.maintenance_fee != current.maintenance_fee))
        if rate_changed or maint_changed:
            db.add(FamilyTariff(
                family_id=family.id,
                start_date=datetime.date.today(),
                hourly_rate=data.hourly_rate if data.hourly_rate is not None else (current.hourly_rate if current else 0),
                maintenance_fee=data.maintenance_fee if data.maintenance_fee is not None else (current.maintenance_fee if current else 0),
                meal_fee=(current.meal_fee if current else None),
                comment="Avenant (modification du contrat)"
            ))
            db.commit()
        return {"status": "success", "family_id": family.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

def _child_weekly_plan(child):
    """Planification hebdo d'un enfant : heures et jours distincts."""
    hours = 0.0
    days = set()
    for sch in child.schedules:
        if not sch.planned_arrival or not sch.planned_departure:
            continue
        days.add(sch.day_of_week)
        hours += _sched_hours(sch)
    return round(hours, 2), len(days)


def _family_weekly_plan(family):
    """Planification hebdo du dossier famille : heures totales et jours distincts
    couverts, à partir des plannings des enfants actifs."""
    hours = 0.0
    days = set()
    for child in family.children:
        if not child.is_active:
            continue
        for sch in child.schedules:
            if not sch.planned_arrival or not sch.planned_departure:
                continue
            days.add(sch.day_of_week)
            hours += _sched_hours(sch)
    return round(hours, 2), len(days)


@app.get("/api/families/{family_id}/cmg-estimation")
def family_cmg_estimation(family_id: str, admin_user: User = Depends(get_admin_user)):
    """Estimation CMG du dossier famille (admin) : coût mensuel à partir des plannings
    hebdo des enfants actifs + barème CAF, comme pour un devis mais sans saisie manuelle."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        tariff = _current_tariff(family)
        hours_week, days_week = _family_weekly_plan(family)
        tarif_horaire = (tariff.hourly_rate if tariff else family.hourly_rate) or 0
        entretien = (tariff.maintenance_fee if tariff else family.maintenance_fee) or 0
        repas = _effective_meal_fee(family.workspace, tariff) or 0
        revenu = family.revenus_caf_mensuel_cents
        nb_enfants = len([c for c in family.children if c.is_active])
        montant = _devis_montant_mensuel(hours_week, days_week, tarif_horaire, entretien, repas)
        heures_mensuelles = hours_week * 52.0 / 12.0
        age_mois, nb_handicap = _cmg_age_handicap(family.children)
        cmg, participation = _compute_cmg(montant, heures_mensuelles, revenu, nb_enfants, _cmg_bareme(family.workspace),
                                          age_mois_moyen=age_mois, nb_enfants_handicap=nb_handicap,
                                          parent_isole=family.parent_isole)
        bareme = _cmg_bareme(family.workspace)
        taux_key = None
        taux_effort_pct = None
        if revenu is not None and heures_mensuelles > 0:
            nbi = max(1, int(nb_enfants or 1))
            if nb_handicap and nb_handicap > 0:
                nbi += 1
            taux_key = "8" if nbi >= 8 else str(nbi) if 2 <= nbi <= 7 else "1"
            taux_effort_pct = round(float(bareme.get("taux_effort", {}).get(taux_key, 0.0619)) * 100, 3)

        children_cmg = []
        cmg_sum = 0
        participation_sum = 0
        montant_sum = 0
        for child in family.children:
            if not child.is_active:
                continue
            child_tariff = _current_child_tariff(child, family)
            child_hours, child_days = _child_weekly_plan(child)
            child_tarif_horaire = (child_tariff.hourly_rate if child_tariff else family.hourly_rate) or 0
            child_entretien = (child_tariff.maintenance_fee if child_tariff else family.maintenance_fee) or 0
            child_repas = _effective_meal_fee(family.workspace, child_tariff) or 0
            child_montant = _devis_montant_mensuel(child_hours, child_days, child_tarif_horaire, child_entretien, child_repas)
            child_heures_mensuelles = child_hours * 52.0 / 12.0
            child_age_mois, child_handicap = _cmg_age_handicap([child])
            child_cmg, child_participation = _compute_cmg(child_montant, child_heures_mensuelles, revenu, nb_enfants, bareme,
                                                          age_mois_moyen=child_age_mois, nb_enfants_handicap=child_handicap,
                                                          parent_isole=family.parent_isole)
            cmg_sum += child_cmg or 0
            participation_sum += child_participation or 0
            montant_sum += child_montant or 0
            children_cmg.append({
                "child_id": child.id,
                "child_name": f"{child.first_name} {child.last_name}",
                "hours_week": child_hours,
                "days_week": child_days,
                "montant_mensuel_cents": round(child_montant),
                "cmg_estime_cents": child_cmg,
                "participation_cents": child_participation,
                "reste_a_charge_cents": (round(child_montant) - child_cmg) if child_cmg is not None else None,
            })

        reste = (round(montant_sum) - round(cmg_sum)) if cmg_sum else None
        credit_impot = (round(reste * 0.5)) if reste is not None else None
        if getattr(family, 'garde_alternée', False) and credit_impot is not None:
            credit_impot = round(credit_impot / 2)
        return {
            "family_id": family.id,
            "family_name": family.name,
            "hours_week": hours_week,
            "days_week": days_week,
            "hours_month": round(heures_mensuelles, 2),
            "days_month": round(days_week * 52.0 / 12.0, 2),
            "tarif_horaire_cents": tarif_horaire,
            "entretien_jour_cents": entretien,
            "repas_jour_cents": repas,
            "revenu_caf_mensuel_cents": revenu,
            "nb_enfants_charge": nb_enfants,
            "nb_enfants_handicap": nb_handicap or 0,
            "taux_key": taux_key,
            "taux_effort_pct": taux_effort_pct,
            "montant_mensuel_cents": round(montant_sum),
            "cmg_estime_cents": round(cmg_sum) if cmg_sum else None,
            "participation_cents": round(participation_sum) if participation_sum else None,
            "reste_a_charge_cents": reste,
            "credit_impot_cents": credit_impot,
            "bareme_year": bareme.get("year", datetime.date.today().year),
            "children_cmg": children_cmg,
        }
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

# ============================================================================
# PâRIODES TARIFAIRES (historique des taux avec applicabilité)
# ============================================================================

@app.get("/api/families/{family_id}/tariffs")
def list_family_tariffs(family_id: str, current_user: User = Depends(get_current_user)):
    """Historique des périodes tarifaires (admin : toutes familles ; parent : sa famille).
    La période courante est celle dont la date de début est <= aujourd'hui."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        if current_user.role == "parent" and family.id != current_user.family_id:
            raise HTTPException(status_code=403, detail="Accès refusé : vous ne pouvez consulter ou modifier que les données de votre propre famille. Vérifiez le compte utilisé.")
        tariffs = sorted(family.tariffs, key=lambda t: t.start_date, reverse=True)
        current = _current_tariff(family)
        default_meal_fee = family.workspace.default_meal_fee_cents if family.workspace else None
        return {
            "default_meal_fee": default_meal_fee,
            "current": {
                "id": current.id,
                "start_date": current.start_date.isoformat(),
                "hourly_rate": current.hourly_rate,
                "maintenance_fee": current.maintenance_fee,
                "meal_fee": current.meal_fee,
                "meal_fee_effective": _effective_meal_fee(family.workspace, current),
                "comment": current.comment
            } if current else None,
            "periods": [
                {
                    "id": t.id,
                    "start_date": t.start_date.isoformat(),
                    "hourly_rate": t.hourly_rate,
                    "maintenance_fee": t.maintenance_fee,
                    "meal_fee": t.meal_fee,
                    "meal_fee_effective": _effective_meal_fee(family.workspace, t),
                    "comment": t.comment
                }
                for t in tariffs
            ]
        }
    finally:
        db.close()

@app.post("/api/families/{family_id}/tariffs")
def create_family_tariff(family_id: str, data: TariffCreate, admin_user: User = Depends(get_admin_user)):
    """Ajoute une période tarifaire (admin only). Le taux affiché = période applicable aujourd'hui."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        try:
            start_date = datetime.datetime.strptime(data.start_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date de début invalide (format YYYY-MM-DD)")
        if data.hourly_rate < 0 or data.maintenance_fee < 0 or (data.meal_fee is not None and data.meal_fee < 0):
            raise HTTPException(status_code=400, detail="Les montants doivent être positifs ou nuls")

        tariff = FamilyTariff(
            family_id=family.id,
            start_date=start_date,
            hourly_rate=data.hourly_rate,
            maintenance_fee=data.maintenance_fee,
            meal_fee=data.meal_fee,
            comment=(data.comment or "").strip() or None
        )
        db.add(tariff)
        # Synchroniser les colonnes de la famille avec la période la plus récente
        current = _current_tariff(family, today=start_date)
        if current:
            family.hourly_rate = current.hourly_rate
            family.maintenance_fee = current.maintenance_fee
        db.commit()
        db.refresh(tariff)
        return {"status": "success", "tariff_id": tariff.id}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.post("/api/families/{family_id}/tariffs/init-from-contract")
def init_tariff_from_contract(family_id: str, admin_user: User = Depends(get_admin_user)):
    """Pour les familles créées avant l'auto-création : matérialise la période initiale
    depuis les champs contrat (taux horaire / entretien / repas défaut). No-op si une
    période existe déjà."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        if family.tariffs:
            return {"status": "success", "created": False,
                    "message": "Des périodes tarifaires existent déjà."}
        if family.hourly_rate is None and family.maintenance_fee is None:
            raise HTTPException(status_code=400,
                                detail="Aucun taux/entretien dans le contrat à reprendre : "
                                       "renseignez d'abord le contrat de la famille.")
        start = family.contract_start_date or datetime.date.today()
        db.add(FamilyTariff(
            family_id=family.id,
            start_date=start,
            hourly_rate=family.hourly_rate or 0,
            maintenance_fee=family.maintenance_fee or 0,
            meal_fee=None,
            comment="Période initiale (contrat)"
        ))
        db.commit()
        return {"status": "success", "created": True, "message": "Période initiale créée."}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.delete("/api/families/{family_id}/tariffs/{tariff_id}")
def delete_family_tariff(family_id: str, tariff_id: str, admin_user: User = Depends(get_admin_user)):
    """Supprime une période tarifaire (admin only). La ligne « Période initiale (contrat) »
    ne peut pas être supprimée pour garantir un point de départ à l'historique."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        tariff = db.query(FamilyTariff).filter(
            FamilyTariff.id == tariff_id, FamilyTariff.family_id == family.id
        ).first()
        if not tariff:
            raise HTTPException(status_code=404, detail="Période introuvable")
        if tariff.comment == "Période initiale (contrat)":
            raise HTTPException(status_code=400, detail="La période initiale issue du contrat ne peut pas être supprimée")
        db.delete(tariff)
        db.commit()
        # Re-synchroniser les colonnes de la famille avec la nouvelle période courante
        current = _current_tariff(family)
        if current:
            family.hourly_rate = current.hourly_rate
            family.maintenance_fee = current.maintenance_fee
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


# ============================================================================
# PâRIODES TARIFAIRES PAR ENFANT (surcouche individuelle au tarif famille)
# ============================================================================

@app.get("/api/children/{child_id}/tariff")
def get_child_tariff(child_id: str, current_user: User = Depends(get_current_user)):
    """Retourne la période tarifaire enfant applicable aujourd'hui (ou la plus récente)."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == child_id).first()
        if not child:
            raise HTTPException(status_code=404, detail="Enfant introuvable")
        if current_user.role == "parent" and child.family_id != current_user.family_id:
            raise HTTPException(status_code=403, detail="Accès refusé")
        tariff = _current_child_tariff(child, child.family)
        if not tariff or not hasattr(tariff, 'child_id'):
            return {}
        return {
            "id": tariff.id,
            "child_id": tariff.child_id,
            "start_date": tariff.start_date.isoformat(),
            "hourly_rate": tariff.hourly_rate,
            "maintenance_fee": tariff.maintenance_fee,
            "meal_fee": tariff.meal_fee,
            "comment": tariff.comment,
            "created_at": tariff.created_at.isoformat() if tariff.created_at else None,
        }
    finally:
        db.close()


@app.post("/api/children/{child_id}/tariff")
def create_child_tariff(child_id: str, data: TariffCreate, admin_user: User = Depends(get_admin_user)):
    """Crée une période tarifaire pour un enfant (admin only)."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == child_id).first()
        if not child:
            raise HTTPException(status_code=404, detail="Enfant introuvable")
        try:
            start_date = datetime.date.fromisoformat(data.start_date)
        except ValueError:
            raise HTTPException(status_code=400, detail="Date de début invalide (format YYYY-MM-DD)")
        if data.hourly_rate < 0 or data.maintenance_fee < 0 or (data.meal_fee is not None and data.meal_fee < 0):
            raise HTTPException(status_code=400, detail="Les montants doivent être positifs ou nuls")
        tariff = ChildTariff(
            child_id=child.id,
            start_date=start_date,
            hourly_rate=data.hourly_rate,
            maintenance_fee=data.maintenance_fee,
            meal_fee=data.meal_fee,
            comment=data.comment,
        )
        db.add(tariff)
        db.commit()
        db.refresh(tariff)
        return {
            "id": tariff.id,
            "child_id": tariff.child_id,
            "start_date": tariff.start_date.isoformat(),
            "hourly_rate": tariff.hourly_rate,
            "maintenance_fee": tariff.maintenance_fee,
            "meal_fee": tariff.meal_fee,
            "comment": tariff.comment,
            "created_at": tariff.created_at.isoformat() if tariff.created_at else None,
        }
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


@app.delete("/api/children/{child_id}/tariff/{tariff_id}")
def delete_child_tariff(child_id: str, tariff_id: str, admin_user: User = Depends(get_admin_user)):
    """Supprime une période tarifaire enfant (admin only)."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == child_id).first()
        if not child:
            raise HTTPException(status_code=404, detail="Enfant introuvable")
        tariff = db.query(ChildTariff).filter(
            ChildTariff.id == tariff_id, ChildTariff.child_id == child.id
        ).first()
        if not tariff:
            raise HTTPException(status_code=404, detail="Période introuvable")
        db.delete(tariff)
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


# ============================================================================
# PARAMâTRAGE HORS FAMILLE (assmat) — tarif repas par défaut, barème CMG, etc.
# ============================================================================

# Barèmes CMG historiques (emploi direct — assistant maternel agréé).
# Sources : Urssaf / CAF / France Emploi Domicile.
# cmg_bareme_json dans le workspace est un dict clé par année : {"2025": {...}, "2026": {...}}
# Chaque valeur contient : plafond_horaire_cents, taux_effort (dict).
# La réforme septembre 2025 a introduit le taux d'effort (avant : % forfaitaire).
CMG_BAREME_HISTORY = {
    "2025": {
        "plafond_horaire_cents": 800,
        "cout_horaire_reference_cents": 485,
        "taux_effort": {"1": 0.0619, "2": 0.0516, "3": 0.0413, "4": 0.0310, "5": 0.0207, "6": 0.0104, "7": 0.0001, "8": 0.0206},
    },
    "2026": {
        "plafond_horaire_cents": 809,
        "cout_horaire_reference_cents": 485,
        "taux_effort": {"1": 0.0619, "2": 0.0516, "3": 0.0413, "4": 0.0310, "5": 0.0207, "6": 0.0104, "7": 0.0001, "8": 0.0206},
    },
}
DEFAULT_CMG_BAREME = dict(CMG_BAREME_HISTORY[str(datetime.date.today().year)])

def _cmg_bareme_history(workspace):
    """Retourne l'historique complet des baremes CMG (dict clé année)."""
    raw = workspace.cmg_bareme_json
    if isinstance(raw, dict):
        # Migration : ancien format (bareme unique) — nouveau format (dict par année)
        if "taux_effort" in raw:
            year = str(raw.get("year", datetime.date.today().year))
            return {year: {k: v for k, v in raw.items() if k != "year" and k not in ("source", "last_fetch")}}
        # Déjà au bon format (dict de dicts) — year-keyed with dict values
        if any(isinstance(v, dict) for v in raw.values()):
            return raw
    return {}

def _cmg_bareme(workspace, year=None):
    """Barème CMG pour une année donnée (ou année la plus récente disponible)."""
    history = _cmg_bareme_history(workspace)
    if year is not None:
        key = str(year)
        if key in history:
            b = dict(CMG_BAREME_HISTORY.get(key, {}))
            b.update({k: v for k, v in history[key].items() if k in ("plafond_horaire_cents", "cout_horaire_reference_cents", "taux_effort")})
            b["year"] = int(key)
            return b
    # Par défaut : année la plus récente de l'historique, ou builtin
    if history:
        latest = max(history.keys())
        b = dict(CMG_BAREME_HISTORY.get(latest, DEFAULT_CMG_BAREME))
        b.update({k: v for k, v in history[latest].items() if k in ("plafond_horaire_cents", "cout_horaire_reference_cents", "taux_effort")})
        b["year"] = int(latest)
        return b
    b = dict(DEFAULT_CMG_BAREME)
    b["year"] = int(datetime.date.today().year)
    return b

def _devis_montant_mensuel(hours_week, days_week, tarif_horaire_cents, entretien_jour_cents, repas_jour_cents):
    """Coût mensuel estimé : heures — taux + jours — (entretien + repas), ramené au mois."""
    heures_mensuelles = hours_week * 52.0 / 12.0
    jours_mensuels = days_week * 52.0 / 12.0
    return heures_mensuelles * tarif_horaire_cents + jours_mensuels * (entretien_jour_cents + repas_jour_cents)

def _compute_cmg(montant_cents, heures_mensuelles, revenu_caf_cents, nb_enfants_charge, bareme,
                   age_mois_moyen=None, nb_enfants_handicap=0, parent_isole=False):
    """Estimation CMG emploi direct (formule 2025/2026, conforme CAF post-réforme 01/09/2025) :
    CMG = coût mensuel plafonné — reste à charge de la famille.
    Reste à charge = coût horaire de garde plafonné — (revenu mensuel — taux d'effort) / coût horaire de référence.
    Le taux d'effort du barème est exprimé en pourcentage (ex. 0,0619 = 0,0619 %).
    L'enfant handicapé compte pour 1 enfant en plus (détermination du taux).
    Le coût horaire de référence assmat est paramétrable (défaut : 4,85 €/h, cents 485).
    Renvoie (cmg_cents, participation_cents) ou (None, None) si revenus inconnus."""
    if revenu_caf_cents is None or montant_cents <= 0 or heures_mensuelles <= 0:
        return None, None
    if age_mois_moyen is not None and age_mois_moyen >= 72:
        return None, None
    cout_horaire = montant_cents / heures_mensuelles
    plafond = bareme.get("plafond_horaire_cents", 809)
    cout_hor_cap_cents = min(cout_horaire, plafond)
    cout_cap = cout_hor_cap_cents * heures_mensuelles
    nb = max(1, int(nb_enfants_charge or 1))
    if nb_enfants_handicap and nb_enfants_handicap > 0:
        nb += 1
    taux_key = "8" if nb >= 8 else str(nb) if 2 <= nb <= 7 else "1"
    taux_pct = float(bareme.get("taux_effort", {}).get(taux_key, 0.0619))
    # Le taux d'effort est un pourcentage du revenu par heure : on le ramène en fraction (÷ 100).
    taux_fraction = taux_pct / 100.0
    # Coût horaire de référence (CHR) assmat en cents (défaut 4,85 €/h).
    chr_cents = float(bareme.get("cout_horaire_reference_cents", 485))
    if chr_cents <= 0:
        chr_cents = 485.0
    # Reste à charge mensuel (€) = CHG(€) — (revenu(€) — taux) / CHR(€), converti en cents.
    cout_hor_cap_eur = cout_hor_cap_cents / 100.0
    revenu_eur = revenu_caf_cents / 100.0
    chr_eur = chr_cents / 100.0
    reste_h_eur = cout_hor_cap_eur * (revenu_eur * taux_fraction) / chr_eur
    participation = round(reste_h_eur * heures_mensuelles * 100)
    return max(0, round(cout_cap - participation)), participation

def _cmg_age_handicap(children_list, reference_date=None):
    """Calcule l'âge moyen en mois et le nombre d'enfants en handicap d'une liste d'enfants actifs."""
    if not children_list:
        return None, 0
    ref = reference_date or datetime.date.today()
    total_mois = 0
    handicap_count = 0
    count = 0
    for c in children_list:
        if not c.is_active:
            continue
        if c.birth_date:
            delta = ref - c.birth_date
            total_mois += delta.days // 30
            count += 1
        if getattr(c, 'situation_handicap', False):
            handicap_count += 1
    age_mois_moyen = round(total_mois / count) if count > 0 else None
    return age_mois_moyen, handicap_count

def _sync_family_from_devis(fam, devis, db=None):
    """Recopie les hypothèses du devis dans le dossier famille (conversion / en attente)."""
    if fam is None or devis is None:
        return
    fam.hourly_rate = devis.tarif_horaire_cents if devis.tarif_horaire_cents else 0
    fam.maintenance_fee = devis.entretien_jour_cents if devis.entretien_jour_cents else 0
    fam.parent_isole = bool(devis.parent_isole)
    fam.revenus_caf_mensuel_cents = devis.revenu_caf_mensuel_cents
    fam.revenu_fiscal_n2_cents = devis.revenu_fiscal_n2_cents
    # Période tarifaire active : on crée une FamilyTariff si aucune n'existe,
    # ou on met à jour la plus récente avec les valeurs du devis (incluant meal_fee).
    if db is None:
        return
    from database import FamilyTariff
    import datetime as _dt
    existing = list(fam.tariffs) if fam.tariffs else []
    tarif = None
    if existing:
        tarif = max(existing, key=lambda t: t.start_date)
    if tarif is None:
        tarif = FamilyTariff(
            family_id=fam.id,
            start_date=_dt.date.today(),
            hourly_rate=fam.hourly_rate or 0,
            maintenance_fee=fam.maintenance_fee or 0,
            meal_fee=devis.repas_jour_cents if devis.repas_jour_cents else None,
            comment="Période issue du devis"
        )
        db.add(tarif)
    else:
        tarif.hourly_rate = fam.hourly_rate or 0
        tarif.maintenance_fee = fam.maintenance_fee or 0
        if devis.repas_jour_cents:
            tarif.meal_fee = devis.repas_jour_cents

def _apply_devis_amounts(devis, bareme, garde_alternée=False):
    """Calcule et enregistre montant / CMG / participation / reste à charge d'un devis."""
    heures_mensuelles = devis.nb_heures_semaine * 52.0 / 12.0
    montant = _devis_montant_mensuel(devis.nb_heures_semaine, devis.nb_jours_semaine,
                                     devis.tarif_horaire_cents, devis.entretien_jour_cents, devis.repas_jour_cents)
    age_mois = None
    if devis.enfant_naissance:
        delta = datetime.date.today() - devis.enfant_naissance
        age_mois = delta.days // 30
    nb_handicap = 1 if getattr(devis, 'enfant_handicap', False) else 0
    parent_isole = getattr(devis, 'parent_isole', False)
    cmg, participation = _compute_cmg(montant, heures_mensuelles,
                                      devis.revenu_caf_mensuel_cents, devis.nb_enfants_charge, bareme,
                                      age_mois_moyen=age_mois, nb_enfants_handicap=nb_handicap,
                                      parent_isole=parent_isole)
    devis.montant_mensuel_cents = round(montant)
    devis.cmg_estime_cents = cmg
    devis.participation_cents = participation
    devis.reste_a_charge_cents = (round(montant) - cmg) if cmg is not None else None
    credit_impot = (round(devis.reste_a_charge_cents * 0.5)) if devis.reste_a_charge_cents is not None else None
    if garde_alternée and credit_impot is not None:
        credit_impot = round(credit_impot / 2)
    devis.credit_impot_cents = credit_impot
    return devis

def _serialize_devis(d, family_name=None):
    return {
        "id": d.id,
        "family_id": d.family_id,
        "family_name": family_name or "",
        "enfant_prenom": d.enfant_prenom,
        "enfant_naissance": d.enfant_naissance.isoformat() if d.enfant_naissance else None,
        "enfant_handicap": getattr(d, 'enfant_handicap', False),
        "parent_isole": getattr(d, 'parent_isole', False),
        "statut": d.statut,
        "date_premier_contact": d.date_premier_contact.isoformat() if d.date_premier_contact else None,
        "date_entretien": d.date_entretien.isoformat() if d.date_entretien else None,
        "date_envoi_devis": d.date_envoi_devis.isoformat() if d.date_envoi_devis else None,
        "date_reponse_parents": d.date_reponse_parents.isoformat() if d.date_reponse_parents else None,
        "nb_heures_semaine": d.nb_heures_semaine,
        "nb_jours_semaine": d.nb_jours_semaine,
        "tarif_horaire_cents": d.tarif_horaire_cents,
        "entretien_jour_cents": d.entretien_jour_cents,
        "repas_jour_cents": d.repas_jour_cents,
        "revenu_caf_mensuel_cents": d.revenu_caf_mensuel_cents,
        "revenu_fiscal_n2_cents": d.revenu_fiscal_n2_cents,
        "nb_enfants_charge": d.nb_enfants_charge,
        "montant_mensuel_cents": d.montant_mensuel_cents,
        "cmg_estime_cents": d.cmg_estime_cents,
        "participation_cents": d.participation_cents,
        "reste_a_charge_cents": d.reste_a_charge_cents,
        "credit_impot_cents": getattr(d, 'credit_impot_cents', None),
        "notes": d.notes,
    }

def _parse_date_optional(value):
    if not value:
        return None
    try:
        return datetime.date.fromisoformat(value)
    except ValueError:
        raise HTTPException(status_code=400, detail="Date invalide (format attendu : AAAA-MM-JJ)")

@app.get("/api/settings")
def get_workspace_settings(admin_user: User = Depends(get_admin_user)):
    """Paramètres du workspace (admin only) : valeurs par défaut hors famille + barème CMG."""
    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        return {
            "name": workspace.name,
            "capacity": workspace.capacity,
            "default_meal_fee_cents": workspace.default_meal_fee_cents,
            "cmg_bareme": _cmg_bareme(workspace),
            "cmg_bareme_history": _cmg_bareme_history(workspace),
            "cp_pris_days": workspace.cp_pris_days,
            "nutrition_targets": workspace.nutrition_targets,
            "unit_conversions": (workspace.unit_conversions if workspace.unit_conversions else DEFAULT_UNIT_CONVERSIONS),
            "unit_bases": {"g": "gramme(s)", "ml": "millilitre(s)", "unit": "pièce(s)"},
            "conges_periods": workspace.conges_periods or [],
            "work_weeks": workspace.work_weeks,
            "children_in_charge": workspace.children_in_charge,
            "cp_payment_mode": workspace.cp_payment_mode or "principal",
            "entretien_bareme": _entretien_bareme(workspace),
             "off_tag_map": _get_off_tag_map(workspace),
             "off_target_rules": workspace.off_target_rules or [],
             "product_natures": workspace.product_natures or DEFAULT_PRODUCT_NATURES,
              "tool_name": workspace.tool_name or "Mon outil d'accueil",
              "tool_icon": workspace.tool_icon or None,
              "tool_initials": workspace.tool_initials or None,
              "meal_adult_count": workspace.meal_adult_count,
              "meal_assmat_children_count": workspace.meal_assmat_children_count,
              "meal_age_targets": workspace.meal_age_targets or {},
              # Showcase (vitrine / vision parent) — exposés aux params pour édition
              "showcase_slogan": workspace.showcase_slogan,
              "showcase_description": workspace.showcase_description,
              "showcase_horaires": workspace.showcase_horaires,
              "showcase_missions": workspace.showcase_missions or [],
              "showcase_services": workspace.showcase_services or [],
              "showcase_pourquoi_moi": workspace.showcase_pourquoi_moi,
              "showcase_hero_image": workspace.showcase_hero_image,
              "showcase_projet_accueil_pdf": workspace.showcase_projet_accueil_pdf,
              # SMTP : on ne renvoie JAMAIS les identifiants en clair dans le GET.
             # On renvoie uniquement un drapeau "smtp_configured" et un
             # aperçu masqué des champs non sensibles (host, port).
             # smtp_user, smtp_from et smtp_password ne sont jamais exposés
             # (mémo: project.md_Constraints_settings_secrets_not_returned_in_get).
             "smtp_configured": bool(workspace.smtp_host and workspace.smtp_user and workspace.smtp_password),
             "smtp_host": workspace.smtp_host,
             "smtp_port": workspace.smtp_port,
             "smtp_use_tls": workspace.smtp_use_tls,
     }
    finally:
        db.close()

@app.put("/api/settings")
def update_workspace_settings(data: WorkspaceSettingsUpdate, admin_user: User = Depends(get_admin_user)):
    """Met à jour les paramètres par défaut (admin only)."""
    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        if data.entretien_bareme is not None:
            if not isinstance(data.entretien_bareme, list) or not data.entretien_bareme:
                raise HTTPException(status_code=400, detail="Barème d'entretien invalide : au moins une tranche requise")
            cleaned = []
            for r in data.entretien_bareme:
                if not isinstance(r, dict):
                    raise HTTPException(status_code=400, detail="Tranche de barème invalide")
                try:
                    h_min = int(r.get("heures_min"))
                except (TypeError, ValueError):
                    raise HTTPException(status_code=400, detail="Heures minimum invalides")
                if h_min < 0 or h_min > 24:
                    raise HTTPException(status_code=400, detail="Heures minimum invalides (0-24)")
                mc = r.get("montant_cents")
                if mc is not None:
                    if isinstance(mc, bool) or not isinstance(mc, (int, float)) or mc < 0:
                        raise HTTPException(status_code=400, detail="Montant de la tranche invalide (€ 0)")
                    mc = int(mc)
                cleaned.append({"heures_min": h_min, "montant_cents": mc})
            cleaned.sort(key=lambda x: x["heures_min"])
            workspace.entretien_bareme = cleaned
        if data.default_meal_fee_cents is not None:
            if data.default_meal_fee_cents < 0:
                raise HTTPException(status_code=400, detail="Le montant doit être positif ou nul")
            workspace.default_meal_fee_cents = data.default_meal_fee_cents
        if data.cmg_bareme is not None:
            if not isinstance(data.cmg_bareme, dict):
                raise HTTPException(status_code=400, detail="Barème CMG invalide")
            year_val = data.cmg_bareme.get("year")
            if year_val is None:
                year_val = datetime.date.today().year
            year_key = str(int(year_val))
            history = _cmg_bareme_history(workspace)
            base = dict(history.get(year_key, {}))
            for k in ("plafond_horaire_cents", "cout_horaire_reference_cents"):
                if k in data.cmg_bareme and data.cmg_bareme[k] is not None:
                    v = data.cmg_bareme[k]
                    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
                        raise HTTPException(status_code=400, detail=f"Valeur invalide pour {k}")
                    base[k] = int(v)
            if "taux_effort" in data.cmg_bareme and isinstance(data.cmg_bareme["taux_effort"], dict):
                if "taux_effort" not in base or not isinstance(base.get("taux_effort"), dict):
                    base["taux_effort"] = {}
                for key, val in data.cmg_bareme["taux_effort"].items():
                    if key in ("1", "2", "3", "4", "8") and isinstance(val, (int, float)) and not isinstance(val, bool):
                        base["taux_effort"][key] = float(val)
            history[year_key] = base
            workspace.cmg_bareme_json = history
        if data.cp_pris_days is not None:
            if not isinstance(data.cp_pris_days, int) or isinstance(data.cp_pris_days, bool) or data.cp_pris_days < 0:
                raise HTTPException(status_code=400, detail="Jours de congés pris invalides")
            workspace.cp_pris_days = data.cp_pris_days
        if data.nutrition_targets is not None:
            if not isinstance(data.nutrition_targets, dict):
                raise HTTPException(status_code=400, detail="Apports nutritionnels invalides")
            workspace.nutrition_targets = data.nutrition_targets
        if data.unit_conversions is not None:
            if not isinstance(data.unit_conversions, list):
                raise HTTPException(status_code=400, detail="Table d'unités invalide")
            cleaned = []
            for c in data.unit_conversions:
                if not isinstance(c, dict) or not c.get("unit"):
                    continue
                unit = str(c["unit"]).strip()
                base = str(c.get("base") or "unit").strip()
                if base not in ("g", "ml", "unit"):
                    base = "unit"
                try:
                    factor = float(c.get("factor") or 0)
                except (TypeError, ValueError):
                    factor = 0
                if factor <= 0:
                    continue
                cleaned.append({"unit": unit, "base": base, "factor": factor})
            if not cleaned:
                raise HTTPException(status_code=400, detail="Au moins une unité valide est requise dans la table")
            workspace.unit_conversions = cleaned
        if data.capacity is not None:
            if not isinstance(data.capacity, int) or isinstance(data.capacity, bool) or not (1 <= data.capacity <= 100):
                raise HTTPException(status_code=400, detail="Capacité d'accueil invalide (1-100)")
            workspace.capacity = data.capacity
        if data.conges_periods is not None:
            if not isinstance(data.conges_periods, list):
                raise HTTPException(status_code=400, detail="Périodes de congés invalides")
            cleaned_periods = []
            for cp in data.conges_periods:
                if not isinstance(cp, dict):
                    continue
                try:
                    start = datetime.date.fromisoformat(str(cp.get("start", "")))
                    end = datetime.date.fromisoformat(str(cp.get("end", "")))
                except (ValueError, TypeError):
                    raise HTTPException(status_code=400, detail="Date de congé invalide")
                if start > end:
                    raise HTTPException(status_code=400, detail="La fin d'une période de congé précède son début")
                cleaned_periods.append({"start": start.isoformat(), "end": end.isoformat()})
            cleaned_periods.sort(key=lambda x: x["start"])
            workspace.conges_periods = cleaned_periods
        if data.work_weeks is not None:
            if not isinstance(data.work_weeks, int) or isinstance(data.work_weeks, bool) or not (1 <= data.work_weeks <= 52):
                raise HTTPException(status_code=400, detail="Semaines travaillées invalides (1-52)")
            workspace.work_weeks = data.work_weeks
        if data.children_in_charge is not None:
            if not isinstance(data.children_in_charge, int) or isinstance(data.children_in_charge, bool) or not (0 <= data.children_in_charge <= 20):
                raise HTTPException(status_code=400, detail="Enfants à charge invalides")
            workspace.children_in_charge = data.children_in_charge
        if data.cp_payment_mode is not None:
            if data.cp_payment_mode not in ("june", "principal", "monthly"):
                raise HTTPException(status_code=400, detail="Mode de versement des congés invalide")
            workspace.cp_payment_mode = data.cp_payment_mode
        if data.off_tag_map is not None:
            if not isinstance(data.off_tag_map, list):
                raise HTTPException(status_code=400, detail="Table de correspondance OFF invalide")
            old_map = _get_off_tag_map(workspace)
            cleaned = []
            for entry in data.off_tag_map:
                if isinstance(entry, dict):
                    off_tag = str(entry.get("off_tag", "")).strip().lower()
                    target = str(entry.get("target", "")).strip()
                    category = str(entry.get("category", "label")).strip().lower()
                    if off_tag and target and category in OFF_TAG_CATEGORIES:
                        cleaned.append({"off_tag": off_tag, "target": target, "category": category})
            workspace.off_tag_map = cleaned  # [] = vide explicitement
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(workspace, "off_tag_map")
            try:
                old_lookup = {(e["off_tag"], e.get("category")): e.get("target", "") for e in old_map if isinstance(e, dict) and e.get("off_tag")}
                new_lookup = {(e["off_tag"], e.get("category")): e.get("target", "") for e in (workspace.off_tag_map or [])}
                modified_tags = set()
                for key, target in new_lookup.items():
                    if old_lookup.get(key) != target:
                        modified_tags.add(key[0])
                _propagate_off_mapping(db, workspace, modified_tags)
            except Exception:
                pass
        if data.off_target_rules is not None:
            if not isinstance(data.off_target_rules, list):
                raise HTTPException(status_code=400, detail="Règles de propagation invalides")
            cleaned_rules = []
            for rule in data.off_target_rules:
                if isinstance(rule, dict):
                    source = str(rule.get("source", "")).strip()
                    if source:
                        add_nature_val = rule.get("add_nature")
                        if isinstance(add_nature_val, list):
                            add_nature = [str(n).strip() for n in add_nature_val if str(n).strip()] if add_nature_val else []
                        else:
                            add_nature = [str(add_nature_val).strip()] if add_nature_val else []
                        cleaned_rules.append({
                            "source": source,
                            "add_nature": add_nature,
                            "add_regime": [str(r).strip() for r in (rule.get("add_regime") or []) if str(r).strip()],
                            "add_label": [str(l).strip() for l in (rule.get("add_label") or []) if str(l).strip()],
                            "add_allergen": [str(a).strip() for a in (rule.get("add_allergen") or []) if str(a).strip()],
                        })
            workspace.off_target_rules = cleaned_rules
            # Forcer SQLAlchemy à détecter le changement : sans flag_modified,
            # une mutation de la liste JSON peut être ignorée (le dict reste
            # structurellement identique et l'ORM ne refait pas un UPDATE).
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(workspace, "off_target_rules")
        if data.product_natures is not None:
            if not isinstance(data.product_natures, list):
                raise HTTPException(status_code=400, detail="Liste de natures invalide")
            cleaned_n = []
            for n in data.product_natures:
                val = str(n).strip() if isinstance(n, str) else ""
                if val and val not in cleaned_n:
                    cleaned_n.append(val)
            workspace.product_natures = cleaned_n if cleaned_n else None
        if data.tool_name is not None:
            workspace.tool_name = data.tool_name.strip() if data.tool_name.strip() else None
        if data.tool_initials is not None:
            workspace.tool_initials = data.tool_initials.strip()[:3] if data.tool_initials.strip() else None
        if data.tool_icon is not None:
            icon = data.tool_icon.strip()
            if icon and not icon.startswith("data:image/"):
                raise HTTPException(status_code=400, detail="Icône invalide (image attendue)")
            if len(icon) > 200_000:
                raise HTTPException(status_code=400, detail="Icône trop lourde (max ~150 Ko après redimensionnement)")
            workspace.tool_icon = icon or None
        if data.meal_adult_count is not None:
            workspace.meal_adult_count = max(0, min(10, int(data.meal_adult_count)))
        if data.meal_assmat_children_count is not None:
            workspace.meal_assmat_children_count = max(0, min(10, int(data.meal_assmat_children_count)))
        if data.meal_age_targets is not None:
            if not isinstance(data.meal_age_targets, dict):
                raise HTTPException(status_code=400, detail="Proportions par âge invalides")
            cleaned_mat = {}
            for age_key, pct in data.meal_age_targets.items():
                if isinstance(pct, bool) or not isinstance(pct, (int, float)):
                    continue
                v = int(max(0, min(150, round(pct))))
                cleaned_mat[str(age_key)] = v
            workspace.meal_age_targets = cleaned_mat or None
        if data.smtp_host is not None:
            workspace.smtp_host = data.smtp_host.strip() or None
        if data.smtp_port is not None:
            workspace.smtp_port = int(data.smtp_port) if data.smtp_port else None
        if data.smtp_user is not None:
            workspace.smtp_user = data.smtp_user.strip() or None
        if data.smtp_password is not None:
            workspace.smtp_password = data.smtp_password.strip() or None
        if data.smtp_from is not None:
            workspace.smtp_from = data.smtp_from.strip() or None
        if data.smtp_use_tls is not None:
            workspace.smtp_use_tls = bool(data.smtp_use_tls)
        # Vitrine (page parent) : hero, missions, services, projet d'accueil
        if data.showcase_slogan is not None:
            workspace.showcase_slogan = data.showcase_slogan.strip() or None
        if data.showcase_description is not None:
            workspace.showcase_description = data.showcase_description.strip() or None
        if data.showcase_horaires is not None:
            workspace.showcase_horaires = data.showcase_horaires.strip() or None
        if data.showcase_missions is not None:
            if not isinstance(data.showcase_missions, list):
                raise HTTPException(status_code=400, detail="showcase_missions doit etre une liste")
            workspace.showcase_missions = [str(m).strip() for m in data.showcase_missions if m]
        if data.showcase_services is not None:
            if not isinstance(data.showcase_services, list):
                raise HTTPException(status_code=400, detail="showcase_services doit etre une liste")
            workspace.showcase_services = [str(s).strip() for s in data.showcase_services if s]
        if data.showcase_pourquoi_moi is not None:
            workspace.showcase_pourquoi_moi = data.showcase_pourquoi_moi.strip() or None
        if data.showcase_hero_image is not None:
            # data-URL ou None ; on accepte vide
            v = data.showcase_hero_image.strip() or None
            if v and len(v) > 2_500_000:  # ~2 Mo en base64
                raise HTTPException(status_code=400, detail="Image hero trop volumineuse (max 2 Mo)")
            workspace.showcase_hero_image = v
        if data.showcase_projet_accueil_pdf is not None:
            workspace.showcase_projet_accueil_pdf = data.showcase_projet_accueil_pdf.strip() or None
        db.commit()
        return {"status": "success", "default_meal_fee_cents": workspace.default_meal_fee_cents,
                "cmg_bareme": _cmg_bareme(workspace), "cp_pris_days": workspace.cp_pris_days,
            "nutrition_targets": _normalize_nutrition_targets(workspace.nutrition_targets) or DEFAULT_NUTRITION_TARGETS,
                "unit_conversions": (workspace.unit_conversions if workspace.unit_conversions else DEFAULT_UNIT_CONVERSIONS),
                "conges_periods": workspace.conges_periods or [],
                "work_weeks": workspace.work_weeks,
                "children_in_charge": workspace.children_in_charge,
                "cp_payment_mode": workspace.cp_payment_mode or "principal",
                "entretien_bareme": _entretien_bareme(workspace),
                "off_tag_map": _get_off_tag_map(workspace),
                "off_target_rules": workspace.off_target_rules or [],
                "product_natures": workspace.product_natures or DEFAULT_PRODUCT_NATURES,
                 "tool_name": workspace.tool_name or "Mon outil d'accueil",
                  "tool_initials": workspace.tool_initials or None,
                  "meal_adult_count": workspace.meal_adult_count,
                  "meal_assmat_children_count": workspace.meal_assmat_children_count,
                  "meal_age_targets": workspace.meal_age_targets or {}}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

# ============================================================================
# CONGâS PAYâS — calcul légal (1er juin N-1 — 31 mai N)
# Règles appliquées :
#   - 2,5 jours ouvrables acquis par 4 semaines d'accueil (périodes travaillées
#     ou assimilées), arrondi systématique à l'entier supérieur, plafond 30 jours.
#   - +2 jours forfaitaires dès qu'on a AU MOINS UN enfant à charge de moins de
#     15 ans (au 30 avril ou handicap) — pas par enfant.
#   - Jours pris : décompte par semaine calendrier (lundi — samedi, dimanche
#     exclu). La 1re semaine (celle qui contient le 1er jour où l'assistante
#     maternelle aurait dû travailler dans la période) est comptée du 1er jour
#     travaillé jusqu'au samedi de cette semaine. Les semaines suivantes sont
#     comptées à 6 ouvrables chacune (semaine entière de congés). Le décompte
#     s'arrête au dernier samedi atteint par la période.
#   - Indemnisation : la plus favorable entre maintien de salaire et 10 % du brut.
#     Modes de versement : june (en juin) / principal (à la prise principale) /
#     monthly (10 % chaque mois).
# ============================================================================

def _count_actual_work_weeks(db, child_ids, start_date, end_date):
    """Compte les semaines ISO où l'assmat a RâELLEMENT travaillé (planning ou pointage).

    Règle légale : l'assmat acquiert 2,5 j ouvrables / 4 semaines de TRAVAIL EFFECTIF.
    Une semaine ISO compte comme "travaillée" si, sur cette semaine, au moins une
    des conditions est remplie :
    - un Schedule existe (jour planifié) sur l'un des enfants actifs
    - une Attendance (pointage, absence maintenue) existe sur l'un des enfants actifs

    Une semaine où l'assmat avait un contrat actif mais aucun planning ET aucun
    pointage NE COMPTE PAS (contrat non démarré, interruption, etc.).

    start_date / end_date : bornes calendaires (incluses) à considérer.
    """
    if not child_ids or start_date > end_date:
        return 0.0
    from database import Schedule, Attendance
    # Récupérer tous les jours (date) où il y a eu au moins une activité réelle :
    # un Schedule couvrant ce jour (toutes les semaines) ou un Attendance/pointage.
    # On collecte les "jours travaillés" puis on compte les ISO weeks distinctes.
    worked_days = set()
    # 1) Schedules : un Schedule pour un day_of_week donné s'applique toutes les
    # semaines. On ajoute donc tous les jours calendaires entre start_date et
    # end_date qui matchent un day_of_week planifié.
    schedules = db.query(Schedule).filter(Schedule.child_id.in_(child_ids)).all()
    planned_weekdays = {int(s.day_of_week) for s in schedules if s.day_of_week is not None}
    # 2) Pointages / absences maintenues (toute Attendance non nulle côté check_in
    #    OU avec absence_reason : les deux prouvent une "semaine travaillée").
    attendances = db.query(Attendance).filter(
        Attendance.child_id.in_(child_ids),
        Attendance.date >= start_date,
        Attendance.date <= end_date,
    ).all()
    att_days = {a.date for a in attendances}
    if not planned_weekdays and not att_days:
        return 0.0
    # Convertir les day_of_week (1=lundi..7=dimanche ISO) en weekday Python
    # (0=lundi..6=dimanche). day_of_week dans Schedule = 1..7 ISO.
    planned_python_weekdays = {(dw - 1) % 7 for dw in planned_weekdays}
    # Itérer jour par jour sur la période
    iso_weeks = set()
    d = start_date
    one_day = datetime.timedelta(days=1)
    while d <= end_date:
        if (d in att_days) or (d.weekday() in planned_python_weekdays):
            iso_year, iso_week, _ = d.isocalendar()
            iso_weeks.add((iso_year, iso_week))
        d += one_day
    return float(len(iso_weeks))


def _iso_weeks_worked(db, child_ids, start_date, end_date):
    """Variante de _count_actual_work_weeks : retourne le SET des ISO weeks
    travaillées, pas seulement le compte. Permet de faire l'union entre
    plusieurs familles (suite 43)."""
    if not child_ids or start_date > end_date:
        return set()
    from database import Schedule, Attendance
    schedules = db.query(Schedule).filter(Schedule.child_id.in_(child_ids)).all()
    planned_weekdays = {int(s.day_of_week) for s in schedules if s.day_of_week is not None}
    attendances = db.query(Attendance).filter(
        Attendance.child_id.in_(child_ids),
        Attendance.date >= start_date,
        Attendance.date <= end_date,
    ).all()
    att_days = {a.date for a in attendances}
    if not planned_weekdays and not att_days:
        return set()
    planned_python_weekdays = {(dw - 1) % 7 for dw in planned_weekdays}
    iso_weeks = set()
    d = start_date
    one_day = datetime.timedelta(days=1)
    while d <= end_date:
        if (d in att_days) or (d.weekday() in planned_python_weekdays):
            iso_year, iso_week, _ = d.isocalendar()
            iso_weeks.add((iso_year, iso_week))
        d += one_day
    return iso_weeks


def _conges_legal(ws, year=None, db=None):
    """Calcul légal des congés payés de l'exercice (1er juin N-1 — 31 mai N).
    Pool commun : 2,5 jours ouvrables / 4 semaines d'accueil réelles.
    +2 jours par enfant < 15 ans, plafonné 30.
    Répartition proportionnelle entre familles selon la durée réelle de contrat.
    COMPTEUR TEMPS RâEL : les semaines sont comptées du début de période jusqu'à
    AUJOURD'HUI (pas jusqu'à la fin théorique) — un contrat démarré le 17/08
    n'a acquis que ~2,5 j après 4 semaines réelles, pas 30 j d'avance.
    Synchronise le statut des familles (auto-activation / auto-clôture) avant le calcul."""
    if db is not None:
        _auto_update_family_status(db)
    today = datetime.date.today()
    if year is None:
        # L'exercice va du 1er juin N-1 au 31 mai N. N = année de FIN de l'exercice.
        # Si on est en juin-décembre, l'exercice courant finit l'année prochaine.
        # Si on est en janvier-mai, l'exercice courant finit cette année.
        year = today.year + 1 if today.month >= 6 else today.year
    p_start = datetime.date(year - 1, 6, 1)
    p_end = datetime.date(year, 5, 31)
    # Borne temps réel : pour l'exercice en cours on s'arrête à aujourd'hui ;
    # pour un exercice passé on garde sa fin ; un exercice futur n'a rien acquis.
    accrual_end = min(p_end, today)

    families_data = []
    if db is not None:
        from database import Family, Child, Schedule, Attendance
        families = db.query(Family).filter(Family.status == "active").all()
        for fam in families:
            contract_start = fam.contract_start_date
            if not contract_start:
                continue
            effective_start = max(contract_start, p_start)
            if effective_start > accrual_end:
                # Contrat pas encore commencé (ou commence après aujourd'hui) : 0 acquis.
                active_children = [c for c in (fam.children or []) if getattr(c, 'is_active', True)]
                families_data.append({
                    "family_id": fam.id, "family_name": fam.name,
                    "contract_start": contract_start.isoformat(),
                    "days_active": 0, "weeks_active": 0.0,
                    "nb_enfants": len(active_children), "nb_enfants_handicap": 0,
                    "nb_enfants_moins15": 0,
                })
                continue
            contract_end = fam.contract_end_date or accrual_end
            effective_end = min(contract_end, accrual_end)
            active_children = [c for c in (fam.children or []) if getattr(c, 'is_active', True)]
            nb_enfants = len(active_children)
            nb_handicap = sum(1 for c in active_children if getattr(c, 'situation_handicap', False))
            nb_enfants_moins15 = 0
            for c in active_children:
                if c.birth_date and (today - c.birth_date).days < 15 * 365:
                    nb_enfants_moins15 += 1

            # Règle légale (cf. Convention collective assistants maternels, Code du
            # travail L3141-3) : l'assmat acquiert 2,5 j ouvrables / 4 SEMAINES DE
            # TRAVAIL EFFECTIF. Une semaine compte comme "travaillée" si elle a au
            # moins UNE journée où l'assmat était censée travailler (planning
            # Schedule) OU a effectivement pointé (Attendance). Sinon, la semaine
            # ne compte PAS : un contrat démarré mais sans aucun engagement réel
            # (ni planning ni pointage) ne génère pas de droits à CP.
            child_ids = [c.id for c in active_children]
            worked_weeks = _count_actual_work_weeks(
                db, child_ids, effective_start, effective_end
            )
            days_active = (effective_end - effective_start).days + 1
            # Heures d'accueil réelles de la famille sur la période :
            # somme (pointages réels + planning prévu par jour). Sert au
            # prorata par famille et au calcul proportionnel d'acquisition.
            from database import Attendance as _Att
            hours_active = 0.0
            att_by_child_date = {}
            for a in db.query(_Att).filter(
                _Att.child_id.in_(child_ids),
                _Att.date >= effective_start, _Att.date <= effective_end,
            ).all():
                hrs = _real_hours_of(a)
                if hrs > 0:
                    hours_active += hrs
                att_by_child_date[(a.child_id, a.date)] = a
            # Compléter avec le planning (pour les jours futurs ou non pointés)
            for c in active_children:
                for sch in (c.schedules or []):
                    if sch.day_of_week is None:
                        continue
                    # Itérer sur les jours du contrat qui matchent ce day_of_week
                    d = effective_start
                    while d <= effective_end:
                        if d.weekday() == (int(sch.day_of_week) - 1) % 7:
                            if (c.id, d) not in att_by_child_date:
                                hrs = _planned_hours_of(c, d.weekday() + 1)
                                hours_active += hrs
                        d += datetime.timedelta(days=1)
            families_data.append({
                "family_id": fam.id, "family_name": fam.name,
                "contract_start": contract_start.isoformat(),
                "days_active": days_active, "weeks_active": round(worked_weeks, 2),
                "hours_active": round(hours_active, 2),
                "nb_enfants": nb_enfants, "nb_enfants_handicap": nb_handicap,
                "nb_enfants_moins15": nb_enfants_moins15,
            })

    # Règle métier (clarification utilisatrice 04/09/2026) : pas de double comptage
    # par famille, pas de fallback bizarre sur workspace.work_weeks.
    #
    # Acquisition : work_weeks = nombre de semaines ISO où l'assmat a réellement
    # travaillé (union sur tous les enfants actifs, sur la fenêtre de chaque
    # contrat). total_acquis = ceil((work_weeks / 4) * 2.5), plafonné 30.
    # Si l'assmat n'a aucune heure d'accueil — 0j acquis.
    # Prorata par famille = heures_famille / heures_totales (plus juste que
    # semaines : on rémunère le TEMPS d'accueil réel).
    if db is not None:
        from database import Family as _F, Child as _C
        all_iso_weeks = set()
        for fam in db.query(_F).filter(_F.status == "active").all():
            contract_start = fam.contract_start_date
            if not contract_start or contract_start > accrual_end:
                continue
            eff_start = max(contract_start, p_start)
            eff_end = min(fam.contract_end_date or accrual_end, accrual_end)
            child_ids = [c.id for c in (fam.children or []) if getattr(c, "is_active", True)]
            if not child_ids:
                continue
            weeks = _iso_weeks_worked(db, child_ids, eff_start, eff_end)
            all_iso_weeks.update(weeks)
        work_weeks = float(len(all_iso_weeks))
    else:
        work_weeks = 0.0
    # Prorata par famille = part de chaque famille dans l'accueil total (en heures)
    total_family_hours = sum(f.get("hours_active", 0) for f in families_data)
    # Bug fix suite 43bis (signalement utilisatrice 04/09/2026) : si 0 famille
    # active OU 0 heures d'accueil, 0 jour de CP acquis. Plus de fallback bizarre
    # sur workspace.work_weeks (qui restituait l'ancienne valeur stockée et
    # générait 30j "sauvés de nulle part" après un reset).
    if not families_data or total_family_hours == 0:
        work_weeks = 0
    # Acquisition : 2,5 j / 4 semaines d'accueil, arrondi supérieur systématique.
    jours_bruts = math.ceil((work_weeks / 4.0) * 2.5) if work_weeks > 0 else 0
    jours_base = min(30, jours_bruts)
    # Bonus enfants à charge : +2 jours forfaitaires dès qu'on en a AU MOINS UN
    # de moins de 15 ans (et non +2 par enfant comme avant).
    children_charge = ws.children_in_charge or 0
    bonus_enfants = 2 if children_charge >= 1 else 0
    bonus_enfants = min(bonus_enfants, max(0, 30 - math.ceil(jours_base)))
    total_acquis = min(30, round(jours_base + bonus_enfants, 2))

    # Jours travaillés habituels = union des Schedule.day_of_week des enfants actifs
    # (toutes familles, pas seulement "active" : le planning reflète ce que
    # l'assmat aurait travaillé pour chaque enfant, indépendamment du statut
    # courant du contrat — un contrat en pause n'efface pas l'habitude de travail).
    work_days = set()
    if db is not None:
        from database import Family as _F, Child as _C
        all_families = db.query(_F).all()
        for fam in all_families:
            for c in (fam.children or []):
                if not getattr(c, "is_active", True):
                    continue
                for sch in (c.schedules or []):
                    if sch.day_of_week is None:
                        continue
                    work_days.add(int(sch.day_of_week))

    def _count_ouvrables_periode(per_start, per_end, work_days):
        """Décompte officiel des congés posés.
        Règle : pour chaque semaine ISO (lundi—dimanche) que la période
        chevauche, on regarde si la période COUVRE ENTIàREMENT la semaine
        (au moins jusqu'au samedi inclus). Si oui : 6 ouvrables (semaine
        entière de congés). Si non : 0 (semaine partielle = on n'a pas
        "consommé" une semaine entière de planning).
        Exception : la 1re semaine (qui contient le 1er jour où l'assmat
        aurait travaillé dans la période) est comptée du 1er jour travaillé
        jusqu'au samedi de cette semaine (3 jours pour un planning 1 j/sem
        type jeudi, 6 si elle travaille du lundi au samedi).
        """
        if per_start > per_end:
            return 0
        if not work_days:
            # Pas de planning connu : on retombe sur le décompte brut des
            # ouvrables de la période (règle "potentiel manqué").
            total = 0
            dd = per_start
            while dd <= per_end:
                if dd.weekday() != 6:
                    total += 1
                dd += datetime.timedelta(days=1)
            return total
        # Trouver le 1er jour ouvré (Mon-Sat) où l'assmat aurait travaillé.
        d = per_start
        first_worked = None
        while d <= per_end:
            if d.weekday() != 6 and (d.weekday() + 1) in work_days:
                first_worked = d
                break
            d += datetime.timedelta(days=1)
        if first_worked is None:
            # Période hors planning (ex. vacances scolaires pdt qu'elle ne
            # travaille pas) : décompte brut des ouvrables de la période.
            total = 0
            dd = per_start
            while dd <= per_end:
                if dd.weekday() != 6:
                    total += 1
                dd += datetime.timedelta(days=1)
            return total
        # 1re semaine : du 1er jour travaillé au samedi de la semaine (toujours,
        # même si la période s'arrête avant — une absence d'1 jour sur un jeudi
        # en plein milieu de semaine compte déjà 3 jours ouvrables).
        week_start = first_worked - datetime.timedelta(days=first_worked.weekday())
        saturday_first = week_start + datetime.timedelta(days=5)
        total = 0
        dd = first_worked
        while dd <= saturday_first:
            if dd.weekday() != 6:
                total += 1
            dd += datetime.timedelta(days=1)
        # Semaines suivantes : ajouter 6 seulement si la période atteint
        # AU MOINS le samedi de la semaine (semaine "entièrement consommée").
        week_start = week_start + datetime.timedelta(days=7)
        while per_end >= week_start + datetime.timedelta(days=5):
            total += 6
            week_start = week_start + datetime.timedelta(days=7)
        # La dernière semaine partielle (per_end entre lundi et vendredi) ne
        # compte pas : on a déjà "encaissé" la 1re semaine, et les suivantes
        # partielles sont des "semaines entamées mais pas consommées".
        return total

    pris = 0
    periods = []
    for cp in (ws.conges_periods or []):
        try:
            s = datetime.date.fromisoformat(str(cp.get("start", "")))
            e = datetime.date.fromisoformat(str(cp.get("end", "")))
        except (ValueError, TypeError):
            continue
        s = max(s, p_start)
        e = min(e, p_end)
        if s > e:
            continue
        days = _count_ouvrables_periode(s, e, work_days)
        pris += days
        periods.append({"start": cp["start"], "end": cp["end"], "days_ouvrables": days})
    # Override manuel : prioritaire sur le calcul automatique (spec conges_payes.json).
    if ws.cp_pris_days is not None:
        pris = ws.cp_pris_days
    restants = max(0, total_acquis - pris)

    # Soldes CP par famille pour cet exercice (FamilyCPSettlement).
    # Une famille soldée n'apparaît plus dans le compteur "restants".
    from database import FamilyCPSettlement
    settled_map = {
        s.family_id: s
        for s in db.query(FamilyCPSettlement).filter(
            FamilyCPSettlement.period_year == year
        ).all()
    } if db is not None else {}

    total_hours_all_breakdown = sum(f.get("hours_active", 0) for f in families_data)
    families_breakdown = []
    total_settled = 0
    for f in families_data:
        # Prorata = part de la famille dans les heures d'accueil totales
        # (plus juste que la part en semaines : on rémunère le TEMPS d'accueil réel)
        share = (f.get("hours_active", 0) / total_hours_all_breakdown) if total_hours_all_breakdown > 0 else 0
        f_acquis = round(total_acquis * share)
        f_pris = round(pris * share)
        f_restants = max(0, f_acquis - f_pris)
        settlement = settled_map.get(f["family_id"])
        cp_settled = settlement is not None
        if cp_settled:
            f_restants = 0  # famille soldée — pas de CP restants à afficher
            total_settled += 1
        families_data_by_id = {fd["family_id"]: fd for fd in families_data}
        families_breakdown.append({
            "family_id": f["family_id"],
            "family_name": f["family_name"],
            "contract_start": f["contract_start"],
            "days_active": f["days_active"],
            "weeks_active": f["weeks_active"],
            "hours_active": f.get("hours_active", 0),
            "prorata": round(share, 4),
            "nb_enfants": f["nb_enfants"],
            "nb_enfants_handicap": f["nb_enfants_handicap"],
            "nb_enfants_moins15": f["nb_enfants_moins15"],
            "cp_acquis": f_acquis,
            "cp_pris": f_pris,
            "cp_restants": f_restants,
            "cp_settled": cp_settled,
            "cp_settled_at": settlement.paid_at.isoformat() if settlement else None,
            "cp_settled_amount_cents": settlement.amount_cents if settlement else None,
            "cp_settled_comment": settlement.comment if settlement else None,
        })

    # Au niveau global : les CP des familles soldées sont considérés comme "pris"
    # (versés = sortis du compteur restants). On retranche ces jours des restants.
    settled_families_ids = {fid for fid, s in settled_map.items() if fid in {fd["family_id"] for fd in families_data}}
    if settled_families_ids:
        settled_share_total = sum(
            (fd.get("hours_active", 0) / total_hours_all_breakdown) if total_hours_all_breakdown > 0 else 0
            for fd in families_data if fd["family_id"] in settled_families_ids
        )
        restants = max(0, total_acquis - pris - round(total_acquis * settled_share_total))

    return {
        "period": {"start": p_start.isoformat(), "end": p_end.isoformat()},
        "work_weeks": int(work_weeks) if work_weeks else 0,
        "children_in_charge": children_charge,
        "jours_base": jours_base,
        "bonus_enfants": bonus_enfants,
        "jours_acquis": total_acquis,
        "jours_pris": pris,
        "jours_restants": restants,
        "periods": periods,
        "families_breakdown": families_breakdown,
    }

@app.get("/api/conges/calc")
def calc_conges(period_year: Optional[int] = None, admin_user: User = Depends(get_admin_user)):
    """Calcul légal des congés payés pour la période de référence de l'année donnée."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        try:
            res = _conges_legal(ws, year=period_year, db=db)
        except Exception as e:
            return {"error": f"Erreur calcul CP : {str(e)}", "period": None, "jours_acquis": 0, "jours_pris": 0, "jours_restants": 0, "periods": [], "families_breakdown": []}
        res["plafond_30"] = True
        res["payment_mode"] = ws.cp_payment_mode or "principal"
        return res
    finally:
        db.close()

@app.get("/api/conges/forecast")
def forecast_conges(period_year: Optional[int] = None, admin_user: User = Depends(get_admin_user)):
    """Projection des congés payés jusqu'à la fin de l'exercice.
    Suppose le rythme hebdomadaire actuel (moyenne sur les 4 dernières semaines)."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        today = datetime.date.today()
        if period_year is None:
            period_year = today.year if today.month >= 6 else today.year - 1
        p_start = datetime.date(period_year - 1, 6, 1)
        p_end = datetime.date(period_year, 5, 31)
        try:
            legal = _conges_legal(ws, year=period_year, db=db)
        except Exception as e:
            return {"error": f"Erreur calcul CP : {str(e)}", "period": {"start": p_start.isoformat(), "end": p_end.isoformat()}}
        current_weeks = legal.get("work_weeks", 0) or 0
        current_jours = legal.get("jours_acquis", 0) or 0
        current_pris = legal.get("jours_pris", 0) or 0
        if p_end <= today:
            return {
                "period": legal.get("period"),
                "current_weeks": current_weeks,
                "current_acquis": current_jours,
                "current_pris": current_pris,
                "projected_acquis": current_jours,
                "projected_pris": current_pris,
                "projected_restants": max(0, current_jours - current_pris),
                "note": "Exercice terminé : pas de projection."
            }
        remaining_days = (p_end - today).days + 1
        remaining_weeks = remaining_days / 7.0
        weeks_per_week = current_weeks / max(1, (today - p_start).days / 7.0) if (today - p_start).days > 0 else current_weeks
        projected_weeks = current_weeks + (weeks_per_week * remaining_weeks)
        projected_weeks = min(projected_weeks, 52.0)
        projected_jours = min(30, math.ceil((projected_weeks / 4.0) * 2.5)) if projected_weeks else 0
        children_charge = ws.children_in_charge or 0
        bonus = min(2 * children_charge, max(0, 30 - math.ceil(projected_jours)))
        projected_acquis = min(30, round(projected_jours + bonus, 2))
        return {
            "period": legal.get("period"),
            "current_weeks": round(current_weeks, 2),
            "current_acquis": round(current_jours, 2),
            "current_pris": current_pris,
            "projected_acquis": round(projected_acquis, 2),
            "projected_pris": current_pris,
            "projected_restants": max(0, round(projected_acquis - current_pris, 2)),
            "remaining_weeks": round(remaining_weeks, 1),
            "note": "Projection basée sur le rythme actuel."
        }
    finally:
        db.close()

# ============================================================================
# DEVIS (pré-inscription)
# ============================================================================

@app.post("/api/devis/calcule")
def calculer_devis(data: DevisCalculeInput, admin_user: User = Depends(get_admin_user)):
    """Calcule en direct montant mensuel / CMG / reste à charge, sans enregistrer (admin only)."""
    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        heures_mensuelles = data.nb_heures_semaine * 52.0 / 12.0
        montant = _devis_montant_mensuel(data.nb_heures_semaine, data.nb_jours_semaine,
                                         data.tarif_horaire_cents, data.entretien_jour_cents, data.repas_jour_cents)
        _birth = _parse_date_optional(data.enfant_naissance)
        _age_mois = (datetime.date.today() - _birth).days // 30 if _birth else None
        cmg, participation = _compute_cmg(montant, heures_mensuelles,
                                          data.revenu_caf_mensuel_cents, data.nb_enfants_charge,
                                          _cmg_bareme(workspace),
                                          age_mois_moyen=_age_mois,
                                          nb_enfants_handicap=1 if data.enfant_handicap else 0,
                                          parent_isole=data.parent_isole)
        return {
            "montant_mensuel_cents": round(montant),
            "cmg_estime_cents": cmg,
            "participation_cents": participation,
            "reste_a_charge_cents": (round(montant) - cmg) if cmg is not None else None,
            "credit_impot_cents": (round(((round(montant) - cmg) if cmg is not None else 0) * 0.5 * (0.5 if data.garde_alternée else 1))) if cmg is not None else None,
            "bareme_year": _cmg_bareme(workspace).get("year"),
            "heures_mensuelles": round(heures_mensuelles, 2),
            "revenu_fiscal_n2_cents": data.revenu_fiscal_n2_cents,
            "jours_mensuels": round(data.nb_jours_semaine * 52.0 / 12.0, 2),
        }
    finally:
        db.close()

@app.get("/api/devis")
def list_devis(admin_user: User = Depends(get_admin_user)):
    """Liste des devis de pré-inscription (admin only)."""
    db = get_session()
    try:
        items = db.query(Devis).order_by(Devis.created_at.desc()).all()
        fams = {f.id: f for f in db.query(Family).all()}
        return [_serialize_devis(d, fams[d.family_id].name if d.family_id and d.family_id in fams else None) for d in items]
    finally:
        db.close()

@app.post("/api/devis")
def create_devis(data: DevisCreate, admin_user: User = Depends(get_admin_user)):
    """Crée un devis de pré-inscription (admin only)."""
    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        if data.family_name and not data.family_id:
            new_fam = Family(name=data.family_name.strip(), status="pending", contract_start_date=None,
                             hourly_rate=0, maintenance_fee=0, payment_mode=None, payment_delay_days=None,
                             absence_policy="", workspace_id=workspace.id)
            db.add(new_fam)
            db.commit()
            db.refresh(new_fam)
            data.family_id = new_fam.id
        if data.family_id:
            fam = db.query(Family).filter(Family.id == data.family_id).first()
            if not fam:
                raise HTTPException(status_code=404, detail="Famille introuvable")
        devis = Devis(
            workspace_id=workspace.id,
            family_id=data.family_id,
            enfant_prenom=data.enfant_prenom or "",
            enfant_naissance=_parse_date_optional(data.enfant_naissance),
            enfant_handicap=data.enfant_handicap,
            parent_isole=data.parent_isole,
            statut=data.statut if data.statut in DEVIS_STATUTS else "contact",
            date_premier_contact=_parse_date_optional(data.date_premier_contact),
            date_entretien=_parse_date_optional(data.date_entretien),
            date_envoi_devis=_parse_date_optional(data.date_envoi_devis),
            date_reponse_parents=_parse_date_optional(data.date_reponse_parents),
            nb_heures_semaine=data.nb_heures_semaine or 0,
            nb_jours_semaine=data.nb_jours_semaine or 0,
            tarif_horaire_cents=data.tarif_horaire_cents or 0,
            entretien_jour_cents=data.entretien_jour_cents or 0,
            repas_jour_cents=data.repas_jour_cents or 0,
            revenu_caf_mensuel_cents=data.revenu_caf_mensuel_cents,
            revenu_fiscal_n2_cents=data.revenu_fiscal_n2_cents,
            nb_enfants_charge=max(1, data.nb_enfants_charge or 1),
            notes=data.notes or "",
        )
        if data.family_id:
            fam = db.query(Family).filter(Family.id == data.family_id).first()
            _sync_family_from_devis(fam, devis, db=db)
        _apply_devis_amounts(devis, _cmg_bareme(workspace), garde_alternée=bool(fam.garde_alternée) if fam else False)
        db.add(devis)
        db.commit()
        db.refresh(devis)
        if data.family_id and data.enfant_prenom and data.enfant_naissance:
            existing_children = db.query(Child).filter(Child.family_id == data.family_id).count()
            birth = _parse_date_optional(data.enfant_naissance)
            if birth and existing_children == 0:
                new_child = Child(
                    family_id=data.family_id,
                    first_name=data.enfant_prenom.strip(),
                    last_name="",
                    birth_date=birth,
                    situation_handicap=data.enfant_handicap,
                    is_active=True
                )
                db.add(new_child)
                db.commit()
        fams = {f.id: f for f in db.query(Family).all()}
        return _serialize_devis(devis, fams[devis.family_id].name if devis.family_id else None)
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.patch("/api/devis/{devis_id}")
def update_devis(devis_id: str, data: DevisUpdate, admin_user: User = Depends(get_admin_user)):
    """Met à jour un devis (statuts, dates, hypothèses) (admin only)."""
    db = get_session()
    try:
        devis = db.query(Devis).filter(Devis.id == devis_id).first()
        if not devis:
            raise HTTPException(status_code=404, detail="Devis introuvable")
        if data.family_id is not None:
            fam = db.query(Family).filter(Family.id == data.family_id).first()
            if not fam:
                raise HTTPException(status_code=404, detail="Famille introuvable")
            devis.family_id = data.family_id
        if data.enfant_prenom is not None:
            devis.enfant_prenom = data.enfant_prenom
        if data.enfant_naissance is not None:
            devis.enfant_naissance = _parse_date_optional(data.enfant_naissance)
        if data.enfant_handicap is not None:
            devis.enfant_handicap = data.enfant_handicap
        for field in ("nb_heures_semaine", "nb_jours_semaine", "tarif_horaire_cents",
                      "entretien_jour_cents", "repas_jour_cents", "nb_enfants_charge"):
            if getattr(data, field) is not None:
                setattr(devis, field, getattr(data, field))
        if data.revenu_caf_mensuel_cents is not None:
            devis.revenu_caf_mensuel_cents = data.revenu_caf_mensuel_cents
        if data.revenu_fiscal_n2_cents is not None:
            devis.revenu_fiscal_n2_cents = data.revenu_fiscal_n2_cents
        if data.notes is not None:
            devis.notes = data.notes
        if data.statut is not None:
            if data.statut not in DEVIS_STATUTS:
                raise HTTPException(status_code=400, detail="Statut invalide")
            devis.statut = data.statut
            if devis.family_id and data.statut == "accord":
                fam_accord = db.query(Family).filter(Family.id == devis.family_id).first()
                if fam_accord and fam_accord.status in ("pending", "draft"):
                    # Au passage à "accord" : la famille reste en pending/draft.
                    # L'activation automatique se fera lorsque contract_start_date
                    # sera atteinte (cf. _auto_update_family_status).
                    if not fam_accord.contract_start_date and devis.enfant_naissance:
                        fam_accord.contract_start_date = datetime.date.today()
        for field in ("date_premier_contact", "date_entretien", "date_envoi_devis", "date_reponse_parents"):
            value = getattr(data, field)
            if value is not None:
                setattr(devis, field, _parse_date_optional(value))
        if devis.nb_enfants_charge < 1:
            devis.nb_enfants_charge = 1
        workspace = db.query(Workspace).first()
        _fam = db.query(Family).filter(Family.id == devis.family_id).first() if devis.family_id else None
        _apply_devis_amounts(devis, _cmg_bareme(workspace), garde_alternée=bool(_fam.garde_alternée) if _fam else False)
        # Resynchroniser la famille avec les nouvelles valeurs tarifaires du devis
        if devis.family_id:
            _sync_family_from_devis(_fam, devis, db=db)
        db.commit()
        _fname = None
        if devis.family_id:
            _f = db.query(Family).filter(Family.id == devis.family_id).first()
            _fname = _f.name if _f else None
        return _serialize_devis(devis, _fname)
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.delete("/api/devis/{devis_id}")
def delete_devis(devis_id: str, admin_user: User = Depends(get_admin_user)):
    """Supprime un devis (admin only)."""
    db = get_session()
    try:
        devis = db.query(Devis).filter(Devis.id == devis_id).first()
        if not devis:
            raise HTTPException(status_code=404, detail="Devis introuvable")
        db.delete(devis)
        db.commit()
        return {"status": "success"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.get("/api/devis/{devis_id}/pdf")
def devis_pdf(devis_id: str, admin_user: User = Depends(get_admin_user)):
    """Export PDF d'un devis (admin only)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    import io

    db = get_session()
    try:
        devis = db.query(Devis).filter(Devis.id == devis_id).first()
        if not devis:
            raise HTTPException(status_code=404, detail="Devis introuvable")
        workspace = db.query(Workspace).first()
        tool_name = (workspace.tool_name if workspace and workspace.tool_name else "Mon outil d'accueil")
        family_name = ""
        if devis.family_id:
            fam = db.query(Family).filter(Family.id == devis.family_id).first()
            family_name = fam.name if fam else ""

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=20 * 2.83, leftMargin=20 * 2.83,
                                topMargin=20 * 2.83, bottomMargin=20 * 2.83)
        styles = getSampleStyleSheet()
        elements = []

        elements.append(Paragraph(f"{tool_name} - Devis", styles["Title"]))
        elements.append(Spacer(1, 10))
        elements.append(Paragraph(f"Famille : {family_name}", styles["Heading3"]))
        elements.append(Paragraph(f"Enfant : {devis.enfant_prenom or '—'}", styles["BodyText"]))
        if devis.enfant_naissance:
            elements.append(Paragraph(f"Date de naissance : {devis.enfant_naissance}", styles["BodyText"]))
        if devis.enfant_handicap:
            elements.append(Paragraph("Situation de handicap : Oui", styles["BodyText"]))
        elements.append(Paragraph(f"Statut : {devis.statut}", styles["BodyText"]))
        elements.append(Spacer(1, 12))

        data_rows = [
            ["Hypothèse", "Valeur"],
            ["Heures / semaine", f"{devis.nb_heures_semaine} h"],
            ["Jours / semaine", f"{devis.nb_jours_semaine} j"],
            ["Taux horaire", f"{(devis.tarif_horaire_cents / 100):.2f} €/h"],
            ["Entretien / jour", f"{(devis.entretien_jour_cents / 100):.2f} €/j"],
            ["Repas / jour", f"{(devis.repas_jour_cents / 100):.2f} €/j"],
        ]
        if devis.revenu_caf_mensuel_cents is not None:
            if devis.revenu_fiscal_n2_cents is not None:
                data_rows.append(["Revenu fiscal N-2", f"{(devis.revenu_fiscal_n2_cents / 100):.2f} €/an"])
            data_rows.append(["Revenu fiscal N-2 ÷ 12", f"{(devis.revenu_caf_mensuel_cents / 100):.2f} €/mois"])
        data_rows.append(["Enfants à charge", f"{devis.nb_enfants_charge}"])

        table = Table(data_rows, colWidths=[150, 150])
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e7ff")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]))
        elements.append(table)
        elements.append(Spacer(1, 14))

        elements.append(Paragraph("Résultat du calcul", styles["Heading3"]))
        result_rows = [
            ["Poste", "Montant"],
            ["Heures mensuelles", f"{(devis.nb_heures_semaine * 52 / 12):.1f} h"],
        ]
        if devis.montant_mensuel_cents is not None:
            result_rows.append(["Montant mensuel", f"{(devis.montant_mensuel_cents / 100):.2f} €"])
        if devis.cmg_estime_cents is not None:
            result_rows.append(["CMG estimé", f"{(devis.cmg_estime_cents / 100):.2f} €"])
        if devis.participation_cents is not None:
            result_rows.append(["Participation famille", f"{(devis.participation_cents / 100):.2f} €"])
        if devis.reste_a_charge_cents is not None:
            result_rows.append(["Reste à charge", f"{(devis.reste_a_charge_cents / 100):.2f} €"])
        if getattr(devis, 'credit_impot_cents', None) is not None:
            result_rows.append(["Crédit d'impôt (50%)", f"{(devis.credit_impot_cents / 100):.2f} €"])

        rtable = Table(result_rows, colWidths=[150, 150])
        rtable.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dcfce7")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ]))
        elements.append(rtable)

        if devis.notes:
            elements.append(Spacer(1, 14))
            elements.append(Paragraph(f"Notes : {devis.notes}", styles["BodyText"]))

        doc.build(elements)
        pdf_bytes = buffer.getvalue()
        buffer.close()

        filename = f"devis_{(devis.enfant_prenom or 'enfant').replace(' ', '_')}_{family_name.replace(' ', '_')}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )
    finally:
        db.close()

# ============================================================================
# BARàME CMG AUTO-FETCH + API URSSAF + BULLETIN MENSUEL
# ============================================================================

_CMG_BAREME_CACHE = {"bareme": None, "fetched_at": None}

@app.get("/api/cmg-bareme")
def get_cmg_bareme(admin_user: User = Depends(get_admin_user)):
    """Barème CMG actif : année en cours depuis le workspace."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        year = datetime.date.today().year
        bareme = _cmg_bareme(ws, year) if ws else dict(DEFAULT_CMG_BAREME)
        return {"bareme": bareme, "source": "workspace", "year": year}
    finally:
        db.close()

@app.get("/api/cmg-bareme/history")
def get_cmg_bareme_history(admin_user: User = Depends(get_admin_user)):
    """Historique complet des baremes CMG stockés."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        history = _cmg_bareme_history(ws) if ws else {}
        # Enrichir avec les valeurs builtin pour les années connues
        for y, defaults in CMG_BAREME_HISTORY.items():
            if y not in history:
                history[y] = dict(defaults)
        return {"history": history}
    finally:
        db.close()

@app.post("/api/simulate-cout-employeur")
def simulate_cout_employeur(data: dict, admin_user: User = Depends(get_admin_user)):
    """Proxy vers l'API mon-entreprise.urssaf.fr pour calculer le coût employeur.
    Body: {"salaire_brut_euros_mois": 2000, "type_contrat": "CDI"}"""
    try:
        salaire = data.get("salaire_brut_euros_mois", 2000)
        type_contrat = data.get("type_contrat", "CDI")
        payload = json.dumps({
            "situation": {
                "salarié . contrat . salaire brut": {"valeur": salaire, "unité": "€/mois"},
                "salarié . contrat": f"'{type_contrat}'"
            },
            "expressions": [
                "salarié . coût total employeur",
                "salarié . rémunération . net . à payer avant impôt",
                "salarié . cotisations . employeur",
                "salarié . cotisations . salarié"
            ]
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://mon-entreprise.urssaf.fr/api/v1/evaluate",
            data=payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read().decode("utf-8"))
        expressions = ["coût_total_employeur", "net_avant_impôt", "cotisations_employeur", "cotisations_salarié"]
        output = {}
        if "evaluate" in result:
            for i, item in enumerate(result["evaluate"]):
                if i < len(expressions):
                    output[expressions[i]] = round(item.get("nodeValue", 0), 2)
        output["salaire_brut_mensuel"] = salaire
        output["annee"] = datetime.date.today().year
        output["source"] = "mon-entreprise.urssaf.fr"
        return output
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Erreur API URSSAF : {str(e)}")

@app.get("/api/reports/monthly/{year}/{month}/{family_id}/bulletin")
def get_monthly_bulletin(year: int, month: int, family_id: str, current_user: User = Depends(get_current_user)):
    """Bulletin mensuel complet pour une famille : pointages + finances + CMG + reste à charge.
    Données nécessaires pour la déclaration Pajemploi."""
    db = get_session()
    try:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        if current_user.role == "parent" and current_user.family_id != family_id:
            raise HTTPException(status_code=403, detail="Accès refusé : vous ne pouvez consulter ou modifier que les données de votre propre famille. Vérifiez le compte utilisé.")
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        start_date = datetime.date(year, month, 1)
        end_date = _month_end(year, month)
        tariff = _current_tariff(family, today=datetime.date(year, month, 15))
        workspace = db.query(Workspace).first()
        hourly_rate = (tariff.hourly_rate if tariff else family.hourly_rate) or 0
        maintenance_default = (tariff.maintenance_fee if tariff else family.maintenance_fee) or 0
        meal_fee = _real_meal_fee(tariff)  # bulletin = vraies valeurs famille, pas le défaut workspace
        bareme_entretien = _entretien_bareme(workspace)
        bareme_cmg = _cmg_bareme(workspace)
        children_data = []
        total_billed_hours = 0.0
        total_real_hours = 0.0
        total_revenue_cents = 0
        total_entretien_cents = 0
        total_surtaxe_cents = 0
        total_meals_cents = 0
        total_days_present = 0
        total_absence_days = 0
        total_absence_billed_hours = 0.0
        for child in family.children:
            if not child.is_active:
                continue
            attendances = db.query(Attendance).filter(and_(
                Attendance.child_id == child.id,
                Attendance.date >= start_date,
                Attendance.date <= end_date
            )).order_by(Attendance.date).all()
            child_real = 0.0
            child_billed = 0.0
            child_revenue = 0
            child_entretien = 0
            child_surtaxe = 0
            child_meals = 0
            child_days_present = 0
            child_absence_days = 0
            child_absence_billed = 0.0
            days_detail = []
            for att in attendances:
                if att.absence_reason:
                    child_absence_days += 1
                    h = att.absence_billed_hours or 0
                    child_absence_billed += h
                    child_billed += h
                    days_detail.append({
                        "date": att.date.isoformat(),
                        "check_in": None,
                        "check_out": None,
                        "absence": att.absence_reason,
                        "hours": round(h, 2),
                        "billed_hours": round(h, 2)
                    })
                    continue
                hours = _real_hours_of(att)
                if hours <= 0 and not att.check_in:
                    continue
                child_real += hours
                child_billed += hours
                child_days_present += 1
                if att.maintenance_fee_cents is not None:
                    maintenance = att.maintenance_fee_cents
                else:
                    maintenance, surtaxe = _entretien_for_hours(bareme_entretien, hours, maintenance_default)
                    child_surtaxe += surtaxe
                child_entretien += maintenance
                child_meals += meal_fee
                days_detail.append({
                    "date": att.date.isoformat(),
                    "check_in": att.check_in,
                    "check_out": att.check_out,
                    "absence": None,
                    "hours": round(hours, 2),
                    "billed_hours": round(hours, 2)
                })
            child_revenue = round(child_billed * hourly_rate)
            child_hours_week = _child_weekly_plan(child)[0]
            children_data.append({
                "child_id": child.id,
                "child_name": f"{child.first_name} {child.last_name}",
                "real_hours": round(child_real, 2),
                "billed_hours": round(child_billed, 2),
                "revenue_cents": child_revenue,
                "entretien_cents": child_entretien,
                "surtaxe_cents": child_surtaxe,
                "meals_cents": child_meals,
                "days_present": child_days_present,
                "absence_days": child_absence_days,
                "absence_billed_hours": round(child_absence_billed, 2),
                "days": days_detail,
                "declaration": {
                    "salaire_net": round((child_revenue + child_surtaxe) / 100, 2),
                    "heures_travaillees": round(child_billed, 1),
                    "heures_complementaires": round(max(0, child_billed - child_hours_week * 4), 1),
                    "indemnites_entretien": round(child_entretien / 100, 2),
                    "frais_repas": round(child_meals / 100, 2),
                    "montant_total": round((child_revenue + child_entretien + child_meals + child_surtaxe) / 100, 2),
                    "date_debut": start_date.isoformat(),
                    "date_fin": end_date.isoformat()
                }
            })
            total_real_hours += child_real
            total_billed_hours += child_billed
            total_revenue_cents += child_revenue
            total_entretien_cents += child_entretien
            total_surtaxe_cents += child_surtaxe
            total_meals_cents += child_meals
            total_days_present += child_days_present
            total_absence_days += child_absence_days
            total_absence_billed_hours += child_absence_billed
        total_montant_cents = total_revenue_cents + total_entretien_cents + total_meals_cents
        heures_mensuelles = total_billed_hours
        revenu = family.revenus_caf_mensuel_cents
        nb_enfants = len([c for c in family.children if c.is_active])
        age_mois, nb_handicap = _cmg_age_handicap(family.children)
        cmg, participation = _compute_cmg(total_montant_cents, max(heures_mensuelles, 1),
                                          revenu, nb_enfants, bareme_cmg,
                                          age_mois_moyen=age_mois, nb_enfants_handicap=nb_handicap,
                                          parent_isole=family.parent_isole)
        reste_a_charge = (total_montant_cents - cmg) if cmg is not None else None
        credit_impot = (round(reste_a_charge * 0.5)) if reste_a_charge is not None else None
        if getattr(family, 'garde_alternée', False) and credit_impot is not None:
            credit_impot = round(credit_impot / 2)
        indirect = _indirect_of_period(db, family, start_date, end_date)
        indirect_total = sum(ic.amount_cents or 0 for ic in indirect)
        payment = db.query(FamilyPayment).filter(and_(
            FamilyPayment.family_id == family.id,
            FamilyPayment.year == year,
            FamilyPayment.month == month
        )).first()
        hours_week, days_week = _family_weekly_plan(family)
        return {
            "family_id": family.id,
            "family_name": family.name,
            "period": f"{month:02d}/{year}",
            "year": year,
            "month": month,
            "contract": {
                "hourly_rate_cents": hourly_rate,
                "maintenance_fee_cents": maintenance_default,
                "meal_fee_cents": meal_fee,
                "tariff_start_date": tariff.start_date.isoformat() if tariff and tariff.start_date else None
            },
            "summary": {
                "total_real_hours": round(total_real_hours, 2),
                "total_billed_hours": round(total_billed_hours, 2),
                "total_days_present": total_days_present,
                "total_absence_days": total_absence_days,
                "total_absence_billed_hours": round(total_absence_billed_hours, 2),
                "revenue_cents": total_revenue_cents,
                "entretien_cents": total_entretien_cents,
                "surtaxe_cents": total_surtaxe_cents,
                "meals_cents": total_meals_cents,
                "montant_total_cents": total_montant_cents,
                "indirect_cents": indirect_total,
                "with_cmg_cents": reste_a_charge,
                "cmg_estime_cents": cmg,
                "credit_impot_cents": credit_impot,
                "participation_cents": participation
            },
            "cmg_bareme": bareme_cmg,
            "payment_status": {
                "status": payment.status if payment else "impayé",
                "payment_date": payment.payment_date if payment else None,
                "comment": payment.comment if payment else None
            },
            "children": children_data,
            "declaration_hint": {
                "salaire_net": round((total_revenue_cents + total_surtaxe_cents) / 100, 2),
                "heures_travaillees": round(total_billed_hours, 1),
                "heures_complementaires": round(max(0, total_billed_hours - hours_week * 4), 1),
                "indemnites_entretien": round(total_entretien_cents / 100, 2),
                "frais_repas": round(total_meals_cents / 100, 2),
                "frais_indirects": round(indirect_total / 100, 2),
                "penalites_absences": round(total_surtaxe_cents / 100, 2),
                "montant_total": round((total_montant_cents + indirect_total + total_surtaxe_cents) / 100, 2),
                "date_debut": start_date.isoformat(),
                "date_fin": end_date.isoformat()
            }
        }
    finally:
        db.close()

# ============================================================================
# ENFANTS & PLANNINGS
# ============================================================================

@app.get("/api/children")
def list_children(current_user: User = Depends(get_current_user)):
    """Liste les enfants (admin) ou uniquement ceux de la famille du parent."""
    db = get_session()
    today = datetime.date.today()
    try:
        if current_user.role == "admin":
            children = db.query(Child).filter(Child.is_active == True).all()
        else:
            family = db.query(Family).filter(Family.id == current_user.family_id).first()
            children = [c for c in family.children if c.is_active] if family else []

        result = []
        for child in children:
            attendance = db.query(Attendance).filter(
                Attendance.child_id == child.id,
                Attendance.date == today
            ).first()
            day_of_week = today.isoweekday()
            schedule = db.query(Schedule).filter(
                Schedule.child_id == child.id,
                Schedule.day_of_week == day_of_week
            ).first()
            result.append({
                "id": child.id,
                "family_id": child.family_id,
                "family_name": child.family.name if child.family else "Sans famille",
                "contract_start_date": child.family.contract_start_date.isoformat() if child.family and child.family.contract_start_date else None,
                "contract_end_date": child.family.contract_end_date.isoformat() if child.family and child.family.contract_end_date else None,
                "first_name": child.first_name,
                "last_name": child.last_name,
                "birth_date": child.birth_date.isoformat(),
                "situation_handicap": getattr(child, 'situation_handicap', False),
                "allergies": child.allergies or [],
                "restrictions": child.restrictions or [],
                "preferences": child.preferences or [],
                "profile": child.profile or {},
                "is_active": child.is_active,
                "photo": child.photo,
                "weight_kg": getattr(child, 'weight_kg', None),
                "planned_hours": f"{schedule.planned_arrival} - {schedule.planned_departure}" if schedule else "Non planifié",
                "checked_in": attendance.check_in if attendance else None,
                "checked_out": attendance.check_out if attendance else None,
                "absence_reason": attendance.absence_reason if attendance else None,
                "absence_billed_hours": (attendance.absence_billed_hours or 0) if attendance else 0
            })
        return result
    finally:
        db.close()

@app.post("/api/children")
def create_child(child_data: ChildCreate, admin_user: User = Depends(get_admin_user)):
    """Crée un enfant + planning type (admin only)."""
    db = get_session()
    try:
        birth_date = datetime.datetime.strptime(child_data.birth_date, "%Y-%m-%d").date()
        new_child = Child(
            family_id=child_data.family_id,
            first_name=child_data.first_name.strip() if child_data.first_name else None,
            last_name=child_data.last_name.strip() if child_data.last_name else None,
            birth_date=birth_date,
            situation_handicap=child_data.situation_handicap,
            allergies=child_data.allergies,
            restrictions=child_data.restrictions,
            preferences=child_data.preferences,
            profile=child_data.profile or {},
            photo=child_data.photo,
            is_active=True
        )
        db.add(new_child)
        db.commit()
        db.refresh(new_child)
        for day in range(1, 6):
            db.add(Schedule(child_id=new_child.id, day_of_week=day, planned_arrival="08:30", planned_departure="17:30"))
        db.commit()
        return {"status": "success", "child_id": new_child.id}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.patch("/api/children/{child_id}")
def update_child(child_id: str, data: ChildUpdate, admin_user: User = Depends(get_admin_user)):
    """Modifie la fiche enfant : profil, contrat, planning (admin only)."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == child_id).first()
        if not child:
            raise HTTPException(status_code=404, detail="Enfant introuvable")
        if data.first_name is not None:
            if not data.first_name.strip():
                raise HTTPException(status_code=400, detail="Prénom requis")
            child.first_name = data.first_name.strip()
        if data.last_name is not None:
            child.last_name = data.last_name.strip() or None
        if data.birth_date is not None:
            try:
                child.birth_date = datetime.datetime.strptime(data.birth_date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date de naissance invalide (format YYYY-MM-DD)")
        if data.allergies is not None:
            child.allergies = data.allergies
        if data.restrictions is not None:
            child.restrictions = data.restrictions
        if data.preferences is not None:
            child.preferences = data.preferences
        if data.profile is not None:
            child.profile = data.profile or {}
        if data.photo is not None:
            child.photo = data.photo or None
        if data.situation_handicap is not None:
            child.situation_handicap = data.situation_handicap
        if data.weight_kg is not None:
            child.weight_kg = data.weight_kg
        if data.is_active is not None:
            child.is_active = data.is_active
        if data.hourly_rate is not None or data.maintenance_fee is not None or data.meal_fee is not None:
            tariff = (
                db.query(ChildTariff)
                .filter(ChildTariff.child_id == child.id)
                .order_by(ChildTariff.start_date.desc())
                .first()
            )
            if tariff:
                if data.hourly_rate is not None:
                    tariff.hourly_rate = data.hourly_rate
                if data.maintenance_fee is not None:
                    tariff.maintenance_fee = data.maintenance_fee
                if data.meal_fee is not None:
                    tariff.meal_fee = data.meal_fee
            else:
                tariff = ChildTariff(
                    child_id=child.id,
                    start_date=datetime.date.today(),
                    hourly_rate=data.hourly_rate or 0,
                    maintenance_fee=data.maintenance_fee or 0,
                    meal_fee=data.meal_fee,
                )
                db.add(tariff)
        if data.work_weeks is not None:
            child.work_weeks = data.work_weeks if data.work_weeks > 0 else None
        if data.weekly_schedule is not None:
            child.weekly_schedule = data.weekly_schedule or None
        db.commit()
        return {"status": "success", "child_id": child.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.get("/api/schedules/{child_id}")
def get_child_schedule(child_id: str, current_user: User = Depends(get_current_user)):
    """Planning d'un enfant (le parent ne voit que ses propres enfants)."""
    db = get_session()
    try:
        ensure_parent_owns_child(db, current_user, child_id)
        schedules = db.query(Schedule).filter(Schedule.child_id == child_id).order_by(Schedule.day_of_week).all()
        return [{"day_of_week": s.day_of_week, "planned_arrival": s.planned_arrival, "planned_departure": s.planned_departure} for s in schedules]
    finally:
        db.close()

@app.post("/api/schedules")
def update_child_schedule(data: ScheduleUpdate, admin_user: User = Depends(get_admin_user)):
    """Met à jour le planning d'un enfant (admin only)."""
    db = get_session()
    try:
        schedule = db.query(Schedule).filter(
            Schedule.child_id == data.child_id,
            Schedule.day_of_week == data.day_of_week
        ).first()
        if schedule:
            schedule.planned_arrival = data.planned_arrival
            schedule.planned_departure = data.planned_departure
        else:
            schedule = Schedule(
                child_id=data.child_id,
                day_of_week=data.day_of_week,
                planned_arrival=data.planned_arrival,
                planned_departure=data.planned_departure
            )
            db.add(schedule)
        db.commit()
        return {"status": "success"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

class ScheduleDelete(BaseModel):
    child_id: str
    day_of_week: int

@app.delete("/api/schedules")
def delete_child_schedule(data: ScheduleDelete, admin_user: User = Depends(get_admin_user)):
    """Supprime un jour de planning d'un enfant (admin only)."""
    db = get_session()
    try:
        schedule = db.query(Schedule).filter(
            Schedule.child_id == data.child_id,
            Schedule.day_of_week == data.day_of_week
        ).first()
        if schedule:
            db.delete(schedule)
            db.commit()
        return {"status": "success"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()


class ChildScheduleBatch(BaseModel):
    child_id: str
    schedule: dict  # {1: {"arrival":"08:30","departure":"17:30"}, ...}

@app.post("/api/children/{child_id}/schedule")
def set_child_schedule_batch(child_id: str, data: ChildScheduleBatch, admin_user: User = Depends(get_admin_user)):
    """Remplace le planning complet d'un enfant (7 jours, admin only)."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == child_id).first()
        if not child:
            raise HTTPException(status_code=404, detail="Enfant introuvable")
        db.query(Schedule).filter(Schedule.child_id == child.id).delete(synchronize_session=False)
        for day, hours in (data.schedule or {}).items():
            try:
                dow = int(day)
            except Exception:
                continue
            arr = (hours.get("arrival") or "").strip()
            dep = (hours.get("departure") or "").strip()
            if not arr or not dep:
                continue
            db.add(Schedule(child_id=child.id, day_of_week=dow, planned_arrival=arr, planned_departure=dep))
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

# ============================================================================
# CONTACTS AUTORISâS / URGENCE
# ============================================================================

class AuthorizedContactCreate(BaseModel):
    first_name: str = ""
    last_name: str = ""
    phone: Optional[str] = None
    relationship: Optional[str] = None
    notes: Optional[str] = None

class AuthorizedContactUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    relationship: Optional[str] = None
    notes: Optional[str] = None

@app.get("/api/children/{child_id}/contacts")
def list_authorized_contacts(child_id: str, current_user: User = Depends(get_current_user)):
    """Liste les contacts autorisés pour un enfant."""
    db = get_session()
    try:
        ensure_parent_owns_child(db, current_user, child_id)
        contacts = db.query(AuthorizedContact).filter(AuthorizedContact.child_id == child_id).all()
        return [{"id": c.id, "first_name": c.first_name, "last_name": c.last_name,
                 "phone": c.phone, "relationship": c.relationship, "notes": c.notes} for c in contacts]
    finally:
        db.close()


@app.get("/api/parent/weekly-news")
def get_parent_weekly_news(current_user: User = Depends(get_current_user)):
    """Nouveautés de la semaine courante vs semaine précédente pour le parent connecté."""
    db = get_session()
    try:
        today = datetime.date.today()
        week_year, week, _ = today.isocalendar()
        last_week_year, last_week = _add_weeks(week_year, week, -1)

        def iso_bounds(year, w):
            jan4 = datetime.date(year, 1, 4)
            start = jan4 + datetime.timedelta(days=((w - 1) * 7) - ((jan4.weekday() + 6) % 7))
            end = start + datetime.timedelta(days=6)
            return start, end

        this_start, this_end = iso_bounds(week_year, week)
        prev_start, prev_end = iso_bounds(last_week_year, last_week)

        news = []

        if current_user.family_id:
            family_id = current_user.family_id
            children = db.query(Child).filter(Child.family_id == family_id).all()
            child_ids = [c.id for c in children]

            # Menus cette semaine vs semaine dernière
            this_menus = db.query(WeeklyMenu).filter(WeeklyMenu.year == week_year, WeeklyMenu.week == week).count()
            prev_menus = db.query(WeeklyMenu).filter(WeeklyMenu.year == last_week_year, WeeklyMenu.week == last_week).count()
            if this_menus > prev_menus:
                news.append({"type": "menu", "label": f"{this_menus - prev_menus} nouveau(x) menu(s) cette semaine", "count": this_menus - prev_menus})

            # Présences cette semaine
            this_presences = db.query(Attendance).filter(Attendance.child_id.in_(child_ids), Attendance.date >= this_start, Attendance.date <= this_end, Attendance.check_in != None).count()
            prev_presences = db.query(Attendance).filter(Attendance.child_id.in_(child_ids), Attendance.date >= prev_start, Attendance.date <= prev_end, Attendance.check_in != None).count()
            if this_presences > prev_presences:
                news.append({"type": "presence", "label": f"{this_presences - prev_presences} nouveau(x) pointage(s) cette semaine", "count": this_presences - prev_presences})

            # Carnets cette semaine
            this_carnets = db.query(DailyLog).filter(DailyLog.child_id.in_(child_ids), DailyLog.date >= this_start, DailyLog.date <= this_end).count()
            prev_carnets = db.query(DailyLog).filter(DailyLog.child_id.in_(child_ids), DailyLog.date >= prev_start, DailyLog.date <= prev_end).count()
            if this_carnets > prev_carnets:
                news.append({"type": "carnet", "label": f"{this_carnets - prev_carnets} nouvelle(s) entrée(s) de carnet cette semaine", "count": this_carnets - prev_carnets})

        return {"week": f"{week_year}-S{week:02d}", "news": news}
    finally:
        db.close()


def _add_weeks(year, week, n):
    jan4 = datetime.date(year, 1, 4)
    start = jan4 + datetime.timedelta(days=((week - 1) * 7) - ((jan4.weekday() + 6) % 7))
    start += datetime.timedelta(weeks=n)
    new_year = start.year
    new_week = _iso_week(start)
    return new_year, new_week


def _iso_week(d):
    d4 = d - datetime.timedelta(days=d.weekday() - 3)
    return d4.isocalendar()[1]


@app.get("/api/parent/showcase")
def get_parent_showcase(current_user: User = Depends(get_current_user)):
    """Vitrine de l'assmat (lecture seule) : hero, missions, services, projet d'accueil.
    Accessible a tout utilisateur authentifie (admin comme parent).
    """
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        if not ws:
            return {
                "tool_name": "Mon outil d'accueil",
                "tool_initials": "MA",
                "slogan": None,
                "description": None,
                "horaires": None,
                "missions": [],
                "services": [],
                "pourquoi_moi": None,
                "hero_image": None,
                "projet_accueil_pdf": None,
            }
        return {
            "tool_name": ws.tool_name or "Mon outil d'accueil",
            "tool_initials": ws.tool_initials or "MA",
            "slogan": ws.showcase_slogan,
            "description": ws.showcase_description,
            "horaires": ws.showcase_horaires,
            "missions": ws.showcase_missions or [],
            "services": ws.showcase_services or [],
            "pourquoi_moi": ws.showcase_pourquoi_moi,
            "hero_image": ws.showcase_hero_image,
            "projet_accueil_pdf": ws.showcase_projet_accueil_pdf,
        }
    finally:
        db.close()


@app.post("/api/admin/showcase/projet-accueil")
async def upload_showcase_projet_accueil(file: UploadFile = File(...), admin_user: User = Depends(get_admin_user)):
    """Dépose le PDF du projet d'accueil dans le workspace.
    Remplace le fichier précédent si existant. Limite 10 Mo, type PDF uniquement.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="Fichier manquant")
    ct = (file.content_type or "").lower()
    if not ct.startswith("application/pdf") and not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Format attendu : PDF")
    content = await file.read()
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Taille maximale : 10 Mo")
    docs = _documents_dir() / "showcase"
    docs.mkdir(parents=True, exist_ok=True)
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        old = ws.showcase_projet_accueil_pdf if ws else None
        if old and old.startswith("showcase/"):
            try:
                (docs.parent / old).unlink()
            except FileNotFoundError:
                pass
        stored = "showcase/" + datetime.datetime.utcnow().strftime("%Y%m%d%H%M%S") + "_" + get_uuid() + ".pdf"
        (docs.parent / stored).write_bytes(content)
        if ws:
            ws.showcase_projet_accueil_pdf = stored
            db.commit()
        return {"status": "success", "filename": file.filename, "stored_name": stored}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()


@app.get("/api/parent/showcase/projet-accueil")
def get_parent_showcase_projet_accueil(current_user: User = Depends(get_current_user)):
    """Visualisation du projet d'accueil (PDF déposé dans le dossier documents du workspace).
    Lecture seule : accessible à tout utilisateur authentifié (admin comme parent).
    Prend aussi en charge une chaîne de type data URI (inline) si elle est stockée directement.
    """
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        value = (ws.showcase_projet_accueil_pdf if ws else None) or ""
        value = value.strip()
        if not value:
            raise HTTPException(status_code=404, detail="Projet d'accueil non configuré")
        # Cas 1 : data URI inline (base64) stockée directement
        if value.startswith("data:"):
            try:
                header, _, b64 = value.partition(",")
                import base64
                content = base64.b64decode(b64)
                media_type = "application/pdf" if "pdf" in header.lower() else header.split(";")[0].replace("data:", "")
                return Response(content=content, media_type=media_type)
            except Exception:
                raise HTTPException(status_code=400, detail="Projet d'accueil invalide (data URI)")
        # Cas 2 : nom de fichier déposé dans le dossier documents du workspace
        from pathlib import Path
        docs_dir = _documents_dir()
        name = value.replace("\\", "/").split("/")[-1]
        if ".." in name or "/" in name or "\\" in name:
            raise HTTPException(status_code=400, detail="Nom de fichier invalide")
        path = (docs_dir / name).resolve()
        try:
            path.relative_to(docs_dir.resolve())
        except ValueError:
            raise HTTPException(status_code=400, detail="Chemin invalide")
        if not path.exists():
            raise HTTPException(status_code=404, detail="Fichier du projet d'accueil introuvable sur le disque")
        from fastapi.responses import FileResponse
        return FileResponse(str(path), filename=path.name, media_type="application/pdf")
    finally:
        db.close()


@app.get("/api/parent/themes")
def get_parent_themes(current_user: User = Depends(get_current_user)):
    """Themes actifs (periode couvrante ou a venir) en lecture seule.
    Pas d'admin-only : un parent peut voir les themes mis en avant par l'assmat.
    """
    db = get_session()
    try:
        today = datetime.date.today()
        today_iso = today.isocalendar()
        all_themes = db.query(Theme).order_by(Theme.created_at.desc()).all()
        # Ne renvoyer que les themes en cours ou a venir (calcule depuis les GeneralActivity
        # issues d'un apply : un theme est "actif" si au moins une de ses GA est dans la
        # semaine ISO courante ou dans une semaine ISO future).
        result = []
        for t in all_themes:
            instances = t.applied_instances or []
            if not instances:
                continue  # theme sans planning = sauvegarde sans apply
            active = False
            for ga in instances:
                if not ga.start_date:
                    continue
                ga_iso = ga.start_date.isocalendar()
                # Actif si la semaine ISO de l'occurrence est >= semaine ISO courante
                if (ga_iso[0], ga_iso[1]) >= (today_iso[0], today_iso[1]):
                    active = True
                    break
            if not active:
                continue
            result.append(_theme_payload(t))
        return {"themes": result}
    finally:
        db.close()


@app.get("/api/parent/agenda")
def get_parent_agenda(weeks: int = 6, current_user: User = Depends(get_current_user)):
    """Calendrier a venir (lecture seule) : menus + activites sur les N prochaines semaines ISO.
    Seules les semaines a partir de la semaine courante sont renvoyees.
    """
    db = get_session()
    try:
        weeks = max(1, min(weeks, 12))  # 1..12 semaines
        today = datetime.date.today()
        year, week, _ = today.isocalendar()
        # Liste des semaines a venir
        week_list = [(year, week)]
        for _ in range(weeks - 1):
            y, w = week_list[-1]
            ny, nw = _add_weeks(y, w, 1)
            week_list.append((ny, nw))

        result = {"weeks": [], "from": None, "to": None}

        for y, w in week_list:
            menu = db.query(WeeklyMenu).filter(WeeklyMenu.year == y, WeeklyMenu.week == w).first()
            entries = menu.entries if menu else []
            # Activites generales (theme_id != NULL ou generiques) sur la semaine
            monday = datetime.date.fromisocalendar(y, w, 1)
            sunday = monday + datetime.timedelta(days=6)
            activities = db.query(GeneralActivity).filter(
                GeneralActivity.start_date <= sunday,
                GeneralActivity.end_date >= monday,
            ).all()
            # Themes lies a ces activites
            theme_ids = {a.theme_id for a in activities if a.theme_id}
            themes = db.query(Theme).filter(Theme.id.in_(theme_ids)).all() if theme_ids else []

            result["weeks"].append({
                "year": y,
                "week": w,
                "monday": monday.isoformat(),
                "sunday": sunday.isoformat(),
                "menu": {
                    "entries": [{
                        "day_of_week": e.get("day_of_week"),
                        "meals": [{
                            "type": m.get("type"),
                            "name": m.get("name"),
                            "dishes": m.get("dishes", []),
                        } for m in (e.get("meals") or [])],
                    } for e in entries],
                } if menu else None,
                "activities": [{
                    "id": a.id,
                    "start_date": a.start_date.isoformat(),
                    "end_date": a.end_date.isoformat(),
                    "title": a.title,
                    "theme_id": a.theme_id,
                } for a in activities],
                "themes": [{
                    "id": t.id,
                    "name": t.name,
                    "color": t.color,
                    "description": t.description,
                } for t in themes],
            })

        if result["weeks"]:
            result["from"] = result["weeks"][0]["monday"]
            result["to"] = result["weeks"][-1]["sunday"]
        return result
    finally:
        db.close()


@app.get("/api/parent/agenda-month")
def get_parent_agenda_month(year: int, month: int, family_id: Optional[str] = None,
                            current_user: User = Depends(get_current_user)):
    """Calendrier mensuel pour les parents : copie lisible du calendrier global admin.
    Pour la famille du parent (ou family_id si admin) renvoie, jour par jour :
    - les thèmes positionnés (nom, couleur, description)
    - les activités générales et les activités prévues pour la famille
    - les menus du jour (partagés entre tous les enfants accueillis)
    - le nombre de présents pour la famille et les jours fériés.
    Lecture seule, accessible à tout utilisateur authentifié."""
    db = get_session()
    try:
        if current_user.role == 'admin' and family_id:
            fid = family_id
        else:
            fid = current_user.family_id
        if not fid:
            raise HTTPException(status_code=404, detail="Aucune famille associée au compte")
        fam = db.query(Family).filter(Family.id == fid).first()
        if not fam:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        children = db.query(Child).filter(Child.family_id == fid, Child.is_active == True).all()
        child_ids = [c.id for c in children]
        start = datetime.date(year, month, 1)
        nxt = datetime.date(year + 1, 1, 1) if month == 12 else datetime.date(year, month + 1, 1)
        end = nxt - datetime.timedelta(days=1)

        # Présence des enfants de la famille
        att_by_day = defaultdict(int)
        if child_ids:
            atts = db.query(Attendance).filter(
                Attendance.child_id.in_(child_ids),
                Attendance.date >= start, Attendance.date <= end
            ).all()
            for a in atts:
                if a.check_in and a.check_out:
                    att_by_day[a.date] += 1

        # Activités générales (thèmes positionnés) dans le mois
        general_by_day = defaultdict(list)
        theme_map = {t.id: t for t in db.query(Theme).all()}
        for ga in db.query(GeneralActivity).filter(
                GeneralActivity.start_date <= end, GeneralActivity.end_date >= start).all():
            theme = theme_map.get(ga.theme_id) if ga.theme_id else None
            for d in _ga_occurrences(ga, start, end):
                general_by_day[d].append({
                    "title": ga.title,
                    "start_time": ga.start_time,
                    "end_time": ga.end_time,
                    "notes": ga.notes or "",
                    "theme_id": ga.theme_id,
                    "theme_name": theme.name if theme else None,
                    "theme_color": (theme.color if theme else None) or ga.color,
                    "theme_description": theme.description if theme else None,
                })

        # Activités prévues pour la famille
        plans_by_day = defaultdict(list)
        for p in db.query(ActivityPlan).filter(
                ActivityPlan.family_id == fid, ActivityPlan.date >= start, ActivityPlan.date <= end).all():
            plans_by_day[p.date].append({
                "description": p.description,
                "start_time": p.start_time,
                "end_time": p.end_time,
            })

        # Menus de la semaine (partagés) pour chaque jour du mois
        menus_by_day = defaultdict(list)
        weeks_of_month = set()
        day_it = start
        while day_it <= end:
            iso = day_it.isocalendar()
            weeks_of_month.add((iso[0], iso[1]))
            day_it += datetime.timedelta(days=1)
        for (wy, ww) in weeks_of_month:
            menu = db.query(WeeklyMenu).filter(WeeklyMenu.year == wy, WeeklyMenu.week == ww).first()
            if not menu:
                continue
            for e in menu.entries or []:
                if "recipe_ids" in e:
                    continue  # ancien format, non exploitable proprement ici
                day_dow = e.get("day_of_week")
                monday = datetime.date.fromisocalendar(wy, ww, 1)
                day_date = monday + datetime.timedelta(days=day_dow - 1)
                if not (start <= day_date <= end):
                    continue
                for meal in _normalize_menu_meals(db, e.get("meals", [])):
                    name = meal.get("name") or ""
                    if not name:
                        continue
                    menus_by_day[day_date].append({"type": meal.get("type", ""), "name": name})

        # Numéro de la semaine ISO pour chaque jour (gouttière du calendrier)
        days = []
        day_it = start
        while day_it <= end:
            iso = day_it.isocalendar()
            days.append({
                "date": day_it.isoformat(),
                "iso_week": iso[1],
                "holiday": bool(est_ferie(day_it)),
                "present_count": att_by_day.get(day_it, 0),
                "themes": [],
                "activities": [],
                "menus": menus_by_day.get(day_it, []),
            })
            day_it += datetime.timedelta(days=1)

        # Agréger les thèmes par jour (nom unique + couleur + description)
        seen_themes_by_day = defaultdict(dict)
        for d, events in general_by_day.items():
            for ev in events:
                if ev.get("theme_name"):
                    seen_themes_by_day[d].setdefault(ev["theme_name"], {
                        "name": ev["theme_name"],
                        "color": ev.get("theme_color") or "#8b5cf6",
                        "description": ev.get("theme_description") or "",
                    })
        by_date = {day["date"]: i for i, day in enumerate(days)}
        for d, themes in seen_themes_by_day.items():
            idx = by_date.get(d.isoformat())
            if idx is not None:
                days[idx]["themes"] = list(themes.values())

        # Activités (générales + famille) par jour avec ordre stable
        for d, events in general_by_day.items():
            idx = by_date.get(d.isoformat())
            if idx is None:
                continue
            for ev in events:
                days[idx]["activities"].append({
                    "title": ev["title"],
                    "start_time": ev["start_time"],
                    "end_time": ev["end_time"],
                    "notes": ev["notes"],
                    "kind": "general",
                })
        for d, plans in plans_by_day.items():
            idx = by_date.get(d.isoformat())
            if idx is None:
                continue
            for p in plans:
                days[idx]["activities"].append({
                    "title": p["description"],
                    "start_time": p["start_time"],
                    "end_time": p["end_time"],
                    "notes": "",
                    "kind": "family",
                })

        return {"year": year, "month": month, "family_id": fid, "days": days}
    finally:
        db.close()


@app.post("/api/children/{child_id}/contacts")
def create_authorized_contact(child_id: str, data: AuthorizedContactCreate, admin_user: User = Depends(get_admin_user)):
    """Ajoute un contact autorisé (admin only)."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == child_id).first()
        if not child:
            raise HTTPException(status_code=404, detail="Enfant introuvable")
        family = db.query(Family).filter(Family.id == child.family_id).first()
        workspace_id = family.workspace_id if family else None
        contact = AuthorizedContact(
            workspace_id=workspace_id,
            child_id=child_id,
            first_name=data.first_name,
            last_name=data.last_name,
            phone=data.phone,
            relationship=data.relationship,
            notes=data.notes
        )
        db.add(contact)
        db.commit()
        return {"id": contact.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.patch("/api/contacts/{contact_id}")
def update_authorized_contact(contact_id: str, data: AuthorizedContactUpdate, admin_user: User = Depends(get_admin_user)):
    """Modifie un contact autorisé (admin only)."""
    db = get_session()
    try:
        contact = db.query(AuthorizedContact).filter(AuthorizedContact.id == contact_id).first()
        if not contact:
            raise HTTPException(status_code=404, detail="Contact introuvable")
        if data.first_name is not None:
            contact.first_name = data.first_name
        if data.last_name is not None:
            contact.last_name = data.last_name
        if data.phone is not None:
            contact.phone = data.phone
        if data.relationship is not None:
            contact.relationship = data.relationship
        if data.notes is not None:
            contact.notes = data.notes
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.delete("/api/contacts/{contact_id}")
def delete_authorized_contact(contact_id: str, admin_user: User = Depends(get_admin_user)):
    """Supprime un contact autorisé (admin only)."""
    db = get_session()
    try:
        contact = db.query(AuthorizedContact).filter(AuthorizedContact.id == contact_id).first()
        if not contact:
            raise HTTPException(status_code=404, detail="Contact introuvable")
        db.delete(contact)
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

# ============================================================================
# PRâSENCE (ADMIN ONLY : l'assistante pointe, le parent consulte)
# ============================================================================

@app.post("/api/attendance/check-in")
def check_in_child(data: AttendanceCheckIn, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    today = datetime.date.today()
    try:
        attendance = db.query(Attendance).filter(
            Attendance.child_id == data.child_id,
            Attendance.date == today
        ).first()
        if attendance:
            attendance.check_in = data.check_in
            attendance.absence_reason = None
        else:
            attendance = Attendance(child_id=data.child_id, date=today, check_in=data.check_in)
            db.add(attendance)
        db.commit()
        return {"status": "success"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.post("/api/attendance/check-out")
def check_out_child(data: AttendanceCheckOut, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    today = datetime.date.today()
    try:
        attendance = db.query(Attendance).filter(
            Attendance.child_id == data.child_id,
            Attendance.date == today
        ).first()
        if not attendance:
            raise HTTPException(status_code=400, detail="L'enfant n'est pas enregistré comme arrivé aujourd'hui")
        attendance.check_out = data.check_out
        db.commit()
        return {"status": "success"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.post("/api/attendance/absence")
def set_absence(data: AttendanceAbsence, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    today = datetime.date.today()
    try:
        attendance = db.query(Attendance).filter(
            Attendance.child_id == data.child_id,
            Attendance.date == today
        ).first()
        if attendance:
            attendance.absence_reason = data.absence_reason if data.absence_reason else None
            if not data.absence_reason:
                db.delete(attendance)
            else:
                attendance.check_in = None
                attendance.check_out = None
        else:
            if data.absence_reason:
                attendance = Attendance(child_id=data.child_id, date=today, absence_reason=data.absence_reason)
                db.add(attendance)
        db.commit()
        return {"status": "success"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.post("/api/attendance/regularize")
def regularize_attendance(data: AttendanceRegularize, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    today = datetime.date.today()
    try:
        if data.date:
            try:
                today = datetime.datetime.strptime(data.date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        attendance = db.query(Attendance).filter(
            Attendance.child_id == data.child_id,
            Attendance.date == today
        ).first()
        if attendance:
            if data.presence_ranges is not None:
                attendance.presence_ranges = data.presence_ranges
                if data.presence_ranges:
                    starts = [r["start"] for r in data.presence_ranges if r.get("start")]
                    ends = [r["end"] for r in data.presence_ranges if r.get("end")]
                    attendance.check_in = min(starts) if starts else None
                    attendance.check_out = max(ends) if ends else None
                else:
                    attendance.check_in = None
                    attendance.check_out = None
            if data.check_in is not None:
                attendance.check_in = data.check_in
            if data.check_out is not None:
                attendance.check_out = data.check_out
            if data.absence_reason is not None:
                attendance.absence_reason = data.absence_reason if data.absence_reason else None
                if data.absence_reason:
                    attendance.check_in = None
                    attendance.check_out = None
                    attendance.presence_ranges = []
            elif data.check_in is not None or data.check_out is not None or (data.presence_ranges is not None and data.presence_ranges):
                # Bug fix (suite 43) : si l'utilisateur saisit un pointage sur une
                # absence pré-existante (sans redéclarer l'absence), on lève l'absence.
                # Sinon rentabilite/daily reste à status=absent alors que l'enfant a
                # réellement pointé (cas du seed de démo qui crée des absences planifiées).
                attendance.absence_reason = None
                attendance.absence_billed_hours = 0
            if data.maintenance_fee_cents is not None:
                attendance.maintenance_fee_cents = data.maintenance_fee_cents
            if data.absence_billed_hours is not None:
                attendance.absence_billed_hours = data.absence_billed_hours
        else:
            check_in = data.check_in
            check_out = data.check_out
            if data.presence_ranges:
                starts = [r["start"] for r in data.presence_ranges if r.get("start")]
                ends = [r["end"] for r in data.presence_ranges if r.get("end")]
                check_in = min(starts) if starts else None
                check_out = max(ends) if ends else None
            attendance = Attendance(
                child_id=data.child_id,
                date=today,
                check_in=check_in,
                check_out=check_out,
                presence_ranges=data.presence_ranges,
                absence_reason=data.absence_reason if data.absence_reason else None,
                maintenance_fee_cents=data.maintenance_fee_cents,
                absence_billed_hours=data.absence_billed_hours or 0,
            )
            db.add(attendance)
        db.commit()
        return {"status": "success"}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

# ============================================================================
# PRODUITS, STOCK & RECETTES (ADMIN ONLY : coûts et stocks internes)
# ============================================================================

@app.get("/api/products")
def list_products(admin_user: User = Depends(get_admin_user)):
    """Stock et CMP (ne doit JAMAIS être exposé aux parents - FOOD-04)."""
    db = get_session()
    try:
        products = db.query(Product).all()
        workspace = db.query(Workspace).first()
        result = []
        for p in products:
            dq, du = _format_qty_display(p.quantity_in_stock, p.unit)
            result.append({
                "id": p.id,
                "name": p.name,
                "unit": p.unit,
                "quantity_in_stock": p.quantity_in_stock,
                "display_quantity": dq,
                "display_unit": du,
                "cmp_cents": p.cmp,
                "labels": p.labels,
                "allergens": p.allergens,
                "restrictions": p.restrictions,
                "barcode": p.barcode,
                "nutrition": p.nutrition,
                "nutriscore": p.nutriscore,
                "nova_group": p.nova_group,
                "ecoscore": p.ecoscore,
                "nature": p.nature,
                "unit_options": _display_units(p.unit, workspace),
                "safety_stock": p.safety_stock,
            })
        return result
    finally:
        db.close()

@app.get("/api/unit-conversions")
def list_unit_conversions(admin_user: User = Depends(get_admin_user)):
    """Unités disponibles à la saisie et facteurs de conversion vers la base (admin only)."""
    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        cmap = _conversion_map(workspace)
        return {
            "bases": {"g": "gramme(s)", "ml": "millilitre(s)", "unit": "pièce(s)"},
            "factors": {u: f for u, (b, f) in cmap.items()},
            "table": (workspace.unit_conversions if workspace else None) or DEFAULT_UNIT_CONVERSIONS,
            "options": {base: _display_units(base, workspace) for base in ("g", "ml", "unit")}
        }
    finally:
        db.close()

# ============================================================================
@app.post("/api/products/purchase")
def purchase_product(purchase: ProductPurchase, admin_user: User = Depends(get_admin_user)):
    """Enregistre un achat et recalcule le Coût Moyen Pondéré (admin only).
    La quantité est convertie dans l'unité de base du produit : 1 kg — 1000 g,
    1 l — 1000 ml, 25 cl — 250 ml—"""
    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        base_unit = _normalize_unit(purchase.unit, workspace)
        base_qty = _to_base_qty(purchase.quantity, purchase.unit, workspace)
        if base_qty <= 0:
            raise HTTPException(status_code=400, detail="Quantité invalide après conversion d'unité")
        product = None
        buy_norm = _strip_accents(purchase.name or "").lower()
        for p in db.query(Product).all():
            if _strip_accents(p.name or "").lower() == buy_norm:
                product = p
                break
        if product and product.unit != base_unit:
            raise HTTPException(status_code=400, detail=f"Unité incompatible : le produit est stocké en {product.unit} mais la saisie convertit en {base_unit}. Vérifiez la table des unités dans Paramètres.")
        if not product:
            cmp_cents = round(purchase.purchase_price_cents / base_qty, 2) if base_qty > 0 else 0
            product = Product(
                workspace_id=workspace.id,
                name=purchase.name,
                unit=base_unit,
                quantity_in_stock=base_qty,
                cmp=cmp_cents,
                labels=purchase.labels,
                allergens=purchase.allergens
            )
            db.add(product)
            db.flush()
        else:
            old_qty = product.quantity_in_stock
            old_cmp = product.cmp
            total_qty = old_qty + base_qty
            if total_qty > 0:
                new_cmp = round(((old_qty * old_cmp) + purchase.purchase_price_cents) / total_qty, 2)
                product.cmp = new_cmp
            product.quantity_in_stock = total_qty
        _record_stock_movement(db, product, "purchase", base_qty, product.quantity_in_stock,
                               product.cmp, datetime.date.today(),
                               price_cents=purchase.purchase_price_cents)
        db.commit()
        return {"status": "success", "product_id": product.id, "new_stock": product.quantity_in_stock, "new_cmp_cents": product.cmp}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

# --- Journal des entrées/sorties de stock ---

MOVEMENT_LABELS = {"purchase": "Entrée", "consume": "Sortie", "adjust": "Ajustement", "create": "Création"}

def _record_stock_movement(db, product, mtype, delta, balance_after, cmp_cents, date,
                           note=None, price_cents=None):
    """Ajoute une ligne au journal ET met à jour le stock du produit."""
    db.add(StockMovement(
        product_id=product.id,
        product_name=product.name,
        type=mtype,
        quantity=delta,
        unit=product.unit,
        price_cents=price_cents,
        cmp_cents=cmp_cents,
        balance_after=balance_after,
        note=note,
        date=date,
    ))
    product.quantity_in_stock = balance_after

def _recompute_balances(db, product):
    """Rejoue le journal en ordre chronologique : le stock devient la somme des
    variations, chaque ligne se voit son solde après opération recalculé.
    Le CMP est recalculé à partir des entrées restantes (moyenne pondérée)."""
    db.flush()
    movements = (db.query(StockMovement)
                 .filter(StockMovement.product_id == product.id)
                 .order_by(StockMovement.date.asc(), StockMovement.created_at.asc())
                 .all())
    running = 0
    for m in movements:
        running += m.quantity
        m.balance_after = running
    product.quantity_in_stock = running
    _recompute_cmp_from_purchases(db, product)
    return movements


def _recompute_cmp_from_purchases(db, product):
    """Recalcule le CMP à partir de toutes les entrées et ajustements ayant un prix."""
    entries = (db.query(StockMovement)
              .filter(StockMovement.product_id == product.id,
                      StockMovement.quantity > 0,
                      StockMovement.price_cents != None)
              .order_by(StockMovement.date.asc(), StockMovement.created_at.asc())
              .all())
    total_qty = 0
    total_cost = 0
    for m in entries:
        total_qty += m.quantity
        total_cost += m.price_cents
    if total_qty > 0:
        product.cmp = round(total_cost / total_qty, 2)
    else:
        product.cmp = 0

def _movement_dict(m):
    return {
        "id": m.id,
        "type": m.type,
        "type_label": MOVEMENT_LABELS.get(m.type, m.type),
        "quantity": m.quantity,
        "unit": m.unit,
        "price_cents": m.price_cents,
        "cmp_cents": m.cmp_cents,
        "balance_after": m.balance_after,
        "note": m.note,
        "date": m.date.isoformat(),
        "created_at": m.created_at.isoformat() if m.created_at else None,
    }

def _migrate_stock_movements(db):
    """Ouvre un journal pour chaque produit sans historique : une ligne de départ
    (stock actuel) plus les consommations déjà tracées dans stock_consumptions,
    pour que la somme des variations du journal = stock actuel."""
    created = 0
    today = datetime.date.today()
    for product in db.query(Product).all():
        if db.query(StockMovement).filter(StockMovement.product_id == product.id).first():
            continue
        consumed = (db.query(StockConsumption)
                    .filter(StockConsumption.product_id == product.id)
                    .order_by(StockConsumption.date.asc()).all())
        if consumed:
            initial = product.quantity_in_stock + sum(c.quantity for c in consumed)
            first_date = consumed[0].date
            db.add(StockMovement(product_id=product.id, product_name=product.name,
                type="adjust", quantity=initial, unit=product.unit, price_cents=None,
                cmp_cents=product.cmp, balance_after=initial,
                note="Stock initial (migration)", date=first_date))
            created += 1
            running = initial
            for c in consumed:
                running -= c.quantity
                db.add(StockMovement(product_id=product.id, product_name=product.name,
                    type="consume", quantity=-c.quantity, unit=c.unit, price_cents=None,
                    cmp_cents=c.cmp_cents, balance_after=running,
                    note="Consommation menu (migration)", date=c.date))
                created += 1
        elif product.quantity_in_stock > 0:
            db.add(StockMovement(product_id=product.id, product_name=product.name,
                type="adjust", quantity=product.quantity_in_stock, unit=product.unit,
                price_cents=None, cmp_cents=product.cmp,
                balance_after=product.quantity_in_stock,
                note="Stock initial (migration)", date=today))
            created += 1
    if created:
        db.commit()
    return created

@app.get("/api/products/{product_id}/movements")
def get_product_movements(product_id: str, admin_user: User = Depends(get_admin_user)):
    """Journal des entrées/sorties d'un produit, du plus récent au plus ancien (admin only)."""
    db = get_session()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="Produit introuvable")
        movements = (db.query(StockMovement)
                     .filter(StockMovement.product_id == product_id)
                     .order_by(StockMovement.date.desc(), StockMovement.created_at.desc())
                     .all())
        return {"product_id": product.id, "product_name": product.name,
                "unit": product.unit,
                "quantity_in_stock": product.quantity_in_stock,
                "cmp_cents": product.cmp,
                "movements": [_movement_dict(m) for m in movements]}
    finally:
        db.close()

@app.post("/api/products/{product_id}/movements")
def add_product_movement(product_id: str, data: StockMovementInput,
                         admin_user: User = Depends(get_admin_user)):
    """Ajoute une ligne d'entrée/sortie (ou un ajustement d'inventaire) au journal
    et régularise le stock en conséquence (admin only)."""
    db = get_session()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="Produit introuvable")
        workspace = db.query(Workspace).first()
        mtype = data.type if data.type in MOVEMENT_TYPES else "purchase"
        unit = _normalize_unit(data.unit, workspace) if data.unit else product.unit
        base_qty = _to_base_qty(data.quantity or 0, data.unit or product.unit, workspace)
        if base_qty <= 0:
            raise HTTPException(status_code=400, detail="Quantité invalide après conversion d'unité")
        try:
            d = datetime.datetime.strptime(data.date, "%Y-%m-%d").date() if data.date else datetime.date.today()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        note = (data.note or "").strip() or None

        if mtype == "purchase":
            price = max(0, int(data.price_cents or 0))
            delta = base_qty
            before = product.quantity_in_stock
            after = before + delta
            if price > 0:
                if before + delta > 0:
                    product.cmp = round(((before * product.cmp) + price) / (before + delta), 2)
            _record_stock_movement(db, product, "purchase", delta, after, product.cmp,
                                   d, note=note, price_cents=price)
        elif mtype == "consume":
            delta = -base_qty
            after = product.quantity_in_stock + delta
            if after < 0:
                raise HTTPException(status_code=400,
                                    detail="Sortie impossible : elle dépasserait le stock (stock actuel : " +
                                           str(product.quantity_in_stock) + " " + product.unit + "). Régularisez d'abord par un ajustement.")
            _record_stock_movement(db, product, "consume", delta, after, product.cmp,
                                   d, note=note, price_cents=max(0, int(data.price_cents or 0)))
        else:  # adjust : l'utilisateur saisit la QUANTITâ RâELLE comptée
            counted = base_qty
            delta = counted - product.quantity_in_stock
            _record_stock_movement(db, product, "adjust", delta, counted, product.cmp,
                                   d, note=note, price_cents=max(0, int(data.price_cents or 0)))
        db.commit()
        return {"status": "success", "movement": _movement_dict(
            db.query(StockMovement).filter(StockMovement.product_id == product.id)
              .order_by(StockMovement.created_at.desc()).first()),
            "new_stock": product.quantity_in_stock, "new_cmp_cents": product.cmp}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.put("/api/products/{product_id}/movements/{movement_id}")
def update_product_movement(product_id: str, movement_id: str, data: StockMovementInput,
                            admin_user: User = Depends(get_admin_user)):
    """Corrige une ligne du journal et répercute la variation sur le stock (admin only)."""
    db = get_session()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="Produit introuvable")
        movement = (db.query(StockMovement)
                    .filter(StockMovement.id == movement_id, StockMovement.product_id == product_id)
                    .first())
        if not movement:
            raise HTTPException(status_code=404, detail="Ligne introuvable")
        workspace = db.query(Workspace).first()

        if data.type in MOVEMENT_TYPES:
            movement.type = data.type
        if data.unit:
            movement.unit = _normalize_unit(data.unit, workspace)
        if data.date:
            try:
                movement.date = datetime.datetime.strptime(data.date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        if data.note is not None:
            movement.note = (data.note or "").strip() or None

        if data.quantity is not None:
            base_qty = _to_base_qty(data.quantity, data.unit or product.unit, workspace)
            if base_qty < 0:
                raise HTTPException(status_code=400, detail="Quantité invalide")
            qty_float = base_qty
            if movement.type == "adjust":
                # l'utilisateur corrige la quantité RâELLE : la variation est recalculée
                stock_sans = product.quantity_in_stock - movement.quantity
                movement.quantity = qty_float - stock_sans
            elif movement.type == "consume":
                movement.quantity = -qty_float
            else:
                movement.quantity = qty_float

        if data.price_cents is not None:
            movement.price_cents = max(0, int(data.price_cents))

        # Rejoue le journal : stock = somme des variations, soldes recalculés
        _recompute_balances(db, product)
        # CMP : recalcule à partir de toutes les entrées avec prix
        _recompute_cmp_from_purchases(db, product)
        db.commit()
        return {"status": "success",
                "movement": _movement_dict(db.query(StockMovement).filter(StockMovement.id == movement_id).first()),
                "new_stock": product.quantity_in_stock, "new_cmp_cents": product.cmp}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.delete("/api/products/{product_id}/movements/{movement_id}")
def delete_product_movement(product_id: str, movement_id: str,
                            admin_user: User = Depends(get_admin_user)):
    """Supprime une ligne du journal et répercute la variation sur le stock (admin only).
    La suppression d'une entrée passée ne recalcule pas le CMP (il reste inchangé)."""
    db = get_session()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="Produit introuvable")
        movement = (db.query(StockMovement)
                    .filter(StockMovement.id == movement_id, StockMovement.product_id == product_id)
                    .first())
        if not movement:
            raise HTTPException(status_code=404, detail="Ligne introuvable")
        db.delete(movement)
        _recompute_balances(db, product)
        db.commit()
        return {"status": "success", "new_stock": product.quantity_in_stock,
                "new_cmp_cents": product.cmp}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.get("/api/stock/movements")
def get_stock_movements(limit: int = 50, admin_user: User = Depends(get_admin_user)):
    """Mouvements de stock récents tous produits confondus (admin only)."""
    db = get_session()
    try:
        rows = (db.query(StockMovement, Product)
                .join(Product, StockMovement.product_id == Product.id)
                .order_by(StockMovement.created_at.desc())
                .limit(max(1, min(limit, 200))).all())
        return {"movements": [
            {
                "id": m.id, "date": m.date.isoformat(), "type": m.type,
                "product_id": p.id, "product_name": p.name,
                "quantity": m.quantity, "unit": m.unit,
                "price_cents": m.price_cents, "note": m.note,
                "balance_after": m.balance_after
            }
            for m, p in rows
        ]}
    finally:
        db.close()

# --- Fiche produit : valeurs nutritionnelles, code-barres (source OpenFoodFacts) ---
OFF_FIELDS = (
    "product_name,product_name_fr,product_name_en,nutriments,nutriments_estimated,nutriscore_grade,nova_group,ecoscore_grade,"
    "labels_tags,allergens_tags,image_small_url,product_type,categories_tags,"
    "ingredients_tags,brands_tags,origins_tags,manufacturing_places_tags,packaging_tags,"
    "quantity,serving_size,additives_tags,ingredients_text,nutrition_grades"
)

def _lookup_openfoodfacts(barcode: str):
    """Interroge l'API publique OpenFoodFacts (open data, code-barres EAN).
    Retourne None si le produit est inconnu ; lève si le réseau est injoignable."""
    barcode = re.sub(r"\D", "", barcode or "")
    if not (len(barcode) >= 8 and barcode.isdigit()):
        raise HTTPException(status_code=400, detail="Code-barres invalide")
    url = f"https://world.openfoodfacts.org/api/v2/product/{barcode}?fields={OFF_FIELDS}"
    req = urllib.request.Request(url, headers={"User-Agent": "MonOutilAccueil/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8", "ignore")
    except urllib.error.HTTPError as e:
        raise HTTPException(status_code=e.code, detail="Produit introuvable sur OpenFoodFacts")
    except Exception:
        raise HTTPException(status_code=503, detail="Impossible de contacter OpenFoodFacts (hors-ligne ?)")
    try:
        data = json.loads(raw)
    except Exception:
        raise HTTPException(status_code=502, detail="Réponse illisible d'OpenFoodFacts")
    if not data.get("status") or not data.get("product"):
        return None
    prod = data["product"]
    # Champs nutritionnels standards (energy-kcal_100g, etc.)
    NUTRITION_STANDARD_KEYS = {"energy-kcal_100g", "proteins_100g", "fat_100g",
                               "carbohydrates_100g", "sugars_100g", "salt_100g", "fiber_100g",
                               "energy-kcal_prepared_100g", "proteins_prepared_100g", "fat_prepared_100g",
                               "carbohydrates_prepared_100g", "sugars_prepared_100g", "salt_prepared_100g", "fiber_prepared_100g"}
    nut = prod.get("nutriments") or {}
    # Si nutriments n'a pas les champs standards, essayer nutriments_estimated
    if not NUTRITION_STANDARD_KEYS.intersection(nut.keys()):
        estimated = prod.get("nutriments_estimated") or {}
        if estimated:
            nut = estimated
    nutrition = {}
    # Mapping avec fallback sur les clés _prepared_100g (OFF utilise parfois ce format)
    mapping = {
        "energy_kcal": ["energy-kcal_100g", "energy-kcal_prepared_100g"],
        "proteins_g": ["proteins_100g", "proteins_prepared_100g"],
        "fat_g": ["fat_100g", "fat_prepared_100g"],
        "carbohydrates_g": ["carbohydrates_100g", "carbohydrates_prepared_100g"],
        "sugars_g": ["sugars_100g", "sugars_prepared_100g"],
        "salt_g": ["salt_100g", "salt_prepared_100g"],
        "fiber_g": ["fiber_100g", "fiber_prepared_100g"],
    }
    for key, fields in mapping.items():
        for field in fields:
            val = nut.get(field)
            if isinstance(val, (int, float)):
                nutrition[key] = round(float(val), 1)
                break
    return {
        "barcode": barcode,
        "product_name": prod.get("product_name") or prod.get("product_name_fr") or prod.get("product_name_en") or None,
        "quantity": prod.get("quantity") or None,
        "serving_size": prod.get("serving_size") or None,
        "nutrition": nutrition,
        "nutriscore": (prod.get("nutriscore_grade") or "").upper() if (prod.get("nutriscore_grade") or "").upper() in ("A", "B", "C", "D", "E") else None,
        "nova_group": prod.get("nova_group"),
        "ecoscore": (prod.get("ecoscore_grade") or "").upper() if (prod.get("ecoscore_grade") or "").upper() in ("A", "B", "C", "D", "E") else None,
        "labels": sorted({l.split(":")[-1] for l in (prod.get("labels_tags") or []) if ":" in l}),
        "allergens": sorted({l.split(":")[-1] for l in (prod.get("allergens_tags") or []) if ":" in l}),
        "additives": sorted({l.split(":")[-1] for l in (prod.get("additives_tags") or []) if ":" in l}),
        "ingredients": [i.split(":")[-1] for i in (prod.get("ingredients_tags") or []) if ":" in i],
        "ingredients_text": prod.get("ingredients_text") or None,
        "brands": [b.split(":")[-1] for b in (prod.get("brands_tags") or []) if ":" in b],
        "origins": [o.split(":")[-1] for o in (prod.get("origins_tags") or []) if ":" in o],
        "manufacturing": [m.split(":")[-1] for m in (prod.get("manufacturing_places_tags") or []) if ":" in m],
        "packaging": [p.split(":")[-1] for p in (prod.get("packaging_tags") or []) if ":" in p],
        "product_type": prod.get("product_type") or None,
        "categories_tags": [c.split(":")[-1] for c in (prod.get("categories_tags") or []) if ":" in c],
    }


def _translate_off_tags(off_data, workspace=None):
    """Traduit les tags OpenFoodFacts en labels/allergènes/régimes/natures français
    selon la table de correspondance unifiée (off_tag_map), sans modifier la base."""
    tag_map_list = _get_off_tag_map(workspace)
    # Lookups par catégorie (clé = off_tag normalisé minuscule)
    lookup_label = {}
    lookup_allergen = {}
    lookup_regime = {}
    lookup_nature = {}
    # Variantes avec/sans préfixe "en:" pour matcher les tags OFF
    for entry in tag_map_list:
        if isinstance(entry, dict) and entry.get("off_tag") and entry.get("target"):
            key = entry["off_tag"].lower().strip()
            cat = entry.get("category", "label")
            if cat == "label":
                lookup_label[key] = entry["target"]
                if key.startswith("en:"):
                    lookup_label[key[3:]] = entry["target"]
                else:
                    lookup_label["en:" + key] = entry["target"]
            elif cat == "allergene":
                lookup_allergen[key] = entry["target"]
                if key.startswith("en:"):
                    lookup_allergen[key[3:]] = entry["target"]
                else:
                    lookup_allergen["en:" + key] = entry["target"]
            elif cat == "regime":
                lookup_regime[key] = entry["target"]
                if key.startswith("en:"):
                    lookup_regime[key[3:]] = entry["target"]
                else:
                    lookup_regime["en:" + key] = entry["target"]
            elif cat == "nature":
                lookup_nature[key] = entry["target"]
                if key.startswith("en:"):
                    lookup_nature[key[3:]] = entry["target"]
                else:
                    lookup_nature["en:" + key] = entry["target"]
    raw_labels = off_data.get("labels") or []
    raw_allergens = off_data.get("allergens") or []
    # Tout tag présent dans la table de correspondance AVEC une cible est « mappé » :
    # il ne doit jamais être signalé comme non mappé, même si sa cible n'est pas
    # dans les listes blanches de l'outil (le message « non mappé » serait trompeur).
    mapped_tag_keys = set()
    for entry in tag_map_list:
        if isinstance(entry, dict) and entry.get("off_tag") and entry.get("target"):
            k = entry["off_tag"].lower().strip()
            mapped_tag_keys.add(k)
            if k.startswith("en:"):
                mapped_tag_keys.add(k[3:])
            else:
                mapped_tag_keys.add("en:" + k)
    translated_allergens = set()
    unmapped_allergens = set()
    for tag in raw_allergens:
        low = tag.lower().strip()
        if low.endswith("-free"):
            continue
        if low in lookup_allergen:
            target = lookup_allergen[low]
            if target in CHILD_ALLERGENS_ALLOWED:
                translated_allergens.add(target)
            elif low not in mapped_tag_keys:
                unmapped_allergens.add(tag)
        elif low in lookup_label:
            target = lookup_label[low]
            if target in CHILD_ALLERGENS_ALLOWED:
                translated_allergens.add(target)
            elif low not in mapped_tag_keys:
                unmapped_allergens.add(tag)
        # Mappé comme régime/nature ailleurs : on n'invente pas d'allergène fantôme
        elif low in lookup_regime or low in lookup_nature:
            continue
        elif low not in mapped_tag_keys:
            unmapped_allergens.add(tag)
    # Filtre final : ne garder que les allergènes autorisés par les listes de l'outil
    translated_allergens = {a for a in translated_allergens if a in CHILD_ALLERGENS_ALLOWED}
    off_data["allergens"] = sorted(translated_allergens)
    off_data["unmapped_allergens"] = sorted(unmapped_allergens)
    # Passe supplémentaire : un tag présent UNIQUEMENT dans categories_tags peut
    # être mappé comme allergène dans la table de correspondance. Ex : 'eggs'
    # arrive dans categories_tags mais est rangé comme allergène « œuf » dans la
    # table. On parcourt donc categories_tags pour peupler allergens si besoin.
    raw_categories = off_data.get("categories_tags") or []
    for tag in raw_categories:
        cl = str(tag).lower().strip()
        if cl in lookup_allergen:
            target = lookup_allergen[cl]
            if target in CHILD_ALLERGENS_ALLOWED:
                translated_allergens.add(target)
    translated_allergens = {a for a in translated_allergens if a in CHILD_ALLERGENS_ALLOWED}
    off_data["allergens"] = sorted(translated_allergens)
    translated_labels = set()
    unmapped_labels = set()
    for tag in raw_labels:
        low = tag.lower().strip()
        if low in lookup_label:
            target = lookup_label[low]
            if target in PRODUCT_LABELS_ALLOWED:
                translated_labels.add(target)
            elif low not in mapped_tag_keys:
                unmapped_labels.add(tag)
        elif low in lookup_allergen:
            target = lookup_allergen[low]
            if target in PRODUCT_LABELS_ALLOWED:
                translated_labels.add(target)
            elif low not in mapped_tag_keys:
                unmapped_labels.add(tag)
        # Mappé comme régime/nature ailleurs : on n'invente pas de label fantôme
        elif low in lookup_regime or low in lookup_nature:
            continue
        elif low not in mapped_tag_keys:
            unmapped_labels.add(tag)
    off_data["labels"] = sorted(translated_labels)
    off_data["unmapped_allergens"] = sorted(unmapped_allergens)
    off_data["unmapped_labels"] = sorted(unmapped_labels)
    # Passe supplémentaire categories_tags pour labels (symétrique allergènes)
    for tag in (off_data.get("categories_tags") or []):
        cl = str(tag).lower().strip()
        if cl in lookup_label:
            target = lookup_label[cl]
            if target in PRODUCT_LABELS_ALLOWED:
                translated_labels.add(target)
    off_data["labels"] = sorted(translated_labels)
    raw_restrictions = off_data.get("restrictions") or []
    translated_restrictions = set()
    for tag in raw_restrictions:
        low = tag.lower().strip()
        translated_restrictions.add(lookup_regime.get(low, tag))
    for tag in raw_labels:
        low = tag.lower().strip()
        if low in lookup_regime:
            translated_restrictions.add(lookup_regime[low])
    # Filtre final : ne garder que les régimes autorisés par les listes de l'outil
    translated_restrictions = {r for r in translated_restrictions if r in CHILD_RESTRICTIONS_ALLOWED}
    off_data["restrictions"] = sorted(translated_restrictions)
    # Natures : la catégorie OFF mappée devient la nature ; les catégories non
    # mappées sont collectées pour apparaître « non mappées » dans Paramètres.
    # On cherche dans categories_tags, allergens ET labels (un tag peut être mappé
    # comme allergène ET nature simultanément).
    unmapped_categories = set()
    nature = None
    off_type = off_data.get("product_type")
    if off_type and off_type.lower().strip() in lookup_nature:
        nature = lookup_nature[off_type.lower().strip()]
    for c in (off_data.get("categories_tags") or []):
        cl = str(c).lower().strip()
        if cl in lookup_nature:
            if nature is None:
                nature = lookup_nature[cl]
        elif cl not in mapped_tag_keys:
            unmapped_categories.add(cl)
    if nature is None:
        for tag in (off_data.get("allergens") or []):
            low = tag.lower().strip()
            if low in lookup_nature:
                nature = lookup_nature[low]
                break
    if nature is None:
        for tag in (off_data.get("labels") or []):
            low = tag.lower().strip()
            if low in lookup_nature:
                nature = lookup_nature[low]
                break
    off_data["nature"] = nature
    off_data["unmapped_categories"] = sorted(unmapped_categories)
    _apply_target_rules(off_data, workspace)
    return off_data

def _apply_target_rules(off_data, workspace):
    """Applique les règles de propagation de cibles (off_target_rules).
    Si une cible est présente, ajoute automatiquement les cibles supplémentaires définies."""
    rules = workspace.off_target_rules if workspace else None
    if not rules:
        return
    labels = set(off_data.get("labels") or [])
    allergens = set(off_data.get("allergens") or [])
    restrictions = set(off_data.get("restrictions") or [])
    nature = off_data.get("nature")
    targets = labels | allergens | restrictions
    if nature:
        targets.add(nature)
    for rule in rules:
        source = rule.get("source", "")
        if not source or source not in targets:
            continue
        add_nature = rule.get("add_nature") or []
        if isinstance(add_nature, str):
            add_nature = [add_nature]
        if add_nature and nature is None:
            off_data["nature"] = add_nature[0]
            nature = add_nature[0]
        add_regime = rule.get("add_regime") or []
        for r in add_regime:
            restrictions.add(r)
        add_label = rule.get("add_label") or []
        for l in add_label:
            labels.add(l)
        add_allergen = rule.get("add_allergen") or []
        for a in add_allergen:
            allergens.add(a)
    off_data["labels"] = sorted(labels)
    off_data["allergens"] = sorted(allergens)
    off_data["restrictions"] = sorted(restrictions)

def _apply_off_mapping(off_data, workspace=None):
    """Traduit les tags OpenFoodFacts (anglais) en labels/allergènes/régimes/natures français
    selon la table de correspondance unifiée (off_tag_map).
    Les tags non mappés sont ajoutés à la table avec target vide, mais ne sont PAS
    ajoutés au produit : l'assmat devra les mapper avant de les valider."""
    _translate_off_tags(off_data, workspace)
    tag_map_list = list(_get_off_tag_map(workspace))
    existing_tags = {e.get("off_tag", "").lower().strip() for e in (tag_map_list or []) if isinstance(e, dict)}
    new_tags_added = False
    for tag in (off_data.get("unmapped_allergens") or []):
        low = tag.lower().strip()
        if low not in existing_tags:
            existing_tags.add(low)
            tag_map_list.append({"off_tag": low, "target": "", "category": "allergene"})
            new_tags_added = True
    for tag in (off_data.get("unmapped_labels") or []):
        low = tag.lower().strip()
        if low not in existing_tags:
            existing_tags.add(low)
            tag_map_list.append({"off_tag": low, "target": "", "category": "label"})
            new_tags_added = True
    for cat in (off_data.get("unmapped_categories") or []):
        low = cat.lower().strip()
        if low not in existing_tags:
            existing_tags.add(low)
            tag_map_list.append({"off_tag": low, "target": "", "category": "nature"})
            new_tags_added = True
    if new_tags_added and workspace:
        workspace.off_tag_map = tag_map_list
    return off_data

def _propagate_off_mapping(db, workspace, modified_tags):
    """Propage les tags modifiés aux produits concernés via lookup+barcode."""
    if not modified_tags:
        return 0
    pairs = workspace.product_with_unmapped_off_tags or []
    barcodes = set()
    for pair in pairs:
        if pair.get("tag") in modified_tags:
            barcodes.add(pair.get("barcode"))
    if not barcodes:
        return 0
    products = db.query(Product).filter(Product.barcode.in_(barcodes)).all()
    count = 0
    for product in products:
        off = _lookup_openfoodfacts(product.barcode)
        if not off:
            continue
        _apply_off_mapping(off, workspace)
        product.labels = sorted(set((product.labels or []) + (off.get("labels") or [])))
        product.allergens = sorted(set((product.allergens or []) + (off.get("allergens") or [])))
        product.restrictions = sorted(set((product.restrictions or []) + (off.get("restrictions") or [])))
        if off.get("nature"):
            valid_natures = workspace.product_natures or DEFAULT_PRODUCT_NATURES
            product.nature = off["nature"] if off["nature"] in valid_natures else None
        product.nutrition = off.get("nutrition") or product.nutrition
        product.nutriscore = off.get("nutriscore") or product.nutriscore
        product.nova_group = off.get("nova_group") or product.nova_group
        product.ecoscore = off.get("ecoscore") or product.ecoscore
        product.off_raw = off
        count += 1
    if pairs:
        updated_pairs = [p for p in pairs if p.get("tag") not in modified_tags or p.get("barcode") not in barcodes]
        workspace.product_with_unmapped_off_tags = updated_pairs
        remaining_tags = set()
        for p in updated_pairs:
            remaining_tags.add(p.get("tag"))
        workspace.unmapped_off_tags = sorted(remaining_tags)
    db.commit()
    return count

@app.post("/api/products/lookup-barcode")
def lookup_product_barcode(data: BarcodeLookup, admin_user: User = Depends(get_admin_user)):
    """Recherche un produit par code-barres sur OpenFoodFacts (admin only).
    Ne modifie pas la base : le front valide avant d'enregistrer."""
    result = _lookup_openfoodfacts(data.barcode)
    if result is None:
        raise HTTPException(status_code=404, detail="Produit introuvable sur OpenFoodFacts")
    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        _translate_off_tags(result, workspace)
        product = db.query(Product).filter(Product.barcode == data.barcode).first()
        if product:
            product.off_raw = result
    finally:
        db.close()
    return result

@app.post("/api/products/from-barcode")
def create_product_from_barcode(data: ProductBarcodeCreate, admin_user: User = Depends(get_admin_user)):
    """Crée (ou enrichit) un produit à partir d'un code-barres scanné (mobile).
    Flux complet : OpenFoodFacts — base. Si un produit porte déjà ce code-barres,
    ses valeurs nutritionnelles / Nutri-Score / NOVA / labels / allergènes sont mis à jour."""
    db = get_session()
    try:
        off = _lookup_openfoodfacts(data.barcode)
        if off is None:
            raise HTTPException(status_code=404, detail="Produit introuvable sur OpenFoodFacts")
        workspace = db.query(Workspace).first()
        _translate_off_tags(off, workspace)
        barcode = off["barcode"]
        product = db.query(Product).filter(Product.barcode == barcode).first()
        created = False
        if not product:
            unit = _normalize_unit(data.unit) if data.unit else "g"
            if unit not in ("g", "ml", "unit"):
                raise HTTPException(status_code=400, detail="Unité invalide (g, ml ou unit)")
            qty = max(0, float(data.quantity_in_stock or 0))
            if qty <= 0 and off.get("quantity"):
                try:
                    qty = float(off["quantity"])
                except (ValueError, TypeError):
                    pass
            price = max(0, int(data.purchase_price_cents or 0))
            cmp_cents = round(price / qty, 2) if qty > 0 else 0
            name = (data.name or off["product_name"] or "Produit " + barcode).strip()
            _nature_map = _get_off_tag_map(workspace)
            _lookup = {e["off_tag"].lower().strip(): e["target"] for e in _nature_map if isinstance(e, dict) and e.get("category") == "nature" and e.get("off_tag") and e.get("target")}
            # La nature peut déjà avoir été déduite par _translate_off_tags
            # (ex. via les règles de propagation) : on ne la recalcule qu'en secours.
            nature = off.get("nature")
            _off_type = off.get("product_type")
            if not nature and _off_type and _off_type.lower().strip() in _lookup:
                nature = _lookup[_off_type.lower().strip()]
            if not nature:
                cats = off.get("categories_tags") or []
                for c in cats:
                    cl = c.lower().strip()
                    if cl in _lookup:
                        nature = _lookup[cl]
                        break
            valid_natures = workspace.product_natures or DEFAULT_PRODUCT_NATURES
            product = Product(
                workspace_id=workspace.id, name=name, unit=unit,
                quantity_in_stock=qty, cmp=cmp_cents,
                labels=off.get("labels") or [],
                allergens=off.get("allergens") or [],
                restrictions=off.get("restrictions") or [],
                nutrition=off.get("nutrition") or None,
                nutriscore=off.get("nutriscore"),
                nova_group=off.get("nova_group"),
                ecoscore=off.get("ecoscore"),
                barcode=barcode,
                nature=nature if nature in valid_natures else None,
                off_raw=off,
            )
            db.add(product)
            db.flush()
            created = True
            if qty > 0:
                _record_stock_movement(db, product, "purchase", qty, product.quantity_in_stock,
                                       product.cmp, datetime.date.today(),
                                       note="Achat (code-barres)",
                                       price_cents=price if price > 0 else None)
        else:
            if data.name and data.name.strip():
                product.name = data.name.strip()
            if off.get("nutrition"):
                product.nutrition = off["nutrition"]
            if off.get("nutriscore"):
                ns = (off["nutriscore"] or "").strip().lower()
                if ns in ("a", "b", "c", "d", "e"):
                    product.nutriscore = ns
            if off.get("nova_group"):
                product.nova_group = off["nova_group"]
            if off.get("ecoscore"):
                product.ecoscore = off["ecoscore"]
            # Filtrer via la table de correspondance de l'utilisateur
            # pour ne pas réinjecter des valeurs qui n'existent pas dans
            # les listes de l'outil (CHILD_ALLERGENS_ALLOWED, etc.).
            _apply_off_mapping(off, workspace)
            if off.get("labels"):
                product.labels = sorted(set(off["labels"]))
            if off.get("allergens"):
                product.allergens = sorted(set(off["allergens"]))
            if off.get("restrictions"):
                product.restrictions = sorted(set(off["restrictions"]))
            if off.get("nature"):
                valid_natures = workspace.product_natures or DEFAULT_PRODUCT_NATURES
                if off["nature"] in valid_natures:
                    product.nature = off["nature"]
        db.commit()
        db.refresh(product)
        return {
            "status": "success", "created": created, "product_id": product.id,
            "name": product.name, "barcode": product.barcode,
            "nutrition": product.nutrition, "nutriscore": product.nutriscore,
            "nova_group": product.nova_group, "ecoscore": product.ecoscore,
            "nature": product.nature,
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

class ScanItemInput(BaseModel):
    barcode: Optional[str] = None
    name: Optional[str] = None
    unit: str = "g"
    quantity: float = 1.0
    price_cents: int = 0


class ScanItemUpdate(BaseModel):
    name: Optional[str] = None
    unit: Optional[str] = None
    quantity: Optional[float] = None
    price_cents: Optional[int] = None
    nature: Optional[str] = None


@app.post("/api/scan-sessions")
def create_scan_session(admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        if not workspace:
            raise HTTPException(status_code=400, detail="Espace de travail non configure")
        session = ScanSession(workspace_id=workspace.id, status="pending")
        db.add(session)
        db.commit()
        db.refresh(session)
        return {"id": session.id, "status": session.status}
    finally:
        db.close()

@app.get("/api/scan-sessions/{session_id}")
def get_scan_session(session_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        session = db.query(ScanSession).filter(ScanSession.id == session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Session introuvable")
        items = db.query(ScanItem).filter(ScanItem.session_id == session_id).all()
        return {
            "id": session.id,
            "status": session.status,
            "created_at": session.created_at.isoformat() if session.created_at else None,
            "items": [
                {
                    "id": item.id, "barcode": item.barcode, "name": item.name,
                    "unit": item.unit, "quantity": item.quantity, "price_cents": item.price_cents
                }
                for item in items
            ]
        }
    finally:
        db.close()

@app.post("/api/scan-sessions/{session_id}/items")
def add_scan_item(session_id: str, data: ScanItemInput, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        session = db.query(ScanSession).filter(ScanSession.id == session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Session introuvable")
        if session.status != "pending":
            raise HTTPException(status_code=400, detail="Session deja validee")
        unit = _normalize_unit(data.unit)
        if unit not in ("g", "ml", "unit"):
            raise HTTPException(status_code=400, detail="Unite invalide (g, ml ou unit)")
        item = ScanItem(
            session_id=session_id, barcode=data.barcode, name=data.name,
            unit=unit, quantity=max(0, data.quantity),
            price_cents=max(0, data.price_cents)
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return {"id": item.id}
    finally:
        db.close()

@app.delete("/api/scan-sessions/{session_id}/items/{item_id}")
def remove_scan_item(session_id: str, item_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        item = db.query(ScanItem).filter(ScanItem.id == item_id, ScanItem.session_id == session_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Article introuvable")
        db.delete(item)
        db.commit()
        return {"status": "success"}
    finally:
        db.close()


@app.patch("/api/scan-sessions/{session_id}/items/{item_id}")
def update_scan_item(session_id: str, item_id: str, data: ScanItemUpdate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        item = db.query(ScanItem).filter(ScanItem.id == item_id, ScanItem.session_id == session_id).first()
        if not item:
            raise HTTPException(status_code=404, detail="Article introuvable")
        if data.name is not None:
            item.name = data.name.strip() or None
        if data.unit is not None:
            item.unit = _normalize_unit(data.unit)
        if data.quantity is not None:
            item.quantity = max(0, float(data.quantity))
        if data.price_cents is not None:
            item.price_cents = max(0, int(data.price_cents))
        if data.nature is not None:
            item.nature = data.nature.strip() or None
        db.commit()
        db.refresh(item)
        return {
            "id": item.id, "barcode": item.barcode, "name": item.name,
            "unit": item.unit, "quantity": item.quantity, "price_cents": item.price_cents,
            "nature": item.nature
        }
    finally:
        db.close()

def _parse_off_quantity(raw):
    """Extrait (quantité, unité) d'une chaîne OpenFoodFacts type '500 g', '1 kg', '6 unités'.
    Retourne (None, None) si rien d'exploitable."""
    if not raw:
        return None, None
    text = str(raw).lower().strip()
    m = re.search(r"(\d+(?:[.,]\d+)?)", text)
    if not m:
        return None, None
    try:
        value = float(m.group(1).replace(",", "."))
    except ValueError:
        return None, None
    if value <= 0:
        return None, None
    if "kg" in text:
        return value * 1000, "g"
    if re.search(r"\bl\b", text):
        return value * 1000, "ml"
    if re.search(r"\bcl\b", text):
        return value * 10, "ml"
    if re.search(r"\bdl\b", text):
        return value * 100, "ml"
    if "g" in text:
        return value, "g"
    if "ml" in text:
        return value, "ml"
    return value, "unit"

@app.post("/api/scan-sessions/{session_id}/enrich")
def enrich_scan_session(session_id: str, admin_user: User = Depends(get_admin_user)):
    """Enrichit les articles non nommés de la session via OpenFoodFacts (nom + quantité).
    Appelé une seule fois à la fermeture de la caméra : un article inconnu ou hors-ligne
    n'interrompt pas le traitement des autres."""
    db = get_session()
    try:
        session = db.query(ScanSession).filter(ScanSession.id == session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Session introuvable")
        if session.status != "pending":
            raise HTTPException(status_code=400, detail="Session deja validee")
        workspace = db.query(Workspace).first()
        items = db.query(ScanItem).filter(ScanItem.session_id == session_id).all()
        enriched_count = 0
        for item in items:
            if item.name or not item.barcode:
                continue
            try:
                off = _lookup_openfoodfacts(item.barcode)
            except Exception:
                off = None
            if not off:
                continue
            changed = False
            if not item.name:
                item.name = (off.get("product_name") or ("Produit " + (item.barcode or "???"))).strip() or None
                changed = True
            if item.quantity <= 1 and off.get("quantity"):
                qty, unit = _parse_off_quantity(off["quantity"])
                if qty is not None:
                    item.quantity = qty
                    if unit:
                        item.unit = unit
                    changed = True
            if changed:
                enriched_count += 1
        db.commit()
        items = db.query(ScanItem).filter(ScanItem.session_id == session_id).all()
        return {
            "status": "success",
            "enriched": enriched_count,
            "items": [
                {
                    "id": it.id, "barcode": it.barcode, "name": it.name,
                    "unit": it.unit, "quantity": it.quantity, "price_cents": it.price_cents,
                    "nature": it.nature
                }
                for it in items
            ],
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.post("/api/scan-sessions/{session_id}/validate")
def validate_scan_session(session_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        session = db.query(ScanSession).filter(ScanSession.id == session_id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Session introuvable")
        if session.status != "pending":
            raise HTTPException(status_code=400, detail="Session deja validee")
        workspace = db.query(Workspace).first()
        items = db.query(ScanItem).filter(ScanItem.session_id == session_id).all()
        if not items:
            raise HTTPException(status_code=400, detail="Session vide")
        created = []
        errors = []
        unmapped_tags = set()
        for item in items:
            if not item.barcode:
                errors.append({"item": item.id, "error": "code-barres manquant"})
                continue
            off = None
            try:
                off = _lookup_openfoodfacts(item.barcode)
            except Exception:
                off = None
            if off:
                _translate_off_tags(off, workspace)
                for tag in (off.get("unmapped_allergens") or []):
                    unmapped_tags.add(tag.lower().strip())
                for tag in (off.get("unmapped_labels") or []):
                    unmapped_tags.add(tag.lower().strip())
                for tag in (off.get("unmapped_categories") or []):
                    unmapped_tags.add(tag.lower().strip())
            name = (item.name or (off.get("product_name") if off else None) or ("Produit " + (item.barcode or "???"))).strip()
            product = db.query(Product).filter(Product.barcode == item.barcode).first()
            if not product:
                unit = _normalize_unit(item.unit or "g")
                if unit not in ("g", "ml", "unit"):
                    unit = "g"
                qty = max(0, float(item.quantity or 0))
                price = max(0, int(item.price_cents or 0))
                cmp_cents = round(price / qty, 2) if qty > 0 else 0
                _nature_map = _get_off_tag_map(workspace)
                _lookup = {e["off_tag"].lower().strip(): e["target"] for e in _nature_map if isinstance(e, dict) and e.get("category") == "nature" and e.get("off_tag") and e.get("target")}
                valid_natures = (workspace.product_natures or DEFAULT_PRODUCT_NATURES) if workspace else DEFAULT_PRODUCT_NATURES
                # La nature saisie manuellement dans la session de scan prime sur OFF
                nature = item.nature if item.nature in valid_natures else None
                if not nature:
                    # La nature peut déjà avoir été déduite par propagation (_translate_off_tags)
                    nature = off.get("nature") if off else None
                _off_type = off.get("product_type") if off else None
                if not nature and _off_type and _off_type.lower().strip() in _lookup:
                    nature = _lookup[_off_type.lower().strip()]
                if not nature:
                    cats = off.get("categories_tags") or [] if off else []
                    for c in cats:
                        cl = c.lower().strip()
                        if cl in _lookup:
                            nature = _lookup[cl]
                            break
                product = Product(
                    workspace_id=workspace.id, name=name, unit=unit,
                    quantity_in_stock=0, cmp=cmp_cents,
                    labels=off.get("labels") or [] if off else [],
                    allergens=off.get("allergens") or [] if off else [],
                    restrictions=off.get("restrictions") or [] if off else [],
                    nutrition=off.get("nutrition") if off else None,
                    nutriscore=off.get("nutriscore") if off else None,
                    nova_group=off.get("nova_group") if off else None,
                    ecoscore=off.get("ecoscore") if off else None,
                    barcode=item.barcode,
                    nature=nature if nature in valid_natures else None,
                    off_raw=off if off else None,
                )
                db.add(product)
                db.flush()
                created.append(item.id)
            else:
                if item.name and item.name.strip():
                    product.name = item.name.strip()
                if off:
                    if off.get("nutrition"):
                        product.nutrition = off["nutrition"]
                    if off.get("nutriscore"):
                        ns = (off["nutriscore"] or "").strip().lower()
                        if ns in ("a", "b", "c", "d", "e"):
                            product.nutriscore = ns
                    if off.get("nova_group"):
                        product.nova_group = off["nova_group"]
                    if off.get("ecoscore"):
                        product.ecoscore = off["ecoscore"]
                    # Filtrer via la table de correspondance (vegan/vegetarian
                    # rangés comme régimes ne doivent pas polluer les labels)
                    _apply_off_mapping(off, workspace)
                    if off.get("labels"):
                        product.labels = sorted(set(off["labels"]))
                    if off.get("allergens"):
                        product.allergens = sorted(set(off["allergens"]))
                    if off.get("restrictions"):
                        product.restrictions = sorted(set(off["restrictions"]))
                    valid_natures = (workspace.product_natures or DEFAULT_PRODUCT_NATURES) if workspace else DEFAULT_PRODUCT_NATURES
                    if item.nature in valid_natures:
                        product.nature = item.nature
                    elif off.get("nature") and off["nature"] in valid_natures:
                        product.nature = off["nature"]
            if float(item.quantity or 0) > 0:
                qty = float(item.quantity or 0)
                new_balance = float(product.quantity_in_stock or 0) + qty
                price = int(item.price_cents or 0)
                if price > 0:
                    product.cmp = round(price / qty, 2)
                _record_stock_movement(db, product, "purchase", qty, new_balance,
                                       product.cmp, datetime.date.today(),
                                       note="Achat (scan)", price_cents=price if price > 0 else None)
        session.status = "validated"
        session.validated_at = datetime.datetime.utcnow()
        if unmapped_tags:
            existing_pairs = workspace.product_with_unmapped_off_tags or []
            existing_pairs = [p for p in existing_pairs if not (p.get("tag") in unmapped_tags)]
            for tag in unmapped_tags:
                for item in items:
                    if item.barcode:
                        existing_pairs.append({"barcode": item.barcode, "tag": tag})
            workspace.product_with_unmapped_off_tags = existing_pairs
            existing_tags = set(workspace.unmapped_off_tags or [])
            existing_tags.update(unmapped_tags)
            workspace.unmapped_off_tags = sorted(existing_tags)
        db.commit()
        return {
            "status": "success",
            "items_created": len(created),
            "items_total": len(items),
            "errors": errors,
        }
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.post("/api/products")
def create_product(data: ProductCreate, admin_user: User = Depends(get_admin_user)):
    """Crée un article en stock (quantité 0) — admin only. Les valeurs nutritionnelles
    facultatives suivent le même format que la fiche produit (PATCH /api/products/{id})."""
    db = get_session()
    try:
        name = data.name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="Nom du produit requis")
        # Détection de doublon insensible aux accents : un nouveau nom « Prévost »
        # doit être refusé si « Prevost » existe déjà.
        name_norm = _strip_accents(name).lower()
        for p in db.query(Product).all():
            if _strip_accents(p.name or "").lower() == name_norm:
                raise HTTPException(status_code=400, detail="Un produit porte déjà ce nom")
        unit = _normalize_unit(data.unit or "g")
        if unit not in ("g", "ml", "unit"):
            raise HTTPException(status_code=400, detail="Unité invalide (g, ml ou unit)")
        ns = (data.nutriscore or "").strip().lower()
        if ns and ns not in ("a", "b", "c", "d", "e"):
            raise HTTPException(status_code=400, detail="Nutri-Score invalide (A-E)")
        if data.nova_group is not None and data.nova_group not in (1, 2, 3, 4):
            raise HTTPException(status_code=400, detail="Groupe NOVA invalide (1-4)")
        es = (data.ecoscore or "").strip().lower()
        if es and es not in ("a", "b", "c", "d", "e"):
            raise HTTPException(status_code=400, detail="Ecoscore invalide (A-E)")
        workspace = db.query(Workspace).first()
        product = Product(
            workspace_id=workspace.id,
            name=name,
            unit=unit,
            quantity_in_stock=0,
            cmp=0,
            barcode=(data.barcode or "").strip() or None,
            nutrition=data.nutrition or None,
            nutriscore=ns or None,
            nova_group=data.nova_group,
            ecoscore=es or None,
            labels=list(data.labels or []),
            allergens=list(data.allergens or []),
            restrictions=list(data.restrictions or []),
            nature=data.nature,
            safety_stock=(float(data.safety_stock) if data.safety_stock and data.safety_stock > 0 else None),
        )
        db.add(product)
        db.commit()
        db.refresh(product)
        return {"status": "success", "id": product.id, "name": product.name,
                "unit": product.unit, "quantity_in_stock": product.quantity_in_stock,
                "safety_stock": product.safety_stock}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.patch("/api/products/{product_id}")
def update_product_info(product_id: str, data: ProductInfoUpdate, admin_user: User = Depends(get_admin_user)):
    """Complète la fiche produit (nutrition, code-barres, Nutri-Score, NOVA—). Admin only."""
    db = get_session()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="Produit introuvable")
        if data.name is not None:
            product.name = data.name.strip() if data.name.strip() else product.name
        workspace = db.query(Workspace).first()
        if data.barcode is not None:
            product.barcode = data.barcode.strip() or None
            if product.barcode:
                off = _lookup_openfoodfacts(product.barcode)
                if off:
                    _apply_off_mapping(off, workspace)
                    if off.get("nutrition"):
                        product.nutrition = off["nutrition"]
                    if off.get("nutriscore"):
                        ns = (off["nutriscore"] or "").strip().lower()
                        if ns in ("a", "b", "c", "d", "e"):
                            product.nutriscore = ns
                    if off.get("nova_group"):
                        product.nova_group = off["nova_group"]
                    if off.get("ecoscore"):
                        product.ecoscore = off["ecoscore"]
                    if off.get("labels"):
                        product.labels = sorted(set((product.labels or []) + off["labels"]))
                    if off.get("allergens"):
                        product.allergens = sorted(set((product.allergens or []) + off["allergens"]))
                    if off.get("restrictions"):
                        product.restrictions = sorted(set((product.restrictions or []) + off["restrictions"]))
                    if off.get("nature"):
                        valid_natures = workspace.product_natures or DEFAULT_PRODUCT_NATURES if workspace else DEFAULT_PRODUCT_NATURES
                        product.nature = off["nature"] if off["nature"] in valid_natures else None
                    product.off_raw = off
                    if off.get("unmapped_allergens") or off.get("unmapped_labels") or off.get("unmapped_categories"):
                        unmapped = set()
                        for tag in (off.get("unmapped_allergens") or []):
                            unmapped.add(tag.lower().strip())
                        for tag in (off.get("unmapped_labels") or []):
                            unmapped.add(tag.lower().strip())
                        for tag in (off.get("unmapped_categories") or []):
                            unmapped.add(tag.lower().strip())
                        existing_pairs = workspace.product_with_unmapped_off_tags or []
                        existing_pairs = [p for p in existing_pairs if not (p.get("barcode") == product.barcode and p.get("tag") in unmapped)]
                        for tag in unmapped:
                            existing_pairs.append({"barcode": product.barcode, "tag": tag})
                        workspace.product_with_unmapped_off_tags = existing_pairs
                        existing_tags = set(workspace.unmapped_off_tags or [])
                        existing_tags.update(unmapped)
                        workspace.unmapped_off_tags = sorted(existing_tags)
        if data.nutrition is not None:
            if not isinstance(data.nutrition, dict):
                raise HTTPException(status_code=400, detail="Valeurs nutritionnelles invalides")
            product.nutrition = data.nutrition
        if data.nutriscore is not None:
            ns = (data.nutriscore or "").strip().lower()
            if ns not in ("a", "b", "c", "d", "e"):
                raise HTTPException(status_code=400, detail="Nutri-Score invalide (A-E)")
            product.nutriscore = ns
        if data.nova_group is not None:
            if data.nova_group not in (1, 2, 3, 4):
                raise HTTPException(status_code=400, detail="Groupe NOVA invalide (1-4)")
            product.nova_group = data.nova_group
        if data.ecoscore is not None:
            es = (data.ecoscore or "").strip().lower()
            if es and es not in ("a", "b", "c", "d", "e"):
                raise HTTPException(status_code=400, detail="Ecoscore invalide (A-E)")
            product.ecoscore = es or None
        if data.labels is not None:
            product.labels = data.labels
        if data.allergens is not None:
            product.allergens = data.allergens
        if data.restrictions is not None:
            product.restrictions = data.restrictions
        if data.nature is not None:
            product.nature = data.nature if data.nature else None
        if data.archived is not None:
            product.archived = data.archived
        if data.safety_stock is not None:
            # A.9 : seuil de sécurité. 0 ou négatif = pas de seuil (on remet à None).
            ss = data.safety_stock
            if ss and ss > 0:
                product.safety_stock = float(ss)
            else:
                product.safety_stock = None
        if data.unit is not None and data.unit.strip():
            raw_unit = data.unit.strip()
            new_base = _normalize_unit(raw_unit, workspace)
            if new_base not in ("g", "ml", "unit"):
                raise HTTPException(status_code=400, detail="Unité invalide (voir la table des unités dans Paramètres)")
            if new_base != product.unit:
                # Changement de base : le stock actuel est réinterprété dans la
                # nouvelle unité saisie puis converti vers sa base via la matrice.
                # Ex : 2 (pièces) — unité « kg » — 2 kg = 2000 g.
                old_qty, old_unit = product.quantity_in_stock, product.unit
                new_qty = _to_base_qty(old_qty, raw_unit, workspace)
                product.unit = new_base
                product.quantity_in_stock = new_qty
                _record_stock_movement(db, product, "adjust", new_qty - old_qty,
                                       product.quantity_in_stock, product.cmp,
                                       datetime.date.today(),
                                       note=f"Changement d'unité : {old_qty} {old_unit} — {new_qty} {new_base}")
        db.commit()
        db.refresh(product)
        return {
            "status": "success",
            "id": product.id, "name": product.name, "barcode": product.barcode,
            "nutrition": product.nutrition, "nutriscore": product.nutriscore,
            "nova_group": product.nova_group, "labels": product.labels, "allergens": product.allergens,
            "restrictions": product.restrictions, "nature": product.nature,
            "archived": product.archived,
            "safety_stock": product.safety_stock,
        }
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.delete("/api/products/{product_id}")
def delete_product(product_id: str, admin_user: User = Depends(get_admin_user)):
    """Supprime un produit et toutes ses données associées (mouvements, consommations). Admin only."""
    db = get_session()
    try:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail="Produit introuvable")
        pname = product.name
        # Supprimer les mouvements et consommations liés
        db.query(StockMovement).filter(StockMovement.product_id == product_id).delete(synchronize_session=False)
        db.query(StockConsumption).filter(StockConsumption.product_id == product_id).delete(synchronize_session=False)
        # Retirer le produit des recettes (recipes stockées en JSON)
        for recipe in db.query(Recipe).all():
            if recipe.ingredients:
                new_ings = [ing for ing in recipe.ingredients if ing.get("product_id") != product_id]
                if len(new_ings) != len(recipe.ingredients):
                    recipe.ingredients = list(new_ings)
        # Retirer le produit des menus hebdomadaires
        for menu in db.query(WeeklyMenu).all():
            if menu.entries:
                changed = False
                for entry in menu.entries:
                    for meal in entry.get("meals", []):
                        before = len(meal.get("ingredients", []))
                        meal["ingredients"] = [i for i in meal.get("ingredients", []) if i.get("product_id") != product_id]
                        if len(meal["ingredients"]) != before:
                            changed = True
                if changed:
                    menu.entries = [dict(e) for e in menu.entries]
        # Retirer le produit des menus favoris
        for fm in db.query(FavoriteMenu).all():
            if fm.dishes:
                new_dishes = [d for d in fm.dishes if d.get("product_id") != product_id]
                if len(new_dishes) != len(fm.dishes):
                    fm.dishes = new_dishes
        db.delete(product)
        db.commit()
        return {"status": "success", "deleted": pname}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.post("/api/products/remap-tags")
def remap_product_tags(admin_user: User = Depends(get_admin_user)):
    """Re-traduit les tags OpenFoodFacts (allergènes + labels) de tous les produits
    existants en utilisant la table de mapping courante. Admin only."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        if not ws:
            raise HTTPException(status_code=500, detail="Workspace introuvable")
        tag_map_list = _get_off_tag_map(ws)
        lookup = {e["off_tag"].lower().strip(): e["target"] for e in tag_map_list if isinstance(e, dict) and e.get("off_tag") and e.get("target")}
        products = db.query(Product).all()
        updated = 0
        for p in products:
            changed = False
            if p.allergens:
                new_allergens = set()
                for tag in p.allergens:
                    low = tag.lower().strip()
                    if low in lookup:
                        new_allergens.add(lookup[low])
                        if lookup[low] != tag:
                            changed = True
                    else:
                        new_allergens.add(tag)
                if changed:
                    p.allergens = sorted(new_allergens)
            if p.labels:
                new_labels = set()
                for tag in p.labels:
                    low = tag.lower().strip()
                    if low in lookup:
                        new_labels.add(lookup[low])
                        if lookup[low] != tag:
                            changed = True
                    else:
                        new_labels.add(tag)
                if changed:
                    p.labels = sorted(new_labels)
            if changed:
                updated += 1
        db.commit()
        return {"status": "success", "updated": updated, "total": len(products)}
    finally:
        db.close()

def propagate_all_rules(admin_user: User = Depends(get_admin_user)):
    """Applique les règles de propagation aux produits existants impactés.
    Ne parcourt que les produits ayant au moins une cible (label/allergène/régime/nature)
    correspondant à une source des règles. Admin only."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        if not ws:
            raise HTTPException(status_code=500, detail="Workspace introuvable")
        rules = ws.off_target_rules or []
        if not rules:
            return {"status": "success", "updated": 0, "total": 0, "message": "Aucune règle définie"}
        # Pré-calculer les sources pour filtrer les produits impactés
        sources = {rule.get("source", "") for rule in rules if rule.get("source")}
        valid_natures = ws.product_natures or DEFAULT_PRODUCT_NATURES
        products = db.query(Product).filter(Product.archived == False).all()
        impacted = []
        for p in products:
            targets = set(p.labels or []) | set(p.allergens or []) | set(p.restrictions or [])
            if p.nature:
                targets.add(p.nature)
            if targets & sources:
                impacted.append(p)
        updated = 0
        for p in impacted:
            labels = set(p.labels or [])
            allergens = set(p.allergens or [])
            restrictions = set(p.restrictions or [])
            nature = p.nature
            targets = labels | allergens | restrictions
            if nature:
                targets.add(nature)
            new_labels = set(labels)
            new_allergens = set(allergens)
            new_restrictions = set(restrictions)
            new_nature = nature
            for rule in rules:
                source = rule.get("source", "")
                if not source or source not in targets:
                    continue
                add_nature = rule.get("add_nature") or []
                if isinstance(add_nature, str):
                    add_nature = [add_nature]
                if add_nature and new_nature is None:
                    for n in add_nature:
                        if n in valid_natures:
                            new_nature = n
                            break
                for r in (rule.get("add_regime") or []):
                    new_restrictions.add(r)
                for l in (rule.get("add_label") or []):
                    new_labels.add(l)
                for a in (rule.get("add_allergen") or []):
                    new_allergens.add(a)
            if (new_labels != labels or new_allergens != allergens or
                    new_restrictions != restrictions or new_nature != nature):
                p.labels = sorted(new_labels)
                p.allergens = sorted(new_allergens)
                p.restrictions = sorted(new_restrictions)
                p.nature = new_nature
                updated += 1
        db.commit()
        return {"status": "success", "updated": updated, "total": len(impacted)}
    finally:
        db.close()

@app.get("/api/recipes")
def list_recipes(admin_user: User = Depends(get_admin_user)):
    """Recettes et coûts (admin only)."""
    db = get_session()
    try:
        recipes = db.query(Recipe).all()
        result = []
        for r in recipes:
            ingredients_detailed = []
            for ing in r.ingredients:
                prod = db.query(Product).filter(Product.id == ing["product_id"]).first()
                if prod:
                    ingredients_detailed.append({
                        "product_name": prod.name,
                        "amount": ing["amount"],
                        "unit": prod.unit,
                        "cmp_cents": prod.cmp
                    })
            result.append({
                "id": r.id,
                "name": r.name,
                "base_cost_cents": r.base_cost,
                "ingredients": ingredients_detailed
            })
        return result
    finally:
        db.close()

# ============================================================================
# KPIs / CONTR—LE DE GESTION (ADMIN ONLY)
# ============================================================================

@app.get("/api/kpis")
def get_kpi_report(admin_user: User = Depends(get_admin_user)):
    """Rapport de contrôle de gestion (admin only)."""
    db = get_session()
    try:
        attendances = db.query(Attendance).filter(Attendance.check_in != None).all()
        total_hours = 0
        for att in attendances:
            if att.check_in and att.check_out:
                try:
                    t1 = datetime.datetime.strptime(att.check_in, "%H:%M")
                    t2 = datetime.datetime.strptime(att.check_out, "%H:%M")
                    total_hours += (t2 - t1).seconds / 3600
                except Exception:
                    total_hours += 8
            else:
                total_hours += 8

        products = db.query(Product).all()
        stock_value_cents = sum(p.quantity_in_stock * p.cmp for p in products)

        hourly_rate_cents = 450
        daily_maintenance_cents = 350
        expected_revenue_cents = round(total_hours * hourly_rate_cents) + (len(attendances) * daily_maintenance_cents)

        recipes = db.query(Recipe).all()
        avg_recipe_cost_cents = round(sum(r.base_cost for r in recipes) / len(recipes)) if recipes else 0

        return {
            "total_hours": round(total_hours, 1),
            "stock_value_euros": round(stock_value_cents / 100, 2),
            "estimated_revenue_euros": round(expected_revenue_cents / 100, 2),
            "average_meal_cost_euros": round(avg_recipe_cost_cents / 100, 2),
            "coverage_gap_status": "green" if expected_revenue_cents > (stock_value_cents / 10) else "orange"
        }
    finally:
        db.close()

# ============================================================================
# RENTABILITâ PAR ENFANT (pointage &/ou rentabilité)
# ============================================================================

# Barème d'entretien par défaut (tranches horaires journalières, montant NULL = entretien
# du contrat). Les montants sont « à ajuster » par l'utilisateur dans Paramètres :
#   € 4 h — 3,00 € · 5-8 h — contrat · 9-10 h — 6,00 € · € 11 h — 7,50 €.
DEFAULT_ENTRETIEN_BAREME = [
    {"heures_min": 0, "montant_cents": 300},
    {"heures_min": 5, "montant_cents": None},
    {"heures_min": 9, "montant_cents": 600},
    {"heures_min": 11, "montant_cents": 750},
]

def _entretien_bareme(workspace):
    """Barème d'entretien configuré (tranches triées) ou défauts."""
    raw = (workspace.entretien_bareme if workspace and workspace.entretien_bareme else None)
    if not raw:
        return [dict(r) for r in DEFAULT_ENTRETIEN_BAREME]
    cleaned = []
    for r in raw:
        try:
            h_min = int(r.get("heures_min", 0))
        except (TypeError, ValueError):
            h_min = 0
        mc = r.get("montant_cents")
        cleaned.append({"heures_min": max(h_min, 0),
                        "montant_cents": (int(mc) if isinstance(mc, (int, float)) and not isinstance(mc, bool) and mc >= 0 else None)})
    cleaned.sort(key=lambda r: r["heures_min"])
    if not cleaned:
        return [dict(r) for r in DEFAULT_ENTRETIEN_BAREME]
    return cleaned

def _entretien_for_hours(bareme, hours, contract_fee):
    """Entretien d'une journée selon le barème : montant de la tranche contenant les
    heures réelles (montant NULL — entretien du contrat). Retourne (montant, surtaxe)
    où surtaxe = max(montant — entretien du contrat, 0) : c'est la base du préremplissage
    des « frais indirects » mensuels."""
    amount = contract_fee
    for row in reversed(bareme):
        if hours >= row["heures_min"]:
            amount = row["montant_cents"] if row["montant_cents"] is not None else contract_fee
            break
    return amount, max(amount - contract_fee, 0)


def _month_end(year: int, month: int) -> datetime.date:
    """Dernier jour calendaire d'un mois donné (helper partagé — DRY, cf. audit suite 43).
    Avant : 11 copies inline du même pattern (mois=12 — 31 déc sinon mois+1 — —1 jour)."""
    if month == 12:
        return datetime.date(year + 1, 1, 1) - datetime.timedelta(days=1)
    return datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)


def _next_month_start(year: int, month: int) -> datetime.date:
    """Premier jour du mois suivant (helper partagé — DRY, cf. audit suite 43)."""
    if month == 12:
        return datetime.date(year + 1, 1, 1)
    return datetime.date(year, month + 1, 1)


# Règle métier centralisée : une famille est "dans le périmètre" d'une période
# (rentabilité, paiements, présence) si son contrat chevauche la période.
# Indépendamment du champ `status` (qui peut être en retard de mise à jour par
# `_auto_update_family_status`). C'est la SOURCE DE VâRITâ pour savoir si une
# famille doit être comptée dans un calcul métier (cf. audit suite 43).
# Règle métier centralisée : heures supplémentaires (Code du travail, > 45 h/sem).
# Source de vérité : tout calcul "heures sup" doit appeler ce helper. Avant l'audit
# suite 43, deux versions existaient : alerte (plage hebdo globale) et families-stats
# (somme par enfant). Unifiées ici.
OVERTIME_WEEKLY_THRESHOLD_HOURS = 45.0


def _overtime_hours(weekly_hours: float) -> float:
    """Heures sup = max(0, total - 45). Si total <= 45, retourne 0."""
    return max(0.0, float(weekly_hours) - OVERTIME_WEEKLY_THRESHOLD_HOURS)


def _family_in_scope(family, period_start: datetime.date, period_end: datetime.date) -> bool:
    """Vrai si la famille a un contrat actif pendant [period_start, period_end].

    Remplace les 4 variantes divergentes trouvées dans l'audit suite 43 :
    - `_rentabilite_base_rows` : `status == 'active'` seulement
    - `list_expected_payments` : `status in ('active','pending')`
    - `_conges_legal` : `status == 'active'` + contrat chevauchant
    - `dashboard_families_stats` : `status == 'active'`

    Le contrat est actif si la période intersecte [contract_start_date, contract_end_date]
    (avec end_date=None = contrat sans fin).
    """
    if not family:
        return False
    if family.contract_start_date and family.contract_start_date > period_end:
        return False
    if family.contract_end_date and family.contract_end_date < period_start:
        return False
    return True


def _surtaxe_month(db, family, year, month):
    """Surtaxe d'entretien (barème — contrat) d'une famille sur un mois, tous enfants confondus :
    préremplit la ligne « Frais indirects » de Familles — Règlements."""
    workspace = family.workspace
    bareme = _entretien_bareme(workspace)
    start = datetime.date(year, month, 1)
    end = datetime.date(year + 1, 1, 1) - datetime.timedelta(days=1) if month == 12 else datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)
    reference = datetime.date(year, month, 15)
    total = 0
    for child in family.children:
        if not child.is_active:
            continue
        tariff = _current_child_tariff(child, family, today=reference)
        contract_fee = (tariff.maintenance_fee if tariff else family.maintenance_fee) or 0
        attendances = db.query(Attendance).filter(
            and_(
                Attendance.child_id == child.id,
                Attendance.date >= start,
                Attendance.date <= end,
                Attendance.absence_reason.is_(None),
            )
        ).all()
        for att in attendances:
            if att.maintenance_fee_cents is not None:
                continue  # frais particuliers : pas de barème
            hours = _real_hours_of(att)
            if hours <= 0:
                continue
            _, surtaxe = _entretien_for_hours(bareme, hours, contract_fee)
            total += surtaxe
    return total

def _indirect_of_period(db, family, start_date, end_date):
    """Frais indirects SAUVEGARDâS d'une famille pour les mois couvrant la période."""
    months = set()
    d = datetime.date(start_date.year, start_date.month, 1)
    while d <= end_date:
        months.add((d.year, d.month))
        if d.month == 12:
            d = datetime.date(d.year + 1, 1, 1)
        else:
            d = datetime.date(d.year, d.month + 1, 1)
    conds = [and_(FamilyIndirectCost.year == y, FamilyIndirectCost.month == m) for y, m in sorted(months)]
    return db.query(FamilyIndirectCost).filter(
        FamilyIndirectCost.family_id == family.id, or_(*conds)
    ).all() if conds else []

def _real_hours_of(att: Attendance) -> float:
    """Heures réelles d'une présence : enveloppe check_in—check_out ; sinon somme des plages."""
    if att.check_in and att.check_out:
        t1 = datetime.datetime.strptime(att.check_in, "%H:%M")
        t2 = datetime.datetime.strptime(att.check_out, "%H:%M")
        return (t2 - t1).seconds / 3600
    total = 0.0
    for rng in att.presence_ranges or []:
        try:
            t1 = datetime.datetime.strptime(rng["start"], "%H:%M")
            t2 = datetime.datetime.strptime(rng["end"], "%H:%M")
            total += (t2 - t1).seconds / 3600
        except Exception:
            continue
    return total

def _rentabilite_base_rows(db, start_date, end_date):
    """Heures réelles, consommation (repas + entretien) et revenu par enfant sur une période.
    Synchronise le statut des familles (auto-activation / auto-clôture) avant le calcul.
    L'entretien du jour utilise l'override (frais particuliers) s'il existe, sinon le barème
    d'entretien (tranche horaire — forfait ; montant NULL = entretien de la période tarifaire).
    Les frais indirects mensuels enregistrés (Familles — Règlements) sont répartis entre les
    enfants de la famille au prorata des jours de présence."""
    _auto_update_family_status(db)
    reference = datetime.date(start_date.year, start_date.month, 15)
    children = db.query(Child).filter(Child.is_active == True).order_by(Child.family_id).all()
    workspace = db.query(Workspace).first()
    bareme = _entretien_bareme(workspace)
    rows = []
    for child in children:
        fam = child.family
        # Règle unifiée (cf. suite 43) : contrat actif sur la période, peu importe
        # le champ `status` (qui peut être en retard de mise à jour par auto_update).
        if not _family_in_scope(fam, start_date, end_date):
            continue
        tariff = _current_child_tariff(child, fam, today=reference)
        hourly_rate = (tariff.hourly_rate if tariff else child.family.hourly_rate) or 0
        default_maintenance = (tariff.maintenance_fee if tariff else child.family.maintenance_fee) or 0
        meal_fee = _real_meal_fee(tariff)  # rentabilité = vraies valeurs enfant/famille, pas le défaut workspace

        attendances = db.query(Attendance).filter(
            and_(
                Attendance.child_id == child.id,
                Attendance.date >= start_date,
                Attendance.date <= end_date
            )
        ).all()

        real_hours = 0.0
        billed_hours = 0.0
        days_present = 0
        meal_days = 0
        consumption_cents = 0
        entretien_cents = 0
        surtaxe_cents = 0
        maintenance_override_days = 0
        for att in attendances:
            if att.absence_reason:
                # Absence : seules les heures retenues (facturées) comptent dans le revenu
                billed_hours += att.absence_billed_hours or 0
                continue
            hours = _real_hours_of(att)
            if hours <= 0 and not att.check_in:
                continue
            real_hours += hours
            billed_hours += hours
            days_present += 1
            if meal_fee > 0:
                meal_days += 1
            if att.maintenance_fee_cents is not None:
                maintenance = att.maintenance_fee_cents
                maintenance_override_days += 1
            else:
                maintenance, surtaxe = _entretien_for_hours(bareme, hours, default_maintenance)
                surtaxe_cents += surtaxe
            entretien_cents += maintenance
            consumption_cents += maintenance + meal_fee

        # Heures PRâVUES (planning) sur la période : ce que le contrat prévoit chaque jour
        planned_hours = 0.0
        d = start_date
        one_day = datetime.timedelta(days=1)
        while d <= end_date:
            if (not fam.contract_start_date or d >= fam.contract_start_date) and (not fam.contract_end_date or d <= fam.contract_end_date):
                planned_hours += _planned_hours_of(child, _schedule_weekday(d))
            d += one_day

        revenue_cents = round(billed_hours * hourly_rate)
        rows.append({
            "child_id": child.id,
            "child_name": f"{child.first_name} {child.last_name}",
            "family_id": child.family_id,
            "family_name": child.family.name if child.family else "Sans famille",
            "days_present": days_present,
            "meal_days": meal_days,
            "meals_billed_cents": meal_days * meal_fee,
            "real_hours": round(real_hours, 2),
            "planned_hours": round(planned_hours, 2),
            "billed_hours": round(billed_hours, 2),
            "hours_variance": round(billed_hours - planned_hours, 2),
            "revenue_cents": revenue_cents,
            "consumption_cents": consumption_cents,
            "entretien_cents": entretien_cents,
            "surtaxe_cents": surtaxe_cents,
            "indirect_cents": 0,
            "maintenance_override_days": maintenance_override_days
        })

    # Frais indirects mensuels enregistrés : répartis au prorata des jours de présence
    family_days = {}
    for r in rows:
        family_days[r["family_id"]] = family_days.get(r["family_id"], 0) + r["days_present"]
    for child in children:
        indirect_total = sum(ic.amount_cents or 0 for ic in _indirect_of_period(db, child.family, start_date, end_date))
        if not indirect_total:
            continue
        fam_days = family_days.get(child.family_id, 0)
        for r in rows:
            if r["child_id"] == child.id and fam_days > 0:
                share = round(indirect_total * r["days_present"] / fam_days)
                r["indirect_cents"] = share
                r["consumption_cents"] += share
    return rows

def _add_months(d, n):
    """Ajoute n mois à une date (sans dépendance dateutil), jour borné au max du mois."""
    import calendar
    y, m = d.year, d.month + n
    y += (m - 1) // 12
    m = (m - 1) % 12 + 1
    return datetime.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))

def _life_months_of(a):
    """Durée d'amortissement en mois (utilisée sur un objet ORM Asset déjà validé).
    Helper interne qui partage la même logique que _asset_life_months(data) mais
    sur un objet ORM (donc pas de validation 1-600, déjà faite à la création).
    """
    if a.useful_life_months is not None:
        return a.useful_life_months
    if a.useful_life_years is not None:
        return a.useful_life_years * 12
    return 60

def _amortization(db, start_date, end_date):
    """Amortissements linéaires des immobilisations sur la période [start_date, end_date].
    Amortissement au mois près sur le coût total (la valeur résiduelle n'est plus prise en
    compte — décision utilisateur) ; archivage automatique en fin de vie."""
    assets = db.query(FixedAsset).all()
    assets_info = []
    total_period = 0
    total_weekly = 0
    today = datetime.date.today()
    for a in assets:
        life_months = _life_months_of(a)
        months = max(life_months, 1)
        depreciable = max(a.cost_cents or 0, 0)
        end_of_life = _add_months(a.acquisition_date, months)
        total_days = max((end_of_life - a.acquisition_date).days + 1, 1)
        monthly = round(depreciable / months)
        annual = monthly * 12
        weekly = round(annual / 52)
        acq_start = max(a.acquisition_date, start_date)
        acq_end = min(end_date, end_of_life)
        period_days = max((acq_end - acq_start).days + 1, 0) if acq_end >= acq_start else 0
        period = round(depreciable * period_days / total_days) if period_days else 0
        elapsed_days = max((min(end_date, end_of_life) - a.acquisition_date).days + 1, 0)
        accumulated = min(depreciable, round(depreciable * elapsed_days / total_days))
        fully_amortized = end_of_life <= today or accumulated >= depreciable
        archived = bool(a.archived) or fully_amortized
        total_period += period
        total_weekly += weekly
        assets_info.append({
            "id": a.id,
            "name": a.name,
            "cost_cents": a.cost_cents,
            "acquisition_date": a.acquisition_date.isoformat(),
            "useful_life_years": a.useful_life_years or round(months / 12),
            "useful_life_months": months,
            "end_of_life": end_of_life.isoformat(),
            "monthly_cents": monthly,
            "annual_cents": annual,
            "weekly_cents": weekly,
            "period_cents": period,
            "accumulated_cents": accumulated,
            "net_value_cents": max((a.cost_cents or 0) - accumulated, 0),
            "fully_amortized": fully_amortized,
            "archived": archived,
            "archived_manually": bool(a.archived),
            "notes": a.notes or ""
        })
    return assets_info, total_period, total_weekly

def _allocate_amortization(rows, total_amort):
    """Répartit l'amortissement au prorata du revenu de chaque enfant (à défaut, parts égales)."""
    total_revenue = sum(r["revenue_cents"] for r in rows)
    n = len(rows) or 1
    for r in rows:
        if total_revenue > 0:
            share = round(total_amort * r["revenue_cents"] / total_revenue)
        else:
            share = total_amort // n
        r["amortization_cents"] = share
        # Entretien net : entretien encaissé — part d'amortissement (l'entretien sert à
        # couvrir l'usure du matériel ; négatif = l'entretien ne suffit pas).
        r["net_entretien_cents"] = r["entretien_cents"] - share
        r["profit_cents"] = r["revenue_cents"] - r["consumption_cents"] - share
    return rows

@app.get("/api/rentabilite")
def get_rentabilite(year: int, month: int = 1, mode: str = "month", admin_user: User = Depends(get_admin_user)):
    """Rentabilité par enfant sur un mois (mode=month) ou une année complète (mode=year).
    Inclut les frais d'immobilisation : amortissement de la période, réparti au prorata du revenu.
    En mode année, `series` contient la rentabilité mensuelle de chaque enfant (pour graphique)."""
    db = get_session()
    try:
        if mode not in ("month", "year"):
            raise HTTPException(status_code=400, detail="Mode invalide (month|year)")
        if mode == "month":
            if not (1 <= month <= 12):
                raise HTTPException(status_code=400, detail="Mois invalide")
            start_date = datetime.date(year, month, 1)
            end_date = _month_end(year, month)
        else:
            start_date = datetime.date(year, 1, 1)
            end_date = datetime.date(year, 12, 31)

        if mode == "year":
            # Série mensuelle par enfant + agrégation annuelle
            series_by_child = {}
            annual = {}
            for m in range(1, 13):
                m_start = datetime.date(year, m, 1)
                m_end = _month_end(year, m)
                m_rows = _rentabilite_base_rows(db, m_start, m_end)
                _, m_amort, _ = _amortization(db, m_start, m_end)
                m_rows = _allocate_amortization(m_rows, m_amort)
                label = f"{year}-{m:02d}"
                for r in m_rows:
                    series_by_child.setdefault(r["child_id"], {
                        "child_id": r["child_id"], "child_name": r["child_name"],
                        "family_name": r["family_name"], "points": []
                    })["points"].append({
                        "month": label,
                        "hours": r["real_hours"],
                        "planned_hours": r["planned_hours"],
                        "billed_hours": r["billed_hours"],
                        "revenue_cents": r["revenue_cents"],
                        "consumption_cents": r["consumption_cents"],
                        "amortization_cents": r["amortization_cents"],
                        "profit_cents": r["profit_cents"]
                    })
                    agg = annual.setdefault(r["child_id"], {
                        "child_id": r["child_id"], "child_name": r["child_name"], "family_name": r["family_name"],
                        "days_present": 0, "meal_days": 0, "meals_billed_cents": 0,
                        "real_hours": 0.0, "planned_hours": 0.0, "billed_hours": 0.0,
                        "hours_variance": 0.0, "revenue_cents": 0,
                        "consumption_cents": 0, "entretien_cents": 0, "surtaxe_cents": 0,
                        "indirect_cents": 0, "maintenance_override_days": 0,
                        "amortization_cents": 0, "net_entretien_cents": 0, "profit_cents": 0
                    })
                    agg["days_present"] += r["days_present"]
                    agg["meal_days"] += r["meal_days"]
                    agg["meals_billed_cents"] += r["meals_billed_cents"]
                    agg["real_hours"] += r["real_hours"]
                    agg["planned_hours"] += r["planned_hours"]
                    agg["billed_hours"] += r["billed_hours"]
                    agg["hours_variance"] += r["hours_variance"]
                    agg["revenue_cents"] += r["revenue_cents"]
                    agg["consumption_cents"] += r["consumption_cents"]
                    agg["entretien_cents"] += r["entretien_cents"]
                    agg["surtaxe_cents"] += r["surtaxe_cents"]
                    agg["indirect_cents"] += r["indirect_cents"]
                    agg["maintenance_override_days"] += r["maintenance_override_days"]
                    agg["amortization_cents"] += r["amortization_cents"]
                    agg["net_entretien_cents"] += r["net_entretien_cents"]
                    agg["profit_cents"] += r["profit_cents"]
            rows = [annual[cid] for cid in annual]
            rows.sort(key=lambda r: (r["family_name"], r["child_name"]))
            for r in rows:
                r["real_hours"] = round(r["real_hours"], 2)
            series = list(series_by_child.values())
        else:
            rows = _rentabilite_base_rows(db, start_date, end_date)
            _, total_amort, total_weekly = _amortization(db, start_date, end_date)
            rows = _allocate_amortization(rows, total_amort)
            series = []

        assets_info, total_period, total_weekly = _amortization(db, start_date, end_date)
        total_entretien = sum(r["entretien_cents"] for r in rows)
        weeks = max(round((end_date - start_date).days / 7), 1)
        entretien_weekly = round(total_entretien / weeks)

        # Repas facturés vs stock consommé : la valeur des ingrédients sortis du stock
        # (menus appliqués) doit être couverte par les repas facturés aux familles.
        total_meal_days = sum(r.get("meal_days", 0) for r in rows)
        total_meals_billed_cents = sum(r.get("meals_billed_cents", 0) for r in rows)
        cons_total = 0
        for c in db.query(StockConsumption).filter(
                StockConsumption.date >= start_date,
                StockConsumption.date <= end_date).all():
            cons_total += (c.quantity or 0) * (c.cmp_cents or 0)
        repas_coverage_pct = round(total_meals_billed_cents / cons_total * 100) if cons_total else None

        return {
            "mode": mode,
            "year": year,
            "month": month,
            "rows": rows,
            "series": series,
            "amortization": {
                "assets": assets_info,
                "total_period_cents": total_period,
                "total_weekly_cents": total_weekly,
                "entretien_period_cents": total_entretien,
                "entretien_weekly_cents": entretien_weekly,
                "entretien_covers_amortization": entretien_weekly >= total_weekly
            },
            "repas": {
                "meal_days": total_meal_days,
                "billed_cents": total_meals_billed_cents,
                "stock_cents": cons_total,
                "coverage_pct": repas_coverage_pct
            }
        }
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

def _planned_hours_of(child, weekday):
    """Heures planifiées (planning hebdo) pour un enfant un jour de semaine (1=Lun..7=Dim)."""
    if not child.schedules:
        return 0.0
    for sch in child.schedules:
        if sch.day_of_week != weekday or not sch.planned_arrival or not sch.planned_departure:
            continue
        try:
            t1 = datetime.datetime.strptime(sch.planned_arrival, "%H:%M")
            t2 = datetime.datetime.strptime(sch.planned_departure, "%H:%M")
            if t2 > t1:
                return (t2 - t1).seconds / 3600
        except Exception:
            continue
    return 0.0

def _schedule_weekday(date):
    """ISO weekday SQLAlchemy (1=Monday..7=Sunday)."""
    return date.isoweekday()

@app.get("/api/rentabilite/daily")
def get_rentabilite_daily(year: int, month: int, child_id: Optional[str] = None,
                          admin_user: User = Depends(get_admin_user)):
    """Détail journalier de la rentabilité sur un mois : par enfant, chaque jour du mois
    (heures réelles vs prévues, heures anormales, origine de la consommation = repas + entretien,
    revenu, part d'amortissement du jour). Alimente le mini-calendrier et la modal amortissement."""
    db = get_session()
    try:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        start = datetime.date(year, month, 1)
        end = _month_end(year, month)
        reference = datetime.date(year, month, 15)

        q = db.query(Child).filter(Child.is_active == True)
        if child_id:
            q = q.filter(Child.id == child_id)
        children = q.order_by(Child.family_id).all()

        # Amortissement du mois, réparti au prorata du revenu (même logique que _allocate_amortization)
        _, m_amort, _ = _amortization(db, start, end)

        def days_in_month(d):
            n = (end - d).days + 1
            return [(d + datetime.timedelta(days=i)) for i in range(max(n, 0))]

        month_days = days_in_month(start)
        # Revenus mensuels par enfant (pré-calcul) pour répartir l'amortissement au prorata
        child_rev = {}
        att_batch = {c.id: {} for c in children}
        for c in children:
            for a in db.query(Attendance).filter(
                    and_(Attendance.child_id == c.id, Attendance.date >= start, Attendance.date <= end)).all():
                att_batch[c.id][a.date] = a
        for c in children:
            tariff = _current_child_tariff(c, c.family, today=reference)
            hr = (tariff.hourly_rate if tariff else c.family.hourly_rate) or 0
            rev = 0.0
            for d in month_days:
                a = att_batch[c.id].get(d)
                if a and not a.absence_reason and (_real_hours_of(a) > 0 or a.check_in):
                    rev += _real_hours_of(a) * hr
                elif a and a.absence_reason and (a.absence_billed_hours or 0) > 0:
                    rev += (a.absence_billed_hours or 0) * hr
            child_rev[c.id] = rev
        total_month_revenue = sum(child_rev.values())

        out_children = []
        workspace = db.query(Workspace).first()
        bareme = _entretien_bareme(workspace)
        for child in children:
            tariff = _current_child_tariff(child, child.family, today=reference)
            hourly_rate = (tariff.hourly_rate if tariff else child.family.hourly_rate) or 0
            default_maintenance = (tariff.maintenance_fee if tariff else child.family.maintenance_fee) or 0
            meal_fee = _real_meal_fee(tariff)  # rentabilité = vraies valeurs enfant/famille, pas le défaut workspace

            att_map = att_batch[child.id]

            day_rows = []
            present_days = 0
            total_revenue = 0.0
            for d in month_days:
                att = att_map.get(d)
                planned = _planned_hours_of(child, _schedule_weekday(d))
                real = 0.0
                status = "weekend"
                check_in = check_out = absence_reason = None
                override = None
                absence_billed_hours = 0.0
                if d.isoweekday() >= 6:
                    status = "weekend"
                elif att:
                    if att.absence_reason:
                        status = "absent"
                        absence_reason = att.absence_reason
                        absence_billed_hours = att.absence_billed_hours or 0
                    else:
                        hrs = _real_hours_of(att)
                        if hrs > 0 or att.check_in:
                            real = hrs
                            status = "present"
                            check_in = att.check_in
                            check_out = att.check_out
                            override = att.maintenance_fee_cents
                if status == "present":
                    present_days += 1
                    total_revenue += real * hourly_rate
                billed = real + absence_billed_hours
                if status == "present" and override is not None:
                    entretien = override
                    surtaxe = 0
                elif status == "present":
                    entretien, surtaxe = _entretien_for_hours(bareme, real, default_maintenance)
                else:
                    entretien, surtaxe = 0, 0
                day_rows.append({
                    "date": d.isoformat(),
                    "status": status,
                    "planned_hours": round(planned, 2),
                    "real_hours": round(real, 2),
                    "billed_hours": round(billed, 2),
                    "absence_billed_hours": round(absence_billed_hours, 2),
                    "extra_hours": round(real - planned, 2),
                    "is_abnormal": status == "present" and planned > 0 and (real - planned) > 1.0,
                    "check_in": check_in,
                    "check_out": check_out,
                    "absence_reason": absence_reason,
                    "maintenance_override": override is not None,
                    "meal_fee_cents": meal_fee if status == "present" else 0,
                    "entretien_cents": entretien,
                    "surtaxe_cents": surtaxe,
                    "consumption_cents": (meal_fee + entretien) if status == "present" else 0,
                    "revenue_cents": round(billed * hourly_rate),
                })

            # Part d'amortissement du mois pour cet enfant (prorata revenu), lissée sur ses jours présents
            child_month_amort = 0
            if total_month_revenue > 0 and m_amort > 0:
                child_month_amort = round(m_amort * total_revenue / total_month_revenue)
            daily_amort = round(child_month_amort / present_days) if present_days else 0
            for r in day_rows:
                r["amortization_cents"] = daily_amort if r["status"] == "present" else 0

            out_children.append({
                "child_id": child.id,
                "child_name": f"{child.first_name} {child.last_name}",
                "family_name": child.family.name if child.family else "Sans famille",
                "hourly_rate_cents": hourly_rate,
                "monthly_amortization_cents": child_month_amort,
                "days": day_rows
            })

        # Somme globale du mois (pour la modal amortissement)
        _, total_amort, total_weekly = _amortization(db, start, end)
        return {
            "year": year,
            "month": month,
            "children": out_children,
            "amortization": {
                "total_period_cents": total_amort,
                "total_weekly_cents": total_weekly,
            }
        }
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

# ---- Immobilisations (frais d'immobilisation, amortissement) ----

class FixedAssetCreate(BaseModel):
    name: str
    cost_cents: int
    acquisition_date: str
    useful_life_months: Optional[int] = None
    useful_life_years: Optional[int] = None   # rétrocompat : remplacé par —12
    notes: Optional[str] = None

class FixedAssetUpdate(BaseModel):
    name: Optional[str] = None
    cost_cents: Optional[int] = None
    acquisition_date: Optional[str] = None
    useful_life_months: Optional[int] = None
    useful_life_years: Optional[int] = None   # rétrocompat : remplacé par —12
    archived: Optional[bool] = None
    notes: Optional[str] = None

# ---- Suivi réglementaire : agréments & contrôles ----

class AgrementCreate(BaseModel):
    titre: str = "Agrément"
    date_applicabilite: Optional[str] = None   # format YYYY-MM-DD
    date_expiration: Optional[str] = None
    notes: Optional[str] = None

class AgrementUpdate(BaseModel):
    titre: Optional[str] = None
    date_applicabilite: Optional[str] = None
    date_expiration: Optional[str] = None
    notes: Optional[str] = None

class ControleCreate(BaseModel):
    date_controle: str
    organisme: Optional[str] = None
    resultat: Optional[str] = None
    compte_rendu: Optional[str] = None
    notes: Optional[str] = None

class ControleUpdate(BaseModel):
    date_controle: Optional[str] = None
    organisme: Optional[str] = None
    resultat: Optional[str] = None
    compte_rendu: Optional[str] = None
    notes: Optional[str] = None

def _asset_life_months(data) -> int:
    """Durée de vie en mois à partir des champs create/update (priorité aux mois).
    Valide que la durée est entre 1 et 600 mois (sinon 400)."""
    if getattr(data, 'useful_life_months', None) is not None:
        months = data.useful_life_months
    elif getattr(data, 'useful_life_years', None) is not None:
        months = data.useful_life_years * 12
    else:
        months = 60
    if not (1 <= months <= 600):
        raise HTTPException(status_code=400, detail="Durée d'amortissement : entre 1 et 600 mois")
    return months

@app.get("/api/assets")
def list_assets(include_archived: bool = True, admin_user: User = Depends(get_admin_user)):
    """Immobilisations avec amortissement calculé (mensuel, annuel, hebdo, cumulé, valeur nette).
    Par défaut les actifs archivés (fin de vie ou manuellement) sont inclus."""
    db = get_session()
    try:
        assets_info, total_period, total_weekly = _amortization(
            db, datetime.date(datetime.datetime.utcnow().year, 1, 1), datetime.date.today()
        )
        if not include_archived:
            assets_info = [a for a in assets_info if not a["archived"]]
        return {"assets": assets_info, "total_weekly_cents": total_weekly, "total_period_cents": total_period}
    finally:
        db.close()

@app.post("/api/assets")
def create_asset(data: FixedAssetCreate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        if not data.name.strip():
            raise HTTPException(status_code=400, detail="Nom requis")
        if data.cost_cents < 0:
            raise HTTPException(status_code=400, detail="Coût invalide")
        months = _asset_life_months(data)
        try:
            acq = datetime.datetime.strptime(data.acquisition_date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date d'acquisition invalide (format YYYY-MM-DD)")
        workspace = db.query(Workspace).first()
        asset = FixedAsset(
            workspace_id=workspace.id,
            name=data.name.strip(),
            cost_cents=data.cost_cents,
            acquisition_date=acq,
            useful_life_years=round(months / 12),
            useful_life_months=months,
            notes=(data.notes or "").strip() or None
        )
        db.add(asset)
        db.commit()
        db.refresh(asset)
        return {"status": "success", "asset_id": asset.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.patch("/api/assets/{asset_id}")
def update_asset(asset_id: str, data: FixedAssetUpdate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        asset = db.query(FixedAsset).filter(FixedAsset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="Immobilisation introuvable")
        if data.name is not None:
            if not data.name.strip():
                raise HTTPException(status_code=400, detail="Nom requis")
            asset.name = data.name.strip()
        if data.cost_cents is not None:
            if data.cost_cents < 0:
                raise HTTPException(status_code=400, detail="Coût invalide")
            asset.cost_cents = data.cost_cents
        if data.useful_life_months is not None or data.useful_life_years is not None:
            months = _asset_life_months(data)
            asset.useful_life_months = months
            asset.useful_life_years = round(months / 12)
        if data.archived is not None:
            asset.archived = data.archived
        if data.acquisition_date is not None:
            try:
                asset.acquisition_date = datetime.datetime.strptime(data.acquisition_date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date d'acquisition invalide (format YYYY-MM-DD)")
        if data.notes is not None:
            asset.notes = data.notes.strip() or None
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.delete("/api/assets/{asset_id}")
def delete_asset(asset_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        asset = db.query(FixedAsset).filter(FixedAsset.id == asset_id).first()
        if not asset:
            raise HTTPException(status_code=404, detail="Immobilisation introuvable")
        db.delete(asset)
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

# ============================================================================
# SUIVI RâGLEMENTAIRE : AGRâMENTS & CONTR—LES
# ============================================================================

def _parse_date_str(value: str, field_name: str):
    try:
        return datetime.datetime.strptime(value, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail=f"{field_name} invalide (format YYYY-MM-DD)")

def _agrement_dict(a: Agrement, today: datetime.date) -> dict:
    """Sérialise un agrément avec statut dérivé (en_cours / futur / expire / sans_echance)
    et jours restants avant échéance (négatif si dépassée)."""
    statut = "sans_echance"
    jours_restants = None
    if a.date_expiration:
        jours_restants = (a.date_expiration - today).days
        if jours_restants < 0:
            statut = "expire"
        elif a.date_applicabilite and today < a.date_applicabilite:
            statut = "futur"
        else:
            statut = "en_cours"
    elif a.date_applicabilite:
        statut = "en_cours" if today >= a.date_applicabilite else "futur"
    return {
        "id": a.id,
        "titre": a.titre,
        "date_applicabilite": a.date_applicabilite.isoformat() if a.date_applicabilite else None,
        "date_expiration": a.date_expiration.isoformat() if a.date_expiration else None,
        "notes": a.notes,
        "statut": statut,
        "jours_restants": jours_restants,
        "attachments": json.loads(a.attachments) if a.attachments else [],
    }

@app.get("/api/agrements")
def list_agrements(admin_user: User = Depends(get_admin_user)):
    """Historique des agréments de la structure, du plus récent au plus ancien."""
    db = get_session()
    try:
        today = datetime.date.today()
        agrements = db.query(Agrement).order_by(
            Agrement.date_expiration.desc().nullslast(), Agrement.created_at.desc()).all()
        return {"agrements": [_agrement_dict(a, today) for a in agrements]}
    finally:
        db.close()

@app.post("/api/agrements")
def create_agrement(data: AgrementCreate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        titre = (data.titre or "").strip() or "Agrément"
        if data.date_applicabilite is not None and data.date_expiration is not None:
            deb = _parse_date_str(data.date_applicabilite, "Date d'applicabilité")
            fin = _parse_date_str(data.date_expiration, "Date d'échéance")
            if fin < deb:
                raise HTTPException(status_code=400, detail="La date d'échéance doit être après la date d'applicabilité")
        workspace = db.query(Workspace).first()
        agrement = Agrement(
            workspace_id=workspace.id,
            titre=titre,
            date_applicabilite=_parse_date_str(data.date_applicabilite, "Date d'applicabilité") if data.date_applicabilite else None,
            date_expiration=_parse_date_str(data.date_expiration, "Date d'échéance") if data.date_expiration else None,
            notes=(data.notes or "").strip() or None
        )
        db.add(agrement)
        db.commit()
        db.refresh(agrement)
        return {"status": "success", "agrement_id": agrement.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.patch("/api/agrements/{agrement_id}")
def update_agrement(agrement_id: str, data: AgrementUpdate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        agrement = db.query(Agrement).filter(Agrement.id == agrement_id).first()
        if not agrement:
            raise HTTPException(status_code=404, detail="Agrément introuvable")
        if data.titre is not None:
            agrement.titre = data.titre.strip() or "Agrément"
        if data.date_applicabilite is not None:
            agrement.date_applicabilite = _parse_date_str(data.date_applicabilite, "Date d'applicabilité")
        if data.date_expiration is not None:
            agrement.date_expiration = _parse_date_str(data.date_expiration, "Date d'échéance")
        if data.date_applicabilite is not None or data.date_expiration is not None:
            if agrement.date_applicabilite and agrement.date_expiration and agrement.date_expiration < agrement.date_applicabilite:
                raise HTTPException(status_code=400, detail="La date d'échéance doit être après la date d'applicabilité")
        if data.notes is not None:
            agrement.notes = data.notes.strip() or None
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.delete("/api/agrements/{agrement_id}")
def delete_agrement(agrement_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        agrement = db.query(Agrement).filter(Agrement.id == agrement_id).first()
        if not agrement:
            raise HTTPException(status_code=404, detail="Agrément introuvable")
        db.delete(agrement)
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.get("/api/controles")
def list_controles(admin_user: User = Depends(get_admin_user)):
    """Historique des contrôles de la structure, du plus récent au plus ancien."""
    db = get_session()
    try:
        controles = db.query(Controle).order_by(
            Controle.date_controle.desc(), Controle.created_at.desc()).all()
        return {"controles": [
            {
                "id": c.id,
                "date_controle": c.date_controle.isoformat() if c.date_controle else None,
                "organisme": c.organisme,
                "resultat": c.resultat,
                "compte_rendu": c.compte_rendu,
                "notes": c.notes,
                "attachments": json.loads(c.attachments) if c.attachments else [],
            } for c in controles]}
    finally:
        db.close()

@app.post("/api/controles")
def create_controle(data: ControleCreate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        date_c = _parse_date_str(data.date_controle, "Date du contrôle")
        workspace = db.query(Workspace).first()
        controle = Controle(
            workspace_id=workspace.id,
            date_controle=date_c,
            organisme=(data.organisme or "").strip() or None,
            resultat=(data.resultat or "").strip() or None,
            compte_rendu=(data.compte_rendu or "").strip() or None,
            notes=(data.notes or "").strip() or None
        )
        db.add(controle)
        db.commit()
        db.refresh(controle)
        return {"status": "success", "controle_id": controle.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.patch("/api/controles/{controle_id}")
def update_controle(controle_id: str, data: ControleUpdate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        controle = db.query(Controle).filter(Controle.id == controle_id).first()
        if not controle:
            raise HTTPException(status_code=404, detail="Contrôle introuvable")
        if data.date_controle is not None:
            controle.date_controle = _parse_date_str(data.date_controle, "Date du contrôle")
        if data.organisme is not None:
            controle.organisme = data.organisme.strip() or None
        if data.resultat is not None:
            controle.resultat = data.resultat.strip() or None
        if data.compte_rendu is not None:
            controle.compte_rendu = data.compte_rendu.strip() or None
        if data.notes is not None:
            controle.notes = data.notes.strip() or None
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.delete("/api/controles/{controle_id}")
def delete_controle(controle_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        controle = db.query(Controle).filter(Controle.id == controle_id).first()
        if not controle:
            raise HTTPException(status_code=404, detail="Contrôle introuvable")
        db.delete(controle)
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

# ============================================================================
# RELEVâS D'HEURES MENSUELS
# ============================================================================

def _compute_monthly_report(db, family, year: int, month: int) -> dict:
    """Construit le relevé mensuel d'une famille (partagé JSON + PDF)."""
    start_date = datetime.date(year, month, 1)
    if month == 12:
        end_date = datetime.date(year + 1, 1, 1) - datetime.timedelta(days=1)
    else:
        end_date = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)

    report = {
        "family_name": family.name,
        "month": f"{month:02d}/{year}",
        "children": [],
        "total_hours": 0
    }

    for child in family.children:
        if not child.is_active:
            continue
        attendances = db.query(Attendance).filter(
            and_(
                Attendance.child_id == child.id,
                Attendance.date >= start_date,
                Attendance.date <= end_date,
                Attendance.check_in != None,
                Attendance.check_out != None
            )
        ).order_by(Attendance.date).all()

        child_hours = 0
        days_list = []
        for att in attendances:
            check_in_parts = att.check_in.split(":")
            check_out_parts = att.check_out.split(":")
            check_in_mins = int(check_in_parts[0]) * 60 + int(check_in_parts[1])
            check_out_mins = int(check_out_parts[0]) * 60 + int(check_out_parts[1])
            duration_hours = (check_out_mins - check_in_mins) / 60
            child_hours += duration_hours
            days_list.append({
                "date": att.date.isoformat(),
                "check_in": att.check_in,
                "check_out": att.check_out,
                "duration": round(duration_hours, 2)
            })

        # Absences facturées (heures retenues) : ajoutées au relevé
        absences = db.query(Attendance).filter(
            and_(
                Attendance.child_id == child.id,
                Attendance.date >= start_date,
                Attendance.date <= end_date,
                Attendance.absence_reason.isnot(None),
                Attendance.absence_billed_hours > 0
            )
        ).order_by(Attendance.date).all()
        for att in absences:
            h = round(att.absence_billed_hours or 0, 2)
            child_hours += h
            days_list.append({
                "date": att.date.isoformat(),
                "check_in": "Absence",
                "check_out": att.absence_reason or "",
                "absence": att.absence_reason or "",
                "duration": h
            })

        report["children"].append({
            "name": f"{child.first_name} {child.last_name}",
            "total_hours": round(child_hours, 2),
            "days": days_list
        })
        report["total_hours"] += child_hours

    report["total_hours"] = round(report["total_hours"], 2)
    return report

def _format_amount(cents: int) -> str:
    """Formate des centimes en euros (ex: 2450 -> "24,50 €")."""
    return f"{cents / 100:.2f}".replace(".", ",") + " €"

@app.get("/api/reports/monthly/{year}/{month}/{family_id}")
def get_monthly_report(
    year: int,
    month: int,
    family_id: str,
    current_user: User = Depends(get_current_user)
):
    """Relevé d'heures mensuel (JSON). Le parent ne voit que SA famille (AUTH-02)."""
    db = get_session()
    try:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        if current_user.role == "parent" and current_user.family_id != family_id:
            raise HTTPException(status_code=403, detail="Accès refusé : vous ne pouvez consulter ou modifier que les données de votre propre famille. Vérifiez le compte utilisé.")

        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable pour cet identifiant. Vérifiez que la famille existe toujours dans l'outil.")

        return _compute_monthly_report(db, family, year, month)
    finally:
        db.close()

@app.get("/api/reports/monthly/{year}/{month}/{family_id}/pdf")
def get_monthly_report_pdf(
    year: int,
    month: int,
    family_id: str,
    current_user: User = Depends(get_current_user)
):
    """Export PDF du relevé mensuel (admin : toutes familles, parent : sa famille)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    import io

    db = get_session()
    try:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        if current_user.role == "parent" and current_user.family_id != family_id:
            raise HTTPException(status_code=403, detail="Accès refusé : vous ne pouvez consulter ou modifier que les données de votre propre famille. Vérifiez le compte utilisé.")

        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable pour cet identifiant. Vérifiez que la famille existe toujours dans l'outil.")

        report = _compute_monthly_report(db, family, year, month)
        workspace = db.query(Workspace).first()
        tool_name = (workspace.tool_name if workspace and workspace.tool_name else "Mon outil d'accueil")
        indirect = db.query(FamilyIndirectCost).filter(
            FamilyIndirectCost.family_id == family.id,
            FamilyIndirectCost.year == year,
            FamilyIndirectCost.month == month
        ).first()

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=20 * 2.83, leftMargin=20 * 2.83,
                                topMargin=20 * 2.83, bottomMargin=20 * 2.83)
        styles = getSampleStyleSheet()
        elements = []

        elements.append(Paragraph(f"{tool_name} - Relevé d'accueil", styles["Title"]))
        elements.append(Paragraph(f"Famille : {report['family_name']}", styles["Heading2"]))
        elements.append(Paragraph(f"Période : {report['month']}", styles["Heading3"]))
        elements.append(Spacer(1, 10))

        for child in report["children"]:
            elements.append(Paragraph(f"{child['name']} - Total : {child['total_hours']} h", styles["Heading3"]))
            if not child["days"]:
                elements.append(Paragraph("Aucun accueil ce mois-ci.", styles["BodyText"]))
            else:
                data = [["Date", "Arrivée", "Départ", "Durée (h)"]]
                for day in child["days"]:
                    data.append([day["date"],
                                 day.get("absence") or day["check_in"],
                                 day["check_out"],
                                 f"{day['duration']}".replace(".", ",")])
                table = Table(data, colWidths=[80, 55, 55, 55])
                table.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e7ff")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ]))
                elements.append(table)
            elements.append(Spacer(1, 8))

        elements.append(Paragraph(f"<b>Total du mois : {report['total_hours']} h</b>", styles["Heading3"]))
        if indirect:
            euros = f"{indirect.amount_cents / 100:.2f}".replace(".", ",")
            elements.append(Spacer(1, 6))
            elements.append(Paragraph(
                f"<b>{indirect.label or 'Frais indirects'} : {euros} €</b>",
                styles["Heading3"]))
        montant = _family_month_montant(db, family, year, month)
        if montant:
            elements.append(Spacer(1, 6))
            elements.append(Paragraph(
                f"<b>Montant facturé : {montant / 100:.2f} €</b>",
                styles["Heading3"]))

        doc.build(elements)
        pdf_bytes = buffer.getvalue()
        buffer.close()

        filename = f"releve_{report['month'].replace('/', '-')}_{family.name.replace(' ', '_')}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )
    finally:
        db.close()


def _family_month_montant(db, family, year: int, month: int) -> int:
    """Montant facturé d'une famille pour un mois donné (centimes) — mêmes règles que le bulletin.

    Revenu = heures facturées — taux horaire ; + entretien (override par jour ou barème) ; + repas.
    Retourne 0 si aucun enfant actif ou aucune présence.
    """
    start_date = datetime.date(year, month, 1)
    end_date = (_month_end(year, month))
    tariff = _current_tariff(family, today=datetime.date(year, month, 15))
    hourly_rate = (tariff.hourly_rate if tariff else family.hourly_rate) or 0
    maintenance_default = (tariff.maintenance_fee if tariff else family.maintenance_fee) or 0
    meal_fee = _real_meal_fee(tariff)
    bareme_entretien = _entretien_bareme(db.query(Workspace).first())
    total = 0
    for child in family.children:
        if not child.is_active:
            continue
        attendances = db.query(Attendance).filter(and_(
            Attendance.child_id == child.id,
            Attendance.date >= start_date,
            Attendance.date <= end_date
        )).all()
        billed_hours = 0.0
        entretien = 0
        surtaxe = 0
        meals = 0
        for att in attendances:
            if att.absence_reason:
                h = att.absence_billed_hours or 0
                billed_hours += h
                continue
            hours = _real_hours_of(att)
            if hours <= 0 and not att.check_in:
                continue
            billed_hours += hours
            if att.maintenance_fee_cents is not None:
                maintenance = att.maintenance_fee_cents
            else:
                maintenance, s = _entretien_for_hours(bareme_entretien, hours, maintenance_default)
                surtaxe += s
            entretien += maintenance
            meals += meal_fee
        total += round(billed_hours * hourly_rate) + entretien + meals + surtaxe
    return total


@app.get("/api/families/{family_id}/payment-certificate/{year}")
def get_payment_certificate(
    family_id: str,
    year: int,
    current_user: User = Depends(get_current_user)
):
    """Attestation annuelle de paiement (PDF) pour crédit d'impôt."""
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    import io

    db = get_session()
    try:
        if current_user.role == "parent" and current_user.family_id != family_id:
            raise HTTPException(status_code=403, detail="Accès refusé : vous ne pouvez consulter ou modifier que les données de votre propre famille. Vérifiez le compte utilisé.")

        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable pour cet identifiant. Vérifiez que la famille existe toujours dans l'outil.")

        payments = db.query(FamilyPayment).filter(
            FamilyPayment.family_id == family_id,
            FamilyPayment.year == year
        ).order_by(FamilyPayment.month).all()

        workspace = db.query(Workspace).first()
        tool_name = (workspace.tool_name if workspace and workspace.tool_name else "Mon outil d'accueil")

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=20 * 2.83, leftMargin=20 * 2.83,
                                topMargin=20 * 2.83, bottomMargin=20 * 2.83)
        styles = getSampleStyleSheet()
        elements = []

        elements.append(Paragraph(f"{tool_name} - Attestation annuelle de paiement", styles["Title"]))
        elements.append(Paragraph(f"Famille : {family.name}", styles["Heading2"]))
        elements.append(Paragraph(f"Année : {year}", styles["Heading3"]))
        elements.append(Spacer(1, 10))

        if not payments:
            elements.append(Paragraph("Aucun règlement enregistré cette année.", styles["BodyText"]))
        else:
            data = [["Mois", "Statut", "Montant facturé", "Date paiement", "Commentaire"]]
            total_paid = 0
            for p in payments:
                montant = _family_month_montant(db, family, p.year, p.month)
                if p.status in ("payé", "partiel"):
                    total_paid += montant
                data.append([
                    f"{p.month:02d}/{p.year}",
                    p.status,
                    f"{montant / 100:.2f} €",
                    p.payment_date.isoformat() if p.payment_date else "—",
                    p.comment or ""
                ])
            data.append(["", "Total", f"{total_paid / 100:.2f} €", "", ""])

            table = Table(data, colWidths=[50, 60, 70, 70, 120])
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e7ff")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#f3f4f6")),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
            ]))
            elements.append(table)
            elements.append(Spacer(1, 10))
            elements.append(Paragraph(
                "Cette attestation récapitule les sommes versées au titre de l'accueil de l'enfant. "
                "Elle est établie à des fins de déclaration fiscale (crédit d'impôt).",
                styles["BodyText"]
            ))

        doc.build(elements)
        pdf_bytes = buffer.getvalue()
        buffer.close()

        filename = f"attestation_{year}_{family.name.replace(' ', '_')}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )
    finally:
        db.close()


@app.get("/api/reglementaire/export-pdf")
def reglementaire_export_pdf(admin_user: User = Depends(get_admin_user)):
    """Export PDF de l'historique réglementaire (agréments + contrôles)."""
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet
    import io

    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        tool_name = (workspace.tool_name if workspace and workspace.tool_name else "Mon outil d'accueil")
        today = datetime.date.today()

        agrements = db.query(Agrement).order_by(Agrement.date_expiration.desc().nullslast(), Agrement.created_at.desc()).all()
        controles = db.query(Controle).order_by(Controle.date_controle.desc()).all()

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=20 * 2.83, leftMargin=20 * 2.83,
                                topMargin=20 * 2.83, bottomMargin=20 * 2.83)
        styles = getSampleStyleSheet()
        elements = []

        elements.append(Paragraph(f"{tool_name} - Suivi réglementaire", styles["Title"]))
        elements.append(Paragraph(f"Généré le {today.strftime('%d/%m/%Y')}", styles["Heading3"]))
        elements.append(Spacer(1, 10))

        elements.append(Paragraph("AGRâMENTS", styles["Heading2"]))
        if not agrements:
            elements.append(Paragraph("Aucun agrément enregistré.", styles["BodyText"]))
        else:
            data = [["Titre", "Date d'applicabilité", "Date d'échéance", "Statut", "Jours restants"]]
            for a in agrements:
                statut = "sans échéance"
                jours = "—"
                if a.date_expiration:
                    if a.date_expiration < today:
                        statut = "expiré"
                        jours = f"{abs((a.date_expiration - today).days)} j"
                    elif a.date_expiration <= today + datetime.timedelta(days=90):
                        statut = "à renouveler"
                        jours = f"{(a.date_expiration - today).days} j"
                    else:
                        statut = "en cours"
                        jours = f"{(a.date_expiration - today).days} j"
                data.append([
                    a.titre or "Agrément",
                    a.date_applicabilite.isoformat() if a.date_applicabilite else "—",
                    a.date_expiration.isoformat() if a.date_expiration else "—",
                    statut,
                    jours
                ])
            table = Table(data, colWidths=[90, 70, 70, 60, 60])
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e7ff")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]))
            elements.append(table)
            elements.append(Spacer(1, 10))

        elements.append(Paragraph("CONTR—LES", styles["Heading2"]))
        if not controles:
            elements.append(Paragraph("Aucun contrôle enregistré.", styles["BodyText"]))
        else:
            data = [["Date", "Organisme", "Résultat", "Notes"]]
            for c in controles:
                data.append([
                    c.date_controle.isoformat() if c.date_controle else "—",
                    c.organisme or "—",
                    c.resultat or "—",
                    (c.notes or "")[:100]
                ])
            table = Table(data, colWidths=[60, 80, 80, 120])
            table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e0e7ff")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]))
            elements.append(table)
            elements.append(Spacer(1, 10))

        elements.append(Paragraph(
            "Document généré automatiquement par " + tool_name + ".",
            styles["BodyText"]
        ))

        doc.build(elements)
        pdf_bytes = buffer.getvalue()
        buffer.close()

        filename = f"reglementaire_{today.strftime('%Y%m%d')}.pdf"
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )
    finally:
        db.close()


# ============================================================================
# HISTORIQUE DE PRâSENCE
# ============================================================================

@app.get("/api/attendance/history/{child_id}")
def get_attendance_history(
    child_id: str,
    year: int,
    month: int,
    current_user: User = Depends(get_current_user)
):
    """Historique de présence d'un enfant sur un mois (parent : ses enfants uniquement)."""
    db = get_session()
    try:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        child = ensure_parent_owns_child(db, current_user, child_id)

        start_date = datetime.date(year, month, 1)
        if month == 12:
            end_date = datetime.date(year + 1, 1, 1) - datetime.timedelta(days=1)
        else:
            end_date = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)

        records = db.query(Attendance).filter(
            and_(
                Attendance.child_id == child_id,
                Attendance.date >= start_date,
                Attendance.date <= end_date,
            )
        ).order_by(Attendance.date).all()

        days = []
        for att in records:
            duration = None
            if att.check_in and att.check_out:
                try:
                    in_parts = att.check_in.split(":")
                    out_parts = att.check_out.split(":")
                    in_mins = int(in_parts[0]) * 60 + int(in_parts[1])
                    out_mins = int(out_parts[0]) * 60 + int(out_parts[1])
                    duration = round((out_mins - in_mins) / 60, 2)
                except (ValueError, IndexError):
                    duration = None
            days.append({
                "date": att.date.isoformat(),
                "check_in": att.check_in,
                "check_out": att.check_out,
                "presence_ranges": att.presence_ranges or [],
                "absence_reason": att.absence_reason,
                "absence_billed_hours": att.absence_billed_hours or 0,
                "maintenance_fee_cents": att.maintenance_fee_cents,
                "duration": duration
            })

        return {
            "child_id": child.id,
            "child_name": f"{child.first_name} {child.last_name}",
            "month": f"{month:02d}/{year}",
            "days": days
        }
    finally:
        db.close()

@app.get("/api/attendance/day")
def get_attendance_day(child_id: str, date: str, current_user: User = Depends(get_current_user)):
    """Présence d'un enfant pour UNE date (grille de surlignage des plages)."""
    db = get_session()
    try:
        child = ensure_parent_owns_child(db, current_user, child_id)
        try:
            d = datetime.datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        att = db.query(Attendance).filter(Attendance.child_id == child.id, Attendance.date == d).first()
        return {
            "child_id": child.id,
            "child_name": f"{child.first_name} {child.last_name}",
            "date": date,
            "check_in": att.check_in if att else None,
            "check_out": att.check_out if att else None,
            "presence_ranges": (att.presence_ranges or []) if att else [],
            "absence_reason": att.absence_reason if att else None,
            "absence_billed_hours": (att.absence_billed_hours or 0) if att else 0,
            "maintenance_fee_cents": att.maintenance_fee_cents if att else None,
        }
    finally:
        db.close()


@app.get("/api/present-children")
def get_present_children(date: str, current_user: User = Depends(get_current_user)):
    """Liste des enfants présents pour une date (basé sur Attendance.check_in != None).
    Parent : uniquement les enfants de SA famille. Admin : tous les enfants du workspace.
    """
    db = get_session()
    try:
        try:
            d = datetime.datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        atts = db.query(Attendance).filter(Attendance.date == d, Attendance.check_in != None).all()
        # Dédoublonne : un même enfant peut avoir plusieurs lignes de présence le même
        # jour (ex. pointage régularisé par-dessus une présence planifiée). count et
        # child_ids doivent alors rester cohérents (un enfant présent = une occurrence).
        child_ids = list(dict.fromkeys(a.child_id for a in atts))
        # Filtrer par famille si parent
        if current_user.role == "parent":
            child_ids = db.query(Child.id).filter(
                Child.id.in_(child_ids),
                Child.family_id == current_user.family_id,
            ).all() if child_ids else []
            child_ids = [c[0] for c in child_ids]
        children = db.query(Child).filter(Child.id.in_(child_ids)).all() if child_ids else []
        return {
            "date": date,
            "count": len(children),
            "child_ids": child_ids,
            "children": [{"id": c.id, "first_name": c.first_name, "last_name": c.last_name} for c in children],
        }
    finally:
        db.close()


@app.get("/api/attendance/month")
def get_attendance_month(year: int, month: int, admin_user: User = Depends(get_admin_user)):
    """Récapitulatif mensuel des présences : nombre de présents, taux de capacité,
    effectif temps plein (ETP = somme des heures réelles / 7 h) par jour, et
    nombre de jours à 100 % de capacité sur le mois."""
    db = get_session()
    try:
        workspace = db.query(Workspace).filter(Workspace.id == admin_user.workspace_id).first()
        capacity = workspace.capacity if workspace and workspace.capacity else 4
        children = db.query(Child).join(Family).filter(
            Family.workspace_id == admin_user.workspace_id,
            Child.is_active == True
        ).all()
        child_ids = [c.id for c in children]
        start = datetime.date(year, month, 1)
        nxt = datetime.date(year + 1, 1, 1) if month == 12 else datetime.date(year, month + 1, 1)
        end = nxt - datetime.timedelta(days=1)
        atts = []
        if child_ids:
            atts = db.query(Attendance).filter(
                Attendance.child_id.in_(child_ids),
                Attendance.date >= start,
                Attendance.date <= end
            ).all()
        by_day = defaultdict(list)
        for att in atts:
            by_day[att.date.isoformat()].append(att)

        days = []
        total_fte = 0.0
        present_days = 0
        full_days = 0
        day = start
        while day <= end:
            iso = day.isoformat()
            present = [a for a in by_day.get(iso, []) if a.check_in and a.check_out]
            n = len(present)
            fte = round(sum(_real_hours_of(a) for a in present) / 7.0, 2)
            days.append({
                "date": iso,
                "day_of_week": day.weekday(),
                "present": n,
                "capacity": capacity,
                "fte": fte,
                "pct_capacity": round(n / capacity * 100, 1) if capacity else 0
            })
            total_fte += fte
            present_days += n
            if n >= capacity:
                full_days += 1
            day += datetime.timedelta(days=1)
        absences = []
        child_map = {c.id: c for c in children}
        for att in atts:
            if att.absence_reason:
                c = child_map.get(att.child_id)
                absences.append({
                    "child_id": att.child_id,
                    "child_name": (c.first_name + ' ' + c.last_name).strip() if c else att.child_id,
                    "date": att.date.isoformat(),
                    "reason": att.absence_reason,
                    "billed_hours": att.absence_billed_hours or 0,
                })
        return {
            "capacity": capacity,
            "days": days,
            "full_days": full_days,
            "total_fte": round(total_fte, 2),
            "avg_fte": round(total_fte / len(days), 2) if days else 0,
            "present_days": present_days,
            "absences": absences,
            "absences_count": len(absences),
        }
    finally:
        db.close()

# ============================================================================
# SUIVI DES RàGLEMENTS (ADMIN ONLY - cases par dossier)
# ============================================================================

@app.get("/api/payments/overview")
def payments_overview(
    family_id: str,
    months: int = 12,
    current_user: User = Depends(get_current_user)
):
    """Vue d'ensemble des règlements d'une famille : tous les mois entre la date
    de début de contrat (ou aujourd'hui) et aujourd'hui (ou fin de contrat si passée).
    Les mois hors période contrat sont exclus. Les mois sans suivi apparaissent en
    « impayé ». Admin : toutes familles ; parent : sa famille en lecture seule."""
    db = get_session()
    try:
        _auto_update_family_status(db)
        if not (1 <= months <= 36):
            raise HTTPException(status_code=400, detail="Le nombre de mois demandé doit être compris entre 1 et 36. Corrigez la valeur puis réessayez.")
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        if current_user.role == "parent" and family.id != current_user.family_id:
            raise HTTPException(status_code=403, detail="Accès refusé : vous ne pouvez consulter ou modifier que les données de votre propre famille. Vérifiez le compte utilisé.")

        today = datetime.date.today()
        # Bornes : du 1er mois du contrat jusqu'au mois courant (ou fin de contrat si passée)
        start_date = family.contract_start_date or today
        start_ym = start_date.replace(day=1)
        end_date = family.contract_end_date if family.contract_end_date and family.contract_end_date < today else today
        end_ym = end_date.replace(day=1)

        months_list = []
        ym = start_ym
        while ym <= end_ym:
            months_list.append((ym.year, ym.month))
            ym = (ym + datetime.timedelta(days=32)).replace(day=1)
        # Limiter à N mois max (paramètre) en ne gardant que les plus récents
        if len(months_list) > months:
            months_list = months_list[-months:]

        records = db.query(FamilyPayment).filter(
            FamilyPayment.family_id == family.id
        ).all()
        by_key = {(r.year, r.month): r for r in records}
        indirect_records = db.query(FamilyIndirectCost).filter(
            FamilyIndirectCost.family_id == family.id
        ).all()
        indirect_sums = {}
        indirect_labels = {}
        for r in indirect_records:
            key = (r.year, r.month)
            indirect_sums[key] = indirect_sums.get(key, 0) + r.amount_cents
            if key not in indirect_labels:
                indirect_labels[key] = r.label

        result = []
        for (year, month) in months_list:
            record = by_key.get((year, month))
            key = (year, month)
            label = f"{datetime.date(year, month, 1).strftime('%B')} {year}"
            result.append({
                "year": year,
                "month": month,
                "label": label,
                "status": record.status if record else "impayé",
                "comment": record.comment if record else None,
                "paid_late": record.paid_late if record else False,
                "payment_date": record.payment_date if record else None,
                "updated_at": record.updated_at.isoformat() if record and record.updated_at else None,
                "indirect_cents": indirect_sums.get(key) if key in indirect_sums else None,
                "indirect_label": indirect_labels.get(key) if key in indirect_labels else None,
            })
        return {"family_id": family.id, "family_name": family.name, "months": result}
    finally:
        db.close()


@app.get("/api/payments/expected")
def list_expected_payments(
    year: int = None,
    month: int = None,
    months_back: int = 6,
    admin_user: User = Depends(get_admin_user)
):
    """âtape 2 — Liste enrichie des règlements attendus pour le mois en cours (+ historique
    récent). Une ligne par famille — mois, avec :
      - status, paid_late, payment_date, comment
      - monthly_due_cents (estimation du montant à facturer — voir _family_month_montant)
      - days_late (0 si payé avant fin de mois, sinon (today — fin_mois))
      - is_overdue (bool — mois terminé et statut € 'payé' OU paid_late)
    Inclut aussi `late_kpi` agrégé (moyenne, max, top 5 familles) pour le mois demandé.
    Les mois futurs sont exclus. Limite : `months_back` mois en arrière (défaut 6)."""
    db = get_session()
    try:
        today = datetime.date.today()
        if year is None:
            year = today.year
        if month is None:
            month = today.month
        if not (1 <= month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        if not (1 <= months_back <= 36):
            raise HTTPException(status_code=400, detail="months_back doit être entre 1 et 36")

        # Mois à inclure (du plus ancien au plus récent, sans futur)
        months = []
        y, m = year, month
        for _ in range(months_back):
            ms = datetime.date(y, m, 1)
            if ms <= today.replace(day=1):
                months.append((y, m))
            # reculer d'un mois
            if m == 1:
                y -= 1; m = 12
            else:
                m -= 1
        months.reverse()

        # Familles avec contrat actif ce mois-ci (sinon 0 ligne)
        ref_start = datetime.date(year, month, 1)
        if month == 12:
            ref_end = datetime.date(year, 12, 31)
        else:
            ref_end = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)
        families = []
        for fam in db.query(Family).order_by(Family.name).all():
            # Règle unifiée (cf. suite 43) : contrat chevauchant la période.
            if not _family_in_scope(fam, ref_start, ref_end):
                continue
            families.append(fam)

        # Paiements existants
        records = db.query(FamilyPayment).filter(
            FamilyPayment.year == year, FamilyPayment.month == month
        ).all()
        by_family = {r.family_id: r for r in records}
        # Historique
        hist_records = []
        for (hy, hm) in months:
            if (hy, hm) == (year, month):
                continue
            hist_records.extend(db.query(FamilyPayment).filter(
                FamilyPayment.year == hy, FamilyPayment.month == hm
            ).all())
        hist_by_key = {(r.year, r.month): r for r in hist_records}

        # Estimation du montant pour le mois demandé
        def _due(fam):
            try:
                return _family_month_montant(db, fam, year, month)
            except Exception:
                return 0

        rows = []
        for fam in families:
            payment = by_family.get(fam.id)
            monthly_due = _due(fam)
            days_late = 0
            is_overdue = False
            status = payment.status if payment else "impayé"
            paid_late = payment.paid_late if payment else False
            raw_pd = payment.payment_date if payment else None
            payment_date = None
            if raw_pd:
                if isinstance(raw_pd, datetime.date):
                    payment_date = raw_pd.isoformat()
                else:
                    payment_date = str(raw_pd)  # déjà une string YYYY-MM-DD
            comment = payment.comment if payment else None
            if payment and payment.status == "payé" and payment.paid_late and payment.payment_date:
                try:
                    pay_d = payment.payment_date if isinstance(payment.payment_date, datetime.date) else datetime.datetime.strptime(str(payment.payment_date), "%Y-%m-%d").date()
                    days_late = max((pay_d - ref_end).days, 0)
                except Exception:
                    pass
            elif (not payment or payment.status in ("impayé", "partiel")) and ref_end < today:
                is_overdue = True
                days_late = (today - ref_end).days
                status = payment.status if payment else "impayé"
            rows.append({
                "family_id": fam.id,
                "family_name": fam.name,
                "payment_id": payment.id if payment else None,
                "year": year,
                "month": month,
                "status": status,
                "paid_late": bool(paid_late),
                "payment_date": payment_date,
                "comment": comment,
                "monthly_due_cents": monthly_due,
                "days_late": days_late,
                "is_overdue": is_overdue,
            })

        # KPI retard (réutilise _dashboard_late_kpi)
        late_kpi = _dashboard_late_kpi(db, year, month)

        return {
            "year": year,
            "month": month,
            "month_label": datetime.date(year, month, 1).strftime("%B %Y"),
            "today": today.isoformat(),
            "payments": rows,
            "late_kpi": late_kpi,
            "history_months": [
                {"year": y, "month": m,
                 "record": (
                     {"status": hist_by_key[(y, m)].status,
                      "paid_late": bool(hist_by_key[(y, m)].paid_late),
                      "payment_date": hist_by_key[(y, m)].payment_date if hist_by_key[(y, m)].payment_date else None}
                     if (y, m) in hist_by_key else None
                 )}
                for (y, m) in months if (y, m) != (year, month)
            ],
        }
    finally:
        db.close()

@app.get("/api/payments")
def list_payments(
    year: int,
    month: int,
    current_user: User = Depends(get_current_user)
):
    """Suivi des règlements du mois : UNE ligne par famille (statut + commentaire).
    Seules les familles dont le contrat est actif ce mois-là sont affichées.
    Les familles sans suivi apparaissent en « impayé ». Réponse 200.
    Admin : toutes familles ; parent : sa famille en lecture seule."""
    db = get_session()
    try:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        records = db.query(FamilyPayment).filter(
            FamilyPayment.year == year,
            FamilyPayment.month == month
        ).all()
        by_family = {r.family_id: r for r in records}
        month_start = datetime.date(year, month, 1)
        month_end = (month_start + datetime.timedelta(days=32)).replace(day=1) - datetime.timedelta(days=1)
        if current_user.role == "parent":
            families = [db.query(Family).filter(Family.id == current_user.family_id).first()]
        else:
            families = [f for f in db.query(Family).order_by(Family.name).all()
                        if f.contract_start_date and f.contract_start_date <= month_end
                        and (not f.contract_end_date or f.contract_end_date >= month_start)]
        result = []
        for fam in families:
            record = by_family.get(fam.id)
            result.append({
                "payment_id": record.id if record else None,
                "family_id": fam.id,
                "family_name": fam.name,
                "year": year,
                "month": month,
                "status": record.status if record else "impayé",
                "comment": record.comment if record else None,
                "paid_late": record.paid_late if record else False,
                "payment_date": record.payment_date if record else None,
            })
        return result
    finally:
        db.close()

@app.post("/api/payments")
def create_payment_status(
    data: PaymentStatusCreate,
    admin_user: User = Depends(get_admin_user)
):
    """Crée (ou met à jour) le suivi de règlement d'une famille pour un mois (admin only)."""
    db = get_session()
    try:
        if not (1 <= data.month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        if data.status not in PAYMENT_STATUSES:
            raise HTTPException(status_code=400, detail=f"Statut invalide (valeurs : {', '.join(PAYMENT_STATUSES)})")
        family = db.query(Family).filter(Family.id == data.family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")

        existing = db.query(FamilyPayment).filter(
            FamilyPayment.family_id == data.family_id,
            FamilyPayment.year == data.year,
            FamilyPayment.month == data.month
        ).first()
        if existing:
            existing.status = data.status
            existing.comment = data.comment
            if data.paid_late is not None:
                existing.paid_late = data.paid_late
            if data.payment_date is not None:
                existing.payment_date = data.payment_date
            db.commit()
            return {"status": "success", "payment_id": existing.id}
        else:
            payment = FamilyPayment(
                family_id=data.family_id,
                year=data.year,
                month=data.month,
                status=data.status,
                comment=data.comment,
                paid_late=bool(data.paid_late),
                payment_date=data.payment_date
            )
            db.add(payment)
            db.commit()
            db.refresh(payment)
            return {"status": "success", "payment_id": payment.id}
    finally:
        db.close()

@app.patch("/api/payments/{payment_id}")
def update_payment_status(
    payment_id: str,
    data: PaymentStatusUpdate,
    admin_user: User = Depends(get_admin_user)
):
    """Met à jour le statut et/ou le commentaire d'un suivi de règlement (admin only)."""
    db = get_session()
    try:
        payment = db.query(FamilyPayment).filter(FamilyPayment.id == payment_id).first()
        if not payment:
            raise HTTPException(status_code=404, detail="Règlement introuvable")
        if data.status is not None:
            if data.status not in PAYMENT_STATUSES:
                raise HTTPException(status_code=400, detail=f"Statut invalide (valeurs : {', '.join(PAYMENT_STATUSES)})")
            payment.status = data.status
        if data.comment is not None:
            payment.comment = data.comment
        if data.paid_late is not None:
            payment.paid_late = data.paid_late
        if data.payment_date is not None:
            payment.payment_date = data.payment_date
        db.commit()
        return {"status": "success", "payment_id": payment.id, "status": payment.status, "comment": payment.comment}
    finally:
        db.close()

# --- Frais indirects mensuels d'une famille (préremplis depuis la surtaxe du barème d'entretien) ---

@app.get("/api/families/{family_id}/indirect-cost")
def get_family_indirect_cost(
    family_id: str,
    year: int,
    month: int,
    admin_user: User = Depends(get_admin_user)
):
    """Frais indirects d'une famille pour un mois (Familles — Règlements).
    Retourne la liste des lignes enregistrées + un montant prérempli si aucune ligne."""
    db = get_session()
    try:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        rows = db.query(FamilyIndirectCost).filter(
            FamilyIndirectCost.family_id == family.id,
            FamilyIndirectCost.year == year,
            FamilyIndirectCost.month == month
        ).order_by(FamilyIndirectCost.id).all()
        prefilled = _surtaxe_month(db, family, year, month)
        items = [{"id": r.id, "label": r.label or "Frais indirects", "amount_cents": r.amount_cents} for r in rows]
        if items:
            return {"items": items, "prefilled_cents": prefilled, "saved": True}
        return {
            "items": [{"label": "Frais indirects", "amount_cents": prefilled}],
            "prefilled_cents": prefilled,
            "saved": False
        }
    finally:
        db.close()

@app.post("/api/families/{family_id}/indirect-cost")
def create_family_indirect_cost(
    family_id: str,
    year: int,
    month: int,
    data: IndirectCostUpdate,
    admin_user: User = Depends(get_admin_user)
):
    """Ajoute une nouvelle ligne « Frais indirects » pour une famille et un mois."""
    db = get_session()
    try:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        amount = data.amount_cents
        if isinstance(amount, bool) or amount is None or amount < 0:
            raise HTTPException(status_code=400, detail="Montant des frais indirects invalide (€ 0)")
        label = (data.label or "").strip() or "Frais indirects"
        row = FamilyIndirectCost(
            family_id=family.id, year=year, month=month,
            label=label, amount_cents=amount
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return {"status": "success", "id": row.id, "label": row.label, "amount_cents": row.amount_cents}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.patch("/api/families/{family_id}/indirect-cost/{cost_id}")
def update_family_indirect_cost(
    family_id: str,
    cost_id: str,
    data: IndirectCostUpdate,
    admin_user: User = Depends(get_admin_user)
):
    """Modifie une ligne « Frais indirects » existante par son ID."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        row = db.query(FamilyIndirectCost).filter(
            FamilyIndirectCost.id == cost_id,
            FamilyIndirectCost.family_id == family.id
        ).first()
        if not row:
            raise HTTPException(status_code=404, detail="Ligne introuvable")
        amount = data.amount_cents
        if isinstance(amount, bool) or amount is None or amount < 0:
            raise HTTPException(status_code=400, detail="Montant des frais indirects invalide (€ 0)")
        row.label = (data.label or "").strip() or "Frais indirects"
        row.amount_cents = amount
        db.commit()
        db.refresh(row)
        return {"status": "success", "id": row.id, "label": row.label, "amount_cents": row.amount_cents}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.put("/api/families/{family_id}/indirect-cost")
def save_family_indirect_cost(
    family_id: str,
    year: int,
    month: int,
    data: IndirectCostUpdate,
    admin_user: User = Depends(get_admin_user)
):
    """Enregistre/upsert la ligne « Frais indirects » d'une famille pour un mois (compatibilité)."""
    db = get_session()
    try:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        amount = data.amount_cents
        if isinstance(amount, bool) or amount is None or amount < 0:
            raise HTTPException(status_code=400, detail="Montant des frais indirects invalide (€ 0)")
        label = (data.label or "").strip() or "Frais indirects"
        saved = db.query(FamilyIndirectCost).filter(
            FamilyIndirectCost.family_id == family.id,
            FamilyIndirectCost.year == year,
            FamilyIndirectCost.month == month
        ).first()
        if saved:
            saved.label = label
            saved.amount_cents = amount
        else:
            saved = FamilyIndirectCost(
                family_id=family.id, year=year, month=month,
                label=label, amount_cents=amount
            )
            db.add(saved)
        db.commit()
        db.refresh(saved)
        return {"status": "success", "id": saved.id, "label": saved.label, "amount_cents": saved.amount_cents}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.delete("/api/families/{family_id}/indirect-cost/{cost_id}")
def delete_family_indirect_cost_by_id(
    family_id: str,
    cost_id: str,
    admin_user: User = Depends(get_admin_user)
):
    """Supprime une ligne « Frais indirects » par son ID."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        row = db.query(FamilyIndirectCost).filter(
            FamilyIndirectCost.id == cost_id,
            FamilyIndirectCost.family_id == family.id
        ).first()
        if not row:
            raise HTTPException(status_code=404, detail="Ligne introuvable")
        db.delete(row)
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.delete("/api/families/{family_id}/indirect-cost")
def delete_family_indirect_cost(
    family_id: str,
    year: int,
    month: int,
    admin_user: User = Depends(get_admin_user)
):
    """Supprime toutes les lignes « Frais indirects » d'un mois (compatibilité)."""
    db = get_session()
    try:
        if not (1 <= month <= 12):
            raise HTTPException(status_code=400, detail="Mois invalide")
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        rows = db.query(FamilyIndirectCost).filter(
            FamilyIndirectCost.family_id == family.id,
            FamilyIndirectCost.year == year,
            FamilyIndirectCost.month == month
        ).all()
        if not rows:
            raise HTTPException(status_code=404, detail="Aucune ligne enregistrée pour ce mois")
        for r in rows:
            db.delete(r)
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()


# ============================================================================
# SOLDES DE CONGâS PAYâS (FamilyCPSettlement)
# ============================================================================
# Quand l'assmat a versé les CP d'une famille (fin de contrat, ou versement
# en cours d'exercice), elle enregistre un FamilyCPSettlement. La famille
# disparaît du compteur "CP restants" du Dashboard/Récap annuel et un badge
# "CP soldés" est affiché dans l'onglet Congés.

class CPSettlementCreate(BaseModel):
    period_year: int  # année de FIN d'exercice (ex: 2026)
    amount_cents: Optional[int] = None
    paid_at: Optional[str] = None  # YYYY-MM-DD, défaut = aujourd'hui
    paid_late: bool = False
    comment: Optional[str] = None


class CPSettlementUpdate(BaseModel):
    amount_cents: Optional[int] = None
    paid_at: Optional[str] = None
    paid_late: Optional[bool] = None
    comment: Optional[str] = None


def _serialize_cp_settlement(s):
    return {
        "id": s.id,
        "family_id": s.family_id,
        "period_year": s.period_year,
        "amount_cents": s.amount_cents,
        "paid_at": s.paid_at.isoformat() if s.paid_at else None,
        "paid_late": s.paid_late,
        "comment": s.comment,
    }


@app.post("/api/families/{family_id}/cp-settlement")
def create_cp_settlement(
    family_id: str,
    data: CPSettlementCreate,
    admin_user: User = Depends(get_admin_user)
):
    """Marque les CP d'une famille comme soldés pour un exercice donné (admin only)."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        existing = db.query(FamilyCPSettlement).filter(
            FamilyCPSettlement.family_id == family.id,
            FamilyCPSettlement.period_year == data.period_year,
        ).first()
        paid_at = None
        if data.paid_at:
            try:
                paid_at = datetime.datetime.strptime(data.paid_at, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date de versement invalide (YYYY-MM-DD)")
        if existing:
            if data.amount_cents is not None:
                existing.amount_cents = data.amount_cents
            if paid_at is not None:
                existing.paid_at = paid_at
            existing.paid_late = data.paid_late
            if data.comment is not None:
                existing.comment = data.comment
            settlement = existing
        else:
            settlement = FamilyCPSettlement(
                family_id=family.id,
                period_year=data.period_year,
                amount_cents=data.amount_cents,
                paid_at=paid_at or datetime.date.today(),
                paid_late=data.paid_late,
                comment=data.comment,
            )
            db.add(settlement)
        db.commit()
        db.refresh(settlement)
        return {"status": "success", "settlement": _serialize_cp_settlement(settlement)}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()


@app.get("/api/families/{family_id}/cp-settlements")
def list_cp_settlements(
    family_id: str,
    admin_user: User = Depends(get_admin_user)
):
    """Liste tous les soldes CP d'une famille (admin only)."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        rows = db.query(FamilyCPSettlement).filter(
            FamilyCPSettlement.family_id == family.id,
        ).order_by(FamilyCPSettlement.period_year.desc()).all()
        return [_serialize_cp_settlement(s) for s in rows]
    finally:
        db.close()


@app.patch("/api/families/{family_id}/cp-settlement/{settlement_id}")
def update_cp_settlement(
    family_id: str,
    settlement_id: str,
    data: CPSettlementUpdate,
    admin_user: User = Depends(get_admin_user)
):
    """Modifie un solde CP existant (admin only)."""
    db = get_session()
    try:
        row = db.query(FamilyCPSettlement).filter(
            FamilyCPSettlement.id == settlement_id,
            FamilyCPSettlement.family_id == family_id,
        ).first()
        if not row:
            raise HTTPException(status_code=404, detail="Solde CP introuvable")
        if data.amount_cents is not None:
            row.amount_cents = data.amount_cents
        if data.paid_at is not None:
            try:
                row.paid_at = datetime.datetime.strptime(data.paid_at, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date de versement invalide (YYYY-MM-DD)")
        if data.paid_late is not None:
            row.paid_late = data.paid_late
        if data.comment is not None:
            row.comment = data.comment
        db.commit()
        db.refresh(row)
        return {"status": "success", "settlement": _serialize_cp_settlement(row)}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()


@app.delete("/api/families/{family_id}/cp-settlement/{settlement_id}")
def delete_cp_settlement(
    family_id: str,
    settlement_id: str,
    admin_user: User = Depends(get_admin_user)
):
    """Supprime un solde CP (la famille réapparaît dans le compteur restants)."""
    db = get_session()
    try:
        row = db.query(FamilyCPSettlement).filter(
            FamilyCPSettlement.id == settlement_id,
            FamilyCPSettlement.family_id == family_id,
        ).first()
        if not row:
            raise HTTPException(status_code=404, detail="Solde CP introuvable")
        db.delete(row)
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()


@app.get("/api/cp-settlements")
def list_all_cp_settlements(
    period_year: Optional[int] = None,
    admin_user: User = Depends(get_admin_user)
):
    """Liste tous les soldes CP du workspace (admin only), filtrables par exercice."""
    db = get_session()
    try:
        q = db.query(FamilyCPSettlement)
        if period_year is not None:
            q = q.filter(FamilyCPSettlement.period_year == period_year)
        rows = q.order_by(FamilyCPSettlement.period_year.desc(), FamilyCPSettlement.paid_at.desc()).all()
        return [_serialize_cp_settlement(s) for s in rows]
    finally:
        db.close()


# ============================================================================
# RAPPROCHEMENT BANCAIRE
# ============================================================================
@app.post("/api/bank/import")
def import_bank_transactions(
    data: BankTransactionImport,
    admin_user: User = Depends(get_admin_user)
):
    """Importe des transactions bancaires depuis un CSV simple (date, montant, libellé).
    Ignore les doublons (même date + montant + libellé)."""
    db = get_session()
    try:
        import csv, io
        ws = db.query(Workspace).first()
        raw_lines = data.csv_text.strip().splitlines()
        if not raw_lines:
            return {"status": "success", "imported": 0, "skipped": 0}
        header = raw_lines[0].lower()
        if any(k in header for k in ['date', 'libell', 'montant', 'débit', 'crédit']):
            body = '\n'.join(raw_lines[1:])
        else:
            body = '\n'.join(raw_lines)
        reader = csv.reader(io.StringIO(body), delimiter=',', quotechar='"')
        rows = list(reader)
        if rows and len(rows[0]) < 3:
            reader = csv.reader(io.StringIO(body), delimiter=';', quotechar='"')
            rows = list(reader)
        imported = 0
        skipped = 0
        for parts in rows:
            if len(parts) < 3:
                continue
            date_str = (parts[0] or '').strip()
            label = (parts[2] or '').strip() if len(parts) > 2 else ''
            debit_str = (parts[3] or '').replace(',', '.').replace(' ', '') if len(parts) > 3 else ''
            credit_str = (parts[4] or '').replace(',', '.').replace(' ', '') if len(parts) > 4 else ''
            amount_str = ''
            if debit_str:
                amount_str = '-' + debit_str
            elif credit_str:
                amount_str = credit_str
            elif len(parts) > 1 and (parts[1] or '').strip():
                amount_str = (parts[1] or '').replace(',', '.').replace(' ', '')
            else:
                continue
            try:
                if '/' in date_str:
                    d = datetime.datetime.strptime(date_str, "%d/%m/%Y").date()
                else:
                    d = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
            except ValueError:
                continue
            try:
                amount_cents = int(float(amount_str) * 100)
            except ValueError:
                continue
            exists = db.query(BankTransaction).filter(
                BankTransaction.workspace_id == ws.id,
                BankTransaction.date == d,
                BankTransaction.amount_cents == amount_cents,
                BankTransaction.label == label
            ).first()
            if exists:
                skipped += 1
                continue
            bt = BankTransaction(
                workspace_id=ws.id,
                date=d,
                amount_cents=amount_cents,
                label=label or ''
            )
            db.add(bt)
            imported += 1
        db.commit()
        return {"status": "success", "imported": imported, "skipped": skipped}
    finally:
        db.close()

@app.post("/api/bank/auto-match")
def auto_match_bank_transactions(admin_user: User = Depends(get_admin_user)):
    """Associe automatiquement les transactions non rapprochées aux règlements en attente
    en fonction du montant et des mots-clés de rapprochement de la famille."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        txs = db.query(BankTransaction).filter(
            BankTransaction.workspace_id == ws.id,
            BankTransaction.matched == False
        ).all()
        families = {f.id: f for f in db.query(Family).all()}
        payments = db.query(FamilyPayment).filter(
            FamilyPayment.family_id.in_(families.keys()),
            or_(
                FamilyPayment.status.in_(["impayé", "partiel"]),
                FamilyPayment.payment_date == None
            )
        ).all()
        pay_by_family = {}
        for p in payments:
            pay_by_family.setdefault(p.family_id, []).append(p)
        matched = 0
        for tx in txs:
            label_lower = (tx.label or '').lower()
            best_fam = None
            for fam in families.values():
                keywords = [k.lower() for k in (fam.reconciliation_keywords or [])]
                if any(k in label_lower for k in keywords):
                    best_fam = fam
                    break
            if not best_fam:
                continue
            candidates = pay_by_family.get(best_fam.id, [])
            if not candidates:
                continue
            match = candidates[0]
            tx.matched_payment_id = match.id
            tx.matched = True
            match.status = "payé"
            match.payment_date = tx.date.isoformat()
            matched += 1
        db.commit()
        return {"status": "success", "matched": matched}
    finally:
        db.close()

@app.get("/api/bank/transactions")
def list_bank_transactions(
    unmatched: bool = True,
    admin_user: User = Depends(get_admin_user)
):
    """Liste les transactions banciques (par défaut uniquement les non rapprochées)."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        q = db.query(BankTransaction).filter(BankTransaction.workspace_id == ws.id)
        if unmatched:
            q = q.filter(BankTransaction.matched == False)
        txs = q.order_by(BankTransaction.date.desc()).all()
        return [{
            "id": t.id,
            "date": t.date.isoformat(),
            "amount_cents": t.amount_cents,
            "label": t.label or '',
            "matched": t.matched,
            "matched_payment_id": t.matched_payment_id,
        } for t in txs]
    finally:
        db.close()

@app.get("/api/bank/unmatched-payments")
def list_unmatched_payments(admin_user: User = Depends(get_admin_user)):
    """Liste les règlements non marqués comme payés ou sans date de règlement."""
    db = get_session()
    try:
        q = db.query(FamilyPayment).filter(
            or_(
                FamilyPayment.status.in_(["impayé", "partiel"]),
                FamilyPayment.payment_date == None
            )
        )
        payments = q.order_by(FamilyPayment.year.desc(), FamilyPayment.month.desc()).all()
        result = []
        for p in payments:
            fam = db.query(Family).filter(Family.id == p.family_id).first()
            result.append({
                "id": p.id,
                "family_id": p.family_id,
                "family_name": fam.name if fam else '?',
                "year": p.year,
                "month": p.month,
                "status": p.status,
                "payment_date": p.payment_date,
                "comment": p.comment or '',
            })
        return result
    finally:
        db.close()

@app.post("/api/bank/match")
def match_bank_transaction(
    data: BankMatch,
    admin_user: User = Depends(get_admin_user)
):
    """Associe une transaction bancaire à un règlement et marque le règlement comme payé."""
    db = get_session()
    try:
        bt = db.query(BankTransaction).filter(BankTransaction.id == data.transaction_id).first()
        if not bt:
            raise HTTPException(status_code=404, detail="Transaction introuvable")
        payment = db.query(FamilyPayment).filter(FamilyPayment.id == data.payment_id).first()
        if not payment:
            raise HTTPException(status_code=404, detail="Règlement introuvable")
        bt.matched_payment_id = payment.id
        bt.matched = True
        payment.status = "payé"
        payment.payment_date = bt.date.isoformat()
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.delete("/api/bank/transactions/{tx_id}")
def unmatch_bank_transaction(
    tx_id: str,
    admin_user: User = Depends(get_admin_user)
):
    """Supprime l'association d'une transaction (dé-rapprochement)."""
    db = get_session()
    try:
        bt = db.query(BankTransaction).filter(BankTransaction.id == tx_id).first()
        if not bt:
            raise HTTPException(status_code=404, detail="Transaction introuvable")
        if bt.matched_payment_id:
            payment = db.query(FamilyPayment).filter(FamilyPayment.id == bt.matched_payment_id).first()
            if payment and payment.status == "payé":
                payment.status = "impayé"
                payment.payment_date = None
        bt.matched = False
        bt.matched_payment_id = None
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


@app.post("/api/bank/clear-unmatched")
def clear_unmatched_bank_transactions(admin_user: User = Depends(get_admin_user)):
    """Supprime les transactions bancaires importées mais jamais rapprochées (état « en attente »).
    Déclenché à la sortie de l'onglet Rapprochement : les lignes non associées disparaissent,
    celles déjà rapprochées (liées à un règlement) sont conservées."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        to_delete = db.query(BankTransaction).filter(
            BankTransaction.workspace_id == ws.id,
            BankTransaction.matched == False
        ).all()
        count = len(to_delete)
        for bt in to_delete:
            db.delete(bt)
        db.commit()
        return {"status": "success", "removed": count}
    finally:
        db.close()

# ============================================================================

def _documents_dir():
    from pathlib import Path
    url = get_sqlite_db_url()
    if url.startswith("sqlite:///"):
        db_path = Path(url[len("sqlite:///"):])
    else:
        db_path = get_base_dir() / "tool.db"
    d = db_path.parent / "documents"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _child_photos_dir():
    from pathlib import Path
    url = get_sqlite_db_url()
    if url.startswith("sqlite:///"):
        db_path = Path(url[len("sqlite:///"):])
    else:
        db_path = get_base_dir() / "tool.db"
    d = db_path.parent / "child_photos"
    d.mkdir(parents=True, exist_ok=True)
    return d

@app.post("/api/uploads/regulatory")
async def upload_regulatory_attachment(
    parent_type: str = Form(...),
    parent_id: str = Form(...),
    file: UploadFile = File(...),
    admin_user: User = Depends(get_admin_user),
):
    """Dépose une pièce jointe sur un agrément ou un contrôle."""
    if parent_type not in ("agrement", "controle"):
        raise HTTPException(status_code=400, detail="parent_type invalide")
    db = get_session()
    try:
        original = (file.filename or "document").replace("\\", "/").split("/")[-1]
        ext = os.path.splitext(original)[1][:10]
        stored_name = datetime.datetime.utcnow().strftime("%Y%m%d%H%M%S") + "_" + get_uuid() + ext
        content = await file.read()
        path = _documents_dir() / stored_name
        path.write_bytes(content)
        if parent_type == "agrement":
            obj = db.query(Agrement).filter(Agrement.id == parent_id).first()
        else:
            obj = db.query(Controle).filter(Controle.id == parent_id).first()
        if not obj:
            raise HTTPException(status_code=404, detail="âlément introuvable")
        import json as _json
        atts = _json.loads(obj.attachments) if obj.attachments else []
        atts.append({"filename": original, "stored_name": stored_name, "size": len(content)})
        obj.attachments = _json.dumps(atts)
        db.commit()
        return {"status": "success", "filename": original, "stored_name": stored_name}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.get("/api/uploads/regulatory/{stored_name}")
def download_regulatory_attachment(stored_name: str, admin_user: User = Depends(get_admin_user)):
    """Télécharge une pièce jointe réglementaire."""
    # Anti-path-traversal : interdit les séparateurs de chemin et les ..
    if "/" in stored_name or "\\" in stored_name or ".." in stored_name:
        raise HTTPException(status_code=400, detail="Nom de fichier invalide")
    docs_dir = _documents_dir()
    path = (docs_dir / stored_name).resolve()
    # Vérifier que le chemin résolu reste bien dans le dossier documents
    try:
        path.relative_to(docs_dir.resolve())
    except ValueError:
        raise HTTPException(status_code=400, detail="Chemin invalide")
    if not path.exists():
        raise HTTPException(status_code=404, detail="Fichier introuvable")
    from fastapi.responses import FileResponse
    return FileResponse(str(path), filename=stored_name)


@app.post("/api/children/{child_id}/photo")
async def upload_child_photo(child_id: str, file: UploadFile = File(...), admin_user: User = Depends(get_admin_user)):
    """Ajoute/remplace la photo d'un enfant."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == child_id).first()
        if not child:
            raise HTTPException(status_code=404, detail="Enfant introuvable")
        content = await file.read()
        if len(content) > 5 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Image trop volumineuse (max 5 Mo)")
        original = (file.filename or "photo").replace("\\", "/").split("/")[-1]
        ext = os.path.splitext(original)[1][:10].lower()
        if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
            raise HTTPException(status_code=400, detail="Format d'image non supporté (jpg, png, webp, gif)")
        stored_name = datetime.datetime.utcnow().strftime("%Y%m%d%H%M%S") + "_" + get_uuid() + ext
        old = child.photo
        (_child_photos_dir() / stored_name).write_bytes(content)
        child.photo = stored_name
        db.commit()
        if old:
            old_path = _child_photos_dir() / old
            if old_path.exists():
                try:
                    old_path.unlink()
                except OSError:
                    pass
        return {"child_id": child.id, "photo": child.photo}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


@app.get("/api/children/{child_id}/photo")
def serve_child_photo(child_id: str, admin_user: User = Depends(get_admin_user)):
    """Sert la photo d'un enfant."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == child_id).first()
        if not child or not child.photo:
            raise HTTPException(status_code=404, detail="Photo introuvable")
        path = _child_photos_dir() / child.photo
        if not path.exists():
            raise HTTPException(status_code=404, detail="Fichier image introuvable sur le disque")
        media = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
                 ".webp": "image/webp", ".gif": "image/gif"}.get(os.path.splitext(child.photo)[1].lower(), "application/octet-stream")
        return FileResponse(str(path), media_type=media)
    finally:
        db.close()


@app.delete("/api/children/{child_id}/photo")
def delete_child_photo(child_id: str, admin_user: User = Depends(get_admin_user)):
    """Supprime la photo d'un enfant."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == child_id).first()
        if not child or not child.photo:
            raise HTTPException(status_code=404, detail="Photo introuvable")
        old = child.photo
        child.photo = None
        db.commit()
        old_path = _child_photos_dir() / old
        if old_path.exists():
            try:
                old_path.unlink()
            except OSError:
                pass
        return {"status": "deleted"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


@app.post("/api/documents")
async def upload_document(
    family_id: str = Form(...),
    description: str = Form(""),
    shared: str = Form("false"),
    child_id: str = Form(""),
    document_type: str = Form("doc"),
    file: UploadFile = File(...),
    admin_user: User = Depends(get_admin_user),
):
    """Dépose un document dans le dossier famille (contrat, pièces—).
    shared='true' = visible par les parents. child_id : rattache le document à un
    enfant (ex: PAI). document_type : 'doc' (générique) ou 'pai'. Admin only."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        if child_id:
            child = db.query(Child).filter(Child.id == child_id, Child.family_id == family.id).first()
            if not child:
                raise HTTPException(status_code=400, detail="Enfant introuvable dans cette famille")
        if document_type not in ("doc", "pai"):
            raise HTTPException(status_code=400, detail="Type de document invalide")
        original = (file.filename or "document").replace("\\", "/").split("/")[-1]
        ext = os.path.splitext(original)[1][:10]
        stored_name = datetime.datetime.utcnow().strftime("%Y%m%d%H%M%S") + "_" + get_uuid() + ext
        content = await file.read()
        path = _documents_dir() / stored_name
        path.write_bytes(content)
        doc = FamilyDocument(
            family_id=family.id,
            filename=original,
            stored_name=stored_name,
            description=description.strip() or None,
            content_type=file.content_type,
            size_bytes=len(content),
            shared=shared.strip().lower() in ("1", "true", "on", "yes"),
            child_id=child_id or None,
            document_type=document_type,
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)
        return {"status": "success", "document_id": doc.id, "filename": doc.filename, "shared": doc.shared}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.get("/api/documents")
def list_documents(family_id: str, current_user: User = Depends(get_current_user), child_id: Optional[str] = Query(None)):
    """Liste les documents d'une famille (parent : uniquement ceux partagés par l'œil admin)."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        if current_user.role == "parent" and family.id != current_user.family_id:
            raise HTTPException(status_code=403, detail="Accès refusé : vous ne pouvez consulter ou modifier que les données de votre propre famille. Vérifiez le compte utilisé.")
        docs = db.query(FamilyDocument).filter(
            FamilyDocument.family_id == family.id
        )
        if current_user.role == "parent":
            docs = docs.filter(FamilyDocument.shared == True)
        if child_id:
            docs = docs.filter(FamilyDocument.child_id == child_id)
        docs = docs.order_by(FamilyDocument.uploaded_at.desc()).all()
        return [
            {
                "id": d.id,
                "filename": d.filename,
                "description": d.description,
                "size_bytes": d.size_bytes,
                "content_type": d.content_type,
                "shared": d.shared,
                "child_id": d.child_id,
                "document_type": d.document_type,
                "uploaded_at": d.uploaded_at.isoformat() if d.uploaded_at else None,
            }
            for d in docs
        ]
    finally:
        db.close()

@app.patch("/api/documents/{document_id}")
def update_document(
    document_id: str,
    data: dict,
    admin_user: User = Depends(get_admin_user),
):
    """Modifie un document (admin only) : bascule l'œil de partage parents et/ou la description."""
    db = get_session()
    try:
        doc = db.query(FamilyDocument).filter(FamilyDocument.id == document_id).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document introuvable")
        if "shared" in data:
            doc.shared = bool(data["shared"])
        if "description" in data:
            doc.description = data["description"].strip() or None
        db.commit()
        db.refresh(doc)
        return {"status": "success", "document_id": doc.id, "shared": doc.shared, "description": doc.description}
    finally:
        db.close()

@app.get("/api/documents/{document_id}/download")
def download_document(document_id: str, current_user: User = Depends(get_current_user)):
    """Télécharge un document (parent : uniquement si l'œil admin a autorisé le partage)."""
    db = get_session()
    try:
        doc = db.query(FamilyDocument).filter(FamilyDocument.id == document_id).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document introuvable")
        if current_user.role == "parent":
            if doc.family_id != current_user.family_id:
                raise HTTPException(status_code=403, detail="Accès refusé : vous ne pouvez consulter ou modifier que les données de votre propre famille. Vérifiez le compte utilisé.")
            if not doc.shared:
                raise HTTPException(status_code=403, detail="Document non partagé aux parents")
        path = _documents_dir() / doc.stored_name
        if not path.exists():
            raise HTTPException(status_code=404, detail="Fichier introuvable sur le disque")
        return FileResponse(path, filename=doc.filename, media_type=doc.content_type or "application/octet-stream")
    finally:
        db.close()


@app.post("/api/documents/{document_id}/send-email")
def send_document_email(document_id: str, data: Optional[dict] = None, admin_user: User = Depends(get_admin_user)):
    """Envoie un document par email aux parents (admin only)."""
    db = get_session()
    try:
        doc = db.query(FamilyDocument).filter(FamilyDocument.id == document_id).first()
        if not doc:
            raise HTTPException(status_code=404, detail="Document introuvable")
        family = db.query(Family).filter(Family.id == doc.family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        parent = db.query(User).filter(User.family_id == family.id, User.role == "parent").first()
        if not parent or not parent.email:
            raise HTTPException(status_code=400, detail="Aucun email parent enregistré")
        safe_data = data or {}
        subject = safe_data.get("subject") or f"Document : {doc.filename}"
        body = safe_data.get("body") or f"Bonjour,\n\nVeuillez trouver ci-joint le document : {doc.filename}\n\nCordialement."
        path = _documents_dir() / doc.stored_name
        if not path.exists():
            raise HTTPException(status_code=404, detail="Fichier introuvable sur le disque")
        from notifications import send_email
        workspace = db.query(Workspace).first()
        send_email(
            parent.email, subject, body, body,
            attachments=[str(path)],
            smtp_host=workspace.smtp_host,
            smtp_port=workspace.smtp_port,
            smtp_user=workspace.smtp_user,
            smtp_password=workspace.smtp_password,
            smtp_from=workspace.smtp_from,
            smtp_use_tls=workspace.smtp_use_tls,
        )
        return {"status": "sent", "to": parent.email}
    finally:
        db.close()


@app.post("/api/settings/test-email")
def test_smtp_email(admin_user: User = Depends(get_admin_user)):
    """Envoie un email de test pour vérifier la configuration SMTP (admin only)."""
    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        host = workspace.smtp_host
        port = workspace.smtp_port
        user = workspace.smtp_user
        password = workspace.smtp_password
        sender = workspace.smtp_from or user
        use_tls = workspace.smtp_use_tls if workspace.smtp_use_tls is not None else True
        if not host or not port or not user or not password:
            raise HTTPException(status_code=400, detail="Configuration SMTP incomplète")
        from notifications import send_email
        ok = send_email(
            user, "Test SMTP", "Ceci est un email de test.", "Ceci est un email de test.",
            smtp_host=host,
            smtp_port=port,
            smtp_user=user,
            smtp_password=password,
            smtp_from=sender,
            smtp_use_tls=use_tls,
        )
        if not ok:
            raise HTTPException(status_code=502, detail="L'envoi de l'email de test a échoué. Vérifiez hôte, port, identifiants SMTP, chiffrement (TLS/STARTTLS) et pare-feu.")
        return {"status": "sent", "to": user}
    finally:
        db.close()


# ============================================================================
# CARNET DE CORRESPONDANCE (5 parties : Sommeil/Activité/Repas/Hygiène/Comportement)
# ============================================================================

@app.get("/api/daily-logs")
def get_daily_log(child_id: str, date: Optional[str] = None, month: Optional[str] = None,
                  current_user: User = Depends(get_current_user)):
    """Carnet d'un enfant (admin : tous ; parent : ses enfants).
    — date=YYYY-MM-DD : le carnet d'un seul jour.
    — month=YYYY-MM : tous les jours du mois (repères du calendrier)."""
    db = get_session()
    try:
        child = ensure_parent_owns_child(db, current_user, child_id)
        if month is not None:
            try:
                ym = datetime.datetime.strptime(month, "%Y-%m")
            except ValueError:
                raise HTTPException(status_code=400, detail="Mois invalide (format YYYY-MM)")
            start = ym.date().replace(day=1)
            if start.month == 12:
                end = start.replace(year=start.year + 1, month=1)
            else:
                end = start.replace(month=start.month + 1)
            logs = db.query(DailyLog).filter(
                DailyLog.child_id == child.id,
                DailyLog.date >= start,
                DailyLog.date < end
            ).all()
            return {
                "child_id": child.id,
                "month": month,
                "days": [
                    {
                        "date": log.date.isoformat(),
                        "sleep": log.sleep,
                        "activity": log.activity,
                        "meals": log.meals,
                        "hygiene": log.hygiene,
                        "behavior": log.behavior,
                        "note": log.note,
                        "diapers": log.diapers or [],
                        "photos": _photos_by_date(db, child.id).get(log.date.isoformat(), []),
                    }
                    for log in logs
                ]
            }
        if not date:
            raise HTTPException(status_code=400, detail="Paramètre date (YYYY-MM-DD) ou month (YYYY-MM) requis")
        try:
            d = datetime.datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        log = db.query(DailyLog).filter(DailyLog.child_id == child.id, DailyLog.date == d).first()
        return {
            "child_id": child.id,
            "date": date,
            "sleep": log.sleep if log else None,
            "activity": log.activity if log else None,
            "meals": log.meals if log else None,
            "hygiene": log.hygiene if log else None,
            "behavior": log.behavior if log else None,
            "note": log.note if log else None,
            "diapers": log.diapers or [] if log else [],
            "photos": _photos_by_date(db, child.id).get(d.isoformat(), []),
        }
    finally:
        db.close()

@app.post("/api/daily-logs")
def upsert_daily_log(data: DailyLogData, admin_user: User = Depends(get_admin_user)):
    """Crée ou met à jour le carnet d'un enfant pour une date (admin only)."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == data.child_id).first()
        if not child:
            raise HTTPException(status_code=404, detail="Enfant introuvable")
        try:
            d = datetime.datetime.strptime(data.date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        log = db.query(DailyLog).filter(DailyLog.child_id == child.id, DailyLog.date == d).first()
        if log:
            log.sleep = data.sleep
            log.activity = data.activity
            log.meals = data.meals
            log.hygiene = data.hygiene
            log.behavior = data.behavior
            log.note = data.note
            if data.diapers is not None:
                log.diapers = data.diapers
        else:
            log = DailyLog(
                child_id=child.id, date=d, sleep=data.sleep, activity=data.activity,
                meals=data.meals, hygiene=data.hygiene, behavior=data.behavior, note=data.note,
                diapers=data.diapers or []
            )
            db.add(log)
        db.commit()
        db.refresh(log)
        return {"status": "success", "log_id": log.id}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()


@app.get("/api/carnet/annual")
def get_carnet_annual(child_id: str, year: Optional[str] = None, current_user: User = Depends(get_current_user)):
    """Vue annuelle du carnet : agrégation des couches (urine/selles) par mois pour un enfant."""
    db = get_session()
    try:
        child = ensure_parent_owns_child(db, current_user, child_id)
        today = datetime.date.today()
        year_int = int(year) if year else today.year
        start = datetime.date(year_int, 1, 1)
        end = datetime.date(year_int + 1, 1, 1)
        logs = db.query(DailyLog).filter(
            DailyLog.child_id == child.id,
            DailyLog.date >= start,
            DailyLog.date < end
        ).all()
        months = {}
        for log in logs:
            m = log.date.month
            if m not in months:
                months[m] = {"urine": {}, "selles": {}}
            for d in (log.diapers or []):
                kind = d.get("kind")
                if kind == "urine":
                    color = d.get("urine_color") or "inconnu"
                    months[m]["urine"][color] = months[m]["urine"].get(color, 0) + 1
                elif kind == "selles":
                    texture = d.get("texture") or "inconnu"
                    color = d.get("selles_color") or "inconnu"
                    key = f"{texture} / {color}"
                    months[m]["selles"][key] = months[m]["selles"].get(key, 0) + 1
        return {
            "child_id": child.id,
            "year": year_int,
            "months": [
                {
                    "month": m,
                    "urine": months.get(m, {}).get("urine", {}),
                    "selles": months.get(m, {}).get("selles", {}),
                }
                for m in range(1, 13)
            ]
        }
    finally:
        db.close()


# ============================================================================
# PHOTOS / DESSINS DU JOUR (carnet de vie)
# ============================================================================

def _photos_dir():
    d = get_base_dir() / "photos"
    d.mkdir(parents=True, exist_ok=True)
    return d

def _favorite_images_dir():
    d = get_base_dir() / "favorite_images"
    d.mkdir(parents=True, exist_ok=True)
    return d

def _photo_serialize(p):
    return {
        "id": p.id,
        "child_id": p.child_id,
        "date": p.date.isoformat(),
        "filename": p.filename,
        "content_type": p.content_type,
        "size_bytes": p.size_bytes,
        "url": f"/api/daily-logs/photos/{p.id}/file",
    }

def _photos_by_date(db, child_id, start=None, end=None):
    """Photos d'un enfant, groupées par date (YYYY-MM-DD)."""
    q = db.query(ChildPhoto).filter(ChildPhoto.child_id == child_id)
    if start is not None:
        q = q.filter(ChildPhoto.date >= start)
    if end is not None:
        q = q.filter(ChildPhoto.date < end)
    photos = q.order_by(ChildPhoto.created_at.asc()).all()
    by_date = {}
    for p in photos:
        by_date.setdefault(p.date.isoformat(), []).append(_photo_serialize(p))
    return by_date

@app.post("/api/daily-logs/photos")
async def upload_daily_photo(
    child_id: str = Form(...),
    date: str = Form(...),
    file: UploadFile = File(...),
    admin_user: User = Depends(get_admin_user),
):
    """Ajoute une photo / un dessin au carnet d'un enfant pour une date (admin only)."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == child_id).first()
        if not child:
            raise HTTPException(status_code=404, detail="Enfant introuvable")
        try:
            d = datetime.datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        content = await file.read()
        if len(content) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Image trop volumineuse (max 10 Mo)")
        original = (file.filename or "photo").replace("\\", "/").split("/")[-1]
        ext = os.path.splitext(original)[1][:10]
        stored_name = datetime.datetime.utcnow().strftime("%Y%m%d%H%M%S") + "_" + get_uuid() + ext
        (_photos_dir() / stored_name).write_bytes(content)
        photo = ChildPhoto(
            workspace_id=child.family.workspace_id,
            child_id=child.id,
            date=d,
            filename=original,
            stored_name=stored_name,
            content_type=file.content_type,
            size_bytes=len(content),
        )
        db.add(photo)
        db.commit()
        db.refresh(photo)
        return {"status": "success", "photo": _photo_serialize(photo)}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.get("/api/daily-logs/photos")
def list_daily_photos(child_id: str, date: str, current_user: User = Depends(get_current_user)):
    """Photos d'un enfant pour une date (admin : tous ; parent : ses enfants)."""
    db = get_session()
    try:
        child = ensure_parent_owns_child(db, current_user, child_id)
        try:
            d = datetime.datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        photos = db.query(ChildPhoto).filter(
            ChildPhoto.child_id == child.id, ChildPhoto.date == d
        ).order_by(ChildPhoto.created_at.asc()).all()
        return {"child_id": child.id, "date": date, "photos": [_photo_serialize(p) for p in photos]}
    finally:
        db.close()

@app.get("/api/daily-logs/photos/{photo_id}/file")
def serve_daily_photo(photo_id: str, current_user: User = Depends(get_current_user)):
    """Sert le fichier image (admin : tous ; parent : ses enfants)."""
    db = get_session()
    try:
        photo = db.query(ChildPhoto).filter(ChildPhoto.id == photo_id).first()
        if not photo:
            raise HTTPException(status_code=404, detail="Photo introuvable")
        ensure_parent_owns_child(db, current_user, photo.child_id)
        path = _photos_dir() / photo.stored_name
        if not path.exists():
            raise HTTPException(status_code=404, detail="Fichier introuvable sur le disque")
        return FileResponse(path, filename=photo.filename, media_type=photo.content_type or "image/jpeg")
    finally:
        db.close()

@app.delete("/api/daily-logs/photos/{photo_id}")
def delete_daily_photo(photo_id: str, admin_user: User = Depends(get_admin_user)):
    """Supprime une photo du carnet (admin only)."""
    db = get_session()
    try:
        photo = db.query(ChildPhoto).filter(ChildPhoto.id == photo_id).first()
        if not photo:
            raise HTTPException(status_code=404, detail="Photo introuvable")
        stored = _photos_dir() / photo.stored_name
        db.delete(photo)
        db.commit()
        if stored.exists():
            try:
                stored.unlink()
            except OSError:
                pass
        return {"status": "success"}
    finally:
        db.close()

# ============================================================================
# MâDICAMENTS (registre des médicaments + validation parents + PAI)
# ============================================================================

def _med_serialize(m):
    return {
        "id": m.id,
        "child_id": m.child_id,
        "date": m.date.isoformat(),
        "time": m.time,
        "name": m.name,
        "dosage": m.dosage,
        "reason": m.reason,
        "notes": m.notes,
        "given": m.given,
        "parent_validated": m.parent_validated,
    }

@app.get("/api/medications")
def list_medications(child_id: str, date: Optional[str] = None, month: Optional[str] = None,
                     current_user: User = Depends(get_current_user)):
    """Registre des médicaments d'un enfant (admin : tous ; parent : ses enfants).
    — date=YYYY-MM-DD : un seul jour. — month=YYYY-MM : tout le mois."""
    db = get_session()
    try:
        child = ensure_parent_owns_child(db, current_user, child_id)
        q = db.query(Medication).filter(Medication.child_id == child.id)
        if month is not None:
            try:
                ym = datetime.datetime.strptime(month, "%Y-%m")
            except ValueError:
                raise HTTPException(status_code=400, detail="Mois invalide (format YYYY-MM)")
            start = ym.date().replace(day=1)
            end = start.replace(year=start.year + 1, month=1) if start.month == 12 \
                else start.replace(month=start.month + 1)
            q = q.filter(Medication.date >= start, Medication.date < end)
        elif date is not None:
            try:
                d = datetime.datetime.strptime(date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
            q = q.filter(Medication.date == d)
        meds = q.order_by(Medication.date, Medication.time).all()
        return {"child_id": child.id, "medications": [_med_serialize(m) for m in meds]}
    finally:
        db.close()

@app.post("/api/medications")
def create_medication(data: MedicationCreate, admin_user: User = Depends(get_admin_user)):
    """Ajoute une administration prévue / faite (admin only)."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == data.child_id).first()
        if not child:
            raise HTTPException(status_code=404, detail="Enfant introuvable")
        try:
            d = datetime.datetime.strptime(data.date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        if not re.match(r"^\d{2}:\d{2}$", data.time or ""):
            raise HTTPException(status_code=400, detail="Heure invalide (format HH:MM)")
        if not data.name.strip():
            raise HTTPException(status_code=400, detail="Nom du médicament requis")
        med = Medication(
            workspace_id=child.family.workspace_id, child_id=child.id, date=d, time=data.time,
            name=data.name.strip(), dosage=data.dosage, reason=data.reason,
            notes=data.notes, given=data.given,
        )
        db.add(med)
        db.commit()
        db.refresh(med)
        return {"status": "success", "medication": _med_serialize(med)}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.patch("/api/medications/{med_id}")
def update_medication(med_id: str, data: MedicationUpdate, admin_user: User = Depends(get_admin_user)):
    """Modifie une administration (admin only)."""
    db = get_session()
    try:
        med = db.query(Medication).filter(Medication.id == med_id).first()
        if not med:
            raise HTTPException(status_code=404, detail="Médicament introuvable")
        if data.time is not None:
            if not re.match(r"^\d{2}:\d{2}$", data.time):
                raise HTTPException(status_code=400, detail="Heure invalide (format HH:MM)")
            med.time = data.time
        if data.name is not None:
            if not data.name.strip():
                raise HTTPException(status_code=400, detail="Nom du médicament requis")
            med.name = data.name.strip()
        if data.dosage is not None:
            med.dosage = data.dosage
        if data.reason is not None:
            med.reason = data.reason
        if data.notes is not None:
            med.notes = data.notes
        if data.given is not None:
            med.given = data.given
        db.commit()
        db.refresh(med)
        return {"status": "success", "medication": _med_serialize(med)}
    finally:
        db.close()

@app.post("/api/medications/{med_id}/validate")
def validate_medication(med_id: str, data: MedicationValidate, current_user: User = Depends(get_current_user)):
    """Validation (ou révocation) parentale d'une administration.
    Parent : uniquement ses enfants. Admin : tous."""
    db = get_session()
    try:
        med = db.query(Medication).filter(Medication.id == med_id).first()
        if not med:
            raise HTTPException(status_code=404, detail="Médicament introuvable")
        ensure_parent_owns_child(db, current_user, med.child_id)
        med.parent_validated = bool(data.validated)
        db.commit()
        db.refresh(med)
        return {"status": "success", "medication": _med_serialize(med)}
    finally:
        db.close()

@app.delete("/api/medications/{med_id}")
def delete_medication(med_id: str, admin_user: User = Depends(get_admin_user)):
    """Supprime une administration (admin only)."""
    db = get_session()
    try:
        med = db.query(Medication).filter(Medication.id == med_id).first()
        if not med:
            raise HTTPException(status_code=404, detail="Médicament introuvable")
        db.delete(med)
        db.commit()
        return {"status": "success"}
    finally:
        db.close()

@app.get("/api/medical/suivi")
def medical_suivi(date: Optional[str] = None, month: Optional[str] = None,
                  admin_user: User = Depends(get_admin_user)):
    """Suivi médical global : tous les traitements de tous les enfants du workspace.
    — date=YYYY-MM-DD : un jour. — month=YYYY-MM : le mois (défaut mois courant)."""
    db = get_session()
    try:
        ws = db.query(Workspace).first()
        if not ws:
            return {"rows": []}
        q = db.query(Medication).join(Child).join(Family).filter(Family.workspace_id == ws.id)
        if month is not None:
            try:
                ym = datetime.datetime.strptime(month, "%Y-%m")
            except ValueError:
                raise HTTPException(status_code=400, detail="Mois invalide (format YYYY-MM)")
            start = ym.date().replace(day=1)
            end = start.replace(year=start.year + 1, month=1) if start.month == 12 else start.replace(month=start.month + 1)
            q = q.filter(Medication.date >= start, Medication.date < end)
        elif date is not None:
            try:
                d = datetime.datetime.strptime(date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
            q = q.filter(Medication.date == d)
        else:
            today = datetime.date.today()
            start = today.replace(day=1)
            end = (start.replace(month=start.month % 12 + 1) if start.month < 12 else start.replace(year=start.year + 1, month=1))
            q = q.filter(Medication.date >= start, Medication.date < end)
        med_list = q.order_by(Medication.date, Medication.time).all()
        child_ids = [m.child_id for m in med_list]
        children = {c.id: c for c in (db.query(Child).filter(Child.id.in_(child_ids)).all() if child_ids else [])}
        rows = []
        today_ref = datetime.date.today()
        for med in med_list:
            child = children.get(med.child_id)
            age_mois = None
            if child and child.birth_date:
                age_mois = int((today_ref - child.birth_date).days / 30.44)
            rows.append({
                "child_id": med.child_id,
                "enfant": (child.first_name + " " + child.last_name) if child else "—",
                "age_mois": age_mois,
                "poids_kg": getattr(child, 'weight_kg', None) if child else None,
                "date": med.date.isoformat(),
                "heure": med.time,
                "medicament": med.name,
                "posologie": med.dosage or "",
                "motif": med.reason or "",
                "donne": med.given,
                "parent_valide": med.parent_validated,
            })
        return {"rows": rows}
    finally:
        db.close()

# ============================================================================
# ACTIVITâS PRâVUES (préremplissage de la partie Activité du carnet)
# ============================================================================

@app.get("/api/activities")
def list_activities(family_id: str, date: Optional[str] = None, current_user: User = Depends(get_current_user)):
    """Activités prévues d'une famille (optionnellement pour une date)."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        if current_user.role == "parent" and family.id != current_user.family_id:
            raise HTTPException(status_code=403, detail="Accès refusé : vous ne pouvez consulter ou modifier que les données de votre propre famille. Vérifiez le compte utilisé.")
        q = db.query(ActivityPlan).filter(ActivityPlan.family_id == family.id)
        if date:
            try:
                d = datetime.datetime.strptime(date, "%Y-%m-%d").date()
            except ValueError:
                raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
            q = q.filter(ActivityPlan.date == d)
        plans = q.order_by(ActivityPlan.date.desc(), ActivityPlan.created_at.desc()).all()
        return [{"id": p.id, "date": p.date.isoformat(), "description": p.description} for p in plans]
    finally:
        db.close()

@app.post("/api/activities")
def create_activity(data: ActivityCreate, admin_user: User = Depends(get_admin_user)):
    """Planifie une activité pour une famille à une date (admin only)."""
    db = get_session()
    try:
        family = db.query(Family).filter(Family.id == data.family_id).first()
        if not family:
            raise HTTPException(status_code=404, detail="Famille introuvable")
        try:
            d = datetime.datetime.strptime(data.date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        if not data.description.strip():
            raise HTTPException(status_code=400, detail="Description requise")
        plan = ActivityPlan(family_id=family.id, date=d, description=data.description.strip())
        db.add(plan)
        db.commit()
        db.refresh(plan)
        return {"status": "success", "activity_id": plan.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.get("/api/activities/global")
def list_activities_global(start: str, end: str, admin_user: User = Depends(get_admin_user)):
    """Activités prévues de toutes les familles sur une période (admin only)."""
    db = get_session()
    try:
        try:
            sd = datetime.datetime.strptime(start, "%Y-%m-%d").date()
            ed = datetime.datetime.strptime(end, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Dates invalides (format YYYY-MM-DD)")
        families = {f.id: f.name for f in db.query(Family).all()}
        plans = db.query(ActivityPlan).filter(
            ActivityPlan.date >= sd, ActivityPlan.date <= ed
        ).order_by(ActivityPlan.date.asc(), ActivityPlan.created_at.asc()).all()
        return [{
            "id": p.id, "date": p.date.isoformat(), "description": p.description,
            "family_id": p.family_id, "family_name": families.get(p.family_id, "")
        } for p in plans]
    finally:
        db.close()

@app.get("/api/activities/realise")
def list_activities_realise(start: str, end: str, admin_user: User = Depends(get_admin_user)):
    """Activités réellement réalisées par enfant (carnet du jour) sur une période (admin only)."""
    db = get_session()
    try:
        try:
            sd = datetime.datetime.strptime(start, "%Y-%m-%d").date()
            ed = datetime.datetime.strptime(end, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Dates invalides (format YYYY-MM-DD)")
        children = db.query(Child).all()
        child_map = {c.id: c for c in children}
        logs = db.query(DailyLog).filter(
            DailyLog.date >= sd, DailyLog.date <= ed, DailyLog.activity.isnot(None)
        ).order_by(DailyLog.date.asc()).all()
        rows = []
        for log in logs:
            if not log.activity:
                continue
            child = child_map.get(log.child_id)
            rows.append({
                "date": log.date.isoformat(),
                "activity": log.activity,
                "child_id": log.child_id,
                "child_name": f"{child.first_name} {child.last_name}" if child else "?"
            })
        return rows
    finally:
        db.close()

def weekDayToDateStr(year: int, week: int, dow: int) -> str:
    """ISO (year, week, dow) -> date string (dow 1=Monday .. 7=Sunday)."""
    jan4 = datetime.date(year, 1, 4)
    start_of_week1 = jan4 - datetime.timedelta(days=jan4.weekday())
    target = start_of_week1 + datetime.timedelta(weeks=week - 1, days=dow - 1)
    return target.isoformat()

@app.get("/api/calendar/events")
def get_calendar_events(start: str, end: str, admin_user: User = Depends(get_admin_user)):
    """Calendrier global agrégé (admin) : congés payés, activités générales,
    activités planifiées des familles, absences prévues et carnet du jour,
    groupés par date."""
    db = get_session()
    try:
        try:
            sd = datetime.datetime.strptime(start, "%Y-%m-%d").date()
            ed = datetime.datetime.strptime(end, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Dates invalides (format YYYY-MM-DD)")
        events = {}
        def push(day, ev):
            events.setdefault(day, []).append(ev)
        # 1. Congés payés
        ws = db.query(Workspace).first()
        for cp in (ws.conges_periods if ws else []) or []:
            try:
                cs = datetime.date.fromisoformat(str(cp.get("start", "")))
                ce = datetime.date.fromisoformat(str(cp.get("end", "")))
            except (ValueError, TypeError):
                continue
            cs = max(cs, sd)
            ce = min(ce, ed)
            d = cs
            while d <= ce:
                push(d.isoformat(), {"type": "conge", "label": "Congé payé", "conge_start": cs.isoformat(), "conge_end": ce.isoformat()})
                d += datetime.timedelta(days=1)
        # 2. Activités générales (multi-jours)
        theme_names = {t.id: t.name for t in db.query(Theme).all()}
        for ga in db.query(GeneralActivity).all():
            gs = max(ga.start_date, sd)
            ge = min(ga.end_date, ed)
            d = gs
            while d <= ge:
                push(d.isoformat(), {
                    "type": "general",
                    "label": ga.title,
                    "color": ga.color or "indigo",
                    "theme_id": ga.theme_id,
                    "theme_name": theme_names.get(ga.theme_id) if ga.theme_id else None,
                    "theme_color": ga.theme.color if ga.theme else None,
                    "start_time": ga.start_time,
                    "end_time": ga.end_time
                })
                d += datetime.timedelta(days=1)
        # 3. Activités planifiées des familles
        families = {f.id: f.name for f in db.query(Family).all()}
        plans = db.query(ActivityPlan).filter(
            ActivityPlan.date >= sd, ActivityPlan.date <= ed
        ).order_by(ActivityPlan.date.asc()).all()
        for p in plans:
            push(p.date.isoformat(), {"type": "activite", "label": p.description,
                                      "family": families.get(p.family_id, ""),
                                      "start_time": p.start_time, "end_time": p.end_time})
        # 4. Absences prévues (absence déclarée sans pointage)
        child_map = {c.id: f"{c.first_name} {c.last_name}" for c in db.query(Child).all()}
        absences = db.query(Attendance).filter(
            Attendance.date >= sd, Attendance.date <= ed,
            Attendance.absence_reason.isnot(None), Attendance.check_in.is_(None)
        ).all()
        for a in absences:
            push(a.date.isoformat(), {"type": "absence", "label": "Absence prévue",
                                      "child": child_map.get(a.child_id, "?"),
                                      "reason": a.absence_reason})
        # 5. Carnet du jour
        carnet_days = {}
        for log in db.query(DailyLog).filter(DailyLog.date >= sd, DailyLog.date <= ed).all():
            carnet_days[log.date] = carnet_days.get(log.date, 0) + 1
        for day, n in carnet_days.items():
            push(day.isoformat(), {"type": "carnet", "label": "Carnet du jour", "count": n})
        # 6. Menus de la semaine
        import math
        d_iter = sd
        menus_found = set()
        theme_names = {t.id: t.name for t in db.query(Theme).all()}
        while d_iter <= ed:
            iso_cal = d_iter.isocalendar()
            mw = (iso_cal[0], iso_cal[1])
            if mw not in menus_found:
                menus_found.add(mw)
                menu = db.query(WeeklyMenu).filter(WeeklyMenu.year == mw[0], WeeklyMenu.week == mw[1]).first()
                if menu:
                    for entry in menu.entries or []:
                        meals = entry.get("meals", [])
                        dish_names = [m.get("name", "") for m in meals if m.get("name")]
                        has_ingredients = any(len(m.get("ingredients", [])) for m in meals)
                        if dish_names or has_ingredients:
                            meal_type = meals[0].get("type", "") if meals else ""
                            theme_id = meals[0].get("theme_id") if meals else None
                            theme_name = theme_names.get(theme_id) if theme_id else None
                            push(weekDayToDateStr(mw[0], mw[1], entry["day_of_week"]),
                                 {"type": "menu", "label": "Menu", "meal_type": meal_type,
                                  "dishes": [{"name": m.get("name", ""), "type": m.get("type", meal_type)} for m in meals if m.get("name")],
                                  "theme_id": theme_id, "theme_name": theme_name})
            d_iter += datetime.timedelta(days=1)
        # 7. Planning enfant (enfants attendus par jour)
        active_children = db.query(Child).filter(Child.is_active == True).all()
        all_schedules = db.query(Schedule).all()
        sched_map = {}
        for s in all_schedules:
            sched_map.setdefault(s.child_id, {})[s.day_of_week] = s
        for child in active_children:
            child_scheds = sched_map.get(child.id, {})
            d_iter = sd
            while d_iter <= ed:
                dow = d_iter.weekday() + 1
                sch = child_scheds.get(dow)
                if sch and (sch.planned_arrival != "00:00" or sch.planned_departure != "00:00"):
                    push(d_iter.isoformat(), {"type": "planning", "label": "Présence prévue",
                         "child": f"{child.first_name} {child.last_name}",
                         "arrival": sch.planned_arrival, "departure": sch.planned_departure})
                d_iter += datetime.timedelta(days=1)
        # 8. Présences réelles (check-in / check-out)
        attendances = db.query(Attendance).filter(
            Attendance.date >= sd, Attendance.date <= ed,
            Attendance.check_in.isnot(None)
        ).all()
        for a in attendances:
            cn = child_map.get(a.child_id, "?")
            push(a.date.isoformat(), {"type": "presence", "label": "Présent",
                 "child": cn, "check_in": a.check_in, "check_out": a.check_out or "—"})
        # 9. Anniversaires des enfants
        for child in active_children:
            if not child.birth_date:
                continue
            bday = datetime.date(sd.year, child.birth_date.month, child.birth_date.day)
            if bday < sd:
                bday = datetime.date(ed.year, child.birth_date.month, child.birth_date.day)
            if sd <= bday <= ed:
                age = bday.year - child.birth_date.year
                push(bday.isoformat(), {"type": "anniversaire", "label": f"Anniversaire {child.first_name}",
                                        "child": f"{child.first_name} {child.last_name}", "age": age})
        # 10. Allergènes des enfants (alerte sur la journée si allergène connu)
        for child in active_children:
            allergens = getattr(child, 'allergies', None) or []
            if not allergens:
                continue
            d_iter = sd
            while d_iter <= ed:
                dow = d_iter.weekday() + 1
                sch = sched_map.get(child.id, {}).get(dow)
                if sch and (sch.planned_arrival != "00:00" or sch.planned_departure != "00:00"):
                    push(d_iter.isoformat(), {"type": "allergene", "label": f"Allergène : {', '.join(allergens)}",
                                                "child": f"{child.first_name} {child.last_name}",
                                                "allergens": allergens})
                d_iter += datetime.timedelta(days=1)

        order = {"conge": 0, "general": 1, "activite": 2, "absence": 3, "menu": 4, "planning": 5, "presence": 6, "carnet": 7, "anniversaire": 8, "allergene": 9}
        for day in events:
            events[day].sort(key=lambda e: order.get(e["type"], 5))
        return {"start": start, "end": end, "events": events}
    finally:
        db.close()

# ============================================================================
# ACTIVITâS GâNâRALES (tous les enfants, multi-jours) + agenda
# ============================================================================

def _ga_payload(ga):
    return {
        "id": ga.id,
        "title": ga.title,
        "start_date": ga.start_date.isoformat(),
        "end_date": ga.end_date.isoformat(),
        "recurrence": ga.recurrence,
        "start_time": ga.start_time,
        "end_time": ga.end_time,
        "color": ga.color,
        "notes": ga.notes or ""
    }

@app.get("/api/general-activities")
def list_general_activities(admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        acts = db.query(GeneralActivity).order_by(GeneralActivity.start_date.asc()).all()
        return {"activities": [_ga_payload(a) for a in acts]}
    finally:
        db.close()

@app.post("/api/general-activities")
def create_general_activity(data: GeneralActivityCreate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        if not data.title.strip():
            raise HTTPException(status_code=400, detail="Titre requis")
        start, end, recurrence, st, et = _parse_ga_dates(
            data.start_date, data.end_date, data.recurrence, data.start_time, data.end_time)
        workspace = db.query(Workspace).first()
        ga = GeneralActivity(
            workspace_id=workspace.id,
            title=data.title.strip(),
            start_date=start,
            end_date=end,
            recurrence=recurrence,
            start_time=st,
            end_time=et,
            color=(data.color or "").strip() or None,
            notes=(data.notes or "").strip() or None
        )
        db.add(ga)
        db.commit()
        db.refresh(ga)
        return {"status": "success", "activity_id": ga.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.patch("/api/general-activities/{activity_id}")
def update_general_activity(activity_id: str, data: GeneralActivityUpdate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        ga = db.query(GeneralActivity).filter(GeneralActivity.id == activity_id).first()
        if not ga:
            raise HTTPException(status_code=404, detail="Activité générale introuvable")
        if data.title is not None:
            if not data.title.strip():
                raise HTTPException(status_code=400, detail="Titre requis")
            ga.title = data.title.strip()
        if data.start_date is not None or data.end_date is not None:
            new_start = data.start_date or ga.start_date.isoformat()
            new_end = data.end_date or ga.end_date.isoformat()
            s, e, _, _, _ = _parse_ga_dates(new_start, new_end, ga.recurrence)
            ga.start_date = s
            ga.end_date = e
        if data.recurrence is not None:
            rec = (data.recurrence or "").lower()
            if rec not in GA_RECURRENCES:
                raise HTTPException(status_code=400, detail="Récurrence invalide. Valeurs acceptées : once (une fois), daily (quotidienne), weekly (hebdomadaire). Corrigez la valeur puis réessayez.")
            if rec == "once" and ga.start_date != ga.end_date:
                rec = "daily"
            ga.recurrence = rec
        if data.start_time is not None:
            ga.start_time = datetime.datetime.strptime(data.start_time, "%H:%M").strftime("%H:%M") if data.start_time else None
        if data.end_time is not None:
            ga.end_time = datetime.datetime.strptime(data.end_time, "%H:%M").strftime("%H:%M") if data.end_time else None
        if data.color is not None:
            ga.color = data.color.strip() or None
        if data.notes is not None:
            ga.notes = data.notes.strip() or None
        db.commit()
        return {"status": "success"}
    except ValueError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Heure invalide (format HH:MM)")
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.delete("/api/general-activities/{activity_id}")
def delete_general_activity(activity_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        ga = db.query(GeneralActivity).filter(GeneralActivity.id == activity_id).first()
        if not ga:
            raise HTTPException(status_code=404, detail="Activité générale introuvable")
        db.delete(ga)
        db.commit()
        return {"status": "success"}
    finally:
        db.close()

@app.get("/api/general-activities/events")
def get_general_activity_events(start: str, end: str, admin_user: User = Depends(get_admin_user)):
    """Occurrences des activités générales (récurrences dépliées) sur la fenêtre [start, end]."""
    db = get_session()
    try:
        try:
            sd = datetime.datetime.strptime(start, "%Y-%m-%d").date()
            ed = datetime.datetime.strptime(end, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Dates invalides (format YYYY-MM-DD)")
        if ed < sd:
            raise HTTPException(status_code=400, detail="Période invalide")
        events = []
        theme_names = {t.id: t.name for t in db.query(Theme).all()}
        for ga in db.query(GeneralActivity).filter(
                GeneralActivity.start_date <= ed, GeneralActivity.end_date >= sd).all():
            for d in _ga_occurrences(ga, sd, ed):
                events.append({
                    "activity_id": ga.id,
                    "title": ga.title,
                    "date": d.isoformat(),
                    "start_time": ga.start_time,
                    "end_time": ga.end_time,
                    "color": ga.color,
                    "theme_id": ga.theme_id,
                    "theme_name": theme_names.get(ga.theme_id) if ga.theme_id else None,
                    "theme_color": ga.theme.color if ga.theme else None,
                    "notes": ga.notes or ""
                })
        events.sort(key=lambda e: (e["date"], e["start_time"] or ""))
        return {"events": events}
    finally:
        db.close()

@app.get("/api/general-activities/parent")
def get_general_activity_events_parent(start: str, end: str, current_user: User = Depends(get_current_user)):
    """Occurrences des activités générales (thèmes positionnés) pour les parents."""
    db = get_session()
    try:
        try:
            sd = datetime.datetime.strptime(start, "%Y-%m-%d").date()
            ed = datetime.datetime.strptime(end, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Dates invalides (format YYYY-MM-DD)")
        if ed < sd:
            raise HTTPException(status_code=400, detail="Période invalide")
        events = []
        theme_names = {t.id: t.name for t in db.query(Theme).all()}
        for ga in db.query(GeneralActivity).filter(
                GeneralActivity.start_date <= ed, GeneralActivity.end_date >= sd).all():
            for d in _ga_occurrences(ga, sd, ed):
                events.append({
                    "title": ga.title,
                    "date": d.isoformat(),
                    "start_time": ga.start_time,
                    "end_time": ga.end_time,
                    "color": ga.color,
                    "theme_id": ga.theme_id,
                    "theme_name": theme_names.get(ga.theme_id) if ga.theme_id else None,
                    "theme_color": ga.theme.color if ga.theme else None,
                    "notes": ga.notes or ""
                })
        events.sort(key=lambda e: (e["date"], e["start_time"] or ""))
        return {"events": events}
    finally:
        db.close()

# ============================================================================
# THàMES D'ACTIVITâS (templates réutilisables positionnables sur le calendrier)
# ============================================================================

def _theme_payload(t):
    activities = [{
        "id": a.id,
        "day_of_week": a.day_of_week,
        "title": a.title,
        "start_time": a.start_time,
        "end_time": a.end_time,
        "notes": a.notes or "",
    } for a in sorted(t.activities, key=lambda x: (x.day_of_week, x.start_time or ""))]
    theme_menus = [{
        "id": m.id,
        "day_of_week": m.day_of_week,
        "meal_type": m.meal_type or "Déjeuner",
        "name": m.name or "",
        "ingredients": m.ingredients or [],
        "replace_for": m.replace_for or [],
    } for m in sorted(t.theme_menus, key=lambda x: (x.day_of_week, x.meal_type))]
    instances = t.applied_instances or []
    dates = [ga.start_date for ga in instances if ga.start_date]
    date_range = ""
    iso_weeks = []
    if dates:
        min_date = min(dates)
        max_date = max(dates)
        if min_date == max_date:
            date_range = min_date.isoformat()
        else:
            date_range = f"{min_date.isoformat()} — {max_date.isoformat()}"
        for d in dates:
            iso = d.isocalendar()
            iso_weeks.append((iso[0], iso[1]))
        iso_weeks = sorted(set(iso_weeks))
    return {
        "id": t.id,
        "name": t.name,
        "description": t.description or "",
        "color": t.color or "#8b5cf6",
        "repeat_yearly": bool(t.repeat_yearly),
        "repeat_week_start": t.repeat_week_start,
        "repeat_week_end": t.repeat_week_end,
        "date_range": date_range,
        "iso_weeks": iso_weeks,
        "activities": activities,
        "theme_menus": theme_menus,
    }

def _workspace(db):
    ws = db.query(Workspace).first()
    if not ws:
        raise HTTPException(status_code=500, detail="Workspace introuvable")
    return ws

@app.get("/api/themes")
def list_themes(admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        themes = db.query(Theme).order_by(Theme.created_at.desc()).all()
        payloads = [_theme_payload(t) for t in themes]
        def sort_key(p):
            if p.get("iso_weeks"):
                y, w = p["iso_weeks"][0]
                return (y, w)
            if p.get("date_range"):
                return (9999, 99)
            return (9999, 98)
        payloads.sort(key=sort_key)
        return {"themes": payloads}
    finally:
        db.close()

@app.post("/api/themes")
def create_theme(data: ThemeCreate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        name = data.name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="Nom du thème requis")
        ws = _workspace(db)
        t = Theme(
            workspace_id=ws.id,
            name=name,
            description=(data.description or "").strip() or None,
            color=(data.color or "").strip() or None
        )
        db.add(t)
        db.commit()
        db.refresh(t)
        return {"status": "success", "theme_id": t.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.patch("/api/themes/{theme_id}")
def update_theme(theme_id: str, data: ThemeUpdate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        t = db.query(Theme).filter(Theme.id == theme_id).first()
        if not t:
            raise HTTPException(status_code=404, detail="Thème introuvable")
        if data.name is not None:
            if not data.name.strip():
                raise HTTPException(status_code=400, detail="Nom du thème requis")
            t.name = data.name.strip()
        if data.description is not None:
            t.description = data.description.strip() or None
        if data.color is not None:
            t.color = data.color.strip() or None
        if data.repeat_yearly is not None:
            t.repeat_yearly = data.repeat_yearly
            if not data.repeat_yearly:
                t.repeat_week_start = None
                t.repeat_week_end = None
        if data.repeat_week_start is not None:
            t.repeat_week_start = data.repeat_week_start
        if data.repeat_week_end is not None:
            t.repeat_week_end = data.repeat_week_end
        db.commit()
        # Propager les modifications vers les activités futures déjà positionnées
        today = datetime.date.today()
        future_activities = (db.query(GeneralActivity)
                             .filter(GeneralActivity.theme_id == theme_id,
                                     GeneralActivity.start_date >= today)
                             .all())
        for ga in future_activities:
            if data.name is not None:
                ga.title = t.name
            if data.color is not None:
                ga.color = t.color
        db.commit()
        return {"status": "success", "updated_future": len(future_activities)}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.delete("/api/themes/{theme_id}")
def delete_theme(theme_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        t = db.query(Theme).filter(Theme.id == theme_id).first()
        if not t:
            raise HTTPException(status_code=404, detail="Thème introuvable")
        db.delete(t)
        db.commit()
        return {"status": "success"}
    finally:
        db.close()

@app.post("/api/themes/{theme_id}/activities")
def add_theme_activity(theme_id: str, data: ThemeActivityCreate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        t = db.query(Theme).filter(Theme.id == theme_id).first()
        if not t:
            raise HTTPException(status_code=404, detail="Thème introuvable")
        if data.day_of_week < 1 or data.day_of_week > 7:
            raise HTTPException(status_code=400, detail="Jour de semaine invalide (1=Lundi — 7=Dimanche)")
        title = data.title.strip()
        if not title:
            raise HTTPException(status_code=400, detail="Titre requis")
        a = ThemeActivity(
            theme_id=t.id,
            day_of_week=data.day_of_week,
            title=title,
            start_time=data.start_time or None,
            end_time=data.end_time or None,
            notes=(data.notes or "").strip() or None,
        )
        db.add(a)
        db.commit()
        db.refresh(a)
        return {"status": "success", "activity_id": a.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.patch("/api/themes/{theme_id}/activities/{activity_id}")
def update_theme_activity(theme_id: str, activity_id: str, data: ThemeActivityUpdate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        a = db.query(ThemeActivity).filter(ThemeActivity.id == activity_id, ThemeActivity.theme_id == theme_id).first()
        if not a:
            raise HTTPException(status_code=404, detail="Activité du thème introuvable")
        if data.day_of_week is not None:
            if data.day_of_week < 1 or data.day_of_week > 7:
                raise HTTPException(status_code=400, detail="Jour de semaine invalide (1=Lundi — 7=Dimanche)")
            a.day_of_week = data.day_of_week
        if data.title is not None:
            if not data.title.strip():
                raise HTTPException(status_code=400, detail="Titre requis")
            a.title = data.title.strip()
        if data.start_time is not None:
            a.start_time = data.start_time or None
        if data.end_time is not None:
            a.end_time = data.end_time or None
        if data.notes is not None:
            a.notes = data.notes.strip() or None
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

@app.delete("/api/themes/{theme_id}/activities/{activity_id}")
def delete_theme_activity(theme_id: str, activity_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        a = db.query(ThemeActivity).filter(ThemeActivity.id == activity_id, ThemeActivity.theme_id == theme_id).first()
        if not a:
            raise HTTPException(status_code=404, detail="Activité du thème introuvable")
        db.delete(a)
        db.commit()
        return {"status": "success"}
    finally:
        db.close()


@app.post("/api/themes/{theme_id}/menus")
def add_theme_menu(theme_id: str, data: ThemeMenuCreate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        t = db.query(Theme).filter(Theme.id == theme_id).first()
        if not t:
            raise HTTPException(status_code=404, detail="Thème introuvable")
        if data.day_of_week < 1 or data.day_of_week > 7:
            raise HTTPException(status_code=400, detail="Jour de semaine invalide (1=Lundi — 7=Dimanche)")
        meal_type = _normalize_meal_type(data.meal_type or "Déjeuner") or "dejeuner"
        m = ThemeMenu(
            theme_id=t.id,
            day_of_week=data.day_of_week,
            meal_type=meal_type,
            name=(data.name or "").strip() or None,
            ingredients=data.ingredients or [],
            replace_for=data.replace_for or [],
        )
        db.add(m)
        db.commit()
        db.refresh(m)
        return {"status": "success", "menu_id": m.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


@app.patch("/api/themes/{theme_id}/menus/{menu_id}")
def update_theme_menu(theme_id: str, menu_id: str, data: ThemeMenuUpdate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        m = db.query(ThemeMenu).filter(ThemeMenu.id == menu_id, ThemeMenu.theme_id == theme_id).first()
        if not m:
            raise HTTPException(status_code=404, detail="Menu du thème introuvable")
        if data.day_of_week is not None:
            if data.day_of_week < 1 or data.day_of_week > 7:
                raise HTTPException(status_code=400, detail="Jour de semaine invalide (1=Lundi — 7=Dimanche)")
            m.day_of_week = data.day_of_week
        if data.meal_type is not None:
            m.meal_type = _normalize_meal_type(data.meal_type or "Déjeuner") or "dejeuner"
        if data.name is not None:
            m.name = (data.name or "").strip() or None
        if data.ingredients is not None:
            m.ingredients = data.ingredients or []
        if data.replace_for is not None:
            m.replace_for = data.replace_for or []
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


@app.delete("/api/themes/{theme_id}/menus/{menu_id}")
def delete_theme_menu(theme_id: str, menu_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        m = db.query(ThemeMenu).filter(ThemeMenu.id == menu_id, ThemeMenu.theme_id == theme_id).first()
        if not m:
            raise HTTPException(status_code=404, detail="Menu du thème introuvable")
        db.delete(m)
        db.commit()
        return {"status": "success"}
    finally:
        db.close()


@app.post("/api/themes/{theme_id}/duplicate")
def duplicate_theme(theme_id: str, data: ThemeDuplicate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        t = db.query(Theme).filter(Theme.id == theme_id).first()
        if not t:
            raise HTTPException(status_code=404, detail="Thème introuvable")
        ws = _workspace(db)
        name = (data.name or "").strip() or (t.name + " (copie)")
        copy = Theme(workspace_id=ws.id, name=name, description=t.description, color=t.color)
        db.add(copy)
        db.flush()
        for a in t.activities:
            db.add(ThemeActivity(
                theme_id=copy.id, day_of_week=a.day_of_week, title=a.title,
                start_time=a.start_time, end_time=a.end_time, notes=a.notes
            ))
        for m in getattr(t, 'theme_menus', []):
            db.add(ThemeMenu(
                theme_id=copy.id, day_of_week=m.day_of_week, meal_type=m.meal_type,
                name=m.name, ingredients=m.ingredients, replace_for=m.replace_for
            ))
        db.commit()
        return {"status": "success", "theme_id": copy.id}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()

def _apply_theme_core(db, theme, year, week_start, week_end):
    """Cœur de l'application d'un thème : crée/met à jour les GeneralActivity et WeeklyMenu
    pour l'année ISO donnée et la plage de semaines [week_start, week_end]."""
    sd = _iso_week_to_date(year, week_start)
    ed = _iso_week_to_date(year, week_end) + datetime.timedelta(days=6)
    ws = _workspace(db)
    created = 0
    updated = 0
    existing_activities = {}
    for ga in db.query(GeneralActivity).filter(
        GeneralActivity.start_date >= sd, GeneralActivity.start_date <= ed,
        GeneralActivity.theme_id == theme.id
    ).all():
        dow = ga.start_date.isoweekday()
        existing_activities[(ga.start_date.isoformat(), dow)] = ga
    d = sd
    while d <= ed:
        for a in theme.activities:
            if a.day_of_week == d.isoweekday():
                key = (d.isoformat(), d.isoweekday())
                if key in existing_activities:
                    ga = existing_activities[key]
                    ga.title = a.title
                    ga.start_time = a.start_time
                    ga.end_time = a.end_time
                    ga.notes = a.notes
                    ga.color = theme.color or "#8b5cf6"
                    updated += 1
                else:
                    ga = GeneralActivity(
                        workspace_id=ws.id, theme_id=theme.id, title=a.title,
                        start_date=d, end_date=d, recurrence="once",
                        start_time=a.start_time, end_time=a.end_time,
                        color=theme.color or "#8b5cf6", notes=a.notes
                    )
                    db.add(ga)
                    created += 1
        d += datetime.timedelta(days=1)
    existing_menus = {}
    for wm in db.query(WeeklyMenu).filter(WeeklyMenu.year == year).all():
        for entry in (wm.entries or []):
            for meal in (entry.get('meals') or []):
                if meal.get('theme_id') == theme.id:
                    existing_menus[(entry['day_of_week'], meal['type'])] = (wm, entry, meal)
    d = sd
    while d <= ed:
        for m in theme.theme_menus:
            if m.day_of_week == d.isoweekday():
                key = (m.day_of_week, m.meal_type)
                iso_cal = d.isocalendar()
                week = iso_cal[1]
                wm = db.query(WeeklyMenu).filter(WeeklyMenu.year == year, WeeklyMenu.week == week).first()
                if not wm:
                    wm = WeeklyMenu(year=year, week=week, workspace_id=ws.id)
                    db.add(wm)
                    db.flush()
                entries = {e['day_of_week']: e for e in (wm.entries or [])}
                entry = entries.get(m.day_of_week)
                if not entry:
                    entry = {'day_of_week': m.day_of_week, 'meals': []}
                    wm.entries = list(wm.entries or []) + [entry]
                meals = {meal['type']: meal for meal in (entry.get('meals') or [])}
                meal = meals.get(m.meal_type)
                if not meal:
                    meal = {'type': m.meal_type, 'name': m.name, 'ingredients': [], 'theme_id': theme.id}
                    entry['meals'] = list(entry.get('meals') or []) + [meal]
                else:
                    meal['name'] = m.name
                    meal['ingredients'] = m.ingredients or []
                    meal['theme_id'] = theme.id
                db.add(wm)
        d += datetime.timedelta(days=1)
    db.commit()
    return created, updated

@app.post("/api/themes/{theme_id}/apply")
def apply_theme(theme_id: str, data: ThemeApply, admin_user: User = Depends(get_admin_user)):
    """Positionne le thème sur la période [week_start, week_end] de l'année ISO : crée/met à jour
    une GeneralActivity par activité du thème, pour chaque jour de la période dont le
    jour de semaine correspond. Les activités existantes liées au thème sont mises à jour.
    Les menus du thème sont également appliqués dans WeeklyMenu.
    Si `repeat_yearly` est True, applique également sur les années suivantes jusqu'à aujourd'hui."""
    db = get_session()
    try:
        t = db.query(Theme).filter(Theme.id == theme_id).first()
        if not t:
            raise HTTPException(status_code=404, detail="Thème introuvable")
        if not t.activities and not t.theme_menus:
            raise HTTPException(status_code=400, detail="Le thème ne contient aucune activité/menu — ajoutez-en d'abord")
        try:
            sd = _iso_week_to_date(data.year, data.week_start)
            ed = _iso_week_to_date(data.year, data.week_end)
            ed = ed + datetime.timedelta(days=6)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Semaine ISO invalide : {e}")
        if ed < sd:
            raise HTTPException(status_code=400, detail="La semaine de fin est antérieure à la semaine de début")
        total_created = 0
        total_updated = 0
        years = [data.year]
        if data.repeat_yearly:
            today = datetime.date.today()
            y = data.year + 1
            while y <= today.year + 5:
                years.append(y)
                y += 1
        for yr in years:
            c, u = _apply_theme_core(db, t, yr, data.week_start, data.week_end)
            total_created += c
            total_updated += u
        if data.repeat_yearly:
            t.repeat_yearly = True
            t.repeat_week_start = data.week_start
            t.repeat_week_end = data.week_end
            db.commit()
        return {"status": "success", "created": total_created, "updated": total_updated}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


def _iso_week_to_date(year, week):
    """Convertit une année ISO et un numéro de semaine ISO en date (lundi de la semaine)."""
    if week < 1 or week > 53:
        raise ValueError(f"Semaine {week} invalide (1-53)")
    return datetime.date.fromisocalendar(year, week, 1)

@app.delete("/api/themes/{theme_id}/future")
def clean_future_theme(theme_id: str, from_date: str, admin_user: User = Depends(get_admin_user)):
    """Supprime les GeneralActivity et les menus WeeklyMenu créés par un thème à partir d'une date donnée."""
    db = get_session()
    try:
        theme = db.query(Theme).filter(Theme.id == theme_id).first()
        if not theme:
            raise HTTPException(status_code=404, detail="Thème introuvable")
        start = datetime.date.fromisoformat(from_date)
        deleted_ga = db.query(GeneralActivity).filter(
            GeneralActivity.theme_id == theme.id,
            GeneralActivity.start_date >= start
        ).delete(synchronize_session=False)
        deleted_wm = 0
        for wm in db.query(WeeklyMenu).all():
            entries = wm.entries or []
            new_entries = []
            changed = False
            for entry in entries:
                meals = entry.get('meals') or []
                new_meals = []
                meal_changed = False
                for meal in meals:
                    if meal.get('theme_id') == theme_id and entry.get('day_of_week') is not None:
                        try:
                            meal_date = datetime.date.fromisocalendar(wm.year, wm.week, entry['day_of_week'])
                        except Exception:
                            new_meals.append(meal)
                            continue
                        if meal_date >= start:
                            meal_changed = True
                            deleted_wm += 1
                        else:
                            new_meals.append(meal)
                    else:
                        new_meals.append(meal)
                if meal_changed:
                    changed = True
                    if new_meals:
                        entry['meals'] = new_meals
                        new_entries.append(entry)
                else:
                    new_entries.append(entry)
            if changed:
                wm.entries = new_entries if new_entries else []
                db.add(wm)
        db.commit()
        return {"status": "success", "deleted": deleted_ga + deleted_wm, "deleted_activities": deleted_ga, "deleted_meals": deleted_wm}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.get("/api/activities/pointage")
def list_activities_pointage(date: str, admin_user: User = Depends(get_admin_user)):
    """Pointage du jour : pour chaque enfant présent (planning du jour de semaine),
    l'activité générale prévue et l'activité réellement réalisée (carnet)."""
    db = get_session()
    try:
        try:
            d = datetime.datetime.strptime(date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        dow = d.isoweekday()
        children = db.query(Child).filter(Child.is_active == True).order_by(Child.first_name.asc()).all()
        scheduled_ids = {s.child_id for s in db.query(Schedule).filter(Schedule.day_of_week == dow).all()}
        scheduled_ids |= {a.child_id for a in db.query(Attendance).filter(Attendance.date == d).all()}
        planned = []
        for ga in db.query(GeneralActivity).filter(GeneralActivity.start_date <= d, GeneralActivity.end_date >= d).all():
            if d in _ga_occurrences(ga, d, d):
                planned.append({
                    "title": ga.title,
                    "start_time": ga.start_time,
                    "end_time": ga.end_time
                })
        logs = {l.child_id: l for l in db.query(DailyLog).filter(DailyLog.date == d).all()}
        rows = []
        for c in children:
            present = c.id in scheduled_ids
            log = logs.get(c.id)
            rows.append({
                "child_id": c.id,
                "child_name": f"{c.first_name} {c.last_name}",
                "present": present,
                "planned": planned,
                "realised": log.activity or "" if log else ""
            })
        return {"date": d.isoformat(), "children": rows}
    finally:
        db.close()

class ActivityPointageUpdate(BaseModel):
    child_id: str
    date: str       # YYYY-MM-DD
    realised: str   # activité réellement réalisée (vide = aucune)

@app.post("/api/activities/pointage")
def save_activity_pointage(data: ActivityPointageUpdate, admin_user: User = Depends(get_admin_user)):
    """Met à jour uniquement l'activité réalisée du carnet pour un enfant/une date
    (ne touche pas sommeil, repas, hygiène—)."""
    db = get_session()
    try:
        child = db.query(Child).filter(Child.id == data.child_id).first()
        if not child:
            raise HTTPException(status_code=404, detail="Enfant introuvable")
        try:
            d = datetime.datetime.strptime(data.date, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        log = db.query(DailyLog).filter(DailyLog.child_id == child.id, DailyLog.date == d).first()
        if log:
            log.activity = data.realised.strip() or None
        else:
            log = DailyLog(
                child_id=child.id, date=d, activity=data.realised.strip() or None,
                sleep=None, meals=None, hygiene=None, behavior=None, note=None, diapers=[]
            )
            db.add(log)
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

# ============================================================================
# MENUS DE LA SEMAINE (consomment le stock, préremplissent le carnet)
# ============================================================================

def _migrate_menu_per_portion(db):
    """Migration unique : les anciens menus stockaient des quantités TOTALES par
    jour sans rattacher les convives. Le nouveau format conserve les quantités
    par personne (per_person=True) : la portion par enfant vaut la quantité saisie.
    Idempotente : les entrées déjà converties sont ignorées."""
    from collections import defaultdict as _dd
    migrated = 0
    for menu in db.query(WeeklyMenu).all():
        changed = False
        for e in menu.entries or []:
            if e.get("per_person"):
                continue
            # Ancien format « recipe_ids » : regrouper les ingrédients sous Déjeuner
            if "recipe_ids" in e and not e.get("meals"):
                totals = _dd(float)
                for rid in e.get("recipe_ids", []):
                    recipe = db.query(Recipe).filter(Recipe.id == rid).first()
                    if recipe:
                        for ing in recipe.ingredients or []:
                            if ing.get("product_id"):
                                totals[ing["product_id"]] += float(ing.get("amount", 0))
                meals = [{"type": "dejeuner", "ingredients": [
                    {"product_id": p, "amount": max(1, round(a))} for p, a in totals.items()
                ]}]
            else:
                meals = []
                for meal in (e.get("meals") or []):
                    ingredients = []
                    for ing in (meal.get("ingredients") or []):
                        if not ing.get("product_id"):
                            continue
                        amount = float(ing.get("amount", 0))
                        ingredients.append({"product_id": ing["product_id"], "amount": max(1, round(amount)) if amount > 0 else 0})
                    meals.append({"type": meal.get("type"), "ingredients": ingredients})
            e["per_person"] = True
            e["meals"] = meals
            changed = True
        if changed:
            migrated += 1
    if migrated:
        db.commit()
    return migrated

def _normalize_meal_type(meal_type: str) -> str:
    """Normalise un type de repas : sans accent, minuscule."""
    if not meal_type:
        return ""
    normalized = unicodedata.normalize("NFKD", str(meal_type))
    ascii_text = "".join(c for c in normalized if ord(c) < 128)
    return ascii_text.lower().strip()


def _strip_accents(text: str) -> str:
    """Supprime les accents d'une chaîne pour les comparaisons/recherches."""
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKD", str(text))
    return "".join(c for c in normalized if ord(c) < 128)


def _normalize_menu_meals(db, meals):
    """Renormalise une liste de repas : garde les 5 types attendus, valeurs par défaut vides.
    Forme : [{"type": "petit_dejeuner", "name": "Nom du plat", "ingredients": [{"product_id": "...", "amount": 100, "replace_for": ["child_id_1"]}]}, ...]
    Les quantités sont par personne (1 portion = 1 personne). Les ingrédients sont décomptés
    automatiquement selon les enfants présents et les paramètres (adultes, enfants du foyer,
    proportions par âge). `replace_for` : liste d'IDs d'enfants pour lesquels cet ingrédient
    est un remplacement/spécifique."""
    by_type = {}
    for meal in meals or []:
        meal_type = _normalize_meal_type(meal.get("type", ""))
        if meal_type not in MEAL_TYPES:
            continue
        ingredients = []
        for ing in meal.get("ingredients", []) or []:
            if not ing.get("product_id") or not ing.get("amount"):
                continue
            amount = round(float(ing["amount"]), 2)
            if amount <= 0:
                continue
            if ing.get("unit"):
                product = db.query(Product).filter(Product.id == ing["product_id"]).first()
                if product:
                    amount = _to_base_qty(ing["amount"], ing["unit"])
            replace_for = ing.get("replace_for")
            if replace_for is not None and not isinstance(replace_for, list):
                replace_for = None
            ingredients.append({"product_id": ing["product_id"], "amount": amount, "replace_for": replace_for})
        by_type[meal_type] = {"name": meal.get("name", ""), "ingredients": ingredients, "theme_id": meal.get("theme_id")}
    return [{"type": t, "name": by_type.get(t, {}).get("name", ""), "ingredients": by_type.get(t, {}).get("ingredients", []), "theme_id": by_type.get(t, {}).get("theme_id")} for t in MEAL_TYPES]

def _meals_day_ratio(meals):
    """Part de la journée couverte par les repas servis (repas ayant des ingrédients).

    Somme les poids de chaque type de repas présent (cf. MEAL_DAY_WEIGHTS), selon la
    répartition énergétique réaliste : petit-déjeuner 20%, collation 7,5%, déjeuner 37,5%,
    goûter 10%, dîner 25%. Renvoie une fraction 0..1 servant à proportionner les cibles
    nutritionnelles journalières à la part réellement prise chez l'assistante maternelle."""
    total = 0.0
    for meal in meals or []:
        if not meal.get("ingredients"):
            continue
        weight = MEAL_DAY_WEIGHTS.get(meal.get("type"))
        if weight:
            total += weight
    return total

def _menu_nutrition_split(db, meals, children_present, age_targets):
    """Réalisation nutritionnelle des repas, convertie à l'assiette des enfants présents.

    Convertit chaque portion du menu selon le % d'assiette adulte de chaque enfant présent
    (meal_age_targets par tranche d'âge), gère les ingrédients ciblés (`replace_for`, portion
    complète), additionne les nutriments (100 g / 100 ml).

    children_present : liste de dicts {id, age_range}.
    Retourne (totals_total, per_child) :
      - totals_total : somme consommée pour TOUS les enfants présents ;
      - per_child : moyenne par enfant (totals_total / nb d'enfants)."""
    if not children_present:
        return {}, {}
    present_child_ids = {c.get("id") for c in children_present if c.get("id")}
    grand = {}
    for meal in meals or []:
        for ing in meal.get("ingredients", []) or []:
            prod = db.query(Product).filter(Product.id == ing.get("product_id")).first()
            if not prod:
                continue
            amount = ing.get("amount", 0)
            replace_for = ing.get("replace_for") or []
            for c in children_present:
                if isinstance(replace_for, list) and c.get("id") in replace_for:
                    portion = amount
                else:
                    pct = age_targets.get(c.get("age_range"), 100)
                    portion = round(amount * pct / 100.0, 2)
                if portion > 0:
                    _add_nutrition(grand, prod, portion)
    totals_total = {k: round(v, 1) for k, v in grand.items()}
    n = len(children_present)
    if n == 0:
        return totals_total, {}
    per = {}
    for k, v in grand.items():
        per[k] = round(v / n, 1)
    return totals_total, per

def _load_children_present(db, day_date):
    """Enfants présents un jour donné (via Schedule + birth_date), avec leur tranche d'âge."""
    children_present = []
    try:
        dow = day_date.isoweekday()
        child_ids = [r[0] for r in db.query(Schedule.child_id)
                     .filter(Schedule.day_of_week == dow).distinct().all()]
        for cid in child_ids:
            child = db.query(Child).filter(Child.id == cid, Child.is_active == True).first()
            if child and child.birth_date:
                age_days = (day_date - child.birth_date).days
                age_months = age_days // 30
                age_range = _age_to_range(age_months)
                children_present.append({"id": child.id, "name": child.first_name, "age_months": age_months, "age_range": age_range})
    except (ValueError, OverflowError):
        pass
    return children_present

def _children_present_for_day(db, day_date):
    """Enfants présents un jour donné : RâEL (pointages) si le jour est pointé, sinon PLANNING.

    Un jour est considéré pointé dès qu'une présence (check_in, check_out ou presence_ranges) existe.
    On ne retient que les enfants réellement présents (pas les absences) ; sinon on retombe sur le planning."""
    try:
        att = db.query(Attendance).filter(Attendance.date == day_date).all()
        if att:
            ids = {a.child_id for a in att if a.check_in or a.check_out or a.presence_ranges}
            if ids:
                children = []
                for ch in db.query(Child).filter(Child.id.in_(ids), Child.is_active == True).all():
                    if ch.birth_date:
                        age_days = max(0, (day_date - ch.birth_date).days)
                        age_months = age_days // 30
                        age_range = _age_to_range(age_months)
                        children.append({"id": ch.id, "name": ch.first_name, "age_months": age_months, "age_range": age_range})
                if children:
                    return children
    except Exception:
        pass
    return _load_children_present(db, day_date)

def _day_targets_for_children(all_targets, children, day_ratio):
    """Cibles nutritionnelles pondérées (AGRâGâES sur les enfants présents) pour un jour/cible donné."""
    age_distribution = {}
    for c in children:
        ar = c["age_range"]
        age_distribution[ar] = age_distribution.get(ar, 0) + 1
    wt = {}
    for nutrient in NUTRITION_LABELS:
        wt[nutrient] = 0.0
    if children:
        for ar, count in age_distribution.items():
            t = all_targets.get(ar, DEFAULT_NUTRITION_TARGETS.get(ar, {}))
            for nutrient in NUTRITION_LABELS:
                wt[nutrient] += (t.get(nutrient, 0) or 0) * count * day_ratio
        for nutrient in NUTRITION_LABELS:
            wt[nutrient] = round(wt[nutrient], 1)
    return wt

def _compute_menu_day_nutrition(db, meals, children_present, all_targets, meal_age_targets):
    """Calcule réalisé (converti à l'assiette) + cibles pondérées par âge pour un jour de menu.

    Retourne (totals_total, per_child, meal_totals, weighted_targets, age_distribution) :
      - totals_total : réalisé agrégé (somme pour tous les enfants présents) ;
      - per_child : réalisé moyen par enfant ;
      - meal_totals : réalisé par repas (totals + per_child) ;
      - weighted_targets : cibles pondérées par âge — part de journée (par enfant) ;
      - age_distribution : répartition par tranche d'âge."""
    totals_total, per_child = _menu_nutrition_split(db, meals, children_present, meal_age_targets)
    meal_totals = []
    for meal in meals:
        m_total, m_per = _menu_nutrition_split(db, [meal], children_present, meal_age_targets)
        meal_totals.append({
            "type": meal["type"],
            "totals": m_total,
            "per_child": m_per if m_per else None,
        })
    age_distribution = {}
    for c in children_present:
        ar = c["age_range"]
        age_distribution[ar] = age_distribution.get(ar, 0) + 1
    total_children = len(children_present)
    meal_ratio = _meals_day_ratio(meals) or 1
    weighted_targets = {}
    for nutrient in NUTRITION_LABELS:
        weighted_targets[nutrient] = 0.0
    if total_children > 0:
        for ar, count in age_distribution.items():
            age_targets = all_targets.get(ar, DEFAULT_NUTRITION_TARGETS.get(ar, {}))
            for nutrient in NUTRITION_LABELS:
                weighted_targets[nutrient] += (age_targets.get(nutrient, 0) or 0) * count * meal_ratio
        for nutrient in NUTRITION_LABELS:
            weighted_targets[nutrient] = round(weighted_targets[nutrient] / total_children, 1) if total_children else 0
    return totals_total, per_child, meal_totals, weighted_targets, age_distribution

def _enrich_menu_ingredients(db, meals):
    """Ajoute aux ingrédients le nom du produit et son unité (pour l'affichage)."""
    theme_names = {t.id: t.name for t in db.query(Theme).all()}
    result = []
    for meal in meals:
        enriched = []
        for ing in meal["ingredients"]:
            prod = db.query(Product).filter(Product.id == ing["product_id"]).first()
            replace_for = ing.get("replace_for")
            replace_names = None
            if replace_for:
                names = db.query(Child.first_name).filter(Child.id.in_(replace_for)).all()
                replace_names = [n[0] for n in names] if names else replace_for
            enriched.append({
                "product_id": ing["product_id"],
                "amount": ing["amount"],
                "product_name": prod.name if prod else "(produit supprimé)",
                "unit": prod.unit if prod else "",
                "replace_for": replace_names,
            })
        theme_id = meal.get("theme_id")
        result.append({"type": meal["type"], "name": meal.get("name", ""), "ingredients": enriched, "theme_id": theme_id, "theme_name": theme_names.get(theme_id) if theme_id else None})
    return result

@app.delete("/api/menus/meal")
def delete_menu_meal(year: int, week: int, day_of_week: int, meal_type: str,
                     admin_user: User = Depends(get_admin_user)):
    """Supprime UN repas (par son type) du menu d'un jour précis de la semaine, sans toucher
    aux autres repas de ce jour (ex. retirer seulement le goûter)."""
    db = get_session()
    try:
        if not (1 <= day_of_week <= 7):
            raise HTTPException(status_code=400, detail="Jour de semaine invalide")
        target = _normalize_meal_type(meal_type)
        menu = db.query(WeeklyMenu).filter(WeeklyMenu.year == year, WeeklyMenu.week == week).first()
        if not menu:
            raise HTTPException(status_code=404, detail="Menu de la semaine introuvable")
        new_entries = []
        changed = False
        for e in menu.entries or []:
            if e.get("day_of_week") == day_of_week:
                meals = e.get("meals") or []
                kept = [m for m in meals if _normalize_meal_type(m.get("type", "")) != target]
                if len(kept) != len(meals):
                    changed = True
                entry = dict(e)
                entry["meals"] = kept
                new_entries.append(entry)
            else:
                new_entries.append(e)
        if not changed:
            raise HTTPException(status_code=404, detail="Repas introuvable pour ce jour")
        menu.entries = new_entries
        from sqlalchemy.orm.attributes import flag_modified
        flag_modified(menu, "entries")
        db.commit()
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()


@app.get("/api/menus")
def get_weekly_menu(year: int, week: int, current_user: User = Depends(get_current_user)):
    """Menu d'une semaine ISO : par jour de la semaine, les 5 repas et leurs ingrédients consommés.
    Tout utilisateur authentifié. Accepte l'ancien format (recipe_ids) pour compatibilité."""
    db = get_session()
    try:
        menu = db.query(WeeklyMenu).filter(WeeklyMenu.year == year, WeeklyMenu.week == week).first()
        if not menu:
            return {"year": year, "week": week, "entries": []}
        entries = []
        for e in menu.entries:
            if "recipe_ids" in e:
                ingredients = {}
                for rid in e.get("recipe_ids", []):
                    recipe = db.query(Recipe).filter(Recipe.id == rid).first()
                    if not recipe:
                        continue
                    for ing in recipe.ingredients or []:
                        pid = ing.get("product_id")
                        if pid:
                            ingredients[pid] = ingredients.get(pid, 0) + ing.get("amount", 0)
                meals = [{"type": "dejeuner", "ingredients": [{"product_id": p, "amount": a} for p, a in ingredients.items()]}]
            else:
                meals = _normalize_menu_meals(db, e.get("meals", []))
            entries.append({"day_of_week": e["day_of_week"], "meals": _enrich_menu_ingredients(db, meals)})
        return {"year": year, "week": week, "menu_id": menu.id, "entries": entries}
    finally:
        db.close()

# Cibles nutritionnelles de référence par défaut (configurables dans les réglages,
# stockées dans workspaces.nutrition_targets : rien n'est codé en dur côté interface).
NUTRITION_AGE_RANGES = ["adult", "0-3m", "3-6m", "6-12m", "12-24m", "24m+"]
NUTRITION_AGE_RANGE_LABELS = {
    "adult": "Adulte", "0-3m": "0 —œ 3 mois", "3-6m": "3 —œ 6 mois", "6-12m": "6 —œ 12 mois",
    "12-24m": "12 —œ 24 mois", "24m+": "2 ans et +",
}

def _age_to_range(age_months):
    if age_months < 3:
        return "0-3m"
    if age_months < 6:
        return "3-6m"
    if age_months < 12:
        return "6-12m"
    if age_months < 24:
        return "12-24m"
    return "24m+"


def _child_pct_sum(db, child_ids, day_date, age_targets):
    """Calcule la somme des % d'assiette adulte pour les enfants donnés à la date donnée."""
    if not child_ids or not day_date:
        return 0
    children = db.query(Child).filter(Child.id.in_(child_ids)).all()
    total = 0
    for child in children:
        if child.birth_date:
            age_days = max(0, (day_date - child.birth_date).days)
            age_months = age_days // 30
            age_range = _age_to_range(age_months)
            total += age_targets.get(age_range, 100)
    return total


DEFAULT_NUTRITION_TARGETS = {
    "adult":  {"energy_kcal": 2200, "proteins_g": 60, "fat_g": 70, "carbohydrates_g": 260, "sugars_g": 50, "salt_g": 2.5, "fiber_g": 30},
    "0-3m":  {"energy_kcal": 880,  "proteins_g": 12, "fat_g": 40, "carbohydrates_g": 130,  "sugars_g": 40, "salt_g": 0.2, "fiber_g": 0},
    "3-6m":  {"energy_kcal": 1100, "proteins_g": 15, "fat_g": 45, "carbohydrates_g": 170,  "sugars_g": 45, "salt_g": 0.3, "fiber_g": 0},
    "6-12m": {"energy_kcal": 1430, "proteins_g": 20, "fat_g": 50, "carbohydrates_g": 200,  "sugars_g": 50, "salt_g": 0.5, "fiber_g": 3},
    "12-24m":{"energy_kcal": 1760, "proteins_g": 25, "fat_g": 60, "carbohydrates_g": 230, "sugars_g": 50, "salt_g": 1.5, "fiber_g": 8},
    "24m+":  {"energy_kcal": 2200, "proteins_g": 60, "fat_g": 70, "carbohydrates_g": 260, "sugars_g": 50, "salt_g": 2,   "fiber_g": 30},
}

def _normalize_nutrition_targets(raw):
    """Migration : ancien format (dict plat) — nouveau (dict par tranche d'âge).
    Si raw est déjà au bon format, le renvoie tel quel."""
    if not isinstance(raw, dict):
        return None
    # Nouveau format : contient au moins une clé de tranche d'âge
    if any(k in raw for k in NUTRITION_AGE_RANGES):
        return raw
    # Ancien format (dict plat : energy_kcal, proteins_g—) — appliquer aux 24m+
    flat_keys = {"energy_kcal", "proteins_g", "fat_g", "carbohydrates_g", "sugars_g", "salt_g", "fiber_g"}
    if any(k in flat_keys for k in raw):
        migrated = {age: dict(DEFAULT_NUTRITION_TARGETS[age]) for age in NUTRITION_AGE_RANGES}
        for k, v in raw.items():
            if k in flat_keys and isinstance(v, (int, float)):
                migrated["24m+"][k] = v
        return migrated
    return None

NUTRITION_LABELS = {
    "energy_kcal": "Énergie (kcal)", "proteins_g": "Protéines (g)", "fat_g": "Lipides (g)",
    "carbohydrates_g": "Glucides (g)", "sugars_g": "Sucres (g)", "salt_g": "Sel (g)", "fiber_g": "Fibres (g)",
}

def _add_nutrition(totals, product, amount):
    """Ajoute la contribution nutritionnelle d'un ingrédient (100 g / 100 ml)."""
    nut = product.nutrition or {}
    if not nut:
        return
    if product.unit not in ("g", "ml"):
        return  # pièces : pas de conversion fiable en grammes
    factor = max(amount, 0) / 100.0
    for key in ("energy_kcal", "proteins_g", "fat_g", "carbohydrates_g", "sugars_g", "salt_g", "fiber_g"):
        val = nut.get(key)
        if isinstance(val, (int, float)):
            totals[key] = totals.get(key, 0.0) + float(val) * factor

@app.get("/api/menus/nutrition")
def get_menu_nutrition(year: int, week: int, day_of_week: int, current_user: User = Depends(get_current_user)):
    """Jauges nutritionnelles d'un jour de menu (tout utilisateur authentifié).
    Calcule automatiquement les cibles selon l'âge des enfants prévus ce jour
    (via Schedule + birth_date)."""
    db = get_session()
    try:
        if not (1 <= day_of_week <= 7):
            raise HTTPException(status_code=400, detail="Jour de semaine invalide")
        menu = db.query(WeeklyMenu).filter(WeeklyMenu.year == year, WeeklyMenu.week == week).first()
        if not menu:
            raise HTTPException(status_code=404, detail="Aucun menu enregistré pour cette semaine")
        entry = next((e for e in menu.entries if e.get("day_of_week") == day_of_week), None)
        if not entry:
            raise HTTPException(status_code=404, detail="Aucun menu enregistré pour ce jour")
        if "recipe_ids" in entry:
            ingredients = {}
            for rid in entry.get("recipe_ids", []):
                recipe = db.query(Recipe).filter(Recipe.id == rid).first()
                if not recipe:
                    continue
                for ing in recipe.ingredients or []:
                    pid = ing.get("product_id")
                    if pid:
                        ingredients[pid] = ingredients.get(pid, 0) + ing.get("amount", 0)
            meals = [{"type": "dejeuner", "ingredients": [{"product_id": p, "amount": a} for p, a in ingredients.items()]}]
        else:
            meals = _normalize_menu_meals(db, entry.get("meals", []))
        workspace = db.query(Workspace).first()
        all_targets = _normalize_nutrition_targets(
            workspace.nutrition_targets if workspace and workspace.nutrition_targets else None
        ) or DEFAULT_NUTRITION_TARGETS
        meal_age_targets = (workspace.meal_age_targets or {}) if workspace else {}

        try:
            day_date = datetime.date.fromisocalendar(year, week, day_of_week)
        except (ValueError, OverflowError):
            day_date = None
        children_present = _load_children_present(db, day_date) if day_date else []

        totals_total, per_child, meal_totals, weighted_targets, age_distribution = \
            _compute_menu_day_nutrition(db, meals, children_present, all_targets, meal_age_targets)

        return {
            "year": year, "week": week, "day_of_week": day_of_week,
            "totals": totals_total,
            "per_child": per_child if per_child else None,
            "meals": meal_totals,
            "labels": NUTRITION_LABELS,
            "targets": weighted_targets,
            "children": children_present,
            "age_distribution": age_distribution,
            "all_targets": all_targets,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.post("/api/menus")
def upsert_weekly_menu(data: MenuData, admin_user: User = Depends(get_admin_user)):
    """Enregistre le menu d'une semaine ISO. Quantités par personne (1 portion = 1 personne) :
    [{"day_of_week": 1, "meals": [{"type": "...", "ingredients": [...]}]}]."""
    db = get_session()
    try:
        if not (1 <= data.week <= 53):
            raise HTTPException(status_code=400, detail="Numéro de semaine invalide")
        for e in data.entries:
            if not isinstance(e.get("day_of_week"), int) or not (1 <= e["day_of_week"] <= 7):
                raise HTTPException(status_code=400, detail="Jour de semaine invalide")
            raw_meals = e.get("meals") or []
            seen_types = set()
            for meal in raw_meals:
                meal_type = meal.get("type")
                if not meal_type or meal_type in seen_types:
                    continue
                seen_types.add(meal_type)
                if not (meal.get("name") or "").strip():
                    raise HTTPException(status_code=400, detail="Un repas n'a pas de titre")
                ingredients = meal.get("ingredients") or []
                if not ingredients:
                    raise HTTPException(status_code=400, detail="Un repas n'a pas d'ingrédients")
                for ing in ingredients:
                    if not db.query(Product).filter(Product.id == ing.get("product_id")).first():
                        raise HTTPException(status_code=400, detail=f"Produit introuvable : {ing.get('product_id')}")
            normalized = [
                {"day_of_week": e["day_of_week"], "per_person": True,
                 "meals": _normalize_menu_meals(db, e.get("meals", []))}
                for e in data.entries
            ]
        workspace = db.query(Workspace).first()
        menu = db.query(WeeklyMenu).filter(WeeklyMenu.year == data.year, WeeklyMenu.week == data.week).first()
        if menu:
            existing = {e["day_of_week"]: e for e in (menu.entries or [])}
            for n in normalized:
                existing[n["day_of_week"]] = n
            menu.entries = [existing[dow] for dow in sorted(existing)]
        else:
            menu = WeeklyMenu(workspace_id=workspace.id, year=data.year, week=data.week, entries=normalized)
            db.add(menu)
        db.commit()
        db.refresh(menu)
        return {"status": "success", "menu_id": menu.id}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@app.post("/api/menus/apply")
def apply_weekly_menu(year: int, week: int, day_of_week: Optional[int] = None, admin_user: User = Depends(get_admin_user)):
    """Applique le menu (un jour ou toute la semaine) : consomme le stock selon les ingrédients.
    Les quantités sont saisies pour 1 portion adulte (1 portion = 1 adulte). La consommation
    professionnelle est calculée à partir des enfants présents (proportions par âge) + les
    adultes/enfants du foyer pour la liste de courses. La valeur consommée fige le CMP du jour
    (trace StockConsumption) : un changement de CMP ultérieur ne modifie rien. Retourne les
    éventuelles ruptures (stock insuffisant)."""
    db = get_session()
    try:
        menu = db.query(WeeklyMenu).filter(WeeklyMenu.year == year, WeeklyMenu.week == week).first()
        if not menu:
            raise HTTPException(status_code=404, detail="Menu introuvable pour cette semaine")
        shortages = []
        consumed = defaultdict(int)
        applied_entries = []
        for e in menu.entries:
            if day_of_week is not None and e.get("day_of_week") != day_of_week:
                continue
            day_date = None
            present_children = 0
            try:
                day_date = datetime.date.fromisocalendar(year, week, e["day_of_week"])
                # Enfants présents = enfants DISTINCTS (une même présence peut avoir
                # plusieurs lignes). Doit correspondre à présent_child_ids / _child_pct_sum
                # pour que le stock consommé soit cohérent avec le nombre affiché.
                present_children = db.query(Attendance.child_id).filter(
                    Attendance.date == day_date, Attendance.check_in != None).distinct().count()
            except (ValueError, OverflowError):
                pass
            if day_of_week is not None and day_date is not None and day_date > datetime.date.today():
                raise HTTPException(
                    status_code=400,
                    detail="Impossible de consommer le stock pour une date future. Appliquez le menu le jour même (ou a posteriori).")
            meals_report = []
            present_child_ids = set()
            if day_date:
                try:
                    present_child_ids = {r[0] for r in db.query(Attendance.child_id)
                                         .filter(Attendance.date == day_date, Attendance.check_in != None).all()}
                except (ValueError, OverflowError):
                    present_child_ids = set()
            workspace = db.query(Workspace).first()
            age_targets = workspace.meal_age_targets or {}
            child_total_pct = _child_pct_sum(db, present_child_ids, day_date, age_targets)
            for meal in _normalize_menu_meals(db, e.get("meals", [])):
                meal_ings = []
                for ing in meal["ingredients"]:
                    product = db.query(Product).filter(Product.id == ing.get("product_id")).first()
                    if not product:
                        continue
                    replace_for = ing.get("replace_for") or []
                    if replace_for:
                        eligible = [cid for cid in replace_for if cid in present_child_ids]
                        if not eligible:
                            continue
                        scaled = math.ceil(ing.get("amount", 0) * len(eligible))
                        available = product.quantity_in_stock
                        taken = min(available, scaled)
                        product.quantity_in_stock = available - taken
                        consumed[product.name] += taken
                        if taken > 0:
                            db.add(StockConsumption(
                                product_id=product.id,
                                product_name=product.name,
                                quantity=taken,
                                unit=product.unit,
                                cmp_cents=product.cmp,
                                date=day_date or datetime.date.fromisocalendar(year, week, e["day_of_week"])
                            ))
                            _record_stock_movement(
                                db, product, "consume", -taken,
                                product.quantity_in_stock, product.cmp,
                                day_date or datetime.date.fromisocalendar(year, week, e["day_of_week"]),
                                note="Consommation menu"
                            )
                        if taken < scaled:
                            shortages.append({"product": product.name, "missing": scaled - taken})
                        child_names = [c[0] for c in db.query(Child.first_name).filter(Child.id.in_(eligible)).all()]
                        meal_ings.append({
                            "product_name": product.name,
                            "total": scaled,
                            "per_child": ing.get("amount", 0),
                            "unit": product.unit,
                            "replace_for": child_names,
                        })
                    else:
                        scaled = math.ceil(ing.get("amount", 0) * child_total_pct / 100)
                        available = product.quantity_in_stock
                        taken = min(available, scaled)
                        product.quantity_in_stock = available - taken
                        consumed[product.name] += taken
                        if taken > 0:
                            db.add(StockConsumption(
                                product_id=product.id,
                                product_name=product.name,
                                quantity=taken,
                                unit=product.unit,
                                cmp_cents=product.cmp,
                                date=day_date or datetime.date.fromisocalendar(year, week, e["day_of_week"])
                            ))
                            _record_stock_movement(
                                db, product, "consume", -taken,
                                product.quantity_in_stock, product.cmp,
                                day_date or datetime.date.fromisocalendar(year, week, e["day_of_week"]),
                                note="Consommation menu"
                            )
                        if taken < scaled:
                            shortages.append({"product": product.name, "missing": scaled - taken})
                        meal_ings.append({
                            "product_name": product.name,
                            "total": scaled,
                            "per_child": ing.get("amount", 0),
                            "unit": product.unit,
                        })
                meals_report.append({"type": meal["type"], "ingredients": meal_ings})
            applied_entries.append({
                "day_of_week": e["day_of_week"],
                "present_children": present_children,
                "meals": meals_report,
            })
        db.commit()
        return {
            "status": "success",
            "consumed": dict(consumed),
            "shortages": shortages,
            "has_shortages": bool(shortages),
            "entries": applied_entries
        }
    finally:
        db.close()


@app.get("/api/menus/breakdown")
def get_menu_breakdown(year: int, week: int, day_of_week: int, current_user: User = Depends(get_current_user)):
    """Répartition du menu par enfant présent pour un jour donné (sans consommation stock)."""
    db = get_session()
    try:
        menu = db.query(WeeklyMenu).filter(WeeklyMenu.year == year, WeeklyMenu.week == week).first()
        if not menu:
            raise HTTPException(status_code=404, detail="Menu introuvable pour cette semaine")
        entry = next((e for e in menu.entries if e.get("day_of_week") == day_of_week), None)
        if not entry:
            raise HTTPException(status_code=404, detail="Jour introuvable dans le menu")
        day_date = None
        try:
            day_date = datetime.date.fromisocalendar(year, week, day_of_week)
        except (ValueError, OverflowError):
            raise HTTPException(status_code=400, detail="Date invalide")
        present_child_ids = {r[0] for r in db.query(Attendance.child_id)
                             .filter(Attendance.date == day_date, Attendance.check_in != None).all()}
        # Filtrer par famille si parent (securite : un parent ne voit que les enfants de SA famille)
        if current_user.role == "parent" and present_child_ids:
            family_child_ids = {r[0] for r in db.query(Child.id).filter(
                Child.id.in_(present_child_ids),
                Child.family_id == current_user.family_id,
            ).all()}
            present_child_ids = family_child_ids
        children = db.query(Child).filter(Child.id.in_(present_child_ids)).all() if present_child_ids else []
        workspace = db.query(Workspace).first()
        age_targets = workspace.meal_age_targets or {}
        child_map = {c.id: c for c in children}
        results = []
        for c in children:
            age_days = max(0, (day_date - c.birth_date).days) if c.birth_date else 0
            age_months = age_days // 30
            age_range = _age_to_range(age_months)
            pct = age_targets.get(age_range, 100)
            meals = []
            for meal in _normalize_menu_meals(db, entry.get("meals", [])):
                for ing in meal["ingredients"]:
                    replace_for = ing.get("replace_for") or []
                    if isinstance(replace_for, list) and any(rid in present_child_ids for rid in replace_for):
                        portion = ing.get("amount", 0)
                    else:
                        portion = round(ing.get("amount", 0) * pct / 100, 2)
                    if portion > 0:
                        product = db.query(Product).filter(Product.id == ing.get("product_id")).first()
                        meals.append({
                            "type": meal["type"],
                            "product_name": product.name if product else "(produit supprimé)",
                            "portion": portion,
                            "unit": product.unit if product else ""
                        })
            results.append({
                "child_id": c.id,
                "child_name": f"{c.first_name} {c.last_name}",
                "age_months": age_months,
                "age_range": age_range,
                "pct": pct,
                "meals": meals
            })
        return {"day_of_week": day_of_week, "date": day_date.isoformat(), "children": results}
    finally:
        db.close()


def _compute_shopping_needs(db, ws, days):
    """Calcule les besoins de courses (enfants accueillis + famille assmat) pour une
    liste de jours. Chaque jour est un dict {day_date, eligible_child_ids, entries}.
    - eligible_child_ids : enfants réellement présents (réel) ou prévus (planning) selon
      le mode choisi par l'appelant. Le calcul de pct par âge et le filtrage replace_for
      s'appuient sur cette liste.
    Le **stock professionnel** (enfants accueillis) est ce qu'on décompte du stock.
    Le **foyer assmat** est purement informatif (l'assmat gère elle-même ses courses
    perso : on n'entre PAS tout en stock). Règle métier (backlog 03/09/2026) :
    "On ne puise pas dans les stocks de l'outil pour les besoins du foyer".
    Règle métier (03/09/2026, 16h46) : le foyer n'est ajouté que pour les repas
    **positionnés sur le calendrier**. Si un jour n'a AUCUN enfant éligible (réel
    ou planning, ex. samedi/dimanche), le foyer est pris à 100% (1 portion = 1
    famille = 100%, indépendamment de meal_adult_count et meal_assmat_children_count).
    Sinon, on prend les proportions paramétrées (adultes — 100% + enfants foyer — 50%).
    Renvoie {by_product: {pid: {name, unit, stock_pro, famille, theme_ids, days_set}},
             theme_names: {tid: name}}.
    """
    age_targets = ws.meal_age_targets or {}
    adult_count = ws.meal_adult_count or 0
    assmat_children_count = ws.meal_assmat_children_count or 0
    assmat_adult_pct_sum = adult_count * 100
    assmat_child_pct_sum = assmat_children_count * 50
    by_product = defaultdict(lambda: {
        "name": "", "unit": "", "stock_pro": 0, "famille": 0,
        "theme_ids": set(), "days_set": set(),
    })
    children_by_id = {c.id: c for c in db.query(Child).all()}
    for day in days:
        day_date = day["day_date"]
        eligible = set(day.get("eligible_child_ids") or [])
        entries = day.get("entries") or []
        # Règle foyer 03/09/2026 : si AUCUN enfant éligible ce jour, le foyer est
        # compté à 100% (1 portion = 1 famille). Sinon, proportions paramétrées.
        foyer_pct_sum = 100 if not eligible else (assmat_adult_pct_sum + assmat_child_pct_sum)
        # pct cumulé des enfants éligibles selon leur tranche d'âge
        child_pct_sum = 0
        for cid in eligible:
            child = children_by_id.get(cid)
            if not child or not child.birth_date or not day_date:
                continue
            age_days = max(0, (day_date - child.birth_date).days)
            age_months = age_days // 30
            age_range = _age_to_range(age_months)
            child_pct_sum += age_targets.get(age_range, 100)
        for entry in entries:
            for meal in _normalize_menu_meals(db, entry.get("meals") or []):
                theme_id = meal.get("theme_id")
                for ing in meal.get("ingredients") or []:
                    product = db.query(Product).filter(Product.id == ing.get("product_id")).first()
                    if not product:
                        continue  # ingrédient sans produit = silencieusement ignoré
                    amount = float(ing.get("amount") or 0)
                    if amount <= 0:
                        continue
                    info = by_product[product.id]
                    info["name"] = product.name
                    info["unit"] = product.unit
                    info["days_set"].add(day_date)
                    if theme_id:
                        info["theme_ids"].add(theme_id)
                    # Ingrédient de remplacement (replace_for) : portion complète
                    # pour les enfants ciblés présents, indépendamment de la tranche d'âge.
                    # Le remplacement N'EST PAS compté dans le foyer assmat (backlog 03/09/2026) :
                    # c'est une substitution pour enfants allergiques, pas une commande foyer.
                    replace_for = ing.get("replace_for") or []
                    targeted = set(replace_for) & eligible
                    if targeted:
                        # Portion complète par enfant ciblé (100% par enfant)
                        info["stock_pro"] += amount * len(targeted)
                        # PAS d'ajout au foyer (remplacement ciblé = enfant spécifique uniquement)
                    else:
                        # Sinon, proportion cumulée des enfants éligibles (pct par âge).
                        info["stock_pro"] += amount * child_pct_sum / 100.0
                        # Foyer assmat (informatif — ne sort pas du stock)
                        info["famille"] += amount * foyer_pct_sum / 100.0
    theme_names = {}
    if any(info["theme_ids"] for info in by_product.values()):
        for t in db.query(Theme).filter(Theme.id.in_(
            {tid for info in by_product.values() for tid in info["theme_ids"]}
        )).all():
            theme_names[t.id] = t.name
    return {"by_product": by_product, "theme_names": theme_names}


def _shopping_items_from_needs(by_product, theme_names, sort_by_name=True):
    """Construit la liste finale d'items pour la liste de courses à partir du résultat
    de _compute_shopping_needs. Calcule total, to_buy, etc. pour chaque produit.
    ``to_buy`` se base UNIQUEMENT sur le stock professionnel (backlog 03/09/2026) :
    on ne puise pas dans les stocks de l'outil pour le foyer de l'assmat."""
    items = []
    for pid, info in by_product.items():
        # total_needed = somme pro + foyer (vue d'ensemble)
        total_needed = info["stock_pro"] + info["famille"]
        items.append({
            "product_id": pid,
            "product_name": info["name"],
            "unit": info["unit"],
            "stock_professionnel": info["stock_pro"],
            "famille_assmat": info["famille"],
            "total_needed": total_needed,
            "in_stock": 0,  # renseigné par l'appelant
            "to_buy": info["stock_pro"],  # par défaut, à raffiner via _enrich_items_with_stock
            "theme_ids": list(info["theme_ids"]),
            "theme_names": [theme_names.get(tid, tid) for tid in info["theme_ids"]],
            "days_count": len(info["days_set"]),
        })
    if sort_by_name:
        items.sort(key=lambda i: i["product_name"].lower())
    return items


def _enrich_items_with_stock(db, items, period_start=None, period_end=None):
    """Ajoute in_stock + to_buy + stock_restant_fin_semaine aux items.
    Distinction explicite (règle métier 03/09/2026, complétée 03/09/2026) :
    - La liste de courses sert pour le BESOIN TOTAL (enfants accueillis + foyer assmat).
      ``to_buy`` = max(0, total_needed - in_stock - already_consumed) : l'assmat achète
      ce qu'il manque pour les 2 usages (courses pro ET courses perso), en tenant
      compte des consommations DâJâ' déduites du stock via "Appliquer le menu"
      (l'utilisatrice a explicitement demandé de soustraire les consommations
      déjà appliquées du besoin, 03/09/2026).
    - Mais la déduction automatique du stock (lors d'un "Appliquer le menu") ne touche
      QUE le besoin des enfants accueillis (``stock_professionnel``). Le foyer est
      purement informatif côté stock : on n'entre pas tout en stock, l'assmat gère
      ses courses perso en dehors de l'outil.
    - ``stock_restant_fin_semaine`` = in_stock - stock_professionnel : prévisualisation
      du stock restant APRES consommation des repas de la semaine (demande backlog
      A.4). Basé sur pro uniquement, conforme à la règle ci-dessus.
    - ``period_start`` / ``period_end`` : plage de dates couverte par la liste
      (typiquement lundi..dimanche de la semaine ISO). Si None, ne soustrait PAS
      les consommations déjà appliquées (= vue théorique pure).
    """
    # Pré-calcul des consommations déjà appliquées par produit sur la période
    already_consumed_by_product = defaultdict(float)
    if period_start is not None and period_end is not None:
        rows = (db.query(StockConsumption.product_id, StockConsumption.quantity)
                .filter(StockConsumption.date >= period_start,
                        StockConsumption.date <= period_end)
                .all())
        for pid, qty in rows:
            if pid is not None:
                already_consumed_by_product[pid] += float(qty or 0)
    for item in items:
        product = db.query(Product).filter(Product.id == item["product_id"]).first()
        in_stock = product.quantity_in_stock if product else 0
        item["in_stock"] = in_stock
        item["cmp_cents"] = product.cmp if product else None
        item["unit"] = product.unit if product else item["unit"]
        # Prix normalisé au kg (ou au litre pour ml) : cmp = centimes par unité (g/ml/unit)
        # — * 1000 unités puis / 100 centimes — euros. Exposé aussi en centimes pour l'UI.
        if product and product.unit in ("g", "ml") and product.cmp is not None:
            item["price_per_kg_cents"] = round(product.cmp * 1000)
        else:
            item["price_per_kg_cents"] = None
        # to_buy = max(0, total_needed - in_stock - already_consumed) :
        # la liste de courses sert pour le pro ET le perso (l'assmat achète ce qu'il
        # manque pour les 2 usages), en tenant compte des consommations DâJâ'
        # déduites du stock (utilisatrice 03/09/2026 : "le consommé est normalement
        # déjà déduit des stocks si la consommation du stock a eu lieu").
        already_consumed = already_consumed_by_product.get(item["product_id"], 0)
        to_buy = max(0, item["total_needed"] - in_stock - already_consumed)
        # A.9 : seuil de sécurité (safety_stock) par produit. Si défini, on force
        # to_buy à au moins safety_stock (l'assmat décide elle-même de sa marge).
        safety_stock = product.safety_stock if (product and product.safety_stock) else None
        if safety_stock and safety_stock > to_buy:
            to_buy = round(safety_stock, 2)
        item["to_buy"] = to_buy
        item["safety_stock"] = safety_stock  # exposé pour l'UI
        item["already_consumed"] = round(already_consumed, 2)
        # Prévisualisation fin de semaine : stock actuel - besoin professionnel uniquement
        # (le foyer n'est pas décompté du stock, c'est la règle métier 03/09/2026).
        # already_consumed est déjà déduit de in_stock via les "Appliquer le menu",
        # donc le stock restant réel = in_stock - ce qui reste à déduire côté pro.
        item["stock_restant_fin_semaine"] = round(
            in_stock - item["stock_professionnel"], 2
        )
    items.sort(key=lambda i: i["product_name"].lower())
    return items


def _weekly_planned_children(db, year, week):
    """Renvoie {day_of_week: set(child_id)} pour la semaine ISO donnée, basé sur les
    Schedule actifs (planning de référence). Utilisé par la liste de courses pour
    faire un fallback sur le planning quand les pointages réels sont partiels
    (semaine en cours) ou absents (jour passé oublié).

    Règle 03/09/2026 17h02 (utilisatrice) : un enfant planifié mais noté ABSENT
    ce jour-là (Attendance.absence_reason) N'EST PAS éligible via le planning.
    Exclut les enfants explicitement absents du fallback.
    """
    from database import Schedule, Child
    rows = (db.query(Schedule.day_of_week, Schedule.child_id)
            .join(Child, Child.id == Schedule.child_id)
            .filter(Child.is_active == True)
            .all())
    # Charge les absences de la semaine
    absent_by_day = {}
    for dow in range(1, 8):
        try:
            day_date = datetime.date.fromisocalendar(year, week, dow)
        except ValueError:
            continue
        absent_ids = {r[0] for r in db.query(Attendance.child_id)
                      .filter(Attendance.date == day_date,
                              Attendance.absence_reason != None).all()}
        absent_by_day[dow] = absent_ids
    out = {}
    for dow, cid in rows:
        if cid in absent_by_day.get(dow, set()):
            continue
        out.setdefault(dow, set()).add(cid)
    return out


@app.get("/api/menus/shopping-list")
def menu_shopping_list(year: int, week: int, admin_user: User = Depends(get_admin_user)):
    """Liste de courses d'une semaine ISO : sépare le stock professionnel (enfants accueillis
    présents) du théorique famille (adultes + enfants du foyer de l'assistante maternelle).
    Le stock professionnel est décompté du stock ; le théorique famille est indiqué
    séparément. Le total général permet de savoir quoi acheter."""
    db = get_session()
    try:
        menu = db.query(WeeklyMenu).filter(WeeklyMenu.year == year, WeeklyMenu.week == week).first()
        if not menu:
            return {"year": year, "week": week, "items": []}
        ws = db.query(Workspace).first()
        # Pour la liste de courses, on calcule la "présence" par jour comme suit :
        #   - jour PASSâ (avant aujourd'hui) avec pointage réel — enfants pointés ;
        #     SANS pointage — on prend le PLANNING prévu (l'assmat a oublié de pointer
        #     un jour passé, ce n'est pas une raison pour mettre 0 dans la liste).
        #   - jour FUTUR (aujourd'hui inclus et après) — PLANNING prévu uniquement
        #     (les pointages partiels du jour même sont fusionnés en OR).
        # âvite la liste de courses à 0 quand on consulte en milieu de semaine sans
        # avoir tout pointé.
        today = datetime.date.today()
        all_planned = _weekly_planned_children(db, year, week)
        days = []
        for e in menu.entries or []:
            day_date = None
            present_child_ids = set()
            try:
                day_date = datetime.date.fromisocalendar(year, week, e["day_of_week"])
                real_ids = {r[0] for r in db.query(Attendance.child_id)
                             .filter(Attendance.date == day_date, Attendance.check_in != None).all()}
                planned_ids = set(all_planned.get(e["day_of_week"], []))
                if day_date < today:
                    # Jour passé : pointage réel s'il existe, sinon planning
                    present_child_ids = real_ids if real_ids else planned_ids
                else:
                    # Jour futur ou aujourd'hui : planning + pointages partiels
                    present_child_ids = real_ids | planned_ids
            except (ValueError, OverflowError):
                continue
            days.append({
                "day_date": day_date,
                "eligible_child_ids": present_child_ids,
                "entries": [e],
            })
        needs = _compute_shopping_needs(db, ws, days)
        items = _shopping_items_from_needs(needs["by_product"], needs["theme_names"])
        # Période de la semaine ISO (lundi..dimanche)
        period_start = datetime.date.fromisocalendar(year, week, 1)
        period_end = datetime.date.fromisocalendar(year, week, 7)
        items = _enrich_items_with_stock(db, items, period_start, period_end)
        return {"year": year, "week": week, "items": items}
    finally:
        db.close()


# ============================================================================
# MENUS FAVORIS (assmat)
# ============================================================================

@app.get("/api/menus/favorites")
def list_favorite_menus(admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        ws = _workspace(db)
        menus = db.query(FavoriteMenu).filter(FavoriteMenu.workspace_id == ws.id).order_by(FavoriteMenu.name).all()
        return [{"id": m.id, "name": m.name, "dishes": m.dishes, "recipe_url": m.recipe_url, "image": m.image} for m in menus]
    finally:
        db.close()


@app.post("/api/menus/favorites")
def create_favorite_menu(data: dict, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        ws = _workspace(db)
        name = (data.get("name") or "").strip()
        if not name:
            raise HTTPException(status_code=400, detail="Nom requis")
        dishes = data.get("dishes") or []
        for d in dishes:
            if not isinstance(d, dict):
                raise HTTPException(status_code=400, detail="Chaque plat du menu favori doit être un objet")
            if not isinstance(d.get("ingredients"), list):
                d["ingredients"] = []
        menu = FavoriteMenu(
            workspace_id=ws.id,
            name=name,
            dishes=data.get("dishes") or [],
            recipe_url=data.get("recipe_url"),
        )
        db.add(menu)
        db.commit()
        db.refresh(menu)
        return {"id": menu.id, "name": menu.name, "dishes": menu.dishes, "recipe_url": menu.recipe_url, "image": menu.image}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


@app.patch("/api/menus/favorites/{menu_id}")
def update_favorite_menu(menu_id: str, data: dict, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        ws = _workspace(db)
        menu = db.query(FavoriteMenu).filter(FavoriteMenu.id == menu_id, FavoriteMenu.workspace_id == ws.id).first()
        if not menu:
            raise HTTPException(status_code=404, detail="Menu favori introuvable")
        if "name" in data:
            name = (data.get("name") or "").strip()
            if not name:
                raise HTTPException(status_code=400, detail="Nom requis")
            menu.name = name
        if "dishes" in data:
            dishes = data.get("dishes") or []
            for d in dishes:
                if not isinstance(d, dict):
                    raise HTTPException(status_code=400, detail="Chaque plat du menu favori doit être un objet")
                if not isinstance(d.get("ingredients"), list):
                    d["ingredients"] = []
            menu.dishes = dishes
        if "recipe_url" in data:
            menu.recipe_url = data.get("recipe_url")
        if "image" in data:
            menu.image = (data.get("image") or "").strip() or None
        db.commit()
        return {"id": menu.id, "name": menu.name, "dishes": menu.dishes, "recipe_url": menu.recipe_url, "image": menu.image}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


@app.delete("/api/menus/favorites/{menu_id}")
def delete_favorite_menu(menu_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        ws = _workspace(db)
        menu = db.query(FavoriteMenu).filter(FavoriteMenu.id == menu_id, FavoriteMenu.workspace_id == ws.id).first()
        if not menu:
            raise HTTPException(status_code=404, detail="Menu favori introuvable")
        image = menu.image
        db.delete(menu)
        db.commit()
        if image:
            stored = _favorite_images_dir() / image
            if stored.exists():
                try:
                    stored.unlink()
                except OSError:
                    pass
        return {"status": "success"}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


@app.post("/api/menus/favorites/{menu_id}/image")
async def upload_favorite_image(menu_id: str, file: UploadFile = File(...), admin_user: User = Depends(get_admin_user)):
    """Ajoute/remplace l'image (pièce jointe) d'un menu favori."""
    db = get_session()
    try:
        ws = _workspace(db)
        menu = db.query(FavoriteMenu).filter(FavoriteMenu.id == menu_id, FavoriteMenu.workspace_id == ws.id).first()
        if not menu:
            raise HTTPException(status_code=404, detail="Menu favori introuvable")
        content = await file.read()
        if len(content) > 10 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Image trop volumineuse (max 10 Mo)")
        original = (file.filename or "image").replace("\\", "/").split("/")[-1]
        ext = os.path.splitext(original)[1][:10].lower()
        if ext not in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
            raise HTTPException(status_code=400, detail="Format d'image non supporté (jpg, png, webp, gif)")
        stored_name = datetime.datetime.utcnow().strftime("%Y%m%d%H%M%S") + "_" + get_uuid() + ext
        old = menu.image
        (_favorite_images_dir() / stored_name).write_bytes(content)
        menu.image = stored_name
        db.commit()
        if old:
            old_path = _favorite_images_dir() / old
            if old_path.exists():
                try:
                    old_path.unlink()
                except OSError:
                    pass
        return {"id": menu.id, "image": menu.image}
    except HTTPException:
        db.rollback()
        raise
    finally:
        db.close()


@app.get("/api/menus/favorites/{menu_id}/image")
def serve_favorite_image(menu_id: str, admin_user: User = Depends(get_admin_user)):
    """Sert l'image (pièce jointe) d'un menu favori."""
    db = get_session()
    try:
        ws = _workspace(db)
        menu = db.query(FavoriteMenu).filter(FavoriteMenu.id == menu_id, FavoriteMenu.workspace_id == ws.id).first()
        if not menu or not menu.image:
            raise HTTPException(status_code=404, detail="Image introuvable")
        path = _favorite_images_dir() / menu.image
        if not path.exists():
            raise HTTPException(status_code=404, detail="Fichier image introuvable sur le disque")
        media = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
                 ".webp": "image/webp", ".gif": "image/gif"}.get(os.path.splitext(menu.image)[1].lower(), "application/octet-stream")
        return FileResponse(str(path), media_type=media)
    finally:
        db.close()


@app.get("/api/menus/shopping-list-period")
def menu_shopping_list_period(start: str, end: str, admin_user: User = Depends(get_admin_user)):
    """Liste de courses sur une PâRIODE (semaine, mois—) : agrège les besoins de TOUS
    les menus enregistrés dont les jours tombent entre start et end (AAAA-MM-JJ).
    Vue "achat" globale sur la période : combine enfants + famille en un seul
    ``needed``, comparé au stock actuel. Tri par 'à acheter' décroissant.
    Le foyer de l'assmat reste informatif ; on n'utilise pas le stock pour le foyer
    (backlog 03/09/2026)."""
    db = get_session()
    try:
        try:
            d_start = datetime.date.fromisoformat(start)
            d_end = datetime.date.fromisoformat(end)
        except ValueError:
            raise HTTPException(status_code=400, detail="Dates invalides (AAAA-MM-JJ)")
        if d_start > d_end:
            raise HTTPException(status_code=400, detail="La date de fin précède le début")
        ws = db.query(Workspace).first()
        days = []
        for menu in db.query(WeeklyMenu).all():
            for e in menu.entries or []:
                dow = e.get("day_of_week")
                if not dow:
                    continue
                try:
                    day_date = datetime.date.fromisocalendar(menu.year, menu.week, dow)
                except ValueError:
                    continue
                if not (d_start <= day_date <= d_end):
                    continue
                scheduled_child_ids = {r[0] for r in db.query(Schedule.child_id)
                                       .filter(Schedule.day_of_week == dow).distinct().all()}
                days.append({
                    "day_date": day_date,
                    "eligible_child_ids": scheduled_child_ids,
                    "entries": [e],
                })
        # Vue achat globale : un seul champ "needed" = stock_pro + famille
        # On construit donc un dict compatible ad hoc (le helper sépare sinon).
        age_targets = ws.meal_age_targets or {}
        adult_count = ws.meal_adult_count or 0
        assmat_children_count = ws.meal_assmat_children_count or 0
        needed = defaultdict(lambda: {"name": "", "unit": "", "needed": 0, "days": set(), "theme_ids": set()})
        children_by_id = {c.id: c for c in db.query(Child).all()}
        assmat_adult_pct_sum = adult_count * 100
        assmat_child_pct_sum = assmat_children_count * 50
        for day in days:
            day_date = day["day_date"]
            eligible = set(day["eligible_child_ids"])
            # Règle foyer 03/09/2026 16h46 : 100% foyer si aucun enfant éligible ce jour
            family_pct_sum = 100 if not eligible else (assmat_adult_pct_sum + assmat_child_pct_sum)
            for entry in day["entries"]:
                child_pct_sum = 0
                for cid in eligible:
                    child = children_by_id.get(cid)
                    if not child or not child.birth_date:
                        continue
                    age_days = max(0, (day_date - child.birth_date).days)
                    age_months = age_days // 30
                    age_range = _age_to_range(age_months)
                    child_pct_sum += age_targets.get(age_range, 100)
                for meal in _normalize_menu_meals(db, entry.get("meals") or []):
                    for ing in meal.get("ingredients") or []:
                        product = db.query(Product).filter(Product.id == ing.get("product_id")).first()
                        if not product:
                            continue
                        amount = ing.get("amount", 0)
                        replace_for = ing.get("replace_for") or []
                        if replace_for:
                            matched = [cid for cid in replace_for if cid in eligible]
                            if not matched:
                                continue
                            scaled = round(amount * len(matched))
                        else:
                            scaled = round(amount * (child_pct_sum + family_pct_sum) / 100)
                        info = needed[product.id]
                        info["name"] = product.name
                        info["unit"] = product.unit
                        info["needed"] += scaled
                        info["days"].add(day_date.isoformat())
                        theme_id = meal.get("theme_id")
                        if theme_id:
                            info["theme_ids"].add(theme_id)
        theme_names = {t.id: t.name for t in db.query(Theme).all()}
        items = []
        # Pré-calcul des consommations déjà appliquées par produit sur la période
        already_consumed_by_product = defaultdict(float)
        rows = (db.query(StockConsumption.product_id, StockConsumption.quantity)
                .filter(StockConsumption.date >= d_start,
                        StockConsumption.date <= d_end)
                .all())
        for pid, qty in rows:
            if pid is not None:
                already_consumed_by_product[pid] += float(qty or 0)
        for pid, info in needed.items():
            product = db.query(Product).filter(Product.id == pid).first()
            in_stock = product.quantity_in_stock if product else 0
            already_consumed = already_consumed_by_product.get(pid, 0)
            base_to_buy = max(0, info["needed"] - in_stock - already_consumed)
            # A.9 safety_stock : forcer to_buy au moins à safety_stock
            safety_stock = product.safety_stock if (product and product.safety_stock) else None
            to_buy = round(safety_stock, 2) if safety_stock and safety_stock > base_to_buy else base_to_buy
            items.append({
                "product_id": pid,
                "product_name": info["name"],
                "unit": info["unit"],
                "cmp_cents": product.cmp if product else None,
                "price_per_kg_cents": (round(product.cmp * 1000) if product and product.unit in ("g", "ml") and product.cmp is not None else None),
                "needed": info["needed"],
                "in_stock": in_stock,
                "already_consumed": round(already_consumed, 2),
                "to_buy": to_buy,
                "safety_stock": safety_stock,
                "days_count": len(info["days"]),
                "theme_ids": list(info["theme_ids"]),
                "theme_names": [theme_names.get(tid, tid) for tid in info["theme_ids"]],
            })
        items.sort(key=lambda i: (-i["to_buy"], i["product_name"].lower()))
        return {"start": start, "end": end, "items": items,
                "total_to_buy": sum(1 for i in items if i["to_buy"] > 0)}
    finally:
        db.close()

# ============================================================================
# RâINITIALISATION SâLECTIVE (zone de danger — Paramètres)
# ============================================================================

class ResetOptions(BaseModel):
    keep_workspace: bool = True        # admin + workspace (sinon verrouillage)
    keep_settings: bool = True         # paramètres métier (CMG, tarifs, capacité...)
    keep_off_mapping: bool = True      # table de correspondance OFF (off_tag_map, off_target_rules, product_natures)
    keep_families: bool = False       # familles + enfants + contrats + devis + paiements + carnets + photos + activités
    keep_stock: bool = False          # produits + stock + menus + mouvements + consommations + recettes
    keep_planning: bool = False       # pointages + plannings + absences + activités générales + thèmes
    keep_documents: bool = False      # documents GED + contrats réglementaires + agréments + contrôles + immobilisations
    keep_contacts: bool = False       # comptes parents (User.role=parent) + tuteurs + contacts autorisés
    confirmation: str = ""            # doit valoir "RESET" pour confirmer

@app.post("/api/admin/reset")
def admin_reset_all(opts: ResetOptions = ResetOptions(), admin_user: User = Depends(get_admin_user)):
    """Supprime définitivement les données cochées comme effaçables.
    Cases à cocher dans l'UI : 5 catégories effaçables (familles, stock, planning, documents, contacts)
    + 2 catégories préservées par défaut (paramètres, table OFF).
    Action irréversible. Demande de taper 'RESET' pour confirmer."""
    if opts.confirmation != "RESET":
        raise HTTPException(status_code=400, detail="Confirmation requise : tapez RESET en majuscules")
    db = get_session()
    try:
        workspace = db.query(Workspace).filter(Workspace.id == admin_user.workspace_id).first()
        removed = 0
        preserved = []
        # Catégories effaçables (par défaut tout coché sauf paramètres/table OFF)
        # NB : l'ordre est important pour respecter les FK (enfants d'abord, puis leurs relations).
        if not opts.keep_families:
            for model in [ChildPhoto, Medication, DailyLog, FamilyDocument, FamilyTariff,
                          FamilyPayment, FamilyIndirectCost, ActivityPlan, Guardian, Child, Family, Devis,
                          AuthorizedContact]:
                removed += db.query(model).delete()
        if not opts.keep_stock:
            for model in [ScanItem, ScanSession, Recipe, Product, WeeklyMenu,
                          StockConsumption, StockMovement]:
                removed += db.query(model).delete()
        if not opts.keep_planning:
            for model in [Attendance, Schedule, ThemeActivity, ThemeMenu,
                          GeneralActivity, FavoriteMenu, Theme]:
                removed += db.query(model).delete()
        if not opts.keep_documents:
            for model in [BankTransaction, FixedAsset, Agrement, Controle]:
                removed += db.query(model).delete()
        if not opts.keep_contacts:
            removed += db.query(User).filter(User.role == "parent").delete()
        # Workspace / admin toujours préservés (sinon verrouillage)
        preserved.append("compte_admin")
        preserved.append("workspace")
        if opts.keep_settings:
            preserved.append("paramètres (CMG, tarifs, capacité, barème, cibles nutritionnelles, conversions, entretien, vitrine, semaines travaillées, enfants à charge, CP, barème, photos, vitrine, enfants à charge—)")
        else:
            if workspace is not None:
                workspace.capacity = 4
                workspace.default_meal_fee_cents = None
                workspace.cmg_bareme_json = None
                workspace.cp_pris_days = None
                workspace.conges_periods = None
                workspace.work_weeks = None
                workspace.children_in_charge = None
                workspace.cp_payment_mode = None
                workspace.nutrition_targets = None
                workspace.unit_conversions = None
                workspace.entretien_bareme = None
                workspace.tool_name = None
                workspace.tool_initials = None
                workspace.showcase_hero_image = None
                workspace.showcase_slogan = None
                workspace.showcase_missions = None
                workspace.showcase_services = None
                workspace.showcase_pourquoi_moi = None
                workspace.showcase_horaires = None
                workspace.showcase_projet_accueil_pdf = None
        if opts.keep_off_mapping:
            preserved.append("table de correspondance OFF (off_tag_map, off_target_rules, product_natures)")
        else:
            if workspace is not None:
                workspace.off_tag_map = None
                workspace.off_target_rules = None
                workspace.product_natures = None
        db.commit()
        return {
            "status": "success",
            "removed": removed,
            "preserved": preserved,
            "options": opts.model_dump(),
        }
    finally:
        db.close()

# ============================================================================
# TUTEURS (GUARDIANS)
# ============================================================================

@app.get("/api/families/{family_id}/guardians")
def list_guardians(family_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        guardians = db.query(Guardian).filter(Guardian.family_id == family_id).order_by(Guardian.is_primary.desc()).all()
        return [{"id": g.id, "first_name": g.first_name, "last_name": g.last_name, "relationship": g.family_link, "phone": g.phone, "phone_pro": g.phone_pro, "phone_perso": g.phone_perso, "email": g.email, "is_primary": g.is_primary} for g in guardians]
    finally:
        db.close()

@app.get("/api/my-family/guardians")
def my_family_guardians(current_user: User = Depends(get_current_user)):
    """Liste les contacts / personnes autorisées de la famille du parent connecté (read-only)."""
    if not current_user.family_id:
        return []
    db = get_session()
    try:
        guardians = db.query(Guardian).filter(Guardian.family_id == current_user.family_id).order_by(Guardian.is_primary.desc()).all()
        return [{"id": g.id, "first_name": g.first_name, "last_name": g.last_name, "relationship": g.family_link, "phone": g.phone, "phone_pro": g.phone_pro, "phone_perso": g.phone_perso, "email": g.email, "is_primary": g.is_primary} for g in guardians]
    finally:
        db.close()

class GuardianInput(BaseModel):
    first_name: str
    last_name: str
    relationship: Optional[str] = None
    phone: Optional[str] = None
    phone_pro: Optional[str] = None
    phone_perso: Optional[str] = None
    email: str
    is_primary: bool = False

@app.post("/api/families/{family_id}/guardians")
def create_guardian(family_id: str, data: GuardianInput, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        g = Guardian(family_id=family_id, first_name=data.first_name, last_name=data.last_name, family_link=data.relationship, phone=data.phone, phone_pro=data.phone_pro, phone_perso=data.phone_perso, email=data.email, is_primary=data.is_primary)
        db.add(g)
        db.commit()
        db.refresh(g)
        return {"id": g.id, "first_name": g.first_name, "last_name": g.last_name, "relationship": g.family_link, "phone": g.phone, "phone_pro": g.phone_pro, "phone_perso": g.phone_perso, "email": g.email, "is_primary": g.is_primary}
    finally:
        db.close()

@app.patch("/api/guardians/{guardian_id}")
def update_guardian(guardian_id: str, data: GuardianInput, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        g = db.query(Guardian).filter(Guardian.id == guardian_id).first()
        if not g: raise HTTPException(status_code=404, detail="Tuteur introuvable")
        g.first_name = data.first_name
        g.last_name = data.last_name
        g.family_link = data.relationship
        g.phone = data.phone
        g.phone_pro = data.phone_pro
        g.phone_perso = data.phone_perso
        g.email = data.email
        g.is_primary = data.is_primary
        db.commit()
        return {"id": g.id, "first_name": g.first_name, "last_name": g.last_name, "relationship": g.family_link, "phone": g.phone, "phone_pro": g.phone_pro, "phone_perso": g.phone_perso, "email": g.email, "is_primary": g.is_primary}
    finally:
        db.close()

@app.delete("/api/guardians/{guardian_id}")
def delete_guardian(guardian_id: str, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        g = db.query(Guardian).filter(Guardian.id == guardian_id).first()
        if not g: raise HTTPException(status_code=404, detail="Tuteur introuvable")
        db.delete(g)
        db.commit()
        return {"status": "success"}
    finally:
        db.close()

# ============================================================================
# UTILISATEURS : MISE A JOUR
# ============================================================================

class UserUpdate(BaseModel):
    email: Optional[str] = None
    role: Optional[str] = None
    family_id: Optional[str] = None

@app.patch("/api/users/{user_id}")
def update_user(user_id: str, data: UserUpdate, admin_user: User = Depends(get_admin_user)):
    db = get_session()
    try:
        user = db.query(User).filter(User.id == user_id).first()
        if not user: raise HTTPException(status_code=404, detail="Utilisateur introuvable")
        if data.email is not None: user.email = data.email
        if data.role is not None: user.role = data.role
        if data.family_id is not None: user.family_id = data.family_id
        db.commit()
        return {"id": user.id, "email": user.email, "role": user.role, "status": user.status, "family_id": user.family_id}
    finally:
        db.close()

# ============================================================================
# TOTP 2FA — par compte utilisateur
# ============================================================================
# La 2FA est gérée PAR COMPTE (chaque utilisateur active son propre TOTP) via :
#   POST /api/account/totp/enable | /verify | /disable  (voir plus haut, section « Compte »).
# Le login (POST /auth/login) exige le code si user.totp_enabled.

# ============================================================================
# DASHBOARD ENRICHI (admin)
# ============================================================================

@app.get("/api/dashboard/enriched")
def get_enriched_dashboard(year: int = None, month: int = None, admin_user: User = Depends(get_admin_user)):
    """Tableau de bord enrichi : rentabilité du mois, nutrition, KPI d'usage.
    Paramètres : year/month optionnels (défaut = mois courant). Le Dashboard permet
    ainsi de naviguer entre les mois comme dans l'onglet Rentabilité."""
    db = get_session()
    try:
        today = datetime.date.today()
        if year is None:
            year = today.year
        if month is None:
            month = today.month
        iso = today.isocalendar()
        week_year, week = iso[0], iso[1]

        # Rentabilité du mois + série annuelle pour la courbe
        try:
            renta = _rentabilite_rows_for_month(db, year, month)
            series = _rentabilite_series_for_year(db, year)
        except Exception as e:
            import logging
            logging.getLogger(__name__).error("dashboard rentabilite: %s", e)
            renta, series = [], []

        # KPI agrégés de rentabilité (profit, taux de marge, couverture immobilisations).
        # Restaurés depuis l'historique après suppression lors de la refonte Dashboard.
        # Codes couleurs à appliquer côté front (vert > 30 %, orange 10-30 %, rouge < 10 %).
        try:
            renta_kpi = _dashboard_renta_kpi(db, year, month)
        except Exception as e:
            import logging
            logging.getLogger(__name__).error("dashboard renta_kpi: %s", e)
            renta_kpi = _empty_renta_kpi()

        # KPI des règlements en retard : moyenne de jours, compteur par famille, total impayés.
        try:
            late_kpi = _dashboard_late_kpi(db, year, month)
        except Exception as e:
            import logging
            logging.getLogger(__name__).error("dashboard late_kpi: %s", e)
            late_kpi = _empty_late_kpi()

        # Nutrition : cibles vs réalisé sur la semaine en cours
        try:
            nutrition, nutrition_summary = _dashboard_nutrition(db, week_year, week)
        except Exception as e:
            import logging
            logging.getLogger(__name__).error("dashboard nutrition: %s", e)
            nutrition, nutrition_summary = [], None

        # KPI usage
        try:
            kpi = _dashboard_usage_kpis(db)
        except Exception as e:
            import logging
            logging.getLogger(__name__).error("dashboard kpi: %s", e)
            kpi = {}

        # Statistiques summary
        try:
            stats = _dashboard_stats_summary(db)
        except Exception as e:
            import logging
            logging.getLogger(__name__).error("dashboard stats: %s", e)
            stats = {}

        # Mini-calendrier du mois courant
        first = datetime.date(year, month, 1)
        last = first + datetime.timedelta(days=32)
        last = datetime.date(last.year, last.month, 1) - datetime.timedelta(days=1)
        cal_events = {}
        try:
            raw = get_calendar_events(first.isoformat(), last.isoformat(), admin_user)
            cal_events = raw.get("events", {})
        except Exception as e:
            import logging
            logging.getLogger(__name__).error("dashboard calendar: %s", e)
            cal_events = {}

        day_of_week = today.isoweekday()
        expected_today = db.query(Child).join(Schedule).filter(
            Child.is_active == True,
            Schedule.day_of_week == day_of_week
        ).distinct().count()

        return {
            "year": year,
            "month": month,
            "rentabilite": renta,
            "series": series,
            "renta_kpi": renta_kpi,
            "late_kpi": late_kpi,
            "nutrition": nutrition,
            "nutrition_summary": nutrition_summary,
            "kpi": kpi,
            "stats": stats,
            "expected_today": expected_today,
            "calendar": {
                "year": year,
                "month": month,
                "events": cal_events,
            }
        }
    except Exception as e:
        import logging
        logging.getLogger(__name__).error("dashboard enriched: %s", e, exc_info=True)
        raise HTTPException(status_code=500, detail="Erreur technique lors du calcul du tableau de bord : " + str(e) + ". C'est un problème technique à résoudre — copiez ce message et signalez-le.")
    finally:
        db.close()


@app.get("/api/dashboard/families-stats")
def dashboard_families_stats(year: int = None, month: int = None, admin_user: User = Depends(get_admin_user)):
    """Statistiques par famille pour le tableau de bord (encart « Familles »).

    Pour chaque famille active (status='active') :
    - impayés : nb de mois en retard sur 12 mois glissants
    - retard paiement max : max(0, fin_mois — today) sur les mois en retard
    - retard arrivée : nb de pointages où l'arrivée réelle > 15 min après l'arrivée prévue
    - absences enfants (mois) : nb d'Attendance avec absence_reason non vide sur le mois demandé
    - heures sup mois (cents) : total des heures au-delà de 45 h/semaine — tarif horaire (règle métier française)
    - heures sup année (cents) : idem sur l'année
    - heures contractualisées (semaine) : somme planned_arrival/planned_departure des Schedule
    """
    db = get_session()
    try:
        today = datetime.date.today()
        if year is None:
            year = today.year
        if month is None:
            month = today.month
        month_start = datetime.date(year, month, 1)
        if month == 12:
            next_month = datetime.date(year + 1, 1, 1)
        else:
            next_month = datetime.date(year, month + 1, 1)
        year_start = datetime.date(year, 1, 1)
        year_end = datetime.date(year, 12, 31)

        # Calcul global
        try:
            late_kpi = _dashboard_late_kpi(db, year, month)
        except Exception:
            late_kpi = _empty_late_kpi()
        by_family_late = {f["family_id"]: f for f in (late_kpi.get("by_family") or []) if f.get("family_id")}

        # Récupérer les familles actives
        # Règle unifiée (cf. suite 43) : contrat chevauchant le mois demandé.
        families = [fam for fam in db.query(Family).all()
                    if _family_in_scope(fam, month_start, _month_end(year, month))]
        results = []
        for fam in families:
            children = [c for c in fam.children if c.is_active]
            child_ids = [c.id for c in children]
            # Impayés + retard paiement
            late_info = by_family_late.get(fam.id, {})
            unpaid_count = late_info.get("late_count", 0) or 0
            max_days_late = late_info.get("max_days_late", 0) or 0
            # Absences du mois demandé
            absences_month = db.query(Attendance).filter(
                Attendance.child_id.in_(child_ids) if child_ids else False,
                Attendance.date >= month_start,
                Attendance.date < next_month,
                Attendance.absence_reason != None,
                Attendance.absence_reason != ""
            ).count() if child_ids else 0
            # Retard arrivée (15 min) sur le mois demandé
            late_arrivals = 0
            # Heures sup semaine (calcul par semaine ISO)
            overtime_month_cents = 0
            overtime_year_cents = 0
            weekly_hours_contract = 0.0
            if children:
                for c in children:
                    # Récupérer les schedules
                    schedules = db.query(Schedule).filter(Schedule.child_id == c.id).all()
                    for s in schedules:
                        try:
                            sh, sm = map(int, s.planned_arrival.split(":"))
                            eh, em = map(int, s.planned_departure.split(":"))
                            hours = (eh * 60 + em - sh * 60 - sm) / 60.0
                            if hours > 0:
                                weekly_hours_contract += hours
                        except Exception:
                            pass
                    # Heures sup du mois : on parcourt les semaines ISO du mois
                    attendances = db.query(Attendance).filter(
                        Attendance.child_id == c.id,
                        Attendance.date >= month_start,
                        Attendance.date < next_month,
                        Attendance.check_in != None,
                        Attendance.check_out != None
                    ).all()
                    # Group by ISO week
                    weekly = {}
                    for a in attendances:
                        iwy, iw = a.date.isocalendar()[0], a.date.isocalendar()[1]
                        key = (iwy, iw)
                        try:
                            ih, im = map(int, a.check_in.split(":"))
                            oh, om = map(int, a.check_out.split(":"))
                            hrs = max(0, (oh * 60 + om - ih * 60 - im) / 60.0)
                        except Exception:
                            continue
                        if hrs > 0:
                            weekly[key] = weekly.get(key, 0.0) + hrs
                    for week_key, total_h in weekly.items():
                        sup = _overtime_hours(total_h)
                        if sup > 0 and fam.hourly_rate:
                            overtime_month_cents += int(sup * fam.hourly_rate)
                    # Retard arrivée (15 min) : on compare check_in à l'heure prévue du jour
                    for a in attendances:
                        if not a.check_in:
                            continue
                        # Trouver le schedule du jour de la semaine
                        dow = a.date.isoweekday()
                        sched = next((s for s in schedules if s.day_of_week == dow), None)
                        if not sched:
                            continue
                        try:
                            ih, im = map(int, a.check_in.split(":"))
                            sh, sm = map(int, sched.planned_arrival.split(":"))
                            real_min = ih * 60 + im
                            plan_min = sh * 60 + sm
                            if real_min - plan_min > 15:
                                late_arrivals += 1
                        except Exception:
                            pass
                # Heures sup année (même logique mais sur l'année)
                attendances_year = db.query(Attendance).filter(
                    Attendance.child_id.in_(child_ids),
                    Attendance.date >= year_start,
                    Attendance.date <= year_end,
                    Attendance.check_in != None,
                    Attendance.check_out != None
                ).all()
                weekly_y = {}
                for a in attendances_year:
                    iwy, iw = a.date.isocalendar()[0], a.date.isocalendar()[1]
                    key = (iwy, iw)
                    try:
                        ih, im = map(int, a.check_in.split(":"))
                        oh, om = map(int, a.check_out.split(":"))
                        hrs = max(0, (oh * 60 + om - ih * 60 - im) / 60.0)
                    except Exception:
                        continue
                    if hrs > 0:
                        weekly_y[key] = weekly_y.get(key, 0.0) + hrs
                for week_key, total_h in weekly_y.items():
                    sup = _overtime_hours(total_h)
                    if sup > 0 and fam.hourly_rate:
                        overtime_year_cents += int(sup * fam.hourly_rate)
            results.append({
                "family_id": fam.id,
                "family_name": fam.name,
                "children_count": len(children),
                "unpaid_months": unpaid_count,
                "max_days_late": max_days_late,
                "late_arrivals_month": late_arrivals,
                "absences_month": absences_month,
                "overtime_month_cents": overtime_month_cents,
                "overtime_year_cents": overtime_year_cents,
                "contracted_weekly_hours": round(weekly_hours_contract, 1),
            })
        return {
            "year": year,
            "month": month,
            "families": results,
        }
    except HTTPException:
        raise
    except Exception as e:
        import logging
        logging.getLogger(__name__).error("dashboard families-stats: %s", e, exc_info=True)
        return {"year": year, "month": month, "families": [], "error": str(e)}
    finally:
        db.close()


@app.post("/api/attendance/manual")
def manual_pointage(data: dict, admin_user: User = Depends(get_admin_user)):
    """Pointage manuel pour un jour non planifié (ou régularisation rapide).

    Body JSON :
    - date : YYYY-MM-DD (requis)
    - items : liste de {child_id, action: 'present'|'absent', arrival?, departure?, reason?}

    Crée/met à jour l'Attendance de chaque enfant ce jour-là. Utile quand les parents
    appellent et que l'assmat doit pointer hors planning."""
    db = get_session()
    try:
        date_str = data.get("date")
        items = data.get("items", [])
        if not date_str:
            raise HTTPException(status_code=400, detail="Date requise (YYYY-MM-DD)")
        try:
            d = datetime.datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            raise HTTPException(status_code=400, detail="Date invalide (format YYYY-MM-DD)")
        if not items:
            raise HTTPException(status_code=400, detail="Liste d'items requise")
        for it in items:
            child_id = it.get("child_id")
            action = it.get("action")
            if not child_id or action not in ("present", "absent"):
                raise HTTPException(status_code=400, detail="Item invalide (child_id et action requis)")
            child = db.query(Child).filter(Child.id == child_id).first()
            if not child:
                raise HTTPException(status_code=404, detail=f"Enfant introuvable : {child_id}")
            att = db.query(Attendance).filter(
                Attendance.child_id == child_id,
                Attendance.date == d
            ).first()
            if action == "absent":
                reason = (it.get("reason") or "Absence déclarée").strip() or "Absence déclarée"
                if att:
                    att.check_in = None
                    att.check_out = None
                    att.absence_reason = reason
                else:
                    db.add(Attendance(child_id=child_id, date=d, absence_reason=reason))
            else:  # present
                arrival = (it.get("arrival") or "08:00").strip()
                departure = (it.get("departure") or "17:00").strip()
                if att:
                    att.check_in = arrival
                    att.check_out = departure
                    att.absence_reason = None
                else:
                    db.add(Attendance(child_id=child_id, date=d, check_in=arrival, check_out=departure))
        db.commit()
        return {"status": "success", "date": d.isoformat(), "items_count": len(items)}
    except HTTPException:
        db.rollback()
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()


@app.get("/api/admin/export")
def export_data(admin_user: User = Depends(get_admin_user)):
    """Export complet des données métier en ZIP (JSON par table)."""
    db = get_session()
    try:
        workspace = db.query(Workspace).first()
        families = db.query(Family).all()
        children = db.query(Child).all()
        attendances = db.query(Attendance).all()
        schedules = db.query(Schedule).all()
        payments = db.query(FamilyPayment).all()
        indirect_costs = db.query(FamilyIndirectCost).all()
        products = db.query(Product).all()
        movements = db.query(StockMovement).all()
        consumptions = db.query(StockConsumption).all()
        menus = db.query(WeeklyMenu).all()
        favorites = db.query(FavoriteMenu).all()
        themes = db.query(Theme).all()
        theme_activities = db.query(ThemeActivity).all()
        theme_menus = db.query(ThemeMenu).all()
        general_activities = db.query(GeneralActivity).all()
        assets = db.query(FixedAsset).all()
        devis = db.query(Devis).all()
        agrements = db.query(Agrement).all()
        controles = db.query(Controle).all()
        documents = db.query(FamilyDocument).all()
        daily_logs = db.query(DailyLog).all()
        photos = db.query(ChildPhoto).all()
        medications = db.query(Medication).all()
        scan_sessions = db.query(ScanSession).all()
        scan_items = db.query(ScanItem).all()

        def dump(model, items):
            return [item._to_dict() if hasattr(item, "_to_dict") else {
                c.name: getattr(item, c.name) for c in item.__table__.columns
            } for item in items]

        payload = {
            "workspace": dump(Workspace, [workspace]) if workspace else [],
            "families": dump(Family, families),
            "children": dump(Child, children),
            "attendances": dump(Attendance, attendances),
            "schedules": dump(Schedule, schedules),
            "payments": dump(FamilyPayment, payments),
            "indirect_costs": dump(FamilyIndirectCost, indirect_costs),
            "products": dump(Product, products),
            "stock_movements": dump(StockMovement, movements),
            "stock_consumptions": dump(StockConsumption, consumptions),
            "menus": dump(WeeklyMenu, menus),
            "favorite_menus": dump(FavoriteMenu, favorites),
            "themes": dump(Theme, themes),
            "theme_activities": dump(ThemeActivity, theme_activities),
            "theme_menus": dump(ThemeMenu, theme_menus),
            "general_activities": dump(GeneralActivity, general_activities),
            "fixed_assets": dump(FixedAsset, assets),
            "devis": dump(Devis, devis),
            "agrements": dump(Agrement, agrements),
            "controles": dump(Controle, controles),
            "family_documents": dump(FamilyDocument, documents),
            "daily_logs": dump(DailyLog, daily_logs),
            "child_photos": dump(ChildPhoto, photos),
            "medications": dump(Medication, medications),
            "scan_sessions": dump(ScanSession, scan_sessions),
            "scan_items": dump(ScanItem, scan_items),
        }

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("export.json", json.dumps(payload, ensure_ascii=False, indent=2, default=str))
        buffer.seek(0)
        return Response(content=buffer.read(), media_type="application/zip", headers={
            "Content-Disposition": "attachment; filename=export.zip"
        })
    finally:
        db.close()


@app.get("/api/admin/export/csv")
def export_data_csv(admin_user: User = Depends(get_admin_user)):
    """Export des données principales en CSV (familles, enfants, paiements)."""
    db = get_session()
    try:
        import csv
        import io as _io
        families = db.query(Family).all()
        children = db.query(Child).all()
        payments = db.query(FamilyPayment).all()

        buf = _io.StringIO()
        writer = csv.writer(buf, delimiter=';')

        writer.writerow(["Famille", "Enfant", "Date naissance", "Handicap", "Année", "Mois", "Statut", "Date paiement", "Payé en retard"])
        for fam in families:
            fam_children = [c for c in fam.children]
            for child in fam_children:
                child_payments = [p for p in payments if p.family_id == fam.id]
                if not child_payments:
                    writer.writerow([fam.name, f"{child.first_name} {child.last_name}", child.birth_date.isoformat(), "Oui" if child.situation_handicap else "Non", "", "", "", "", ""])
                else:
                    for p in child_payments:
                        writer.writerow([
                            fam.name,
                            f"{child.first_name} {child.last_name}",
                            child.birth_date.isoformat(),
                            "Oui" if child.situation_handicap else "Non",
                            p.year,
                            p.month,
                            p.status,
                            p.payment_date or "",
                            "Oui" if p.paid_late else "Non"
                        ])

        csv_bytes = buf.getvalue().encode('utf-8-sig')
        buf.close()
        return Response(content=csv_bytes, media_type="text/csv", headers={
            "Content-Disposition": "attachment; filename=export.csv"
        })
    finally:
        db.close()


@app.post("/api/admin/import")
def import_data(admin_user: User = Depends(get_admin_user), file: UploadFile = File(...)):
    """Import complet des données métier depuis un ZIP exporté par l'outil.
    Attention : écrase toutes les données existantes (sauf le compte admin)."""
    if not file.filename or not file.filename.endswith('.zip'):
        raise HTTPException(status_code=400, detail="Le fichier doit être un .zip")
    try:
        zip_bytes = file.file.read()
        with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
            names = zf.namelist()
            json_name = None
            for n in names:
                if n.endswith('.json'):
                    json_name = n
                    break
            if not json_name:
                raise HTTPException(status_code=400, detail="Le ZIP ne contient pas de fichier JSON")
            payload = json.loads(zf.read(json_name))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail="Erreur lecture ZIP : " + str(e))

    if not isinstance(payload, dict):
        raise HTTPException(status_code=400, detail="Format JSON invalide (objet attendu)")

    db = get_session()
    try:
        ws = db.query(Workspace).first()
        if not ws:
            raise HTTPException(status_code=500, detail="Aucun workspace trouvé")
        ws_id = ws.id
        admin_email = admin_user.email

        # Ordre de suppression (respects FK inversées)
        for model in [
            ScanItem, ScanSession, Medication, ChildPhoto, DailyLog,
            FamilyDocument, Controle, Agrement, Devis, FixedAsset,
            GeneralActivity, ThemeMenu, ThemeActivity, Theme,
            FavoriteMenu, WeeklyMenu, StockConsumption, StockMovement,
            Product, Schedule, Attendance,
            FamilyIndirectCost, FamilyPayment, FamilyTariff,
            Child, AuthorizedContact, BankTransaction,
            User, Family,
        ]:
            try:
                if model == User:
                    db.query(model).filter(
                        model.workspace_id == ws_id,
                        model.email != admin_email
                    ).delete(synchronize_session=False)
                elif hasattr(model, 'workspace_id'):
                    db.query(model).filter(model.workspace_id == ws_id).delete(synchronize_session=False)
                elif hasattr(model, 'family_id'):
                    fam_ids = [f.id for f in db.query(Family).filter(Family.workspace_id == ws_id).all()]
                    if fam_ids:
                        db.query(model).filter(model.family_id.in_(fam_ids)).delete(synchronize_session=False)
            except Exception:
                db.rollback()
                continue

        # Helper : insérer une liste de dicts dans un modèle
        def _import_rows(model, rows):
            count = 0
            for row in rows:
                if not isinstance(row, dict):
                    continue
                # Remplacer les dates string par objets date/datetime si nécessaire
                for col in model.__table__.columns:
                    val = row.get(col.name)
                    if val is not None and hasattr(col.type, 'python_type'):
                        if col.type.python_type == datetime.date and isinstance(val, str):
                            try:
                                row[col.name] = datetime.date.fromisoformat(val)
                            except (ValueError, TypeError):
                                row[col.name] = None
                        elif col.type.python_type == datetime.datetime and isinstance(val, str):
                            try:
                                row[col.name] = datetime.datetime.fromisoformat(val.replace('Z', '+00:00'))
                            except (ValueError, TypeError):
                                row[col.name] = None
                # Ignorer les relations SQLAlchemy
                rel_keys = set()
                for rel in model.__mapper__.relationships:
                    rel_keys.add(rel.key)
                filtered = {k: v for k, v in row.items() if k in {c.name for c in model.__table__.columns}}
                try:
                    obj = model(**filtered)
                    db.add(obj)
                    count += 1
                except Exception:
                    pass
            return count

        # Importer dans l'ordre FK
        imported = {}
        if 'workspace' in payload and payload['workspace']:
            ws_data = payload['workspace'][0]
            for k, v in ws_data.items():
                if k != 'id' and hasattr(ws, k):
                    setattr(ws, k, v)
            imported['workspace'] = 1

        imported['families'] = _import_rows(Family, payload.get('families', []))
        imported['users'] = _import_rows(User, [
            u for u in payload.get('users', [])
            if isinstance(u, dict) and u.get('email') != admin_email
        ])
        imported['children'] = _import_rows(Child, payload.get('children', []))
        imported['schedules'] = _import_rows(Schedule, payload.get('schedules', []))
        imported['attendances'] = _import_rows(Attendance, payload.get('attendances', []))
        imported['products'] = _import_rows(Product, payload.get('products', []))
        imported['stock_movements'] = _import_rows(StockMovement, payload.get('stock_movements', []))
        imported['stock_consumptions'] = _import_rows(StockConsumption, payload.get('stock_consumptions', []))
        imported['payments'] = _import_rows(FamilyPayment, payload.get('payments', []))
        imported['indirect_costs'] = _import_rows(FamilyIndirectCost, payload.get('indirect_costs', []))
        imported['menus'] = _import_rows(WeeklyMenu, payload.get('menus', []))
        imported['favorite_menus'] = _import_rows(FavoriteMenu, payload.get('favorite_menus', []))
        imported['themes'] = _import_rows(Theme, payload.get('themes', []))
        imported['theme_activities'] = _import_rows(ThemeActivity, payload.get('theme_activities', []))
        imported['theme_menus'] = _import_rows(ThemeMenu, payload.get('theme_menus', []))
        imported['general_activities'] = _import_rows(GeneralActivity, payload.get('general_activities', []))
        imported['fixed_assets'] = _import_rows(FixedAsset, payload.get('fixed_assets', []))
        imported['devis'] = _import_rows(Devis, payload.get('devis', []))
        imported['agrements'] = _import_rows(Agrement, payload.get('agrements', []))
        imported['controles'] = _import_rows(Controle, payload.get('controles', []))
        imported['family_documents'] = _import_rows(FamilyDocument, payload.get('family_documents', []))
        imported['daily_logs'] = _import_rows(DailyLog, payload.get('daily_logs', []))
        imported['child_photos'] = _import_rows(ChildPhoto, payload.get('child_photos', []))
        imported['medications'] = _import_rows(Medication, payload.get('medications', []))
        imported['scan_sessions'] = _import_rows(ScanSession, payload.get('scan_sessions', []))
        imported['scan_items'] = _import_rows(ScanItem, payload.get('scan_items', []))

        db.commit()
        return {"status": "ok", "imported": imported, "message": "Import terminé. Rechargez la page."}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Erreur import : " + str(e))
    finally:
        db.close()

@app.get("/api/admin/stats/summary")
def admin_stats_summary(admin_user: User = Depends(get_admin_user)):
    """Résumé statistique pour le tableau de bord admin."""
    db = get_session()
    try:
        today = datetime.date.today()
        month_start = today.replace(day=1)
        month_end = (today.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)

        families = db.query(Family).count()
        children = db.query(Child).filter(Child.is_active == True).count()
        attendance_month = db.query(Attendance).filter(
            Attendance.date >= month_start,
            Attendance.check_in != None
        ).count()
        menus_month = db.query(WeeklyMenu).filter(
            WeeklyMenu.year == today.year,
            WeeklyMenu.week == today.isocalendar().week
        ).count()
        unpaid = db.query(FamilyPayment).filter(
            FamilyPayment.year == month_start.year,
            FamilyPayment.month == month_start.month,
            FamilyPayment.status == "impayé"
        ).count()
        return {
            "families": families,
            "children": children,
            "attendance_month": attendance_month,
            "menus_month": menus_month,
            "unpaid_count": unpaid
        }
    finally:
        db.close()


def _rentabilite_rows_for_month(db, year, month):
    start_date = datetime.date(year, month, 1)
    end_date = _month_end(year, month)
    rows = _rentabilite_base_rows(db, start_date, end_date)
    _, total_amort, _ = _amortization(db, start_date, end_date)
    rows = _allocate_amortization(rows, total_amort)
    for r in rows:
        r["real_hours"] = round(r.get("real_hours", 0), 2)
        r["profit_cents"] = r.get("profit_cents", 0)
    return rows


def _rentabilite_series_for_year(db, year):
    series_by_child = {}
    for m in range(1, 13):
        m_start = datetime.date(year, m, 1)
        m_end = _month_end(year, m)
        m_rows = _rentabilite_base_rows(db, m_start, m_end)
        _, m_amort, _ = _amortization(db, m_start, m_end)
        m_rows = _allocate_amortization(m_rows, m_amort)
        label = f"{year}-{m:02d}"
        for r in m_rows:
            series_by_child.setdefault(r["child_id"], {
                "child_id": r["child_id"], "child_name": r["child_name"],
                "family_name": r["family_name"], "points": []
            })["points"].append({
                "month": label,
                "profit_cents": r.get("profit_cents", 0)
            })
    return list(series_by_child.values())


def _empty_renta_kpi():
    """Structure vide pour renta_kpi (compat frontend si erreur)."""
    return {
        "revenue_cents": 0,
        "consumption_cents": 0,
        "entretien_cents": 0,
        "amortization_cents": 0,
        "profit_cents": 0,
        "billed_hours": 0.0,
        "taux_marge_pct": None,
        "marge_horaire_cents": 0,
        "couverture_immobilisations_pct": None,
    }


def _empty_late_kpi():
    """Structure vide pour late_kpi (compat frontend si erreur)."""
    return {
        "expected_total": 0,
        "unpaid_count": 0,
        "late_count": 0,
        "late_pct": 0.0,
        "avg_days_late": 0.0,
        "max_days_late": 0,
        "by_family": [],
        "current_month": None,
    }


def _dashboard_renta_kpi(db, year, month):
    """KPI agrégés de rentabilité pour le mois (âtape 3 Dashboard) : profit, taux de marge,
    marge horaire, couverture immobilisations. Restaurés depuis l'historique après suppression
    lors de la refonte Dashboard. Calculs basés sur `_rentabilite_rows_for_month` :
    - `revenue_cents` = somme des revenus enfants
    - `consumption_cents` = entretien + repas + frais indirects
    - `amortization_cents` = amortissement de la période
    - `profit_cents` = revenue - consumption - amortization
    - `billed_hours` = heures facturées (avec absences retenues)
    - `taux_marge_pct` = profit / revenue — 100 (le « vrai » taux de marge nette)
    - `marge_horaire_cents` = profit / heures facturées (combien chaque heure rapporte)
    - `couverture_immobilisations_pct` = amortization / revenue — 100 (l'usure mange X % du CA)"""
    rows = _rentabilite_rows_for_month(db, year, month)
    revenue = sum(r.get("revenue_cents", 0) for r in rows)
    consumption = sum(r.get("consumption_cents", 0) for r in rows)
    entretien = sum(r.get("entretien_cents", 0) for r in rows)
    amortization = sum(r.get("amortization_cents", 0) for r in rows)
    profit = revenue - consumption - amortization
    billed_hours = round(sum(r.get("billed_hours", 0) for r in rows), 2)
    taux_marge = round(profit / revenue * 100, 1) if revenue > 0 else None
    marge_horaire = round(profit / billed_hours) if billed_hours > 0 else 0
    couverture_immos = round(amortization / revenue * 100, 1) if revenue > 0 else None
    return {
        "revenue_cents": revenue,
        "consumption_cents": consumption,
        "entretien_cents": entretien,
        "amortization_cents": amortization,
        "profit_cents": profit,
        "billed_hours": billed_hours,
        "taux_marge_pct": taux_marge,
        "marge_horaire_cents": marge_horaire,
        "couverture_immobilisations_pct": couverture_immos,
    }


def _dashboard_late_kpi(db, year, month):
    """KPI des règlements en retard sur le mois (âtape 2/3) : moyenne de jours, compteur
    par famille, total impayés. Un mois est EN RETARD si :
      - status == 'impayé' et fin de mois < today ;
      - status == 'partiel' et today > fin de mois ;
      - status == 'payé' et paid_late == True (jours retard = payment_date — fin de mois).
    Si pas de saisie FamilyPayment pour un mois terminé, c'est aussi un retard.
    `by_family` = top 5 familles avec le plus de mois en retard cumulés sur l'historique récent."""
    today = datetime.date.today()
    month_start = datetime.date(year, month, 1)
    if month == 12:
        month_end = datetime.date(year, 12, 31)
    else:
        month_end = datetime.date(year, month + 1, 1) - datetime.timedelta(days=1)
    month_has_passed = month_end < today

    families = {f.id: f for f in db.query(Family).all()}
    payments = db.query(FamilyPayment).filter(
        FamilyPayment.year == year,
        FamilyPayment.month == month
    ).all()
    by_family = {p.family_id: p for p in payments}

    expected_total = 0
    unpaid_count = 0
    late_count = 0
    days_late_list = []
    by_family_count = {}

    for fam in families.values():
        if fam.contract_start_date and fam.contract_start_date > month_end:
            continue
        if fam.contract_end_date and fam.contract_end_date < month_start:
            continue
        if fam.status not in ("active", "pending"):
            continue
        expected_total += 1
        payment = by_family.get(fam.id)
        if not payment:
            if month_has_passed:
                unpaid_count += 1
                late_count += 1
                by_family_count[fam.id] = by_family_count.get(fam.id, 0) + 1
                days_late_list.append((today - month_end).days)
            continue
        if payment.status == "payé":
            if payment.paid_late and payment.payment_date:
                try:
                    pay_d = payment.payment_date if isinstance(payment.payment_date, datetime.date) else datetime.datetime.strptime(str(payment.payment_date), "%Y-%m-%d").date()
                    days = max((pay_d - month_end).days, 0)
                    if days > 0:
                        late_count += 1
                        by_family_count[fam.id] = by_family_count.get(fam.id, 0) + 1
                        days_late_list.append(days)
                except Exception:
                    pass
        elif payment.status == "partiel":
            if month_has_passed:
                unpaid_count += 1
                late_count += 1
                by_family_count[fam.id] = by_family_count.get(fam.id, 0) + 1
                days_late_list.append((today - month_end).days)
        elif payment.status == "impayé":
            unpaid_count += 1
            if month_has_passed:
                late_count += 1
                by_family_count[fam.id] = by_family_count.get(fam.id, 0) + 1
                days_late_list.append((today - month_end).days)

    by_family_top = sorted(
        [{"family_id": fid, "family_name": families[fid].name if families.get(fid) else '?', "late_count": cnt}
         for fid, cnt in by_family_count.items() if cnt > 0],
        key=lambda x: -x["late_count"]
    )[:5]

    avg_days = round(sum(days_late_list) / len(days_late_list), 1) if days_late_list else 0.0
    max_days = max(days_late_list) if days_late_list else 0
    late_pct = round(late_count / expected_total * 100, 1) if expected_total else 0.0

    return {
        "expected_total": expected_total,
        "unpaid_count": unpaid_count,
        "late_count": late_count,
        "late_pct": late_pct,
        "avg_days_late": avg_days,
        "max_days_late": max_days,
        "by_family": by_family_top,
        "current_month": f"{year}-{month:02d}",
    }


def _dashboard_nutrition(db, year, week):
    """Nutrition du Dashboard sur la semaine : par jour + résumé global (jauge hebdomadaire).

    Base de présence par jour :
      - jour POINTâ (au moins une présence réelle) — enfants réellement présents (Attendance) ;
      - jour NON pointé — enfants planifiés (Schedule).
    Chaque jour (lundi—vendredi) contribue au total hebdomadaire ; un jour sans apport nutritionnel
    (menu absent ou aucun produit renseigné) compte pour 0 % (réalisé 0 pour sa cible).

    Retourne (days, summary) :
      - days : liste par jour (day, date, totals, targets, coverage, labels, per_child,
               per_child_targets, children, age_distribution, meal_totals) ;
      - summary : résumé hebdomadaire (totals, targets, coverage, overall de la jauge globale, labels)."""
    workspace = db.query(Workspace).first()
    all_targets = _normalize_nutrition_targets(
        workspace.nutrition_targets if workspace and workspace.nutrition_targets else None
    ) or DEFAULT_NUTRITION_TARGETS
    age_targets = workspace.meal_age_targets or {} if workspace else {}

    days = []
    grand_totals = {}
    grand_targets = {}
    for dow in range(1, 6):
        day_div = {"day": dow, "date": "", "totals": {}, "targets": {}, "coverage": {},
                   "labels": NUTRITION_LABELS, "per_child": None, "per_child_targets": {},
                   "children": [], "age_distribution": {}, "meal_totals": []}
        try:
            day_date = datetime.date.fromisocalendar(year, week, dow)
        except ValueError:
            days.append(day_div)
            continue
        day_div["date"] = day_date.isoformat()

        children_present = _children_present_for_day(db, day_date)
        age_distribution = {}
        for c in children_present:
            ar = c["age_range"]
            age_distribution[ar] = age_distribution.get(ar, 0) + 1

        menu = db.query(WeeklyMenu).filter(WeeklyMenu.year == year, WeeklyMenu.week == week).first()
        meals = []
        if menu:
            entry = next((e for e in menu.entries if e.get("day_of_week") == dow), None)
            if entry:
                meals = _normalize_menu_meals(db, entry.get("meals", []))

        totals_total, per_child = _menu_nutrition_split(db, meals, children_present, age_targets)
        # Part de journée : réelle si menu, sinon pleine (le jour compte alors pour 0 % s'il n'a rien)
        day_ratio = (_meals_day_ratio(meals) or 1) if meals else 1.0
        weighted_targets = _day_targets_for_children(all_targets, children_present, day_ratio)

        coverage = {}
        for nutrient in NUTRITION_LABELS:
            t = weighted_targets.get(nutrient, 0)
            v = totals_total.get(nutrient, 0)
            coverage[nutrient] = round(v / t * 100, 1) if t > 0 else None

        n = len(children_present)
        per_child_targets = {k: (round(v / n, 1) if n else 0) for k, v in weighted_targets.items()}

        meal_totals = []
        for meal in meals:
            m_total, m_per = _menu_nutrition_split(db, [meal], children_present, age_targets)
            meal_totals.append({"type": meal["type"], "totals": m_total, "per_child": m_per if m_per else None})

        # Cumul hebdo : chaque jour compte (0 % si pas d'apport nutritionnel ce jour)
        for nutrient in NUTRITION_LABELS:
            grand_totals[nutrient] = grand_totals.get(nutrient, 0.0) + (totals_total.get(nutrient, 0) or 0)
            grand_targets[nutrient] = grand_targets.get(nutrient, 0.0) + (weighted_targets.get(nutrient, 0) or 0)

        day_div.update({
            "totals": {k: round(v, 1) for k, v in totals_total.items()},
            "targets": {k: round(v, 1) for k, v in weighted_targets.items()},
            "coverage": coverage,
            "per_child": per_child if per_child else None,
            "per_child_targets": {k: round(v, 1) for k, v in per_child_targets.items()},
            "children": children_present,
            "age_distribution": age_distribution,
            "meal_totals": meal_totals,
        })
        days.append(day_div)

    summary = None
    if any((v or 0) > 0 for v in grand_targets.values()):
        summary_coverage = {}
        for nutrient in NUTRITION_LABELS:
            t = grand_targets.get(nutrient, 0)
            v = grand_totals.get(nutrient, 0)
            summary_coverage[nutrient] = round(v / t * 100, 1) if t > 0 else None
        finite = [c for c in summary_coverage.values() if c is not None]
        overall = round(sum(finite) / len(finite), 1) if finite else None
        summary = {
            "totals": {k: round(v, 1) for k, v in grand_totals.items()},
            "targets": {k: round(v, 1) for k, v in grand_targets.items()},
            "coverage": summary_coverage,
            "overall": overall,
            "labels": NUTRITION_LABELS,
        }
    return days, summary


def _dashboard_usage_kpis(db):
    today = datetime.date.today()
    week_start = today - datetime.timedelta(days=today.weekday())
    week_end = week_start + datetime.timedelta(days=6)

    attendance_week = db.query(Attendance).filter(
        Attendance.date >= week_start,
        Attendance.date <= week_end,
        Attendance.check_in != None
    ).count()

    menus_week = db.query(WeeklyMenu).filter(
        WeeklyMenu.year == today.year,
        WeeklyMenu.week == today.isocalendar().week
    ).count()

    carnet_week = db.query(DailyLog).filter(
        DailyLog.date >= week_start,
        DailyLog.date <= week_end
    ).count()

    families = db.query(Family).count()
    children = db.query(Child).filter(Child.is_active == True).count()

    month_start = today.replace(day=1)
    unpaid = db.query(FamilyPayment).filter(
        FamilyPayment.year == month_start.year,
        FamilyPayment.month == month_start.month,
        FamilyPayment.status == "impayé"
    ).count()

    work_days = 0
    d = week_start
    while d <= week_end:
        if d.weekday() < 5:
            work_days += 1
        d += datetime.timedelta(days=1)
    menu_coverage = round((menus_week / work_days) * 100, 1) if work_days > 0 else 0

    expected_days = db.query(Schedule).join(Child).filter(
        Child.is_active == True
    ).count()
    # Taux d'occupation = présences réellement pointées / jours d'accueil prévus sur la
    # semaine (une semaine contient un exemplaire de chaque jour ouvré planifié). Plafonné à
    # 100 % pour rester un « taux » cohérent (évite les valeurs absurdes > 100 %).
    raw_occ = (attendance_week / expected_days) * 100 if expected_days > 0 else 0
    occupancy_rate = round(min(raw_occ, 100), 1)

    stock_value_cents = sum(p.quantity_in_stock * p.cmp for p in db.query(Product).all())

    return {
        "attendance_week": attendance_week,
        "menus_week": menus_week,
        "carnet_week": carnet_week,
        "families": families,
        "children": children,
        "unpaid_count": unpaid,
        "menu_coverage": menu_coverage,
        "occupancy_rate": occupancy_rate,
        "stock_value_cents": stock_value_cents,
        "week_start": week_start.isoformat(),
        "week_end": week_end.isoformat()
    }


def _dashboard_stats_summary(db):
    today = datetime.date.today()
    month_start = today.replace(day=1)
    unpaid = db.query(FamilyPayment).filter(
        FamilyPayment.year == month_start.year,
        FamilyPayment.month == month_start.month,
        FamilyPayment.status == "impayé"
    ).count()
    attendance_month = db.query(Attendance).filter(
        Attendance.date >= month_start,
        Attendance.check_in != None
    ).count()
    children = db.query(Child).filter(Child.is_active == True).count()
    families = db.query(Family).count()
    month_cal = db.query(WeeklyMenu).filter(
        WeeklyMenu.year == today.year
    ).count()
    # Stock : valeur totale et nombre de produits en rupture (quantité <= 0)
    products = db.query(Product).all()
    stock_value_cents = 0
    stock_out_count = 0
    stock_low_count = 0
    for p in products:
        qty = p.quantity_in_stock or 0
        # `Product.cmp` est en centimes d'euros (Float, ex: 12.5 = 0,125 €/g)
        cmp = p.cmp or 0
        stock_value_cents += int(qty * cmp)
        if qty <= 0:
            stock_out_count += 1
        elif qty < 2:
            stock_low_count += 1
    # Immobilisations : nombre, valeur résiduelle, amortissement mensuel
    assets = db.query(FixedAsset).all()
    assets_count = len(assets)
    assets_value_cents = 0
    assets_residual_cents = 0
    assets_amortization_monthly_cents = 0
    for a in assets:
        cost = a.cost_cents or 0
        # Durée : utile_mois en priorité, sinon utilie_années — 12
        if a.useful_life_months:
            duration = a.useful_life_months
        elif a.useful_life_years:
            duration = a.useful_life_years * 12
        else:
            duration = 60  # défaut 5 ans
        duration = max(1, duration)
        assets_value_cents += cost
        # valeur résiduelle = coût * (1 - mois_écoulés / durée), plancher 0
        from_asset_date = a.acquisition_date or today
        if isinstance(from_asset_date, str):
            try:
                from_asset_date = datetime.date.fromisoformat(from_asset_date)
            except Exception:
                from_asset_date = today
        months_elapsed = (today.year - from_asset_date.year) * 12 + (today.month - from_asset_date.month)
        amortized_ratio = min(1.0, max(0.0, months_elapsed / duration))
        assets_residual_cents += int(cost * (1 - amortized_ratio))
        assets_amortization_monthly_cents += int(cost / duration)
    return {
        "families": families,
        "children": children,
        "attendance_month": attendance_month,
        "menus_month": month_cal,
        "unpaid_count": unpaid,
        "stock": {
            "product_count": len(products),
            "value_cents": stock_value_cents,
            "out_count": stock_out_count,
            "low_count": stock_low_count,
        },
        "assets": {
            "count": assets_count,
            "value_cents": assets_value_cents,
            "residual_cents": assets_residual_cents,
            "monthly_amortization_cents": assets_amortization_monthly_cents,
        },
    }


# ============================================================================
# FRONTEND STATIQUE
# ============================================================================

frontend_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")

def _serve_page(filename: str):
    path = os.path.join(frontend_path, filename)
    if os.path.exists(path):
        return FileResponse(path)
    return HTMLResponse(f"<h1>{filename} introuvable</h1><p>{path}</p>")

@app.get("/", include_in_schema=False)
def serve_root():
    """Redirige la racine vers la page de connexion.
    Fichier nommé connexion.html (renommé depuis login.html) pour court-circuiter
    les anciennes entrées de cache navigateur empoisonnées."""
    return RedirectResponse("/connexion.html")

# NOTE : /admin et /parent sont servies statiquement. La vérification de rôle
# est faite côté navigateur (sessionStorage) ET côté API (tous les /api/*
# exigent un token ; les endpoints sensibles exigent le rôle admin).
# L'isolation des données est garantie par l'API, pas par les pages.
@app.get("/admin", include_in_schema=False)
def serve_admin():
    return _serve_page("admin.html")

@app.get("/parent", include_in_schema=False)
def serve_parent():
    return _serve_page("parent.html")

# Dernier : mount statique (les routes ci-dessus ont priorité)
if os.path.exists(frontend_path):
    app.mount("/", StaticFiles(directory=frontend_path, html=True), name="frontend")
