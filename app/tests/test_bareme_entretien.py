"""
Tests : barème d'entretien par tranche horaire (heures sup) + frais indirects mensuels.
- Le barème (Paramètres) est configurable : [{heures_min, montant_cents}], montant NULL = contrat.
- L'entretien d'un jour de présence = forfait de la tranche contenant les heures réelles
  (ex. ��€�� 4 h ��€��€ 300, 5-8 h ��€��€ contrat, ��€�� 9 h ��€��€ 600, ��€�� 11 h ��€��€ 750) ; l'override prime.
- La surtaxe (barème ��œ�€ contrat) préremplit la ligne « Frais indirects » de la famille
  (Familles ��€��€ Règlements), modifiable, agrégée dans la rentabilité (colonne « Frais indirects »).
"""
import datetime

from conftest import login


def _workday(today, excluded):
    """Un jour ouvré du mois courant, différent de tous les jours exclus."""
    d = datetime.date(today.year, today.month, 1)
    while d.isoweekday() > 5 or d in excluded:
        d += datetime.timedelta(days=1)
        if d.month != today.month:
            d = today - datetime.timedelta(days=1)
            while d.isoweekday() > 5 or d in excluded:
                d -= datetime.timedelta(days=1)
            break
    return d


def _fresh_family_and_child(client, headers):
    """Famille + enfant sans présence de démo (base propre), avec période tarifaire
    4,50 ��€š�/h, entretien 5,00 ��€š�/jour, repas 3,50 ��€š�/jour. Retourne (family_id, child_id)."""
    r = client.post("/api/families", json={
        "name": "Famille Bareme", "contract_start_date": "2025-09-01"
    }, headers=headers)
    assert r.status_code == 200, r.text
    fam_id = r.json()["family_id"]
    r = client.post("/api/children", json={
        "family_id": fam_id, "first_name": "Noa", "last_name": "Bareme",
        "birth_date": "2024-01-15"
    }, headers=headers)
    assert r.status_code == 200, r.text
    child_id = r.json()["child_id"]
    r = client.post(f"/api/families/{fam_id}/tariffs",
                    json={"start_date": "2026-01-01", "hourly_rate": 450, "maintenance_fee": 500, "meal_fee": 350},
                    headers=headers)
    assert r.status_code == 200, r.text
    return fam_id, child_id


def test_entretien_bareme_defaults_and_settings(client, admin_headers):
    """Entretien bareme defaults and settings.
    Rejouer en terminal : python -m pytest app/tests/test_bareme_entretien.py::test_entretien_bareme_defaults_and_settings -v"""
    st = client.get("/api/settings", headers=admin_headers).json()
    assert [x["heures_min"] for x in st["entretien_bareme"]] == [0, 5, 9, 11]
    assert st["entretien_bareme"][0]["montant_cents"] == 300
    assert st["entretien_bareme"][1]["montant_cents"] is None  # = entretien du contrat
    assert st["entretien_bareme"][2]["montant_cents"] == 600
    assert st["entretien_bareme"][3]["montant_cents"] == 750

    r = client.put("/api/settings", json={
        "entretien_bareme": [{"heures_min": 10, "montant_cents": 800}, {"heures_min": 0, "montant_cents": 400}]
    }, headers=admin_headers)
    assert r.status_code == 200
    st = client.get("/api/settings", headers=admin_headers).json()
    assert [x["heures_min"] for x in st["entretien_bareme"]] == [0, 10]

    # Validations
    assert client.put("/api/settings", json={"entretien_bareme": []}, headers=admin_headers).status_code == 400
    assert client.put("/api/settings", json={"entretien_bareme": [{"heures_min": -1, "montant_cents": 300}]}, headers=admin_headers).status_code == 400
    assert client.put("/api/settings", json={"entretien_bareme": [{"heures_min": 0, "montant_cents": -5}]}, headers=admin_headers).status_code == 400
    assert client.put("/api/settings", json={"entretien_bareme": "nope"}, headers=admin_headers).status_code == 422
    # Parent : pas accès aux paramètres
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    assert client.put("/api/settings", json={"entretien_bareme": [{"heures_min": 0, "montant_cents": 100}]}, headers=parent1[0]).status_code == 403


