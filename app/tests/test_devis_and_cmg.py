"""
Tests du module Devis (pré-inscription) + estimateur CMG :
- Formule CMG officielle (dépense moyenne par heure = salaire + entretien + repas,
  plafond horaire appliqué au calcul de l'aide, participation selon revenus bornés)
- Barème CMG configurable via /api/settings
- CRUD des devis + pipeline de statuts (contact ��€��€ entretien ��€��€ devis_envoye ��€��€ accord/refuse)
- Séparation admin / parent (403)
"""
import datetime

from conftest import login
from main import DEFAULT_CMG_BAREME


def _family_id(client, headers, name="Famille Martin"):
    families = client.get("/api/families", headers=headers).json()
    return next(f["id"] for f in families if f["name"] == name)


def _expected_cmg(montant_cents, heures_mensuelles, revenu_caf_cents, nb_enfants_charge, bareme,
                    age_mois_moyen=None, nb_enfants_handicap=0, parent_isole=False):
    """Réimplémente _compute_cmg du backend (formule CAF post-réforme) pour vérifier l'exactitude."""
    if revenu_caf_cents is None or montant_cents <= 0 or heures_mensuelles <= 0:
        return None, None
    if age_mois_moyen is not None and age_mois_moyen >= 72:
        return None, None
    cout_horaire = montant_cents / heures_mensuelles
    plafond = bareme["plafond_horaire_cents"]
    cout_hor_cap_cents = min(cout_horaire, plafond)
    cout_cap = cout_hor_cap_cents * heures_mensuelles
    nb = max(1, int(nb_enfants_charge or 1))
    if nb_enfants_handicap and nb_enfants_handicap > 0:
        nb += 1
    taux_key = "8" if nb >= 8 else str(nb) if 2 <= nb <= 7 else "1"
    taux_pct = bareme["taux_effort"][taux_key]
    taux_fraction = taux_pct / 100.0
    chr_cents = float(bareme.get("cout_horaire_reference_cents", 485))
    cout_hor_cap_eur = cout_hor_cap_cents / 100.0
    revenu_eur = revenu_caf_cents / 100.0
    reste_h_eur = cout_hor_cap_eur * (revenu_eur * taux_fraction) / (chr_cents / 100.0)
    participation = round(reste_h_eur * heures_mensuelles * 100)
    return max(0, round(cout_cap - participation)), participation


