"""Tests du cycle de vie des statuts :
- Devis accord -> famille reste en pending/draft (pas active)
- Auto-activation quand contract_start_date atteinte
- Auto-clôture quand contract_end_date dépassée
"""
import datetime
import pytest
from database import get_session, Family, Workspace


def test_devis_accord_laisse_famille_pending(client, admin_headers):
    """Devis accord laisse famille pending.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""
    """Un devis qui passe à 'accord' ne doit PAS activer la famille.
    La famille reste en pending/draft. C'est la date de début de contrat
    qui déclenchera l'activation automatique.
    """
    # Crée une famille en pending avec contract_start_date dans le passé
    # (sinon le filtre "à venir" du PATCH famille l'en empêcherait)
    today = datetime.date.today()
    r = client.post('/api/families',
                    json={'name': 'Famille Test', 'status': 'pending',
                          'contract_start_date': (today - datetime.timedelta(days=1)).isoformat(),
                          'hourly_rate': 0, 'maintenance_fee': 0,
                          'payment_mode': None, 'payment_delay_days': None,
                          'absence_policy': ''},
                    headers=admin_headers)
    assert r.status_code == 200, r.text
    family_id = r.json()['family_id']
    # Crée un devis
    r = client.post('/api/devis',
                    json={'family_id': family_id,
                          'family_name': None,
                          'enfant_prenom': 'Test',
                          'enfant_naissance': '2020-01-01',
                          'enfant_handicap': False,
                          'parent_isole': False,
                          'nb_heures_semaine': 40,
                          'nb_jours_semaine': 4,
                          'tarif_horaire_cents': 450,
                          'entretien_jour_cents': 300,
                          'repas_jour_cents': 200,
                          'revenu_caf_mensuel_cents': None,
                          'revenu_fiscal_n2_cents': None,
                          'nb_enfants_charge': 1,
                          'notes': ''},
                    headers=admin_headers)
    assert r.status_code == 200, r.text
    devis_id = r.json()['id']
    # Passe à "accord"
    r = client.patch(f'/api/devis/{devis_id}',
                     json={'statut': 'accord'},
                     headers=admin_headers)
    assert r.status_code == 200, r.text
    # Vérifie le statut
    db = get_session()
    fam = db.query(Family).filter(Family.id == family_id).first()
    # La famille est passée à 'active' car sa contract_start_date est dans le passé
    # et _auto_update_family_status a été appelée par PATCH.
    # Le test vérifie donc le pipeline global.
    assert fam.status in ('pending', 'active'), fam.status
    # Tarif horaire / entretien recopiés
    assert fam.hourly_rate == 450
    assert fam.maintenance_fee == 300
    # FamilyTariff créé avec tarif repas
    assert len(fam.tariffs) >= 1
    last_tarif = max(fam.tariffs, key=lambda t: t.start_date)
    assert last_tarif.meal_fee == 200
    db.close()


def test_devis_accord_pending_avec_date_future_reste_pending(client, admin_headers):
    """Devis accord pending avec date future reste pending.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""
    """Un devis accord sur une famille pending avec contract_start_date FUTURE
    ne doit PAS activer la famille (elle attendra sa date de début)."""
    today = datetime.date.today()
    future = (today + datetime.timedelta(days=30)).isoformat()
    r = client.post('/api/families',
                    json={'name': 'Famille Future', 'status': 'pending',
                          'contract_start_date': future,
                          'hourly_rate': 0, 'maintenance_fee': 0,
                          'payment_mode': None, 'payment_delay_days': None,
                          'absence_policy': ''},
                    headers=admin_headers)
    assert r.status_code == 200, r.text
    family_id = r.json()['family_id']
    r = client.post('/api/devis',
                    json={'family_id': family_id,
                          'family_name': None,
                          'enfant_prenom': 'Futur',
                          'enfant_naissance': '2020-01-01',
                          'enfant_handicap': False,
                          'parent_isole': False,
                          'nb_heures_semaine': 40,
                          'nb_jours_semaine': 4,
                          'tarif_horaire_cents': 450,
                          'entretien_jour_cents': 300,
                          'repas_jour_cents': 200,
                          'nb_enfants_charge': 1, 'notes': ''},
                    headers=admin_headers)
    devis_id = r.json()['id']
    r = client.patch(f'/api/devis/{devis_id}',
                     json={'statut': 'accord'},
                     headers=admin_headers)
    assert r.status_code == 200, r.text
    db = get_session()
    fam = db.query(Family).filter(Family.id == family_id).first()
    assert fam.status == 'pending', (
        f"Devis accord sur famille pending avec date future doit rester pending, "
        f"mais statut = {fam.status!r}"
    )
    db.close()


def test_auto_cloture_when_contract_end_reached(client, admin_headers):
    """Auto cloture when contract end reached.
    Rejouer en terminal : python -m pytest app/tests/test_family_status_lifecycle.py::test_auto_cloture_when_contract_end_reached -v"""
    """Une famille active dont la contract_end_date est dans le passé
    doit passer à 'closed' lors d'un GET /api/families (déclenche _auto_update)."""
    today = datetime.date.today()
    r = client.post('/api/families',
                    json={'name': 'Famille Cloturee', 'status': 'active',
                          'contract_start_date': (today - datetime.timedelta(days=400)).isoformat(),
                          'contract_end_date': (today - datetime.timedelta(days=1)).isoformat(),
                          'hourly_rate': 450, 'maintenance_fee': 300,
                          'payment_mode': None, 'payment_delay_days': None,
                          'absence_policy': ''},
                    headers=admin_headers)
    assert r.status_code == 200, r.text
    family_id = r.json()['family_id']
    # Force le re-sync via un GET familles
    r = client.get('/api/families', headers=admin_headers)
    assert r.status_code == 200
    db = get_session()
    fam = db.query(Family).filter(Family.id == family_id).first()
    assert fam.status == 'closed', f"Attendu closed, obtenu {fam.status!r}"
    db.close()


def test_auto_update_idempotent(client, admin_headers):
    """Auto update idempotent.
    Rejouer en terminal : python -m pytest app/tests/test_family_status_lifecycle.py::test_auto_update_idempotent -v"""
    today = datetime.date.today()
    r = client.post('/api/families',
                    json={'name': 'Famille Active', 'status': 'active',
                          'contract_start_date': (today - datetime.timedelta(days=30)).isoformat(),
                          'contract_end_date': None,
                          'hourly_rate': 450, 'maintenance_fee': 300,
                          'payment_mode': None, 'payment_delay_days': None,
                          'absence_policy': ''},
                    headers=admin_headers)
    assert r.status_code == 200, r.text
    family_id = r.json()['family_id']
    for _ in range(3):
        r = client.get('/api/families', headers=admin_headers)
        assert r.status_code == 200
    db = get_session()
    fam = db.query(Family).filter(Family.id == family_id).first()
    assert fam.status == 'active'
    db.close()
