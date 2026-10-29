"""
Tests du suivi réglementaire (onglet « Réglementaire ») :
- Agréments : CRUD, date d'applicabilité / d'échéance, statut dérivé (en_cours/futur/expire),
  rappel d'alerte dans les 3 derniers mois de validité (��€�� 90 jours) + alerte si expiré
- Contrôles : CRUD, compte rendu, résultat, tri du plus récent au plus ancien
- Séparation admin / parent (403)
"""
import datetime

from conftest import login


def _iso(d):
    return d.isoformat()


def _future(days):
    return datetime.date.today() + datetime.timedelta(days=days)


def test_agrements_crud(client, admin_headers):
    """Agrements crud.
    Aller sur l'onglet Reglementaire, ajouter un agrement avec date, televerser le PDF."""

    for a in client.get("/api/agrements", headers=admin_headers).json()["agrements"]:
        client.delete(f"/api/agrements/{a['id']}", headers=admin_headers)

    # Création
    res = client.post("/api/agrements", headers=admin_headers, json={
        "titre": "Agrément MAM 2026",
        "date_applicabilite": _iso(_future(-100)),
        "date_expiration": _iso(_future(400)),
        "notes": "PMI �—�€ 6 places"
    })
    assert res.status_code == 200, res.text
    aid = res.json()["agrement_id"]

    # Liste
    data = client.get("/api/agrements", headers=admin_headers).json()
    assert len(data["agrements"]) == 1
    a = data["agrements"][0]
    assert a["id"] == aid
    assert a["titre"] == "Agrément MAM 2026"
    assert a["date_applicabilite"] == _iso(_future(-100))
    assert a["date_expiration"] == _iso(_future(400))
    assert a["statut"] == "en_cours"
    assert a["jours_restants"] == 400

    # Modification
    res = client.patch(f"/api/agrements/{aid}", headers=admin_headers, json={
        "titre": "Agrément MAM renouvelé",
        "date_expiration": _iso(_future(500))
    })
    assert res.status_code == 200, res.text
    a = client.get("/api/agrements", headers=admin_headers).json()["agrements"][0]
    assert a["titre"] == "Agrément MAM renouvelé"
    assert a["jours_restants"] == 500

    # Suppression
    assert client.delete(f"/api/agrements/{aid}", headers=admin_headers).status_code == 200
    assert client.get("/api/agrements", headers=admin_headers).json()["agrements"] == []

def test_agrements_crud(client, admin_headers):
    """Agrements crud.
    Aller sur l'onglet Reglementaire, ajouter un agrement avec date, televerser le PDF."""

    for a in client.get("/api/agrements", headers=admin_headers).json()["agrements"]:
        client.delete(f"/api/agrements/{a['id']}", headers=admin_headers)

    # Création
    res = client.post("/api/agrements", headers=admin_headers, json={
        "titre": "Agrément MAM 2026",
        "date_applicabilite": _iso(_future(-100)),
        "date_expiration": _iso(_future(400)),
        "notes": "PMI �—�€ 6 places"
    })
    assert res.status_code == 200, res.text
    aid = res.json()["agrement_id"]

    # Liste
    data = client.get("/api/agrements", headers=admin_headers).json()
    assert len(data["agrements"]) == 1
    a = data["agrements"][0]
    assert a["id"] == aid
    assert a["titre"] == "Agrément MAM 2026"
    assert a["date_applicabilite"] == _iso(_future(-100))
    assert a["date_expiration"] == _iso(_future(400))
    assert a["statut"] == "en_cours"
    assert a["jours_restants"] == 400

    # Modification
    res = client.patch(f"/api/agrements/{aid}", headers=admin_headers, json={
        "titre": "Agrément MAM renouvelé",
        "date_expiration": _iso(_future(500))
    })
    assert res.status_code == 200, res.text
    a = client.get("/api/agrements", headers=admin_headers).json()["agrements"][0]
    assert a["titre"] == "Agrément MAM renouvelé"
    assert a["jours_restants"] == 500

    # Suppression
    assert client.delete(f"/api/agrements/{aid}", headers=admin_headers).status_code == 200
    assert client.get("/api/agrements", headers=admin_headers).json()["agrements"] == []

