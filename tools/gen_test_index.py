"""Regenere app/tests/INDEX.md a partir des tests existants.
Lit chaque test_*.py, extrait les fonctions test_*, leur docstring, et les regroupe.
"""
import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "app/tests"
INDEX = TESTS / "INDEX.md"

# --- Collecter tous les tests ---
all_tests = []  # (file, name, docstring, line)
for f in sorted(TESTS.glob("test_*.py")):
    try:
        tree = ast.parse(f.read_text(encoding="utf-8"))
    except SyntaxError:
        continue
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            doc = ast.get_docstring(node) or ""
            # Nettoyer la docstring (1 ligne par defaut)
            doc_short = doc.strip().split("\n")[0] if doc else "(sans description)"
            all_tests.append((f.name, node.name, doc_short, node.lineno))

total = len(all_tests)
print(f"Tests trouves: {total}")

# --- Grouper par fichier puis par theme (cherche mots-cles dans le nom) ---
THEMES = {
    "Auth & TOTP": ["auth", "totp", "login", "password", "lock"],
    "Familles & contrats": ["family", "families", "tariff", "indirect", "contact", "guardian"],
    "Devis & CMG": ["devis", "cmg", "credit", "garde_alternee"],
    "Enfants & planning": ["child", "schedule", "attendance", "present", "pointage"],
    "Calendrier & activites": ["calendar", "agenda", "activity", "theme", "general", "events"],
    "Menus & nutrition": ["menu", "nutrition", "shopping", "breakdown", "favorites", "apply"],
    "Stock & OFF": ["stock", "product", "off_", "openfoodfacts", "tag", "barcode", "scan"],
    "Carnet & medicaments": ["carnet", "daily_log", "medic", "couche", "log", "annual"],
    "Conges & CP": ["conge", "cp_", "jours_pris"],
    "Paiements & rentabilite": ["payment", "reglement", "rentabilite", "bulletin", "recu"],
    "Reglementaire": ["agrement", "controle", "reglementaire"],
    "Immobilisations": ["asset", "amortis"],
    "Banque & rapprochement": ["bank", "rapproche", "transaction"],
    "KPI / dashboard": ["kpi", "dashboard", "stats", "summary", "alert"],
    "Parents / portail": ["parent", "weekly_news", "portal"],
    "Migrations & schema": ["migration", "schema", "column", "old_schema"],
    "Frontend (Playwright)": ["_real"],
    "JS / HTML": ["js_syntax", "html_"],
    "Smoke / debug": ["debug", "preview"],
}

def classify(name):
    n = name.lower()
    for theme, kws in THEMES.items():
        for kw in kws:
            if kw in n:
                return theme
    return "Autres"

by_theme = {}
for file, name, doc, line in all_tests:
    theme = classify(name)
    by_theme.setdefault(theme, []).append((file, name, doc, line))

# --- Generer le markdown ---
out = [
    "# Index des tests",
    "",
    "> Ce document recense **chaque test** du dépôt et ce qu'il vérifie, pour retrouver",
    "> rapidement un comportement sans chercher dans le code.",
    ">",
    "> **Régénérable** : `python tools/gen_test_index.py` (lit les docstrings des tests).",
    "> ��‚� mettre à jour à chaque ajout/modif/suppression de test.",
    "",
    f"**Total : {total} tests** (run complet, hors JS/Playwright).",
    "",
    "## Sommaire",
    "",
]
for theme in sorted(by_theme.keys()):
    out.append(f"- [{theme} ({len(by_theme[theme])})](#{theme.lower().replace(' ', '-').replace('é','e').replace('è','e').replace('à','a')})")

out.append("")
out.append("---")
out.append("")

for theme in sorted(by_theme.keys()):
    out.append(f"## {theme}")
    out.append("")
    out.append("| Fichier | Test | Description |")
    out.append("|---|---|---|")
    for file, name, doc, line in sorted(by_theme[theme]):
        # Securite markdown dans la docstring
        doc_safe = doc.replace("|", "\\|").replace("\n", " ")
        out.append(f"| `{file}` | `{name}` | {doc_safe} |")
    out.append("")

INDEX.write_text("\n".join(out), encoding="utf-8")
print(f"INDEX.md regenere: {total} tests, {len(by_theme)} themes")
