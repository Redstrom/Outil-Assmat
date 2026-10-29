"""
Test régression : la fiche "presentation showcase" des paramètres s'enregistre bien.
Comment rejouer : python -m pytest app/tests/test_showcase_presentation.py -v
"""


def _login_admin(client):
    r = client.post("/auth/login", json={"email": "assistante@outil.local", "password": "admin123"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_showcase_settings_persist(client):
    h = _login_admin(client)
    r = client.put("/api/settings", headers=h, json={
        "showcase_slogan": "Petite section de garde de qualité",
        "showcase_description": "Accueil de qualité pour enfants.",
        "showcase_horaires": "Lundi à vendredi 7h-19h",
    })
    assert r.status_code == 200
    r2 = client.get("/api/settings", headers=h)
    s = r2.json()
    assert s["showcase_slogan"] == "Petite section de garde de qualité"
    assert s["showcase_description"] == "Accueil de qualité pour enfants."
    assert s["showcase_horaires"] == "Lundi à vendredi 7h-19h"
