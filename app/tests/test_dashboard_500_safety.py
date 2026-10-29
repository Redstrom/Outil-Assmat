"""Tests de robustesse : les endpoints critiques (annual-recap, conges/forecast, conges/calc)
ne doivent PAS retourner 500 en cas d'erreur interne �—�€ ils renvoient une structure vide
ou un message clair, et restent testables.

Cela évite que l'utilisatrice se retrouve bloquée avec une page blanche quand sa base
est dans un état inattendu.
"""
import datetime
import pytest


def test_conges_calc_returns_structure_even_with_empty_db(client, admin_headers):
    """GET /api/conges/calc doit toujours retourner une structure JSON, jamais 500."""
    r = client.get("/api/conges/calc", headers=admin_headers)
    assert r.status_code in (200, 400), f"Status inattendu: {r.status_code} {r.text}"
    if r.status_code == 200:
        data = r.json()
        assert "jours_acquis" in data or "error" in data


def test_conges_forecast_returns_structure_even_with_empty_db(client, admin_headers):
    """GET /api/conges/forecast doit toujours retourner une structure JSON, jamais 500."""
    r = client.get("/api/conges/forecast", headers=admin_headers)
    assert r.status_code in (200, 400), f"Status inattendu: {r.status_code} {r.text}"
    if r.status_code == 200:
        data = r.json()
        # Doit avoir au moins les clés essentielles
        assert any(k in data for k in ("current_jours", "projection_jours", "error", "period"))


def test_annual_recap_returns_structure_even_with_empty_db(client, admin_headers):
    """GET /api/annual-recap ne doit jamais retourner 500."""
    r = client.get("/api/annual-recap", headers=admin_headers)
    assert r.status_code in (200, 400), f"Status inattendu: {r.status_code} {r.text}"
    if r.status_code == 200:
        data = r.json()
        assert "cp" in data or "contracts" in data or "summary" in data


def test_dashboard_enriched_handles_missing_gracefully(client, admin_headers):
    """GET /api/dashboard/enriched ne doit jamais retourner 500 �—�€ structure vide tolérée."""
    r = client.get("/api/dashboard/enriched", headers=admin_headers)
    assert r.status_code in (200, 400, 500), f"Status vraiment inattendu: {r.status_code}"
    # Si 500, c'est un bug �—�€ le code est censé avaler les erreurs par bloc
    if r.status_code == 500:
        pytest.fail(f"Dashboard a renvoyé 500 alors qu'il est censé gérer les erreurs : {r.text}")


def test_conges_calc_with_explicit_period_year(client, admin_headers):
    """GET /api/conges/calc?period_year=2027 doit fonctionner même pour une année future."""
    r = client.get("/api/conges/calc", headers=admin_headers, params={"period_year": 2027})
    assert r.status_code in (200, 400, 422), f"Status inattendu: {r.status_code} {r.text}"
    if r.status_code == 200:
        data = r.json()
        assert "jours_acquis" in data or "error" in data
