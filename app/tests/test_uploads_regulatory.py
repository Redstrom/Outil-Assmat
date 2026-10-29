"""Tests pour les uploads de pieces jointes reglementaires.

Couvre POST /api/uploads/regulatory et GET /api/uploads/regulatory/{stored_name}
qui etaient les derniers endpoints non testes du backend.
"""
import datetime
import io
from conftest import login


def test_upload_regulatory_to_agrement(client, admin_headers):
    """Upload regulatory to agrement.
    Aller sur l'onglet concerne, televerser un fichier PDF/JPEG, verifier le telechargement."""
    # Creer un agrement
    r = client.post("/api/agrements", headers=admin_headers, json={
        "titre": "Agrement upload test",
        "date_applicabilite": (datetime.date.today() - datetime.timedelta(days=10)).isoformat(),
        "date_expiration": (datetime.date.today() + datetime.timedelta(days=365)).isoformat(),
    })
    assert r.status_code == 200, r.text
    aid = r.json()["agrement_id"]

    # Upload d'un fichier (multipart/form-data)
    file_content = b"%PDF-1.4\n%test agrement\n%%EOF"
    files = {"file": ("test_agrement.pdf", io.BytesIO(file_content), "application/pdf")}
    data = {"parent_type": "agrement", "parent_id": aid}
    r = client.post(
        "/api/uploads/regulatory",
        headers=admin_headers,
        data=data,
        files=files,
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert "stored_name" in body
    stored_name = body["stored_name"]
    assert body["filename"] == "test_agrement.pdf"

    # Le fichier est lie a l'agrement
    lst = client.get("/api/agrements", headers=admin_headers).json()["agrements"]
    a = next(x for x in lst if x["id"] == aid)
    assert len(a["attachments"]) == 1
    assert a["attachments"][0]["stored_name"] == stored_name

    # Telechargement
    r = client.get(f"/api/uploads/regulatory/{stored_name}", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.content == file_content, "Contenu du fichier telecharge incorrect"

    # 400 si parent_type invalide
    files = {"file": ("x.pdf", io.BytesIO(b"x"), "application/pdf")}
    r = client.post(
        "/api/uploads/regulatory",
        headers=admin_headers,
        data={"parent_type": "invalide", "parent_id": aid},
        files=files,
    )
    assert r.status_code == 400, r.text

    # 404 si parent_id inexistant
    files = {"file": ("x.pdf", io.BytesIO(b"x"), "application/pdf")}
    r = client.post(
        "/api/uploads/regulatory",
        headers=admin_headers,
        data={"parent_type": "agrement", "parent_id": "nope"},
        files=files,
    )
    assert r.status_code == 404, r.text

    # 404 si fichier inexistant au telechargement
    r = client.get("/api/uploads/regulatory/inexistant.pdf", headers=admin_headers)
    assert r.status_code == 404


def test_upload_regulatory_to_controle(client, admin_headers):
    """Upload regulatory to controle.
    Aller sur l'onglet concerne, televerser un fichier PDF/JPEG, verifier le telechargement."""
    # Creer un controle
    r = client.post("/api/controles", headers=admin_headers, json={
        "date_controle": datetime.date.today().isoformat(),
        "organisme": "PMI",
        "resultat": "OK",
    })
    assert r.status_code == 200, r.text
    cid = r.json()["controle_id"]

    # Upload
    file_content = b"Contenu controle"
    files = {"file": ("controle.txt", io.BytesIO(file_content), "text/plain")}
    data = {"parent_type": "controle", "parent_id": cid}
    r = client.post(
        "/api/uploads/regulatory",
        headers=admin_headers,
        data=data,
        files=files,
    )
    assert r.status_code == 200, r.text
    stored_name = r.json()["stored_name"]

    # Telechargement
    r = client.get(f"/api/uploads/regulatory/{stored_name}", headers=admin_headers)
    assert r.status_code == 200, r.text
    assert r.content == file_content