def test_devis_calcule_formule_cmg(client, admin_headers):
    """Devis calcule formule cmg.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    heures_mensuelles = 35 * 52.0 / 12.0
    jours_mensuels = 5 * 52.0 / 12.0
    montant_attendu = round(heures_mensuelles * 450 + jours_mensuels * (300 + 200))

    r = client.post("/api/devis/calcule", headers=admin_headers, json={
        "nb_heures_semaine": 35, "nb_jours_semaine": 5,
        "tarif_horaire_cents": 450, "entretien_jour_cents": 300, "repas_jour_cents": 200,
        "revenu_caf_mensuel_cents": 300000, "nb_enfants_charge": 1,
    })
    assert r.status_code == 200
    data = r.json()
    assert data["montant_mensuel_cents"] == montant_attendu
    assert data["heures_mensuelles"] == round(heures_mensuelles, 2)
    assert data["jours_mensuels"] == round(jours_mensuels, 2)
    assert data["bareme_year"] == 2026

    # CMG = coût plafonné ��œ�€ participation (formule officielle)
    cmg, part = _expected_cmg(montant_attendu, heures_mensuelles, 300000, 1,
                              {"year": 2026, "plafond_horaire_cents": 809,
                               "taux_effort": {"1": 0.0619, "2": 0.0516, "3": 0.0413, "4": 0.0310, "8": 0.0206}})
    assert data["cmg_estime_cents"] == cmg
    assert data["participation_cents"] == part
    assert data["reste_a_charge_cents"] == montant_attendu - cmg

    # Sans revenus renseignés : pas d'estimation CMG (mais montant calculé)
    r = client.post("/api/devis/calcule", headers=admin_headers, json={
        "nb_heures_semaine": 35, "nb_jours_semaine": 5,
        "tarif_horaire_cents": 450, "entretien_jour_cents": 300, "repas_jour_cents": 200,
        "revenu_caf_mensuel_cents": None, "nb_enfants_charge": 1,
    })
    assert r.status_code == 200
    data = r.json()
    assert data["montant_mensuel_cents"] == montant_attendu
    assert data["cmg_estime_cents"] is None
    assert data["reste_a_charge_cents"] is None

def test_devis_calcule_plafond_horaire(client, admin_headers):
    """Devis calcule plafond horaire.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    heures_mensuelles = 35 * 52.0 / 12.0
    plafond = 809
    # 20 ��€š�/h : coût horaire moyen bien au-dessus du plafond
    r = client.post("/api/devis/calcule", headers=admin_headers, json={
        "nb_heures_semaine": 35, "nb_jours_semaine": 5,
        "tarif_horaire_cents": 2000, "entretien_jour_cents": 300, "repas_jour_cents": 200,
        "revenu_caf_mensuel_cents": 300000, "nb_enfants_charge": 1,
    })
    assert r.status_code == 200
    data = r.json()
    # Le coût mensuel affiché reflète bien le tarif libre (20 ��€š�/h)
    assert data["montant_mensuel_cents"] > plafond * heures_mensuelles
    # Mais le CMG est borné par le coût plafonné (jamais plus que le plafond à heures)
    assert data["cmg_estime_cents"] <= round(plafond * heures_mensuelles)

    # Revenus au-delà du plafond CAF : bornés à 8500 ��€š�/mois
    r = client.post("/api/devis/calcule", headers=admin_headers, json={
        "nb_heures_semaine": 35, "nb_jours_semaine": 5,
        "tarif_horaire_cents": 450, "entretien_jour_cents": 300, "repas_jour_cents": 200,
        "revenu_caf_mensuel_cents": 9999999, "nb_enfants_charge": 1,
    })
    data = r.json()
    cmg_borne, _ = _expected_cmg(data["montant_mensuel_cents"], heures_mensuelles, 9999999, 1,
                                 {"year": 2026, "plafond_horaire_cents": 809,
                                  "taux_effort": {"1": 0.0619, "2": 0.0516, "3": 0.0413, "4": 0.0310, "8": 0.0206}})
    assert data["cmg_estime_cents"] == cmg_borne

