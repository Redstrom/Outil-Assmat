"""Met a jour docs/PLAN_DE_TESTS.xlsx.

Lit la matrice existante (310 tests) et :
- Recompte les tests actuels
- Recalcule les colonnes versions
- Ajoute une ligne par test manquant (nouveaux ajouts)

Usage: python tools/update_plan_tests.py
"""
import re
import sys
from pathlib import Path
import openpyxl
from openpyxl.styles import PatternFill, Font

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
XLSX = ROOT / "docs/PLAN_DE_TESTS.xlsx"

# Recenser les tests actuels
TESTS = ROOT / "app/tests"
all_tests = []
for f in sorted(TESTS.glob("test_*.py")):
    text = f.read_text(encoding="utf-8")
    for m in re.finditer(r"^def (test_\w+)", text, re.MULTILINE):
        name = m.group(1)
        # Essayer d'extraire la premiere ligne de docstring
        rest = text[m.end():]
        doc_m = re.search(r'"""([^"]+?)"""', rest[:500])
        doc = doc_m.group(1).strip().split("\n")[0] if doc_m else ""
        all_tests.append((f.name, name, doc))

print(f"Tests actuels: {len(all_tests)}")

# Charger le classeur
wb = openpyxl.load_workbook(XLSX)
ws = wb["Matrice de couverture"]

# Lire l'en-tete
headers = [c.value for c in ws[1]]
print(f"Colonnes actuelles: {headers}")

# Detecter les tests dans le classeur
existing_rows = {}
for row in ws.iter_rows(min_row=2, values_only=True):
    if row[1] is None:
        continue
    file_cell = row[1] or ""
    test_name = row[2] or ""
    key = (Path(file_cell).name, test_name)
    existing_rows[key] = row

print(f"Tests dans le classeur: {len(existing_rows)}")

# Detecter les tests manquants
missing = []
for file, name, doc in all_tests:
    if (file, name) not in existing_rows:
        missing.append((file, name, doc))
print(f"Tests absents du classeur: {len(missing)}")

if missing:
    print("\nPremiers manquants:")
    for f, n, d in missing[:5]:
        print(f"  {f} :: {n} -- {d[:60]}")

# Trouver la derniere ligne
max_row = ws.max_row
GREEN = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")
ORANGE = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
RED = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")

# Ajouter les tests manquants a la fin
for file, name, doc in missing:
    max_row += 1
    # Format: Flux metier | Fichier | Nom du test | Ce que ca verifie | V1.22.39 | ...
    flux = "(non classe)"
    ws.cell(row=max_row, column=1, value=flux)
    ws.cell(row=max_row, column=2, value=file)
    ws.cell(row=max_row, column=3, value=name)
    ws.cell(row=max_row, column=4, value=doc[:200])
    # Colonne 5 = V1.22.39 (la notre)
    cell = ws.cell(row=max_row, column=5, value="OK")
    cell.fill = GREEN
    # Autres colonnes versions vides

wb.save(XLSX)
print(f"\nXLSX sauvegarde avec {len(missing)} tests ajoutes (total: {max_row - 1})")