def test_entretien_bareme_applies_per_day(client, admin_headers):
    """Entretien bareme applies per day.
    Rejouer en terminal : python -m pytest app/tests/test_bareme_entretien.py::test_entretien_bareme_applies_per_day -v"""
    fam_id, child_id = _fresh_family_and_child(client, admin_headers)
    today = datetime.date.today()

    # Jour court (3 h) ��€��€ tranche ��€�� 4 h ��€��€ 300 ��€š�cts ; jour long (9,5 h) ��€��€ tranche ��€�� 9 h ��€��€ 600
    day1 = _workday(today, {today})
    day2 = _workday(today, {today, day1})
    client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": day1.isoformat(), "check_in": "08:00", "check_out": "11:00"
    }, headers=admin_headers)
    client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": day2.isoformat(), "check_in": "08:00", "check_out": "17:30"
    }, headers=admin_headers)

    data = client.get(f"/api/rentabilite?year={today.year}&month={today.month}", headers=admin_headers).json()
    row = next(r for r in data["rows"] if r["child_id"] == child_id)
    assert row["days_present"] == 2
    assert row["entretien_cents"] == 300 + 600
    assert row["surtaxe_cents"] == 100  # (600 ��œ�€ 500) sur le jour long
    assert row["consumption_cents"] == (300 + 350) + (600 + 350)

    # Détail journalier : chaque jour expose son entretien et sa surtaxe
    daily = client.get(f"/api/rentabilite/daily?year={today.year}&month={today.month}", headers=admin_headers).json()
    c = next(x for x in daily["children"] if x["child_id"] == child_id)
    d1 = next(x for x in c["days"] if x["date"] == day1.isoformat())
    d2 = next(x for x in c["days"] if x["date"] == day2.isoformat())
    assert d1["entretien_cents"] == 300 and d1["surtaxe_cents"] == 0
    assert d2["entretien_cents"] == 600 and d2["surtaxe_cents"] == 100


def test_indirect_cost_prefill_and_rentability(client, admin_headers):
    """Indirect cost prefill and rentability.
    Rejouer en terminal : python -m pytest app/tests/test_bareme_entretien.py::test_indirect_cost_prefill_and_rentability -v"""
    """La ligne « Frais indirects » d'une famille est préremplie avec la surtaxe du mois,
    modifiable, et agrégée dans la rentabilité ; le reset la supprime."""
    fam_id, child_id = _fresh_family_and_child(client, admin_headers)
    today = datetime.date.today()

    # Deux journées longues (9,5 h) ��€��€ surtaxe 100/jour ��€��€ préremplissage 200
    day1 = _workday(today, {today})
    day2 = _workday(today, {today, day1})
    for d in (day1, day2):
        client.post("/api/attendance/regularize", json={
            "child_id": child_id, "date": d.isoformat(), "check_in": "08:00", "check_out": "17:30"
        }, headers=admin_headers)

    url = f"/api/families/{fam_id}/indirect-cost?year={today.year}&month={today.month}"
    data = client.get(url, headers=admin_headers).json()
    assert data["saved"] is False
    assert data["items"][0]["label"] == "Frais indirects"
    assert data["items"][0]["amount_cents"] == 200 and data["prefilled_cents"] == 200

    # Modification (montant + libellé) puis persistance
    r = client.put(url, json={"label": "Entretien heures sup", "amount_cents": 250}, headers=admin_headers)
    assert r.status_code == 200
    data = client.get(url, headers=admin_headers).json()
    assert data["saved"] is True
    assert data["items"][0]["amount_cents"] == 250 and data["items"][0]["label"] == "Entretien heures sup"

    # Agrégé dans la rentabilité : consommation = (600+350)à2 + 250, colonne frais indirects
    data = client.get(f"/api/rentabilite?year={today.year}&month={today.month}", headers=admin_headers).json()
    row = next(r for r in data["rows"] if r["child_id"] == child_id)
    assert row["indirect_cents"] == 250
    assert row["consumption_cents"] == (600 + 350) * 2 + 250
    assert row["profit_cents"] == row["revenue_cents"] - row["consumption_cents"] - row["amortization_cents"]

    # Parent : pas d'accès aux frais indirects
    parent1 = login(client, "jean.martin@example.com", "TempPass123!")
    assert client.get(url, headers=parent1[0]).status_code == 403
    assert client.put(url, json={"amount_cents": 1}, headers=parent1[0]).status_code == 403

    # Réinitialisation : la ligne est supprimée
    assert client.post("/api/admin/reset", json={"confirmation": "RESET"}, headers=admin_headers).status_code == 200
    assert client.get(url, headers=admin_headers).status_code == 404