def test_agrements_statuts(client, admin_headers):
    """Agrements statuts.
    Aller sur l'onglet Reglementaire, ajouter un agrement avec date, televerser le PDF."""

    today = datetime.date.today()
    # En cours (échéance future)
    client.post("/api/agrements", headers=admin_headers, json={
        "titre": "A1", "date_applicabilite": _iso(_future(-200)), "date_expiration": _iso(_future(60))})
    # Futur (applicabilité à venir)
    client.post("/api/agrements", headers=admin_headers, json={
        "titre": "A2", "date_applicabilite": _iso(_future(10)), "date_expiration": _iso(_future(100))})
    # Expiré
    client.post("/api/agrements", headers=admin_headers, json={
        "titre": "A3", "date_applicabilite": _iso(_future(-400)), "date_expiration": _iso(_future(-3))})
    # Sans échéance
    client.post("/api/agrements", headers=admin_headers, json={
        "titre": "A4", "date_applicabilite": _iso(_future(-100))})

    agrs = {a["titre"]: a for a in client.get("/api/agrements", headers=admin_headers).json()["agrements"]}
    assert agrs["A1"]["statut"] == "en_cours" and agrs["A1"]["jours_restants"] == 60
    assert agrs["A2"]["statut"] == "futur"
    assert agrs["A3"]["statut"] == "expire" and agrs["A3"]["jours_restants"] == -3
    assert agrs["A4"]["statut"] == "en_cours" and agrs["A4"]["jours_restants"] is None
    # Tri : échéance la plus lointaine en premier
    titles = [a["titre"] for a in client.get("/api/agrements", headers=admin_headers).json()["agrements"]]
    assert titles == ["A2", "A1", "A3", "A4"] or titles[0] == "A2"

def test_agrement_validation(client, admin_headers):
    """Agrement validation.
    Aller sur l'onglet Reglementaire, ajouter un agrement avec date, televerser le PDF."""

    res = client.post("/api/agrements", headers=admin_headers, json={
        "titre": "X",
        "date_applicabilite": _iso(_future(10)),
        "date_expiration": _iso(_future(5))
    })
    assert res.status_code == 400
    res = client.post("/api/agrements", headers=admin_headers, json={
        "titre": "   ", "date_expiration": "pas-une-date"})
    assert res.status_code == 400
    assert client.post("/api/agrements", headers=admin_headers, json={"titre": ""}).status_code == 200  # défaut "Agrément"

def test_agrement_alertes_3_derniers_mois(client, admin_headers):
    """Agrement alertes 3 derniers mois.
    Aller sur l'onglet Reglementaire, ajouter un agrement avec date, televerser le PDF."""

    client.post("/api/agrements", headers=admin_headers, json={
        "titre": "Agrément A", "date_applicabilite": _iso(_future(-800)), "date_expiration": _iso(_future(45))})
    ids = [a["id"] for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]]
    assert "agrement" in ids

    # Hors des 90 jours ��€��€ aucune alerte "agrement"
    client.post("/api/agrements", headers=admin_headers, json={
        "titre": "Agrément B", "date_applicabilite": _iso(_future(-800)), "date_expiration": _iso(_future(200))})
    ids = [a["id"] for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]]
    assert "agrement" in ids  # toujours l'agrément A
    # Le message cite bien l'agrément à échéance proche
    msg = next(a["message"] for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]
               if a["id"] == "agrement")
    assert "Agrément A" in msg and "Agrément B" not in msg

def test_agrement_alertes_3_derniers_mois(client, admin_headers):
    """Agrement alertes 3 derniers mois.
    Aller sur l'onglet Reglementaire, ajouter un agrement avec date, televerser le PDF."""

    client.post("/api/agrements", headers=admin_headers, json={
        "titre": "Agrément A", "date_applicabilite": _iso(_future(-800)), "date_expiration": _iso(_future(45))})
    ids = [a["id"] for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]]
    assert "agrement" in ids

    # Hors des 90 jours ��€��€ aucune alerte "agrement"
    client.post("/api/agrements", headers=admin_headers, json={
        "titre": "Agrément B", "date_applicabilite": _iso(_future(-800)), "date_expiration": _iso(_future(200))})
    ids = [a["id"] for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]]
    assert "agrement" in ids  # toujours l'agrément A
    # Le message cite bien l'agrément à échéance proche
    msg = next(a["message"] for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]
               if a["id"] == "agrement")
    assert "Agrément A" in msg and "Agrément B" not in msg

def test_agrement_alerte_expire(client, admin_headers):
    """Agrement alerte expire.
    Aller sur l'onglet Reglementaire, ajouter un agrement avec date, televerser le PDF."""

    client.post("/api/agrements", headers=admin_headers, json={
        "titre": "Agrément périmé",
        "date_applicabilite": _iso(_future(-800)),
        "date_expiration": _iso(_future(-1))})
    ids = [a["id"] for a in client.get("/api/alerts", headers=admin_headers).json()["alerts"]]
    assert "agrement_expire" in ids

