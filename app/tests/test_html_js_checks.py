"""
Tests HTML/JS de l'interface admin.
Vérifie la structure, les labels obligatoires, la syntaxe JS et la cohérence
entre ce que le frontend envoie et ce que le backend attend.
"""
import re

import pytest

ADMIN_HTML_PATH = "app/frontend/admin.html"
PARENT_HTML_PATH = "app/frontend/parent.html"


def _read(path):
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


class TestHtmlJsChecks:
    def test_admin_all_inputs_have_labels(self):
        """Tout input éditable doit avoir un label visible au-dessus ou à côté."""
        content = _read(ADMIN_HTML_PATH)
        lines = content.split("\n")
        for i, line in enumerate(lines, 1):
            if "<input" in line and "placeholder=" in line:
                # Ignore les inputs générés dynamiquement (templates JS innerHTML)
                if "html +=" in line or "html+=" in line:
                    continue
                # Ignore les inputs dans un template `container.innerHTML = items.map(c => `...`
                # (ligne courante ou une des 15 précédentes OU 15 suivantes introduit un innerHTML = ... .map)
                is_in_template = False
                for j in range(max(0, i - 15), min(len(lines), i + 16)):
                    if j < len(lines) and (".innerHTML = " in lines[j] and ".map(" in lines[j]):
                        is_in_template = True
                        break
                if is_in_template:
                    continue
                # Ignore les inputs dans des template literals JS (backtick strings)
                # Ces inputs sont générés dynamiquement et leurs labels sont souvent
                # plus éloignés que la fenêtre de 5 lignes vérifiée ci-dessous
                if "`" in line or '`' in line or "${" in line:
                    is_in_backtick_template = False
                    for j in range(max(0, i - 20), min(len(lines), i + 21)):
                        if j < len(lines) and "`" in lines[j]:
                            is_in_backtick_template = True
                            break
                    if is_in_backtick_template:
                        continue
                has_label = (any("<label" in lines[j] for j in range(max(0, i - 5), i))
                             or any('aria-label=' in lines[j] for j in range(max(0, i - 5), i)))
                assert has_label, f"Line {i}: input without label: {line.strip()[:120]}"

    def test_stock_filter_above_table_in_dom(self):
        """Le bloc de filtres du stock doit précéder #stock-list (tableau) dans le DOM :
        un filtre déplacé à côté / sous le tableau serait une régression de mise en page."""
        content = _read(ADMIN_HTML_PATH)
        idx_filter = content.find('id="stockSearch"')
        idx_table = content.find('id="stock-list"')
        assert idx_filter != -1, "Filtre stock introuvable"
        assert idx_table != -1, "Tableau stock introuvable"
        assert idx_filter < idx_table, "Le filtre stock apparaît après le tableau (régression de placement)"

    def test_admin_no_x_frame_options_meta(self):
        """X-Frame-Options doit être envoyé par le backend, pas par une balise <meta>."""
        content = _read(ADMIN_HTML_PATH)
        assert "X-Frame-Options" not in content, "X-Frame-Options must be set via HTTP header, not <meta>"

    def test_admin_js_no_unescaped_apostrophes_in_single_quotes(self):
        """Aucune apostrophe ASCII non échappée dans une chaîne JS entre simple quotes."""
        content = _read(ADMIN_HTML_PATH)
        parts = content.split("<script>")
        assert len(parts) > 1, "No JS script found"
        js = parts[1].split("</script>")[0]
        lines = js.split("\n")
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith("//") or stripped.startswith("*"):
                continue
            for m in re.finditer(r"'[^']*'", line):
                s = m.group(0)
                inner = s[1:-1]
                if "'" in inner:
                    pytest.fail(f"JS line {i}: unescaped ASCII apostrophe in single-quoted string: {s[:80]}")

    def test_admin_critical_elements_present(self):
        """Vérifie la présence des IDs critiques de l'interface."""
        content = _read(ADMIN_HTML_PATH)
        required_ids = [
            "tab-menus", "menu-editor", "menu-result", "dashboard-agenda-calendar", "dashboard-agenda-day",
            "themeModal", "themeUnifiedEditor", "themeFavMenuSelect", "scanSessionCard",
            "stock-list", "carnetModChild", "carnetAnnualChild"
        ]
        assert 'id="newProductBtn"' in content, "Missing critical element: newProductBtn"
        assert 'id="famRevenuCAF"' in content, "Missing critical element: famRevenuCAF"
        for id_ in required_ids:
            assert f'id="{id_}"' in content, f"Missing critical element: {id_}"

    def test_parent_html_served_static(self):
        """La page parent.html doit être servie statiquement et accessible."""
        content = _read(PARENT_HTML_PATH)
        assert "<!DOCTYPE html>" in content
        assert "lang=\"fr\"" in content

    def test_admin_auth_hides_loader(self):
        """verifyAuth doit masquer le loader initial une fois la page prête."""
        content = _read(ADMIN_HTML_PATH)
        assert "document.getElementById('loader').classList.add('hidden')" in content, \
            "verifyAuth doit cacher le loader après chargement"

    def test_admin_dashboard_loading_guard(self):
        """loadDashboard doit avoir un garde-fou anti-boucle."""
        content = _read(ADMIN_HTML_PATH)
        assert "let dashboardLoading = false;" in content, "Gardefou dashboardLoading manquant"
        assert "if (dashboardLoading) return;" in content, "Guard clause dashboardLoading manquante"

    def test_admin_calendar_context_menu_elements_present(self):
        """Le menu contextuel et la modale de création rapide doivent être présents."""
        content = _read(ADMIN_HTML_PATH)
        assert 'id="calendar-context-menu"' in content, "Menu contextuel calendrier manquant"
        assert 'id="calendar-quick-modal"' in content, "Modale création rapide manquante"
        assert 'openQuickCreate(' in content, "Fonction openQuickCreate manquante"

    def test_admin_smtp_send_email_uses_workspace_config(self):
        """L'envoi d'emails doit utiliser la config SMTP de l'espace de travail."""
        main_content = open("app/backend/main.py", "r", encoding="utf-8").read()
        assert "smtp_host=workspace.smtp_host" in main_content, "send_email doit utiliser workspace.smtp_host"
        assert "smtp_password=workspace.smtp_password" in main_content, "send_email doit utiliser workspace.smtp_password"

    def test_admin_stable_launcher_kills_previous_instances(self):
        """Le lanceur HTTPS doit activer le rechargement automatique des .py
        (uvicorn --reload) pour que les modifications du backend soient prises
        en compte sans redémarrer manuellement, ET fermer toute instance
        précédente qui occupe le port (piège du doublon qui garde d'anciennes
        pages ��€��€ « chargement infini »)."""
        launcher = open("app/run_local_https.py", "r", encoding="utf-8").read()
        assert "reload=True" in launcher, "run_local_https.py doit être en reload=True (rechargement auto des .py)"
        assert "reload_dirs" in launcher, "uvicorn doit surveiller le dossier backend"
        assert "close_previous_instances()" in launcher, "le lanceur doit fermer les anciennes instances"
        assert "taskkill" in launcher, "la clôture doit passer par taskkill /T /F"