def test_devis_crud_and_statuts(client, admin_headers):
    """Devis crud and statuts.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    fam_id = _family_id(client, admin_headers)

    r = client.post("/api/devis", headers=admin_headers, json={
        "family_id": fam_id, "enfant_prenom": "Léa",
        "nb_heures_semaine": 30, "nb_jours_semaine": 4,
        "tarif_horaire_cents": 450, "entretien_jour_cents": 300, "repas_jour_cents": 200,
        "revenu_caf_mensuel_cents": 250000, "nb_enfants_charge": 2,
        "notes": "Arrivée prévue en janvier",
    })
    assert r.status_code == 200
    d = r.json()
    assert d["statut"] == "contact"
    assert d["family_name"] == "Famille Martin"
    assert d["montant_mensuel_cents"] > 0
    assert d["cmg_estime_cents"] is not None
    assert d["reste_a_charge_cents"] == d["montant_mensuel_cents"] - d["cmg_estime_cents"]
    devis_id = d["id"]

    # Statut invalide au PATCH ��€��€ 400
    r = client.patch(f"/api/devis/{devis_id}", headers=admin_headers, json={"statut": "bogus"})
    assert r.status_code == 400

    # Pipeline : entretien ��€��€ devis envoyé (dates posées automatiquement côté front)
    r = client.patch(f"/api/devis/{devis_id}", headers=admin_headers, json={"statut": "entretien"})
    assert r.status_code == 200
    assert r.json()["statut"] == "entretien"
    r = client.patch(f"/api/devis/{devis_id}", headers=admin_headers,
                     json={"statut": "devis_envoye", "date_envoi_devis": "2026-07-01"})
    assert r.status_code == 200
    assert r.json()["date_envoi_devis"] == "2026-07-01"

    # Modification des hypothèses ��€��€ recalcul du montant / CMG
    r = client.patch(f"/api/devis/{devis_id}", headers=admin_headers, json={"tarif_horaire_cents": 500})
    assert r.status_code == 200
    assert r.json()["montant_mensuel_cents"] != d["montant_mensuel_cents"]

    # Liste : présent avec le nom de la famille
    lst = client.get("/api/devis", headers=admin_headers).json()
    assert len(lst) == 1
    assert lst[0]["id"] == devis_id
    assert lst[0]["family_name"] == "Famille Martin"

    # Suppression
    assert client.delete(f"/api/devis/{devis_id}", headers=admin_headers).status_code == 200
    assert client.get("/api/devis", headers=admin_headers).json() == []

    # Famille inconnue ��€��€ 404 ; devis inconnu ��€��€ 404
    assert client.post("/api/devis", headers=admin_headers, json={"family_id": "nope"}).status_code == 404
    assert client.patch("/api/devis/nope", headers=admin_headers, json={"statut": "accord"}).status_code == 404

def test_devis_nouveau_nom_famille_cree_family(client, admin_headers):
    """Devis nouveau nom famille cree family.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    """Saisir un nom de famille libre (sans family_id) crée une Family et un Devis sans erreur.

    Régression : l'ancien code passait `revenu_caf_mensuel_cents` à Family (colonne inexistante),
    ce qui déclenchait « 'revenu_caf_mensuel_cents' is an invalid keyword argument for Family ».
    Le revenu mensuel est stocké sur le Devis, pas sur la Family, et reste optionnel.
    """
    avant = len(client.get("/api/families", headers=admin_headers).json())

    # Sans revenu CAF renseigné (optionnel) : doit enregistrer sans erreur
    r = client.post("/api/devis", headers=admin_headers, json={
        "family_name": "Nouvelle Famille Libre", "enfant_prenom": "Noa",
        "nb_heures_semaine": 32, "nb_jours_semaine": 4,
        "tarif_horaire_cents": 500, "entretien_jour_cents": 300, "repas_jour_cents": 200,
        "revenu_caf_mensuel_cents": None, "nb_enfants_charge": 1,
    })
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["statut"] == "contact"
    assert d["family_name"] == "Nouvelle Famille Libre"
    assert d["cmg_estime_cents"] is None  # pas de revenu CAF ��€��€ pas d'estimation CMG

    # La family a bien été créée en base
    familles = client.get("/api/families", headers=admin_headers).json()
    assert len(familles) == avant + 1
    assert any(f["name"] == "Nouvelle Famille Libre" for f in familles)

    # Avec revenu CAF : le CMG est calculé et le revenu reste sur le devis
    r2 = client.post("/api/devis", headers=admin_headers, json={
        "family_name": "Autre Famille", "enfant_prenom": "Eva",
        "nb_heures_semaine": 32, "nb_jours_semaine": 4,
        "tarif_horaire_cents": 500, "entretien_jour_cents": 300, "repas_jour_cents": 200,
        "revenu_caf_mensuel_cents": 183300, "nb_enfants_charge": 1,
    })
    assert r2.status_code == 200, r2.text
    assert r2.json()["cmg_estime_cents"] is not None
    assert r2.json()["revenu_caf_mensuel_cents"] == 183300

