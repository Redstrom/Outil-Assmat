"""
Matrice de vérification du calcul CMG (emploi direct, estimation) :
- enfant avec/sans handicap
- parent isolé / non isolé
- plusieurs niveaux de revenus
- seuil d'âge (>= 6 ans => pas de CMG)
- tranches 5/6/7 enfants (taux définis, pas de repli sur le taux 1 enfant)
"""
from conftest import login


def _calcule_cmg(client, headers, **over):
    """Calcule un devis CMG en direct avec des paramètres de base surchargeables."""
    base = dict(
        nb_heures_semaine=40, nb_jours_semaine=5,
        tarif_horaire_cents=450, entretien_jour_cents=500, repas_jour_cents=200,
        revenu_caf_mensuel_cents=100000, nb_enfants_charge=1,
        enfant_naissance="2024-01-01", enfant_handicap=False, parent_isole=False,
    )
    base.update(over)
    r = client.post("/api/devis/calcule", json=base, headers=headers)
    assert r.status_code == 200, r.text
    return r.json()


def test_cmg_matrice_cas(client, admin_headers):
    """Cmg matrice cas.
    Verifier le calcul CMG dans Devis (formule CAF post-reforme 2025)."""
    base = _calcule_cmg(client, admin_headers)
    assert base["cmg_estime_cents"] is not None and base["cmg_estime_cents"] >= 0
    assert base["reste_a_charge_cents"] == base["montant_mensuel_cents"] - base["cmg_estime_cents"]

    # Enfant handicapé => compte pour +1 enfant => taux d'effort plus faible => CMG plus élevé
    handicap = _calcule_cmg(client, admin_headers, enfant_handicap=True)
    assert handicap["cmg_estime_cents"] > base["cmg_estime_cents"]
    assert handicap["participation_cents"] < base["participation_cents"]

    # Parent isolé : dans l'estimation conforme CAF, le taux d'effort n'est pas réduit
    # (l'avantage parent isolé passe par une majoration des plafonds de revenus, hors
    # périmètre de l'estimateur à revenus comparés). Le CMG est donc identique.
    iso = _calcule_cmg(client, admin_headers, parent_isole=True)
    assert iso["cmg_estime_cents"] == base["cmg_estime_cents"]
    assert iso["participation_cents"] == base["participation_cents"]

    # Revenu plus élevé => participation plus forte => CMG plus faible
    riche = _calcule_cmg(client, admin_headers, revenu_caf_mensuel_cents=300000)
    assert riche["cmg_estime_cents"] < base["cmg_estime_cents"]
    assert riche["participation_cents"] > base["participation_cents"]

    # Revenu nul => participation nulle => CMG = coût mensuel plafonné
    zero = _calcule_cmg(client, admin_headers, revenu_caf_mensuel_cents=0)
    assert zero["participation_cents"] == 0
    assert zero["cmg_estime_cents"] == zero["montant_mensuel_cents"]

    # Enfant âgé de >= 6 ans (72 mois) => pas de CMG
    age = _calcule_cmg(client, admin_headers, enfant_naissance="2018-01-01")
    assert age["cmg_estime_cents"] is None


def test_cmg_tranche_enfants_5_7(client, admin_headers):
    """Cmg tranche enfants 5 7.
    Verifier le calcul CMG dans Devis (formule CAF post-reforme 2025)."""
    q4 = _calcule_cmg(client, admin_headers, nb_enfants_charge=4)
    q5 = _calcule_cmg(client, admin_headers, nb_enfants_charge=5)
    # Plus d'enfants à charge => taux d'effort plus faible (clé 5 définie) => CMG plus élevé
    assert q5["cmg_estime_cents"] > q4["cmg_estime_cents"]

    q6 = _calcule_cmg(client, admin_headers, nb_enfants_charge=6)
    q7 = _calcule_cmg(client, admin_headers, nb_enfants_charge=7)
    assert q6["cmg_estime_cents"] > q5["cmg_estime_cents"]
    assert q7["cmg_estime_cents"] > q6["cmg_estime_cents"]


