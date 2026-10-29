"""Test pour POST /api/simulate-cout-employeur (proxy URSSAF).

L'endpoint depend de l'API externe mon-entreprise.urssaf.fr.
On utilise monkeypatch pour simuler la reponse.
"""
import json
from unittest.mock import patch, MagicMock
from conftest import login


def test_simulate_cout_employeur_success(client, admin_headers):
    """Simulate cout employeur success.
    Rejouer en terminal : python -m pytest app/tests/test_simulate_cout_employeur.py::test_simulate_cout_employeur_success -v"""
    fake_response = {
        "evaluate": [
            {"nodeValue": 2500.50},
            {"nodeValue": 1500.75},
            {"nodeValue": 700.00},
            {"nodeValue": 300.00},
        ]
    }
    fake_resp_obj = MagicMock()
    fake_resp_obj.read.return_value = json.dumps(fake_response).encode("utf-8")
    fake_resp_obj.__enter__ = MagicMock(return_value=fake_resp_obj)
    fake_resp_obj.__exit__ = MagicMock(return_value=False)

    with patch("urllib.request.urlopen", return_value=fake_resp_obj):
        r = client.post("/api/simulate-cout-employeur", headers=admin_headers, json={
            "salaire_brut_euros_mois": 2000,
            "type_contrat": "CDI",
        })

    assert r.status_code == 200, r.text
    body = r.json()
    assert body["coût_total_employeur"] == 2500.5
    assert body["net_avant_impôt"] == 1500.75
    assert body["cotisations_employeur"] == 700.0
    assert body["cotisations_salarié"] == 300.0
    assert body["salaire_brut_mensuel"] == 2000
    assert body["source"] == "mon-entreprise.urssaf.fr"


def test_simulate_cout_employeur_api_failure(client, admin_headers):
    """Simulate cout employeur api failure.
    Rejouer en terminal : python -m pytest app/tests/test_simulate_cout_employeur.py::test_simulate_cout_employeur_api_failure -v"""
    def fake_urlopen(*args, **kwargs):
        raise ConnectionError("Impossible de joindre l'API URSSAF")

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        r = client.post("/api/simulate-cout-employeur", headers=admin_headers, json={
            "salaire_brut_euros_mois": 1800,
            "type_contrat": "CDD",
        })

    # Le backend retourne 502 en cas d'erreur de l'API externe
    assert r.status_code == 502, r.text
    assert "URSSAF" in r.json()["detail"] or "API" in r.json()["detail"]


def test_simulate_cout_employeur_default_values(client, admin_headers):
    """Simulate cout employeur default values.
    Rejouer en terminal : python -m pytest app/tests/test_simulate_cout_employeur.py::test_simulate_cout_employeur_default_values -v"""
    fake_response = {
        "evaluate": [
            {"nodeValue": 2500}, {"nodeValue": 1500},
            {"nodeValue": 700}, {"nodeValue": 300},
        ]
    }
    fake_resp_obj = MagicMock()
    fake_resp_obj.read.return_value = json.dumps(fake_response).encode("utf-8")
    fake_resp_obj.__enter__ = MagicMock(return_value=fake_resp_obj)
    fake_resp_obj.__exit__ = MagicMock(return_value=False)

    with patch("urllib.request.urlopen", return_value=fake_resp_obj):
        r = client.post("/api/simulate-cout-employeur", headers=admin_headers, json={})

    assert r.status_code == 200, r.text
    body = r.json()
    # Defaut : 2000 / CDI
    assert body["salaire_brut_mensuel"] == 2000