def test_devis_edit_reload_restores_all_fields(client, admin_headers):
    """Devis edit reload restores all fields.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    """Ré-édition d'un devis : la liste renvoie toutes les données éditables, y compris parent_isole.

    Régression (demande utilisateur) : _serialize_devis ne renvoyait pas parent_isole ��€��€ à la
    réédition frontend, la case « Parent isolé » restait décochée même pour un devis enregistré isolé.
    """
    r = client.post("/api/devis", headers=admin_headers, json={
        "family_name": "Dupont Edition", "enfant_prenom": "Nino",
        "enfant_naissance": "2021-05-10", "enfant_handicap": True,
        "parent_isole": True, "nb_heures_semaine": 40, "nb_jours_semaine": 5,
        "tarif_horaire_cents": 700, "entretien_jour_cents": 360, "repas_jour_cents": 230,
        "revenu_caf_mensuel_cents": 180000, "revenu_fiscal_n2_cents": 2500000,
        "nb_enfants_charge": 2, "notes": "note de test",
    })
    assert r.status_code == 200, r.text
    devis_id = r.json()["id"]

    lst = client.get("/api/devis", headers=admin_headers).json()
    d = next(x for x in lst if x["id"] == devis_id)
    assert d["parent_isole"] is True
    assert d["enfant_handicap"] is True
    assert d["nb_heures_semaine"] == 40
    assert d["tarif_horaire_cents"] == 700
    assert d["entretien_jour_cents"] == 360
    assert d["repas_jour_cents"] == 230
    assert d["revenu_caf_mensuel_cents"] == 180000
    assert d["revenu_fiscal_n2_cents"] == 2500000
    assert d["nb_enfants_charge"] == 2
    assert d["notes"] == "note de test"

    # Un PATCH ne doit pas perdre parent_isole (conservé à la réédition)
    r2 = client.patch(f"/api/devis/{devis_id}", headers=admin_headers, json={"notes": "modif"})
    assert r2.status_code == 200, r2.text
    d2 = next(x for x in client.get("/api/devis", headers=admin_headers).json() if x["id"] == devis_id)
    assert d2["parent_isole"] is True

def test_devis_conversion_synchronise_famille(client, admin_headers):
    """Devis conversion synchronise famille.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    """Convertir un devis en 'accord' recopie les hypothèses dans le dossier famille.

    Régression (demande utilisateur) : les données du devis (tarif horaire, entretien,
    parent isolé, revenus CAF/fiscaux) n'étaient pas reprises dans la Family au moment
    de la conversion. On vérifie aussi que supprimer le devis ne supprime PAS la famille.
    """
    r = client.post("/api/devis", headers=admin_headers, json={
        "family_name": "Dupont Conversion", "enfant_prenom": "Timéo",
        "enfant_naissance": "2023-04-12", "enfant_handicap": False,
        "parent_isole": True, "nb_heures_semaine": 35, "nb_jours_semaine": 5,
        "tarif_horaire_cents": 620, "entretien_jour_cents": 350, "repas_jour_cents": 220,
        "revenu_caf_mensuel_cents": 150000, "revenu_fiscal_n2_cents": 2400000,
        "nb_enfants_charge": 2,
    })
    assert r.status_code == 200, r.text
    d = r.json()
    devis_id = d["id"]
    family_id = d["family_id"]
    assert family_id, "un devis avec family_name doit créer une famille"

    # Dès la création, la famille porte déjà les hypothèses du devis
    fam = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == family_id)
    assert fam["hourly_rate"] == 620
    assert fam["maintenance_fee"] == 350
    assert fam["parent_isole"] is True
    assert fam["revenus_caf_mensuel_cents"] == 150000
    assert fam["revenu_fiscal_n2_cents"] == 2400000

    # Conversion au statut "accord" ��€��€ la famille passe active
    r2 = client.patch(f"/api/devis/{devis_id}", headers=admin_headers, json={"statut": "accord"})
    assert r2.status_code == 200, r2.text
    fam2 = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == family_id)
    assert fam2["status"] == "active"

    # Supprimer le devis ne supprime pas la famille (cycle de vie propre)
    assert client.delete(f"/api/devis/{devis_id}", headers=admin_headers).status_code == 200
    familles = client.get("/api/families", headers=admin_headers).json()
    assert any(f["id"] == family_id for f in familles), "la famille doit rester après suppression du devis"