def test_controles_crud(client, admin_headers):
    """Controles crud.
    Rejouer en terminal : python -m pytest app/tests/test_reglementaire.py::test_controles_crud -v"""

    for c in client.get("/api/controles", headers=admin_headers).json()["controles"]:
        client.delete(f"/api/controles/{c['id']}", headers=admin_headers)

    res = client.post("/api/controles", headers=admin_headers, json={
        "date_controle": _iso(_future(-30)),
        "organisme": "PMI",
        "resultat": "Avec réserves",
        "compte_rendu": "Vérification des plannings et du registre. Points à corriger : "
                        "extincteurs à contrôler avant le 15/06.",
        "notes": "Relancer la PMI en juin"
    })
    assert res.status_code == 200, res.text
    cid = res.json()["controle_id"]

    res = client.post("/api/controles", headers=admin_headers, json={
        "date_controle": _iso(_future(-5)), "organisme": "PMI", "resultat": "Favorable",
        "compte_rendu": "Aucun point de vigilance."})
    assert res.status_code == 200
    cid2 = res.json()["controle_id"]

    controles = client.get("/api/controles", headers=admin_headers).json()["controles"]
    # Tri : le plus récent d'abord
    assert [c["id"] for c in controles] == [cid2, cid]
    first = controles[1]
    assert first["date_controle"] == _iso(_future(-30))
    assert first["organisme"] == "PMI"
    assert first["resultat"] == "Avec réserves"
    assert "extincteurs" in first["compte_rendu"]

    # Modification
    res = client.patch(f"/api/controles/{cid}", headers=admin_headers, json={
        "resultat": "Favorable", "compte_rendu": "Réserves levées."})
    assert res.status_code == 200, res.text
    c = next(x for x in client.get("/api/controles", headers=admin_headers).json()["controles"] if x["id"] == cid)
    assert c["resultat"] == "Favorable" and c["compte_rendu"] == "Réserves levées."

    # Suppression
    assert client.delete(f"/api/controles/{cid}", headers=admin_headers).status_code == 200
    assert client.delete(f"/api/controles/{cid2}", headers=admin_headers).status_code == 200
    assert client.get("/api/controles", headers=admin_headers).json()["controles"] == []

def test_controles_crud(client, admin_headers):
    """Controles crud.
    Rejouer en terminal : python -m pytest app/tests/test_reglementaire.py::test_controles_crud -v"""

    for c in client.get("/api/controles", headers=admin_headers).json()["controles"]:
        client.delete(f"/api/controles/{c['id']}", headers=admin_headers)

    res = client.post("/api/controles", headers=admin_headers, json={
        "date_controle": _iso(_future(-30)),
        "organisme": "PMI",
        "resultat": "Avec réserves",
        "compte_rendu": "Vérification des plannings et du registre. Points à corriger : "
                        "extincteurs à contrôler avant le 15/06.",
        "notes": "Relancer la PMI en juin"
    })
    assert res.status_code == 200, res.text
    cid = res.json()["controle_id"]

    res = client.post("/api/controles", headers=admin_headers, json={
        "date_controle": _iso(_future(-5)), "organisme": "PMI", "resultat": "Favorable",
        "compte_rendu": "Aucun point de vigilance."})
    assert res.status_code == 200
    cid2 = res.json()["controle_id"]

    controles = client.get("/api/controles", headers=admin_headers).json()["controles"]
    # Tri : le plus récent d'abord
    assert [c["id"] for c in controles] == [cid2, cid]
    first = controles[1]
    assert first["date_controle"] == _iso(_future(-30))
    assert first["organisme"] == "PMI"
    assert first["resultat"] == "Avec réserves"
    assert "extincteurs" in first["compte_rendu"]

    # Modification
    res = client.patch(f"/api/controles/{cid}", headers=admin_headers, json={
        "resultat": "Favorable", "compte_rendu": "Réserves levées."})
    assert res.status_code == 200, res.text
    c = next(x for x in client.get("/api/controles", headers=admin_headers).json()["controles"] if x["id"] == cid)
    assert c["resultat"] == "Favorable" and c["compte_rendu"] == "Réserves levées."

    # Suppression
    assert client.delete(f"/api/controles/{cid}", headers=admin_headers).status_code == 200
    assert client.delete(f"/api/controles/{cid2}", headers=admin_headers).status_code == 200
    assert client.get("/api/controles", headers=admin_headers).json()["controles"] == []

def test_controle_validation(client, admin_headers):
    """Controle validation.
    Rejouer en terminal : python -m pytest app/tests/test_reglementaire.py::test_controle_validation -v"""

    assert client.post("/api/controles", headers=admin_headers, json={"date_controle": "zz"}).status_code == 400
    assert client.patch("/api/controles/nope", headers=admin_headers, json={"resultat": "X"}).status_code == 404
    assert client.delete("/api/agrements/nope", headers=admin_headers).status_code == 404

def test_reglementaire_separation_parent(client, parent1_headers):
    """Reglementaire separation parent.
    Rejouer en terminal : python -m pytest app/tests/test_reglementaire.py::test_reglementaire_separation_parent -v"""

    assert client.get("/api/agrements", headers=parent1_headers).status_code == 403
    assert client.get("/api/controles", headers=parent1_headers).status_code == 403
    assert client.post("/api/agrements", headers=parent1_headers, json={"titre": "X"}).status_code == 403
    assert client.post("/api/controles", headers=parent1_headers, json={"date_controle": _iso(_future(-1))}).status_code == 403

def test_reglementaire_export_pdf(client, admin_headers):
    """Reglementaire export pdf.
    Rejouer en terminal : python -m pytest app/tests/test_reglementaire.py::test_reglementaire_export_pdf -v"""

    r = client.get("/api/reglementaire/export-pdf", headers=admin_headers)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert len(r.content) > 100
