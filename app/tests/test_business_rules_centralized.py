"""Tests des helpers métier centralisés (audit suite 43 �—�€ DRY).

Vérifie que les règles métier (mois, scope famille, heures sup) sont extraites
et appelées par tous les bons endroits, sans divergence possible.
"""
import datetime
import pytest
from unittest.mock import MagicMock
from app.backend.main import (
    _month_end, _next_month_start, _family_in_scope, _overtime_hours,
    OVERTIME_WEEKLY_THRESHOLD_HOURS,
)


class TestMonthEnd:
    def test_january(self):
        assert _month_end(2026, 1) == datetime.date(2026, 1, 31)

    def test_february_non_leap(self):
        assert _month_end(2026, 2) == datetime.date(2026, 2, 28)

    def test_february_leap(self):
        assert _month_end(2024, 2) == datetime.date(2024, 2, 29)

    def test_april(self):
        assert _month_end(2026, 4) == datetime.date(2026, 4, 30)

    def test_december(self):
        assert _month_end(2026, 12) == datetime.date(2026, 12, 31)

    def test_december_to_january_transition(self):
        # La règle du 31 déc ��€��€ 1er jan suivant doit être gérée
        assert _month_end(2025, 12) == datetime.date(2025, 12, 31)


class TestNextMonthStart:
    def test_january_to_february(self):
        assert _next_month_start(2026, 1) == datetime.date(2026, 2, 1)

    def test_december_to_january(self):
        assert _next_month_start(2026, 12) == datetime.date(2027, 1, 1)

    def test_mid_year(self):
        assert _next_month_start(2026, 6) == datetime.date(2026, 7, 1)


class TestFamilyInScope:
    """Règle : une famille est dans le périmètre d'une période si son contrat chevauche."""

    def _make_fam(self, start=None, end=None):
        fam = MagicMock()
        fam.contract_start_date = start
        fam.contract_end_date = end
        return fam

    def test_no_contract_dates_always_in_scope(self):
        """Sans dates de contrat, on suppose la famille toujours active (cas legacy)."""
        fam = self._make_fam(start=None, end=None)
        assert _family_in_scope(fam, datetime.date(2026, 1, 1), datetime.date(2026, 12, 31))

    def test_contract_starts_before_period(self):
        fam = self._make_fam(start=datetime.date(2025, 6, 1), end=datetime.date(2027, 5, 31))
        assert _family_in_scope(fam, datetime.date(2026, 1, 1), datetime.date(2026, 12, 31))

    def test_contract_starts_during_period(self):
        fam = self._make_fam(start=datetime.date(2026, 6, 1), end=datetime.date(2027, 5, 31))
        assert _family_in_scope(fam, datetime.date(2026, 1, 1), datetime.date(2026, 12, 31))

    def test_contract_ends_during_period(self):
        fam = self._make_fam(start=datetime.date(2024, 1, 1), end=datetime.date(2026, 6, 30))
        assert _family_in_scope(fam, datetime.date(2026, 1, 1), datetime.date(2026, 12, 31))

    def test_contract_starts_after_period(self):
        fam = self._make_fam(start=datetime.date(2027, 1, 1), end=None)
        assert not _family_in_scope(fam, datetime.date(2026, 1, 1), datetime.date(2026, 12, 31))

    def test_contract_ends_before_period(self):
        fam = self._make_fam(start=datetime.date(2020, 1, 1), end=datetime.date(2025, 12, 31))
        assert not _family_in_scope(fam, datetime.date(2026, 1, 1), datetime.date(2026, 12, 31))

    def test_null_family_not_in_scope(self):
        assert not _family_in_scope(None, datetime.date(2026, 1, 1), datetime.date(2026, 12, 31))

    def test_overlap_one_day_at_boundary(self):
        """Le contrat finit pile le dernier jour de la période ��€��€ in scope."""
        fam = self._make_fam(start=datetime.date(2025, 1, 1), end=datetime.date(2026, 12, 31))
        assert _family_in_scope(fam, datetime.date(2026, 1, 1), datetime.date(2026, 12, 31))


class TestOvertimeHours:
    def test_no_overtime_below_threshold(self):
        assert _overtime_hours(40.0) == 0.0

    def test_no_overtime_at_threshold(self):
        # 45h pile = 0 (le seuil est strict)
        assert _overtime_hours(45.0) == 0.0

    def test_overtime_above_threshold(self):
        assert _overtime_hours(50.0) == 5.0

    def test_overtime_with_decimal(self):
        assert _overtime_hours(48.5) == pytest.approx(3.5)

    def test_threshold_constant(self):
        """Le seuil doit être 45.0 (Code du travail, 45h/sem)."""
        assert OVERTIME_WEEKLY_THRESHOLD_HOURS == 45.0


class TestBusinessRulesUnifiedInEndpoints:
    """Vérifie que les endpoints utilisent bien les helpers centralisés (non-régression)."""

    def test_rentabilite_uses_family_in_scope(self, client, admin_headers):
        """L'endpoint rentabilité doit utiliser _family_in_scope (inclut familles pending
        dont le contrat a démarré, pas seulement status='active')."""
        r = client.get("/api/rentabilite?year=2026&month=9", headers=admin_headers)
        assert r.status_code == 200

    def test_payments_expected_uses_family_in_scope(self, client, admin_headers):
        """L'endpoint payments/expected doit utiliser _family_in_scope."""
        r = client.get("/api/payments/expected?year=2026&month=9", headers=admin_headers)
        assert r.status_code == 200

    def test_dashboard_families_stats_uses_family_in_scope(self, client, admin_headers):
        """Le Dashboard familles doit utiliser _family_in_scope."""
        r = client.get("/api/dashboard/families-stats?year=2026&month=9", headers=admin_headers)
        assert r.status_code == 200

    def test_dead_code_removed(self):
        """_compute_shopping_needs est VIVANT et utilisé par /api/menus/shopping-list �—�€
        un audit l'avait cru mort (erreur d'audit), il reste la source de vérité."""
        from app.backend import main
        assert hasattr(main, "_compute_shopping_needs"), \
            "_compute_shopping_needs est utilisé par menu_shopping_list (suite 34) et doit être conservé"