def test_devis_un_devis_par_enfant_meme_famille(client, admin_headers):
    """Devis un devis par enfant meme famille.
    Aller sur Devis, creer un devis enfant 1, puis un devis enfant 2 pour la meme famille.
    Chaque devis est conservé et reçoit sa propre CMG."""
    fam_id = _family_id(client, admin_headers)

    def creer(prenom, naissance, handicap):
        return client.post("/api/devis", headers=admin_headers, json={
            "family_id": fam_id, "enfant_prenom": prenom,
            "enfant_naissance": naissance, "enfant_handicap": handicap,
            "nb_heures_semaine": 30, "nb_jours_semaine": 4,
            "tarif_horaire_cents": 450, "entretien_jour_cents": 300, "repas_jour_cents": 200,
            "revenu_caf_mensuel_cents": 250000, "nb_enfants_charge": 1,
        }).json()

    # Deux enfants de la même famille : l'enfant 2 est handicapé ��€��€ CMG individuelle différente.
    a = creer("Lola", "2023-01-10", False)
    b = creer("Milo", "2022-06-20", True)

    lst = client.get("/api/devis", headers=admin_headers).json()
    assert a["id"] in [d["id"] for d in lst] and b["id"] in [d["id"] for d in lst]
    # Les deux devis pour la même famille coexistent (le 2e ne supprime pas le 1er)
    devis_fam = [d for d in lst if d["family_id"] == fam_id]
    assert len(devis_fam) == 2

    # CMG calculée SUR CHAQUE devis, individuelle (handicap propre à l'enfant)
    assert a["cmg_estime_cents"] is not None
    assert b["cmg_estime_cents"] is not None
    assert a["cmg_estime_cents"] != b["cmg_estime_cents"]
    assert a["reste_a_charge_cents"] == a["montant_mensuel_cents"] - a["cmg_estime_cents"]
    assert b["reste_a_charge_cents"] == b["montant_mensuel_cents"] - b["cmg_estime_cents"]

def test_devis_settings_cmg_bareme(client, admin_headers):
    """Devis settings cmg bareme.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    st = client.get("/api/settings", headers=admin_headers).json()
    assert st["cmg_bareme"]["year"] == 2026
    assert st["cmg_bareme"]["plafond_horaire_cents"] == 809

    # Mise à jour du barème (nouvelle année)
    r = client.put("/api/settings", headers=admin_headers, json={
        "cmg_bareme": {"year": 2027, "plafond_horaire_cents": 850, "taux_effort": {"1": 0.0600}}
    })
    assert r.status_code == 200
    st = client.get("/api/settings", headers=admin_headers).json()
    assert st["cmg_bareme"]["year"] == 2027
    assert st["cmg_bareme"]["plafond_horaire_cents"] == 850
    assert st["cmg_bareme"]["taux_effort"]["1"] == 0.0600

    # Le calcul utilise le nouveau barème
    r = client.post("/api/devis/calcule", headers=admin_headers, json={
        "nb_heures_semaine": 35, "nb_jours_semaine": 5,
        "tarif_horaire_cents": 2000, "entretien_jour_cents": 0, "repas_jour_cents": 0,
        "revenu_caf_mensuel_cents": 300000, "nb_enfants_charge": 1,
    })
    assert r.json()["bareme_year"] == 2027
    assert r.json()["cmg_estime_cents"] <= round(850 * 35 * 52.0 / 12.0)

    # Barème invalide ��€��€ 400
    r = client.put("/api/settings", headers=admin_headers, json={"cmg_bareme": {"plafond_horaire_cents": -5}})
    assert r.status_code == 400

def test_devis_settings_cmg_bareme(client, admin_headers):
    """Devis settings cmg bareme.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    st = client.get("/api/settings", headers=admin_headers).json()
    assert st["cmg_bareme"]["year"] == 2026
    assert st["cmg_bareme"]["plafond_horaire_cents"] == 809

    # Mise à jour du barème (nouvelle année)
    r = client.put("/api/settings", headers=admin_headers, json={
        "cmg_bareme": {"year": 2027, "plafond_horaire_cents": 850, "taux_effort": {"1": 0.0600}}
    })
    assert r.status_code == 200
    st = client.get("/api/settings", headers=admin_headers).json()
    assert st["cmg_bareme"]["year"] == 2027
    assert st["cmg_bareme"]["plafond_horaire_cents"] == 850
    assert st["cmg_bareme"]["taux_effort"]["1"] == 0.0600

    # Le calcul utilise le nouveau barème
    r = client.post("/api/devis/calcule", headers=admin_headers, json={
        "nb_heures_semaine": 35, "nb_jours_semaine": 5,
        "tarif_horaire_cents": 2000, "entretien_jour_cents": 0, "repas_jour_cents": 0,
        "revenu_caf_mensuel_cents": 300000, "nb_enfants_charge": 1,
    })
    assert r.json()["bareme_year"] == 2027
    assert r.json()["cmg_estime_cents"] <= round(850 * 35 * 52.0 / 12.0)

    # Barème invalide ��€��€ 400
    r = client.put("/api/settings", headers=admin_headers, json={"cmg_bareme": {"plafond_horaire_cents": -5}})
    assert r.status_code == 400