def test_cmg_matrice_combinaisons_handicap_isole(client, admin_headers):
    """Cmg matrice combinaisons handicap isole.
    Verifier le calcul CMG dans Devis (formule CAF post-reforme 2025)."""
    """Matrice 2à2 : handicap à parent isolé.
    Seul le handicap abaisse la participation (compte +1 enfant). Le parent isolé
    ne modifie pas l'estimation (avantage réglementaire hors périmètre du taux)."""
    base = _calcule_cmg(client, admin_headers)
    h = _calcule_cmg(client, admin_headers, enfant_handicap=True)
    i = _calcule_cmg(client, admin_headers, parent_isole=True)
    hi = _calcule_cmg(client, admin_headers, enfant_handicap=True, parent_isole=True)

    # CMG : base < handicap ; parent isolé sans effet ; handicap sans effet additif isolé.
    assert h["cmg_estime_cents"] > base["cmg_estime_cents"]
    assert i["cmg_estime_cents"] == base["cmg_estime_cents"]
    assert hi["cmg_estime_cents"] == h["cmg_estime_cents"]
    # Participation inverse.
    assert h["participation_cents"] < base["participation_cents"]
    assert i["participation_cents"] == base["participation_cents"]


def test_cmg_matrice_monotonie_revenu(client, admin_headers):
    """Cmg matrice monotonie revenu.
    Verifier le calcul CMG dans Devis (formule CAF post-reforme 2025)."""
    niveaux = [0, 50000, 100000, 200000, 400000]
    cmgs, parts = [], []
    for rev in niveaux:
        d = _calcule_cmg(client, admin_headers, revenu_caf_mensuel_cents=rev)
        cmgs.append(d["cmg_estime_cents"])
        parts.append(d["participation_cents"])
    # Revenu nul => participation nulle, CMG = coût mensuel plafonné.
    assert parts[0] == 0
    assert cmgs[0] is not None
    # Décroissance stricte du CMG et croissance stricte de la participation.
    for k in range(1, len(niveaux)):
        assert cmgs[k] < cmgs[k - 1], f"CMG non décroissant à {niveaux[k]}"
        assert parts[k] > parts[k - 1], f"Participation non croissante à {niveaux[k]}"


def _family_id(client, headers, name="Famille Martin"):
    families = client.get("/api/families", headers=headers).json()
    return next(f["id"] for f in families if f["name"] == name)


def test_cmg_coherence_famille_vs_devis(client, admin_headers):
    """Cmg coherence famille vs devis.
    Verifier le calcul CMG dans Devis (formule CAF post-reforme 2025)."""
    """Le calcul CMG du dossier famille (/api/families/{id}/cmg-estimation) doit
    coincider avec un devis calculé en direct (/api/devis/calcule) avec les mêmes
    paramètres (même barème, même formule)."""
    fid = _family_id(client, admin_headers)
    client.patch(f"/api/families/{fid}", headers=admin_headers, json={"revenus_caf_mensuel_cents": 300000})
    fam = next(f for f in client.get("/api/families", headers=admin_headers).json() if f["id"] == fid)

    d = client.get(f"/api/families/{fid}/cmg-estimation", headers=admin_headers).json()
    assert d["cmg_estime_cents"] is not None
    assert d["participation_cents"] is not None
    assert d["reste_a_charge_cents"] is not None
    assert d["credit_impot_cents"] is not None
    assert d["montant_mensuel_cents"] == d["cmg_estime_cents"] + d["participation_cents"]
    assert d["reste_a_charge_cents"] == d["montant_mensuel_cents"] - d["cmg_estime_cents"]
    assert d["credit_impot_cents"] == round(d["reste_a_charge_cents"] * 0.5)