def test_rentabilite_uses_real_meal_fee_not_workspace_default(client, admin_headers):
    """Rentabilite uses real meal fee not workspace default.
    Aller sur l'onglet Rentabilite, choisir un mois, observer les indicateurs."""
    """Le « tarif repas par défaut » (workspace) ne doit PAS alimenter la rentabilité :
    seules les vraies valeurs d'entrée de la famille (période tarifaire) comptent.
    Ici le tarif n'a pas de meal_fee ��€��€ rentabilité facture 0 repas, pas le défaut 5,00 ��€š�."""
    # Définir un défaut workspace 5,00 ��€š�
    r = client.put("/api/settings", json={"default_meal_fee_cents": 500}, headers=admin_headers)
    assert r.status_code == 200

    # Famille + enfant avec période tarifaire SANS repas renseigné
    r = client.post("/api/families", json={"name": "Famille Defaut Repas", "contract_start_date": "2025-09-01"}, headers=admin_headers)
    assert r.status_code == 200, r.text
    fam_id = r.json()["family_id"]
    r = client.post("/api/children", json={"family_id": fam_id, "first_name": "Livia", "last_name": "DefautRepas", "birth_date": "2023-05-20"}, headers=admin_headers)
    assert r.status_code == 200, r.text
    child_id = r.json()["child_id"]
    r = client.post(f"/api/families/{fam_id}/tariffs",
                    json={"start_date": "2026-01-01", "hourly_rate": 450, "maintenance_fee": 500},
                    headers=admin_headers)
    assert r.status_code == 200, r.text

    today = datetime.date.today()
    day = _workday(today, {today})
    client.post("/api/attendance/regularize", json={
        "child_id": child_id, "date": day.isoformat(), "check_in": "08:00", "check_out": "16:00"
    }, headers=admin_headers)

    # Le tarif/contrat expose bien effective = défaut (pour devis/contrat)
    data = client.get(f"/api/families/{fam_id}/tariffs", headers=admin_headers).json()
    assert data["current"]["meal_fee_effective"] == 500

    # Mais la rentabilité n'utilise QUE la valeur réelle de la famille ��€��€ 0 repas
    renta = client.get(f"/api/rentabilite?year={today.year}&month={today.month}", headers=admin_headers).json()
    row = next(r for r in renta["rows"] if r["child_id"] == child_id)
    assert row["days_present"] == 1
    # entretien 500 (bareme ��€��4h��€��€300? non, 8h ��€��€ contrat 500) ; repas 0
    assert row["entretien_cents"] == 500
    assert row["meals_billed_cents"] == 0

    daily = client.get(f"/api/rentabilite/daily?year={today.year}&month={today.month}", headers=admin_headers).json()
    c = next(x for x in daily["children"] if x["child_id"] == child_id)
    d = next(x for x in c["days"] if x["date"] == day.isoformat())
    assert d["meal_fee_cents"] == 0

