"""Audit des inputs sans label visible dans les templates HTML (sans dépendance externe)."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = [ROOT / "app" / "frontend" / "admin.html"]

INPUT_RE = re.compile(r'<(?:input|select|textarea)\b[^>]*\bid="([^"]+)"[^>]*>', re.IGNORECASE)
LABEL_RE = re.compile(r'<label\b[^>]*\bfor="([^"]+)"[^>]*>', re.IGNORECASE)


def audit(path: Path) -> list[str]:
    html = path.read_text(encoding="utf-8")
    ids = set(INPUT_RE.findall(html))
    labels = set(LABEL_RE.findall(html))
    issues: list[str] = []
    for id_ in sorted(ids):
        if id_ in labels:
            continue
        if id_.startswith("ing") or id_.startswith("dish"):
            continue
        if id_.startswith(("photo", "replace", "stat-", "sch-", "medTime-", "medGiven-", "piLabel-", "piAllergen-")):
            continue
        idx = html.find(f'id="{id_}"')
        if idx == -1:
            continue
        tag = html[idx - 20:html.find('>', idx) + 1]
        if 'type="hidden"' in tag.lower() or "type='hidden'" in tag.lower():
            continue
        start = max(0, idx - 300)
        nearby = html[start:idx]
        if re.search(r'<label\b[^>]*>', nearby, re.IGNORECASE):
            continue
        line = html[:idx].count("\n") + 1
        issues.append(f"{path}:{line}: input/select/textarea sans label proche (id={id_})")
    return issues


def main() -> int:
    all_issues: list[str] = []
    for path in TEMPLATES:
        if path.exists():
            all_issues.extend(audit(path))
    if all_issues:
        print(f"{len(all_issues)} input(s) sans label proche détecté(s) :")
        for issue in all_issues[:100]:
            print(f"  {issue}")
        return 1
    print("OK : tous les inputs ont un label proche.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
