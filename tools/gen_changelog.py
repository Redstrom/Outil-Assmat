"""Genere le CHANGELOG a partir de l'historique des sessions consignees
dans ETAT_DES_LIEUX.md (section 'Derniere session')."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
ETAT = (ROOT / "ETAT_DES_LIEUX.md").read_text(encoding="utf-8")

# Extraire les blocs "## Derniere session" tries du plus recent au plus ancien
blocks = re.split(r"(?=^## Derni[eÃ¨]re session)", ETAT, flags=re.MULTILINE)
blocks = [b for b in blocks if b.strip().startswith("## Dern")]

print(f"Blocs de session trouves: {len(blocks)}")

# Pour chaque bloc, extraire date, titre, et resume
entries = []
for b in blocks:
    m = re.match(r"## Derni[eÃ¨]re session \(([^)]+)\)\s*[âââ€š¬ââ‚¬-]\s*(.+?)(?:\n|$)", b)
    if not m:
        continue
    date_raw = m.group(1).strip()
    title = m.group(2).strip()
    # Trouver la sous-section "### Contexte" (premier paragraphe)
    ctx_m = re.search(r"### Contexte\s*\n(.+?)(?=\n###|\Z)", b, re.DOTALL)
    ctx = ctx_m.group(1).strip() if ctx_m else ""
    # Tronquer le contexte
    ctx = re.sub(r"\n+", " ", ctx)[:300]
    entries.append((date_raw, title, ctx))

# Trier par date desc (la date brute est "JJ/MM/YYYY, suite XX")
def sort_key(e):
    d = e[0]
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})", d)
    if m:
        return m.group(3) + m.group(2) + m.group(1) + d
    return d

entries.sort(key=sort_key, reverse=True)

# Generer le CHANGELOG
out = ["# Changelog", "",
       "> Historique des versions de l'outil. Mis a jour a chaque release "
       "(gros lot de modifications).",
       "",
       "Format inspire de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).",
       ""]

# Grouper par mois
from collections import defaultdict
by_month = defaultdict(list)
for d, t, c in entries:
    m = re.match(r"(\d{2})/(\d{2})/(\d{4})", d)
    if m:
        ym = f"{m.group(3)}-{m.group(2)}"
        by_month[ym].append((d, t, c))

for ym in sorted(by_month.keys(), reverse=True):
    out.append(f"## {ym}")
    out.append("")
    for d, t, c in by_month[ym]:
        out.append(f"### {d} - {t}")
        out.append("")
        if c:
            out.append(c)
            out.append("")
    out.append("")

(ROOT / "CHANGELOG.md").write_text("\n".join(out), encoding="utf-8")
print(f"CHANGELOG.md genere: {len(by_month)} mois, {len(entries)} entrees")