def test_devis_parent_forbidden(client, parent1_headers):
    """Devis parent forbidden.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    assert client.get("/api/devis", headers=parent1_headers).status_code == 403
    assert client.post("/api/devis/calcule", headers=parent1_headers, json={}).status_code == 403
    assert client.get("/api/settings", headers=parent1_headers).status_code == 403

def test_cmg_estimation_dossier(client, admin_headers, parent1_headers):
    """Cmg estimation dossier.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    fid = _family_id(client, admin_headers)

    # Revenus CAF renseignés sur la famille (nouveau champ du dossier)
    r = client.patch(f"/api/families/{fid}", headers=admin_headers, json={"revenus_caf_mensuel_cents": 300000})
    assert r.status_code == 200
    fam = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == fid)
    assert fam["revenus_caf_mensuel_cents"] == 300000

    r = client.get(f"/api/families/{fid}/cmg-estimation", headers=admin_headers)
    assert r.status_code == 200
    d = r.json()
    # Famille Martin : Léo accueilli 5 jours à 9h30 = 47,5 h/semaine
    assert d["hours_week"] == 47.5
    assert d["days_week"] == 5
    assert d["nb_enfants_charge"] == 1
    assert d["revenu_caf_mensuel_cents"] == 300000

    montant = d["montant_mensuel_cents"]
    attendu = round(d["hours_week"] * 52.0 / 12.0 * d["tarif_horaire_cents"]
                    + d["days_week"] * 52.0 / 12.0 * (d["entretien_jour_cents"] + d["repas_jour_cents"]))
    assert montant == attendu

    # Valeurs brutes identiques à celles du backend (pas les valeurs arrondies)
    montant_brut = d["hours_week"] * 52.0 / 12.0 * d["tarif_horaire_cents"] \
        + d["days_week"] * 52.0 / 12.0 * (d["entretien_jour_cents"] + d["repas_jour_cents"])
    heures_mensuelles_brutes = d["hours_week"] * 52.0 / 12.0
    # Léo né le 2024-05-12, âge moyen ~27 mois (< 36 ��€��€ taux à 0.75)
    today = datetime.date.today()
    age_mois = (today - datetime.date(2024, 5, 12)).days // 30
    cmg, part = _expected_cmg(montant_brut, heures_mensuelles_brutes, 300000, 1, dict(DEFAULT_CMG_BAREME),
                               age_mois_moyen=age_mois, nb_enfants_handicap=0)
    assert d["cmg_estime_cents"] == cmg
    assert d["participation_cents"] == part
    assert d["reste_a_charge_cents"] == montant - cmg

    # Famille sans revenus CAF : pas d'estimation CMG
    r = client.post("/api/families", headers=admin_headers, json={"name": "Famille Sans Revenu", "status": "draft"})
    assert r.status_code == 200
    fid2 = r.json()["family_id"]
    d2 = client.get(f"/api/families/{fid2}/cmg-estimation", headers=admin_headers).json()
    assert d2["cmg_estime_cents"] is None
    assert d2["reste_a_charge_cents"] is None

    # Sécurité : famille inconnue ��€��€ 404 ; parent ��€��€ 403
    assert client.get("/api/families/nope/cmg-estimation", headers=admin_headers).status_code == 404
    assert client.get(f"/api/families/{fid}/cmg-estimation", headers=parent1_headers).status_code == 403

