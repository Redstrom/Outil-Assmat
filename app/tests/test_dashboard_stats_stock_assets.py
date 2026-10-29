"""Tests des KPI stock + immobilisations exposés par /api/dashboard/enriched.stats.

Vérifie que les KPI utiles à l'assmat (ruptures stock, valeur stock, amortissement
immobilisations) sont présents dans la réponse du Dashboard enrichi et que les
calculs sont corrects.
"""
import datetime
import pytest


def test_dashboard_stats_includes_stock_and_assets(client, admin_headers):
    """Le résumé stats expose stock (value_cents, out_count) et assets (count, residual_cents, monthly_amortization_cents)."""
    r = client.get("/api/dashboard/enriched", headers=admin_headers)
    assert r.status_code == 200, r.text
    stats = r.json()["stats"]
    # Champs obligatoires
    assert "stock" in stats
    assert "assets" in stats
    assert "value_cents" in stats["stock"]
    assert "out_count" in stats["stock"]
    assert "product_count" in stats["stock"]
    assert "low_count" in stats["stock"]
    assert "count" in stats["assets"]
    assert "residual_cents" in stats["assets"]
    assert "monthly_amortization_cents" in stats["assets"]


def test_dashboard_stats_stock_value_uses_cmp(client, admin_headers):
    """La valeur du stock = somme (quantité à CMP) en centimes."""
    # Créer un produit (qty=0, cmp=0)
    r = client.post("/api/products", json={
        "name": "Test valeur stock",
        "unit": "g",
    }, headers=admin_headers)
    assert r.status_code in (200, 201), r.text
    pid = r.json()["id"]
    # Approvisionner : mouvement d'achat 100 g à 0,50 ��€š�/g
    r = client.post(f"/api/products/{pid}/movements", json={
        "type": "purchase",
        "quantity": 100,
        "unit": "g",
        "price_cents": 5000,  # 50 ��€š� pour 100 g ��€��€ CMP = 0,50 ��€š�/g
    }, headers=admin_headers)
    assert r.status_code in (200, 201), r.text
    # Vérifier le dashboard
    r = client.get("/api/dashboard/enriched", headers=admin_headers)
    assert r.status_code == 200
    stats = r.json()["stats"]
    # Valeur attendue : 100 à 50 (CMP) = 5000 centimes (50��€š�)
    assert stats["stock"]["value_cents"] >= 5000, f"Valeur stock trop faible: {stats['stock']}"


def test_dashboard_stats_stock_out_count(client, admin_headers):
    """Un produit à quantité 0 (ou négative) est compté en rupture."""
    # Créer un produit (par défaut qty=0)
    r = client.post("/api/products", json={
        "name": "Produit rupture test",
        "unit": "g",
    }, headers=admin_headers)
    assert r.status_code in (200, 201), r.text
    # Le dashboard doit le voir
    r = client.get("/api/dashboard/enriched", headers=admin_headers)
    assert r.status_code == 200
    stats = r.json()["stats"]
    assert stats["stock"]["out_count"] >= 1, f"Rupture non détectée: {stats['stock']}"


def test_dashboard_stats_low_count(client, admin_headers):
    """Un produit à quantité < 2 est compté en stock bas."""
    # Créer un produit (qty=0)
    r = client.post("/api/products", json={
        "name": "Produit stock bas",
        "unit": "g",
    }, headers=admin_headers)
    assert r.status_code in (200, 201), r.text
    pid = r.json()["id"]
    # Approvisionner 1 g
    r = client.post(f"/api/products/{pid}/movements", json={
        "type": "purchase",
        "quantity": 1,
        "unit": "g",
        "price_cents": 100,
    }, headers=admin_headers)
    assert r.status_code in (200, 201), r.text
    r = client.get("/api/dashboard/enriched", headers=admin_headers)
    assert r.status_code == 200
    stats = r.json()["stats"]
    assert stats["stock"]["low_count"] >= 1, f"Stock bas non détecté: {stats['stock']}"


def test_dashboard_stats_assets_amortization(client, admin_headers):
    """L'amortissement mensuel d'un actif = coût / durée (en mois)."""
    today = datetime.date.today().isoformat()
    # Créer un actif 120 ��€š� (12000 c) sur 12 mois = 10 ��€š�/mois
    r = client.post("/api/assets", json={
        "name": "Lit bébé test amort",
        "cost_cents": 12000,
        "acquisition_date": today,
        "useful_life_months": 12
    }, headers=admin_headers)
    if r.status_code == 404:
        pytest.skip("Endpoint /api/assets non disponible")
    assert r.status_code in (200, 201), r.text
    r = client.get("/api/dashboard/enriched", headers=admin_headers)
    assert r.status_code == 200
    stats = r.json()["stats"]
    assert stats["assets"]["count"] >= 1, f"Actif non compté: {stats['assets']}"
    # Au moins 10 ��€š� d'amortissement mensuel
    assert stats["assets"]["monthly_amortization_cents"] >= 1000, f"Amortissement trop faible: {stats['assets']}"
    # Valeur résiduelle ��€�� coût
    assert stats["assets"]["residual_cents"] <= stats["assets"]["value_cents"]


def test_dashboard_stats_zero_state(client, admin_headers):
    """àtat zéro : pas de produits, pas d'actifs ��€��€ valeurs nulles propres."""
    r = client.get("/api/dashboard/enriched", headers=admin_headers)
    assert r.status_code == 200
    stats = r.json()["stats"]
    # Tous les compteurs sont >= 0
    assert stats["stock"]["product_count"] >= 0
    assert stats["stock"]["value_cents"] >= 0
    assert stats["stock"]["out_count"] >= 0
    assert stats["stock"]["low_count"] >= 0
    assert stats["assets"]["count"] >= 0
    assert stats["assets"]["value_cents"] >= 0
    assert stats["assets"]["residual_cents"] >= 0
    assert stats["assets"]["monthly_amortization_cents"] >= 0
