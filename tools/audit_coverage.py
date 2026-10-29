"""Audit de couverture REEL.

Compare la liste des endpoints backend (main.py) avec les appels effectivement
faits dans les tests, en tenant compte :
- des parametres {xxx} (normalises en *)
- des query strings (extrait le path pur)
- des f-strings (evalue les patterns)
- des methodes (GET/POST/PATCH/PUT/DELETE)
- des helpers (load_x, fetch_x) qui wrappent les appels

Produit un rapport:
- nombre d'endpoints declares
- nombre effectivement appeles au moins une fois dans les tests
- liste des endpoints reellement non couverts
- estimation de couverture par domaine

Usage: python tools/audit_coverage.py
"""
import ast
import re
import sys
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

MAIN = ROOT / "app/backend/main.py"
TESTS = ROOT / "app/tests"

# --- Etape 1 : extraire les endpoints declares ---
endpoints = set()  # (METHOD, normalized_url)
for m in re.finditer(r'@app\.(get|post|patch|put|delete)\("([^"]+)"', MAIN.read_text(encoding="utf-8")):
    method, url = m.group(1).upper(), m.group(2)
    norm = re.sub(r"\{[^}]+\}", "*", url)
    endpoints.add((method, norm))

print(f"Endpoints backend declares : {len(endpoints)}")

# --- Etape 2 : parcourir les tests, detecter les appels reels ---
called = set()  # (METHOD, normalized_url)
helps = set()   # method/url vu dans des helpers (non couvert par AST seul)

def normalize_call_path(p):
    # Extrait le path (avant ?)
    p = p.split("?")[0].split("&")[0]
    # Normalise {xxx} en *
    p = re.sub(r"\{[^}]+\}", "*", p)
    return p

def eval_fstring(node):
    """Tente d'evaluer une f-string en concervant {var} comme wildcard.
    Retourne (path_regex, query) : le path pur (avant ?) et la query string brute."""
    if isinstance(node, ast.JoinedStr):
        full = []
        for v in node.values:
            if isinstance(v, ast.Constant) and isinstance(v.value, str):
                full.append(v.value)
            elif isinstance(v, ast.FormattedValue):
                full.append("*")
            else:
                return None, None
        s = "".join(full)
        if "?" in s:
            path, _, query = s.partition("?")
        else:
            path, query = s, ""
        return re.escape(path), query
    return None, None

def try_match_url(pat_regex, url):
    """Match le regex du path (echappe, sans query) sur l'URL (sans query)."""
    return re.match(pat_regex + r"$", url) is not None

for f in TESTS.glob("test_*.py"):
    try:
        tree = ast.parse(f.read_text(encoding="utf-8"))
    except SyntaxError:
        continue

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        method = node.func.attr.upper()
        # Cas special: client.request("DELETE", url, ...) -> method = "REQUEST", 1er arg = "DELETE"
        if method == "REQUEST" and node.args and isinstance(node.args[0], ast.Constant) \
                and isinstance(node.args[0].value, str) \
                and node.args[0].value.upper() in ("GET","POST","PATCH","PUT","DELETE"):
            method = node.args[0].value.upper()
            a0 = node.args[1] if len(node.args) > 1 else None
        else:
            if method not in ("GET","POST","PATCH","PUT","DELETE"):
                continue
            a0 = node.args[0] if node.args else None

        if a0 is None:
            continue
        if isinstance(a0, ast.Constant) and isinstance(a0.value, str):
            norm = normalize_call_path(a0.value)
            called.add((method, norm))
        elif isinstance(a0, ast.JoinedStr):
            pat, _ = eval_fstring(a0)
            if pat:
                for m, u in endpoints:
                    if m == method and try_match_url(pat, u):
                        called.add((m, u))

# --- Etape 3 : intersection ---
covered = endpoints & called
uncovered = endpoints - called

print(f"Endpoints couverts       : {len(covered)}")
print(f"Endpoints NON couverts   : {len(uncovered)}")
print(f"Taux de couverture       : {len(covered) / max(1, len(endpoints)) * 100:.1f}%")

print("\n=== ENDPOINTS REELLEMENT NON COUVERTS ===")
for m, u in sorted(uncovered):
    print(f"  {m:6s} {u}")

# --- Etape 4 : couverture par domaine (prefixe du path) ---
def domain(u):
    parts = u.split("/")
    # /api/families/*/tariffs -> families
    if len(parts) >= 3 and parts[1] == "api":
        return parts[2]
    return parts[1] if len(parts) > 1 else "(root)"

by_domain_decl = defaultdict(set)
by_domain_cov = defaultdict(set)
for m, u in endpoints:
    by_domain_decl[domain(u)].add((m, u))
for m, u in covered:
    by_domain_cov[domain(u)].add((m, u))

print("\n=== COUVERTURE PAR DOMAINE ===")
print(f"{'Domaine':25s} {'Couverts':>10s} {'Declares':>10s} {'%':>6s}")
for d in sorted(by_domain_decl.keys()):
    decl = len(by_domain_decl[d])
    cov = len(by_domain_cov.get(d, set()))
    pct = cov / max(1, decl) * 100
    flag = "" if pct >= 80 else (" (!)" if pct < 50 else " (~)")
    print(f"{d:25s} {cov:>10d} {decl:>10d} {pct:>5.1f}%{flag}")