def test_garde_alternee_divise_credit_impot(client, admin_headers):
    """Garde alternee divise credit impot.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    fam = client.post("/api/families", json={"name": "Famille Garde Alternee", "garde_alternée": True}, headers=admin_headers).json()
    fid = fam["family_id"]
    r = client.post("/api/devis/calcule", headers=admin_headers, json={
        "family_id": fid, "nb_heures_semaine": 20, "nb_jours_semaine": 4,
        "tarif_horaire_cents": 500, "entretien_jour_cents": 300, "repas_jour_cents": 200,
        "revenu_caf_mensuel_cents": 150000, "nb_enfants_charge": 1, "parent_isole": False, "garde_alternée": True
    })
    assert r.status_code == 200
    d = r.json()
    assert d["reste_a_charge_cents"] is not None
    expected_credit = round(d["reste_a_charge_cents"] * 0.5 / 2)
    assert d["credit_impot_cents"] == expected_credit

def test_cmg_cas_parent_isole_conforme_caf(client, admin_headers):
    """Cmg cas parent isole conforme caf.
    Aller sur Devis, creer un devis, remplir, cliquer Calculer puis Enregistrer."""

    """Cas réel (parent isolé, 4 j/sem, 6 ��€š�/h, 5 ��€š�/j entretien, 42 h/sem, 5,5 ��€š� repas/j,
    22 000 ��€š�/an, 1 enfant 1 an non handicapé) : le CMG doit suivre la formule CAF
    post-réforme et coller au simulateur officiel (~979 ��€š�), pas à 1188,90 ��€š�.

    Avant correction la participation était = revenu à taux (113 ��€š�, sans division par
    le coût horaire de référence), surévaluant le CMG. La formule retenue :
    reste_à_charge = CHG à (revenu à taux) / CHR, avec CHR assmat = 4,85 ��€š�/h.
    """
    d = client.post("/api/devis/calcule", headers=admin_headers, json={
        "nb_heures_semaine": 42, "nb_jours_semaine": 4,
        "tarif_horaire_cents": 600, "entretien_jour_cents": 500, "repas_jour_cents": 550,
        "revenu_caf_mensuel_cents": round(22000 * 100 / 12),  # 22 000 ��€š�/an ��€��€ mensuel en cents
        "nb_enfants_charge": 1,
        "enfant_naissance": "2025-05-01", "enfant_handicap": False, "parent_isole": True,
    }).json()

    # Cohérence interne avec la réimplémentation de référence (formule CAF).
    montant_brut = 42 * 52.0 / 12.0 * 600 + 4 * 52.0 / 12.0 * (500 + 550)
    heures_m = 42 * 52.0 / 12.0
    age_mois = (datetime.date.today() - datetime.date(2025, 5, 1)).days // 30
    cmg, part = _expected_cmg(montant_brut, heures_m, round(22000 * 100 / 12), 1,
                              dict(DEFAULT_CMG_BAREME), age_mois_moyen=age_mois, nb_enfants_handicap=0)
    assert d["cmg_estime_cents"] == cmg
    assert d["participation_cents"] == part

    # Ordre de grandeur conforme au simulateur CAF (~979 ��€š�), non plus 1188,90 ��€š�.
    assert 90000 <= d["cmg_estime_cents"] <= 100000
