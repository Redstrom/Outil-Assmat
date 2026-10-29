"""Test : paramSaveAll doit bien persister off_target_rules via PUT /api/settings."""
import os
import sys
from pathlib import Path
import tempfile

# Base isolée
db_path = Path(tempfile.gettempdir()) / "kilo_test_target_rules.db"
if db_path.exists():
    db_path.unlink()
os.environ["TOOL_DB_URL"] = f"sqlite:///{db_path}"

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))
from main import app
from database import Base, get_engine, get_session, Workspace
from fastapi.testclient import TestClient

eng = get_engine()
Base.metadata.create_all(eng)
db = get_session()
ws = Workspace(id=1, name="W", capacity=4)
db.add(ws)
db.commit()

from auth import hash_password
from database import User
admin = User(
    email="a@a", hashed_password=hash_password("xxxxxxxx"), role="admin", workspace_id=1
)
db.add(admin)
db.commit()

c = TestClient(app)
r = c.post("/auth/login", json={"email": "a@a", "password": "xxxxxxxx"})
assert r.status_code == 200, r.text
tok = r.json()["access_token"]
H = {"Authorization": "Bearer " + tok}

# GET initial
r = c.get("/api/settings", headers=H)
assert r.status_code == 200
rules_before = r.json().get("off_target_rules", [])
print(f"BEFORE: {len(rules_before)} rules")

# PUT une nouvelle règle
new_rule = {
    "source": "en:eggs",
    "add_nature": "œ�uf",
    "add_regime": [],
    "add_label": ["Bio"],
    "add_allergen": [],
}
rules_before.append(new_rule)
r = c.put("/api/settings", headers=H, json={"off_target_rules": rules_before})
print(f"PUT status: {r.status_code}")
assert r.status_code == 200, r.text

# GET après
r = c.get("/api/settings", headers=H)
rules_after = r.json().get("off_target_rules", [])
print(f"AFTER: {len(rules_after)} rules")
for rr in rules_after:
    if rr.get("source") == "en:eggs":
        print(f"  FOUND en:eggs: {rr}")
        # Le backend normalise add_nature en liste
        assert rr["add_nature"] == ["œ�uf"], f"add_nature mismatch: {rr['add_nature']!r}"
        assert "Bio" in rr["add_label"]
        print("OK add_nature=[œ�uf], add_label=[Bio]")

# Test : modifier add_nature sur règle existante
for rr in rules_after:
    if rr.get("source") == "en:eggs":
        rr["add_nature"] = "œ�uf de poule"
        rr["add_label"] = ["Bio", "Local"]
r = c.put("/api/settings", headers=H, json={"off_target_rules": rules_after})
print(f"PUT modif status: {r.status_code}")
assert r.status_code == 200

r = c.get("/api/settings", headers=H)
rules_final = r.json().get("off_target_rules", [])
for rr in rules_final:
    if rr.get("source") == "en:eggs":
        print(f"  FINAL en:eggs: {rr}")
        assert rr["add_nature"] == ["œ�uf de poule"], f"modif add_nature not persisted: {rr['add_nature']!r}"
        assert rr["add_label"] == ["Bio", "Local"]
        print("OK modif persistée")

print("ALL OK")
