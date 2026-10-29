"""Audit de securite : verifie que les endpoints qui acceptent un current_user
parent utilisent bien ensure_parent_owns_child AVANT d'exposer des donnees
liees a un enfant.

Cible : eviter qu'un parent de la famille A accede aux photos / planning /
pointages / carnet des enfants de la famille B.
"""
import re
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAIN = ROOT / "app/backend/main.py"
text = MAIN.read_text(encoding="utf-8")
tree = ast.parse(text)

# Index des fonctions (nom -> node)
funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}

# Pour chaque endpoint avec current_user et child_id, verifier la garde
issues = []
for n in tree.body:
    if not isinstance(n, ast.FunctionDef):
        continue
    # Filtre : ignorer les helpers prives (commencent par _) et les fonctions sans decorateur
    if n.name.startswith("_"):
        continue
    if not any(
        d.arg == "current_user" for d in n.args.args if isinstance(d, ast.arg)
    ):
        continue
    # Verifier qu'il y a au moins un decorateur @app.* (endpoint HTTP)
    has_endpoint_decorator = any(
        isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute)
        and isinstance(d.func.value, ast.Name) and d.func.value.id == "app"
        for d in n.decorator_list
    )
    if not has_endpoint_decorator:
        continue
    # A un current_user
    src = ast.get_source_segment(text, n)
    if "child_id" not in (src or ""):
        continue
    # Verifie qu'il y a au moins un appel a ensure_parent_owns_child
    has_ensure = False
    for sub in ast.walk(n):
        if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name):
            if sub.func.id == "ensure_parent_owns_child":
                has_ensure = True
                break
    if not has_ensure:
        issues.append((n.name, src[:200] if src else ""))

print(f"Endpoints avec current_user + child_id SANS ensure_parent_owns_child : {len(issues)}")
for name, src in issues:
    print(f"\n  === {name} ===")
    print(f"  {src}")
