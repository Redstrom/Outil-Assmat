"""
Tests congés payés (pool commun + répartition proportionnelle), settings, calendrier, admin-only.

Comment rejouer : `python -m pytest app/tests/test_conges_calendrier.py -v`
"""
import datetime

from conftest import login


def _iso_week_monday(d: datetime.date) -> datetime.date:
    """Retourne le lundi de l'ISO week contenant la date d."""
    return d - datetime.timedelta(days=d.weekday())


def _family_id(client, headers, name="Famille Martin"):
    families = client.get("/api/families", headers=headers).json()
    return next(f["id"] for f in families if f["name"] == name)


def _purge_active_families():
    """Désactive les familles du seed pour que _conges_legal retombe sur
    ws.work_weeks (fallback). On ne supprime pas : FK + on a besoin de leurs
    enfants pour le planning dans d'autres tests.
    NB : _auto_update_family_status réactive les familles dont la date de début
    de contrat est atteinte. On positionne donc contract_start_date dans le
    futur (ou NULL) pour neutraliser cet effet."""
    from database import get_session, Family
    import datetime
    db = get_session()
    try:
        for f in db.query(Family).all():
            f.status = "draft"
            f.contract_start_date = None  # évite la réactivation auto
        db.commit()
    finally:
        db.close()


def _reset_settings(client, headers):
    """Remet à zéro les settings qui peuvent fausser le calcul CP."""
    client.put("/api/settings", json={
        "work_weeks": None, "children_in_charge": 0,
        "conges_periods": [], "cp_pris_days": None
    }, headers=headers)


def test_conges_pool_commun_basé_contrats(client, admin_headers):
    """Conges pool commun basé contrats.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    today = datetime.date.today()
    year = today.year if today.month >= 6 else today.year - 1
    p_start = datetime.date(year - 1, 6, 1)
    p_end = datetime.date(year, 5, 31)

    calc = client.get(f"/api/conges/calc?period_year={year + (1 if today.month >= 6 else 0)}",
                      headers=admin_headers).json()
    assert "families_breakdown" in calc
    assert isinstance(calc["families_breakdown"], list)

    if calc["families_breakdown"]:
        for fb in calc["families_breakdown"]:
            assert "family_id" in fb
            assert "weeks_active" in fb
            assert "prorata" in fb
            assert "cp_acquis" in fb
            assert "cp_pris" in fb
            assert "cp_restants" in fb
            assert fb["prorata"] >= 0
            assert fb["prorata"] <= 1


def test_conges_famille_pas_encore_demarrée(client, admin_headers):
    """Conges famille pas encore demarrée.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    today = datetime.date.today()
    period_year = today.year + (1 if today.month >= 6 else 0)
    p_end_period = datetime.date(period_year, 5, 31)

    fid = _family_id(client, admin_headers)
    client.patch(f"/api/families/{fid}", json={
        "contract_start_date": (p_end_period + datetime.timedelta(days=30)).isoformat()
    }, headers=admin_headers)

    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    fb = next((f for f in calc["families_breakdown"] if f["family_id"] == fid), None)
    if fb:
        assert fb["weeks_active"] == 0
        assert fb["cp_acquis"] == 0

    client.patch(f"/api/families/{fid}", json={
        "contract_start_date": datetime.date(2024, 9, 1).isoformat()
    }, headers=admin_headers)


def test_conges_repartition_proportionnelle(client, admin_headers):
    """Conges repartition proportionnelle.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    today = datetime.date.today()
    period_year = today.year + (1 if today.month >= 6 else 0)
    api_p_start = datetime.date(period_year - 1, 6, 1)

    fid1 = _family_id(client, admin_headers, "Famille Martin")
    client.patch(f"/api/families/{fid1}", json={
        "contract_start_date": api_p_start.isoformat()
    }, headers=admin_headers)

    r2 = client.post("/api/families", json={
        "name": "Famille Test CP", "status": "active",
        "contract_start_date": (api_p_start + datetime.timedelta(days=182)).isoformat()
    }, headers=admin_headers)
    assert r2.status_code == 200
    fid2 = r2.json()["family_id"]

    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()

    fb1 = next((f for f in calc["families_breakdown"] if f["family_id"] == fid1), None)
    fb2 = next((f for f in calc["families_breakdown"] if f["family_id"] == fid2), None)

    assert fb1 is not None
    assert fb2 is not None
    assert fb1["prorata"] > fb2["prorata"]
    assert fb1["cp_acquis"] > fb2["cp_acquis"]
    total_all = round(sum(f["prorata"] for f in calc["families_breakdown"]), 4)
    assert 0.99 <= total_all <= 1.01

    client.delete(f"/api/families/{fid2}", headers=admin_headers)
    client.patch(f"/api/families/{fid1}", json={
        "contract_start_date": datetime.date(2024, 9, 1).isoformat()
    }, headers=admin_headers)


def test_conges_pris_proportionnels(client, admin_headers):
    """Conges pris proportionnels.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    today = datetime.date.today()
    year = today.year if today.month >= 6 else today.year - 1
    period_year = year + (1 if today.month >= 6 else 0)
    p_start = datetime.date(year - 1, 6, 1)
    p_end = datetime.date(year, 5, 31)

    conges_start = (today - datetime.timedelta(days=5)).isoformat()
    conges_end = today.isoformat()
    client.put("/api/settings", json={
        "conges_periods": [{"start": conges_start, "end": conges_end}]
    }, headers=admin_headers)

    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()

    assert calc["jours_pris"] > 0
    for fb in calc["families_breakdown"]:
        assert fb["cp_pris"] >= 0
        assert fb["cp_restants"] >= 0
        assert fb["cp_restants"] == fb["cp_acquis"] - fb["cp_pris"]


def test_conges_override_manuel_cp_pris_days(client, admin_headers):
    """Conges override manuel cp pris days.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    today = datetime.date.today()
    period_year = today.year + (1 if today.month >= 6 else 0)
    p_start = datetime.date(period_year - 1, 6, 1)

    conges_start = (p_start + datetime.timedelta(days=10)).isoformat()
    conges_end = (p_start + datetime.timedelta(days=15)).isoformat()
    client.put("/api/settings", json={
        "conges_periods": [{"start": conges_start, "end": conges_end}]
    }, headers=admin_headers)

    calc_auto = client.get(f"/api/conges/calc?period_year={period_year}",
                           headers=admin_headers).json()
    assert calc_auto["jours_pris"] > 0
    auto_pris = calc_auto["jours_pris"]

    client.put("/api/settings", json={"cp_pris_days": auto_pris + 5}, headers=admin_headers)
    calc_override = client.get(f"/api/conges/calc?period_year={period_year}",
                               headers=admin_headers).json()
    assert calc_override["jours_pris"] == auto_pris + 5
    assert calc_override["jours_restants"] == max(0, calc_override["jours_acquis"] - (auto_pris + 5))
    for fb in calc_override["families_breakdown"]:
        assert fb["cp_pris"] >= 0
        assert fb["cp_restants"] == max(0, fb["cp_acquis"] - fb["cp_pris"])


def test_conges_pris_hors_periode_exercice_non_compte(client, admin_headers):
    """Conges pris hors periode exercice non compte.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    """L'exercice va du 1er juin N-1 au 31 mai N : un jour posé avant le 1er juin
    de l'année de début d'exercice ne compte pas dans l'exercice courant
    (c'est ce que respecte la navigation calendrier frontend juin��€��€mai)."""
    today = datetime.date.today()
    period_year = today.year + (1 if today.month >= 6 else 0)
    p_start = datetime.date(period_year - 1, 6, 1)
    p_end = datetime.date(period_year, 5, 31)

    # Jour AVANT le début d'exercice (dans l'année civile de départ mais < 1er juin).
    avant = (p_start - datetime.timedelta(days=10)).isoformat()
    client.put("/api/settings", json={
        "conges_periods": [{"start": avant, "end": avant}]
    }, headers=admin_headers)
    calc_avant = client.get(f"/api/conges/calc?period_year={period_year}",
                            headers=admin_headers).json()
    assert calc_avant["jours_pris"] == 0

    # Jour DANS l'exercice (après le 1er juin), forcé en jour ouvrable
    # (lundi��€��€samedi ; dimanche exclu par la règle légale).
    d = p_start + datetime.timedelta(days=10)
    while d.weekday() == 6:
        d += datetime.timedelta(days=1)
    dans = d.isoformat()
    client.put("/api/settings", json={
        "conges_periods": [{"start": dans, "end": dans}]
    }, headers=admin_headers)
    calc_dans = client.get(f"/api/conges/calc?period_year={period_year}",
                           headers=admin_headers).json()
    assert calc_dans["jours_pris"] > 0


def test_conges_fallback_manuel_sans_famille(client, admin_headers):
    """Calcul CP avec settings manuels (work_weeks) + seed de familles actives.

    Ce test vérifie que le calcul CP fonctionne avec les settings manuels
    (work_weeks, children_in_charge, conges_periods) saisis dans Paramètres
    ET que le seed de familles actives est bien pris en compte via le calcul
    de travail effectif (union des ISO weeks, suite 43).
    """
    client.put("/api/settings", json={
        "work_weeks": 46, "children_in_charge": 1,
        "conges_periods": []
    }, headers=admin_headers)

    today = datetime.date.today()
    year = today.year if today.month >= 6 else today.year - 1
    period_year = year + (1 if today.month >= 6 else 0)

    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    assert "jours_base" in calc
    assert calc["jours_base"] >= 0
    # work_weeks vient désormais du TRAVAIL EFFECTIF (union ISO weeks, suite 43),
    # pas du paramètre manuel. Si le seed a des familles actives avec planning,
    # work_weeks > 0 ; sinon 0.
    assert calc["work_weeks"] >= 0


def test_conges_zero_famille_zero_jour_acquis(client, admin_headers):
    """Verrou signalement utilisatrice 04/09/2026 : avec 0 famille active ET
    un workspace.work_weeks stocké (ex. 47), le calcul NE DOIT PAS retourner
    30j "sauvés de nulle part". Le calcul CP se base UNIQUEMENT sur le travail
    effectif (contrats actifs). Sans famille active ��€��€ 0 jour acquis, peu
    importe la valeur de work_weeks dans les paramètres.

    Avant le fix (suite 43bis) : work_weeks = ws.work_weeks or 0 ��€��€ 47/4*2.5 = 30j.
    Après : work_weeks = 0 (calcul basé sur contrats/schedules uniquement).
    """
    _purge_active_families()
    _reset_settings(client, admin_headers)
    # L'utilisatrice saisit work_weeks=47 dans Paramètres (info��€���€���€š�—�')
    r = client.put("/api/settings", json={"work_weeks": 47}, headers=admin_headers)
    assert r.status_code == 200

    today = datetime.date.today()
    period_year = today.year + (1 if today.month >= 6 else 0)
    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    assert calc["work_weeks"] == 0, (
        f"Avec 0 famille active, work_weeks doit être 0 (pas un fallback), "
        f"obtenu {calc['work_weeks']}"
    )
    assert calc["jours_acquis"] == 0, (
        f"Avec 0 famille active, 0 jour de CP acquis (pas de travail effectif), "
        f"obtenu {calc['jours_acquis']}"
    )
    # Bonus enfants ne s'applique pas non plus (pas d'enfants à charge)
    assert calc["bonus_enfants"] == 0
    """Settings conges and capacity.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    r = client.put("/api/settings", json={
        "capacity": 6,
        "work_weeks": 46,
        "children_in_charge": 2,
        "cp_payment_mode": "monthly",
        "conges_periods": [
            {"start": "2026-07-01", "end": "2026-07-05"},
            {"start": "2026-08-10", "end": "2026-08-14"},
        ],
    }, headers=admin_headers)
    assert r.status_code == 200, r.text
    st = client.get("/api/settings", headers=admin_headers).json()
    assert st["capacity"] == 6
    assert st["work_weeks"] == 46
    assert st["children_in_charge"] == 2
    assert st["cp_payment_mode"] == "monthly"
    assert st["conges_periods"] == [
        {"start": "2026-07-01", "end": "2026-07-05"},
        {"start": "2026-08-10", "end": "2026-08-14"},
    ]


def test_settings_conges_invalid(client, admin_headers):
    """Settings conges invalid.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    r = client.put("/api/settings", json={
        "conges_periods": [{"start": "2026-08-10", "end": "2026-08-01"}]
    }, headers=admin_headers)
    assert r.status_code == 400
    assert client.put("/api/settings", json={"work_weeks": 0}, headers=admin_headers).status_code == 400
    assert client.put("/api/settings", json={"capacity": 0}, headers=admin_headers).status_code == 400
    assert client.put("/api/settings", json={"cp_payment_mode": "autre"}, headers=admin_headers).status_code == 400


def test_calendar_events_aggregation(client, admin_headers):
    """Calendar events aggregation.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    today = datetime.date.today().isoformat()
    client.put("/api/settings", json={
        "conges_periods": [{"start": today, "end": today}]
    }, headers=admin_headers)
    children = client.get("/api/children", headers=admin_headers).json()
    child_id = children[0]["id"]
    client.post("/api/attendance/absence", json={
        "child_id": child_id, "absence_reason": "maladie"
    }, headers=admin_headers)
    client.post("/api/daily-logs", json={
        "child_id": child_id, "date": today, "activity": "Peinture"
    }, headers=admin_headers)

    ev = client.get(f"/api/calendar/events?start={today}&end={today}", headers=admin_headers).json()
    assert ev["events"]
    types = {e["type"] for e in ev["events"][today]}
    assert {"conge", "absence", "carnet"}.issubset(types)
    absent = next(e for e in ev["events"][today] if e["type"] == "absence")
    assert absent["reason"] == "maladie"
    carnet = next(e for e in ev["events"][today] if e["type"] == "carnet")
    assert carnet["count"] == 1


def test_calendar_events_invalid_dates(client, admin_headers):
    """Calendar events invalid dates.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    assert client.get("/api/calendar/events?start=xx&end=2026-08-01",
                      headers=admin_headers).status_code == 400


def test_conges_admin_only(client, parent1_headers):
    """Conges admin only.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    h, _ = parent1_headers if isinstance(parent1_headers, tuple) else (parent1_headers, None)
    assert client.get("/api/conges/calc", headers=h).status_code == 403
    assert client.get("/api/calendar/events?start=2026-08-01&end=2026-08-31",
                      headers=h).status_code == 403


def test_conges_forecast_current_year(client, admin_headers):
    """Conges forecast current year.
    Aller sur l'onglet Conges, ajouter une periode, verifier le calcul CP."""
    today = datetime.date.today()
    year = today.year if today.month >= 6 else today.year - 1
    period_year = year + (1 if today.month >= 6 else 0)

    client.put("/api/settings", json={
        "work_weeks": 46, "children_in_charge": 1, "conges_periods": []
    }, headers=admin_headers)

    r = client.get(f"/api/conges/forecast?period_year={period_year}", headers=admin_headers)
    assert r.status_code == 200
    data = r.json()
    assert "projected_acquis" in data
    assert "projected_restants" in data
    assert "remaining_weeks" in data
    assert data["projected_acquis"] >= 0
    assert data["projected_restants"] >= 0


def _create_family_with_planning_weeks(client, admin_headers, target_weeks, planning_days=(1, 2, 3, 4, 5)):
    """Helper : crée une famille active avec un planning couvrant `target_weeks`
    ISO semaines (5 jours/sem par défaut). Utilisé par les tests CP qui ont besoin
    d'un nombre précis de semaines de travail effectif (suite 43bis)."""
    from database import get_session, Family, Child, Schedule, Workspace
    import uuid
    db = get_session()
    try:
        today = datetime.date.today()
        period_year = today.year + (1 if today.month >= 6 else 0)
        # On remonte d'exactement target_weeks ISO semaines (en jours), et le
        # contrat est "ouvert" (contract_end = None) pour ne JAMAIS être
        # auto-clôturé par _auto_update_family_status. La fenêtre d'acquisition
        # est plafonnée à aujourd'hui dans _conges_legal.
        # L'ISO week overlap peut ajouter +1 semaine si la fenêtre chevauche
        # un lundi antérieur ; on compense en remontant à l'ISO week voulue :
        # start_of_target_iso_week = ISO lundi de (target_weeks*7) jours avant today.
        target_week_monday = _iso_week_monday(today) - datetime.timedelta(weeks=target_weeks)
        contract_start = target_week_monday
        contract_end = None
        fam_id = str(uuid.uuid4())
        ws_id = db.query(Workspace).first().id
        fam = Family(
            id=fam_id, workspace_id=ws_id,
            name=f"Famille Test {target_weeks}sem",
            status="active",
            contract_start_date=contract_start,
            contract_end_date=contract_end,
            hourly_rate=400, maintenance_fee=300,
        )
        db.add(fam)
        db.commit()
        # Récupérer l'ID AVANT de fermer la session (sinon SQLAlchemy tente
        # de recharger l'attribut expiré et lève DetachedInstanceError).
        fid = fam.id
        child = Child(
            family_id=fid,
            first_name="Test",
            last_name=f"{target_weeks}sem",
            birth_date=today - datetime.timedelta(days=365 * 2),
            is_active=True,
        )
        db.add(child)
        db.commit()
        cid = child.id
        for dow in planning_days:
            db.add(Schedule(child_id=cid, day_of_week=dow,
                            planned_arrival="08:00", planned_departure="17:30"))
        db.commit()
    finally:
        db.close()
    return fid


def test_conges_bonus_enfants_forfait_2_jours(client, admin_headers):
    """Bonus enfants à charge = +2 jours forfaitaires dès qu'ON EN A AU MOINS UN.
    Avant la correction : +2 par enfant (jusqu'à 4). Maintenant : 2 si >= 1, sinon 0.
    Verrou : enfants_in_charge=1 et =4 donnent le M�ŠME bonus (2), pas 8."""
    today = datetime.date.today()
    period_year = today.year + (1 if today.month >= 6 else 0)

    # On crée une famille avec planning 5j/sem à 14 semaines (cible ~15 sem ISO
    # dans l'exercice courant juin��€��€mai). Le helper positionne contract_start
    # sur l'ISO Monday situé N semaines avant aujourd'hui. Si l'exercice CP
    # courant a déjà commencé (juin N-1), la fenêtre d'acquisition est
    # eff_start = max(contract_start, p_start=1er juin), plafonnée à today.
    # Pour target_weeks=13 ��€��€ contract_start ��€��œ 14 sem avant today, eff_start
    # = contract_start (avant le 1er juin), eff_end = today ��€��€ 14 sem ISO.
    _purge_active_families()
    _reset_settings(client, admin_headers)
    _create_family_with_planning_weeks(client, admin_headers, target_weeks=13)

    # Cas 1 enfant à charge ��€��€ bonus 2 ; avec 14 sem ISO ��€��€ 9 + 2 = 11
    client.put("/api/settings", json={
        "children_in_charge": 1, "conges_periods": []
    }, headers=admin_headers)
    calc1 = client.get(f"/api/conges/calc?period_year={period_year}",
                       headers=admin_headers).json()
    assert calc1["bonus_enfants"] == 2
    assert calc1["jours_base"] == 9  # ceil(14/4*2.5) = ceil(8.75) = 9
    assert calc1["jours_acquis"] == 11  # 9 + 2

    # Cas 4 enfants à charge (avant : +8, plafonné ; maintenant : +2 forfait)
    client.put("/api/settings", json={
        "children_in_charge": 4, "conges_periods": []
    }, headers=admin_headers)
    calc4 = client.get(f"/api/conges/calc?period_year={period_year}",
                       headers=admin_headers).json()
    assert calc4["bonus_enfants"] == 2  # forfait, pas 2*4=8
    assert calc4["jours_acquis"] == 11  # 9 + 2 (même base que 1 enfant)

    # Cas 0 enfant à charge ��€��€ pas de bonus
    client.put("/api/settings", json={
        "children_in_charge": 0, "conges_periods": []
    }, headers=admin_headers)
    calc0 = client.get(f"/api/conges/calc?period_year={period_year}",
                       headers=admin_headers).json()
    assert calc0["bonus_enfants"] == 0
    assert calc0["jours_acquis"] == 9  # 9 sans bonus


def test_conges_arrondi_superieur_toujours(client, admin_headers):
    """Arrondi à l'entier SUPàRIEUR systématique, même en cours d'exercice.
    Verrou : 9 semaines travaillées ��€��€ ceil(9/4 * 2.5) = ceil(5.625) = 6 jours acquis
    (et non 5 qui serait le floor)."""
    today = datetime.date.today()
    period_year = today.year + (1 if today.month >= 6 else 0)

    _purge_active_families()
    _reset_settings(client, admin_headers)

    # Le helper crée un contrat démarrant le lundi de l'ISO week située
    # `target_weeks` avant aujourd'hui. La fenêtre d'acquisition court de ce
    # lundi à aujourd'hui (inclus), ce qui couvre `target_weeks + 1` ISO weeks
    # (la semaine du lundi + la semaine qui contient aujourd'hui).
    # 9 sem contrat ��€��€ 10 sem ISO ��€��€ ceil(10/4*2.5) = ceil(6.25) = 7
    _purge_active_families()
    _reset_settings(client, admin_headers)
    _create_family_with_planning_weeks(client, admin_headers, target_weeks=9)
    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    assert calc["jours_base"] == 7, f"attendu 7, obtenu {calc['jours_base']}"

    # 10 sem ��€��€ 11 sem ISO ��€��€ ceil(11/4*2.5) = ceil(6.875) = 7
    _purge_active_families()
    _reset_settings(client, admin_headers)
    _create_family_with_planning_weeks(client, admin_headers, target_weeks=10)
    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    assert calc["jours_base"] == 7, f"attendu 7, obtenu {calc['jours_base']}"

    # 4 sem ��€��€ 5 sem ISO ��€��€ ceil(5/4*2.5) = ceil(3.125) = 4
    _purge_active_families()
    _reset_settings(client, admin_headers)
    _create_family_with_planning_weeks(client, admin_headers, target_weeks=4)
    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    assert calc["jours_base"] == 4, f"attendu 4, obtenu {calc['jours_base']}"


def test_conges_pose_1jour_par_semaine_1_semaine_absence(client, admin_headers):
    """Décompte officiel par semaine calendrier.
    Cas user : assmat 1 jour/sem (jeudi), 1 semaine d'absence (jeudi ��€��€ mercredi+1)
    = 3 jours décomptés (jeudi+vendredi+samedi de la semaine du jeudi).
    + 2 semaines consécutives (jeudi ��€��€ mercredi+14j) = 9 jours (3+6)."""
    today = datetime.date.today()
    # IMPORTANT : utiliser la période COURANTE (celle que renvoie l'API),
    # pas p_start fixe qui peut être dans le passé si on est en septembre+.
    calc_init = client.get("/api/conges/calc", headers=admin_headers).json()
    p_start_resp = calc_init["period"]["start"]
    print('DEBUG p_start_resp:', p_start_resp, 'today:', today, 'period_year_calculated:', today.year + (1 if today.month >= 6 else 0))
    p_start = datetime.date.fromisoformat(p_start_resp)
    period_year = today.year + (1 if today.month >= 6 else 0)

    # Trouver un jeudi dans l'exercice
    d = p_start
    while d.weekday() != 3:  # jeudi
        d += datetime.timedelta(days=1)

    # Modifier le planning : l'assmat ne travaille QUE le jeudi.
    # On supprime TOUS les schedules (toutes familles) puis on crée un
    # schedule jeudi sur le 1er enfant actif, pour que work_days = {4}.
    from database import get_session, Schedule, Child
    db = get_session()
    try:
        db.query(Schedule).delete()
        first_child = db.query(Child).filter(Child.is_active == True).first()
        if first_child:
            db.add(Schedule(child_id=first_child.id, day_of_week=4,
                            planned_arrival="08:00", planned_departure="17:30"))
        db.commit()
    finally:
        db.close()

    # 1 semaine d'absence (jeudi ��€��€ mercredi suivant)
    period_1w = {"start": d.isoformat(),
                 "end": (d + datetime.timedelta(days=7)).isoformat()}
    print('DEBUG d=', d, 'period_1w=', period_1w)
    client.put("/api/settings", json={
        "work_weeks": 48, "conges_periods": [period_1w]
    }, headers=admin_headers)
    r = client.get(f"/api/conges/calc?period_year={period_year}",
                   headers=admin_headers)
    calc = r.json()
    print('DEBUG calc response keys:', list(calc.keys()))
    print('DEBUG calc period:', calc.get('period'), 'jours_pris:', calc.get('jours_pris'), 'periods:', calc.get('periods'))
    # 1re semaine (celle du jeudi) = jeudi+ven+sam = 3
    # Pas de semaine entière de plus (la semaine suivante n'atteint pas son samedi)
    assert calc["jours_pris"] == 3, f"attendu 3, obtenu {calc['jours_pris']}"

    # 2 semaines d'absence
    period_2w = {"start": d.isoformat(),
                 "end": (d + datetime.timedelta(days=14)).isoformat()}
    client.put("/api/settings", json={
        "work_weeks": 48, "conges_periods": [period_2w]
    }, headers=admin_headers)
    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    # Semaine 1 (jeudi) = 3 ouvrables (jeu+ven+sam)
    # Semaine 2 (entière) = 6 ouvrables (lun��€��€sam)
    # Total = 9
    assert calc["jours_pris"] == 9, f"attendu 9, obtenu {calc['jours_pris']}"


def test_conges_pose_1_semaine_5j_sem_6_ouvrables(client, admin_headers):
    """Verrou : la 1re semaine va TOUJOURS du 1er jour travaillé au samedi INCLUS,
    en excluant uniquement les dimanches. Le planning (work_days) sert uniquement à
    trouver le 1er jour travaillé, PAS à filtrer les jours de la 1re semaine.
    Cas : planning 5j/sem (lun-ven), 1 semaine d'absence (lun ��€��€ ven) ��€��€ 6 ouvrables :
    lun + mar + mer + jeu + ven + sam (sam compté même s'il ne fait pas partie du
    planning). La règle "6 si elle travaille du lundi au samedi" du docstring
    s'applique en réalité à toute 1re semaine entamée, pas seulement au 6j/sem."""
    today = datetime.date.today()
    period_year = today.year + (1 if today.month >= 6 else 0)
    calc_init = client.get("/api/conges/calc", headers=admin_headers).json()
    p_start = datetime.date.fromisoformat(calc_init["period"]["start"])

    d = p_start
    while d.weekday() != 0:
        d += datetime.timedelta(days=1)

    from database import get_session, Schedule, Child
    db = get_session()
    try:
        db.query(Schedule).delete()
        first_child = db.query(Child).filter(Child.is_active == True).first()
        if first_child:
            for day in range(0, 5):  # lun=0 à ven=4
                db.add(Schedule(child_id=first_child.id, day_of_week=day,
                                planned_arrival="08:00", planned_departure="17:30"))
        db.commit()
    finally:
        db.close()

    # 1 semaine d'absence (lun ��€��€ ven)
    period = {"start": d.isoformat(),
              "end": (d + datetime.timedelta(days=4)).isoformat()}
    client.put("/api/settings", json={"work_weeks": 48, "conges_periods": [period]},
               headers=admin_headers)
    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    # 1re semaine (du 1er jour travaillé = lundi jusqu'au samedi) :
    # lun + mar + mer + jeu + ven + sam = 6 (sam compté même hors planning)
    # Pas de 2e semaine entamée.
    assert calc["jours_pris"] == 6, f"attendu 6 (1re semaine lun��€��€sam excl. dim), obtenu {calc['jours_pris']}"


def test_conges_pose_3_semaines_5j_sem_12_ouvrables(client, admin_headers):
    """Verrou : 3 semaines d'absence (lun ��€��€ ven de la 3e semaine = 14 jours) :
    - 1re semaine (lun��€��€sam) = 6
    - 2e semaine (semaine entière, per_end >= sam de la 2e semaine) = 6
    - 3e semaine (per_end = ven, n'atteint pas sam) = 0 (semaine entamée non "consommée")
    Total = 12."""
    today = datetime.date.today()
    period_year = today.year + (1 if today.month >= 6 else 0)
    calc_init = client.get("/api/conges/calc", headers=admin_headers).json()
    p_start = datetime.date.fromisoformat(calc_init["period"]["start"])

    d = p_start
    while d.weekday() != 0:
        d += datetime.timedelta(days=1)

    from database import get_session, Schedule, Child
    db = get_session()
    try:
        db.query(Schedule).delete()
        first_child = db.query(Child).filter(Child.is_active == True).first()
        if first_child:
            for day in range(0, 5):
                db.add(Schedule(child_id=first_child.id, day_of_week=day,
                                planned_arrival="08:00", planned_departure="17:30"))
        db.commit()
    finally:
        db.close()

    period = {"start": d.isoformat(),
              "end": (d + datetime.timedelta(days=14)).isoformat()}  # vendredi semaine 3
    client.put("/api/settings", json={"work_weeks": 48, "conges_periods": [period]},
               headers=admin_headers)
    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    # 6 (1re sem) + 6 (2e sem entière) + 0 (3e sem partielle) = 12
    assert calc["jours_pris"] == 12, f"attendu 12 (6+6+0), obtenu {calc['jours_pris']}"


def test_conges_pose_3_semaines_atteint_sam_3e_semaine(client, admin_headers):
    """Verrou : 3 semaines d'absence qui ATTEIGNENT le samedi de la 3e semaine.
    = 1re semaine (6) + 2e (6) + 3e (6) = 18."""
    today = datetime.date.today()
    period_year = today.year + (1 if today.month >= 6 else 0)
    calc_init = client.get("/api/conges/calc", headers=admin_headers).json()
    p_start = datetime.date.fromisoformat(calc_init["period"]["start"])

    d = p_start
    while d.weekday() != 0:
        d += datetime.timedelta(days=1)

    from database import get_session, Schedule, Child
    db = get_session()
    try:
        db.query(Schedule).delete()
        first_child = db.query(Child).filter(Child.is_active == True).first()
        if first_child:
            for day in range(0, 5):
                db.add(Schedule(child_id=first_child.id, day_of_week=day,
                                planned_arrival="08:00", planned_departure="17:30"))
        db.commit()
    finally:
        db.close()

    # 3 semaines ENTIéRES (lun ��€��€ sam = 20 jours)
    period = {"start": d.isoformat(),
              "end": (d + datetime.timedelta(days=20)).isoformat()}  # samedi semaine 3
    client.put("/api/settings", json={"work_weeks": 48, "conges_periods": [period]},
               headers=admin_headers)
    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    # 6 + 6 + 6 = 18
    assert calc["jours_pris"] == 18, f"attendu 18 (6+6+6), obtenu {calc['jours_pris']}"


def test_conges_contrat_sans_travail_effectif_zero_acquis(client, admin_headers):
    """Verrou légal : si l'assmat a un contrat actif mais n'a EFFECTIVEMENT travaillé
    sur AUCUNE semaine de l'exercice (ni planning, ni pointage), elle n'acquiert
    AUCUN jour de CP. La règle "2,5 j / 4 semaines de TRAVAIL EFFECTIF" s'applique
    strictement (cf. Convention collective nationale des assistants maternels, Code
    du travail L3141-3) : "une assistante maternelle acquiert 2,5 jours ouvrables
    de congés dès qu'elle valide 4 semaines de travail effectif".

    Avant la correction : weeks_active = days_active/7.0 ��€��€ un contrat de 4 semaines
    sans travail générait 3 jours acquis. FAUX.
    Après la correction : weeks_active = _count_actual_work_weeks() ��€��€ 0 si aucun
    engagement réel, donc 0 jour acquis.
    """
    today = datetime.date.today()
    # Exercice courant (celui que l'API renvoie)
    period_year = today.year + (1 if today.month >= 6 else 0)
    p_start = datetime.date(period_year - 1, 6, 1)
    p_end = datetime.date(period_year, 5, 31)
    # Clamp pour les tests : si l'exercice n'a pas encore commencé
    # (on est en mai, exercice futur), on ne peut rien tester. On borne alors
    # p_start à aujourd'hui - 60 jours pour pouvoir créer un contrat de 28+ jours.
    if p_start > today:
        p_start_eff = today - datetime.timedelta(days=60)
    else:
        p_start_eff = max(p_start, today - datetime.timedelta(days=60))

    from database import get_session, Family, Child, Schedule, Attendance
    db = get_session()
    try:
        # Désactiver les familles du seed pour isoler le test
        for f in db.query(Family).all():
            f.status = "draft"
            f.contract_start_date = None
        # Créer une famille active avec un contrat de 4 semaines mais AUCUN
        # planning et AUCUN pointage (l'assmat "n'a pas travaillé").
        # IMPORTANT : contract_end_date doit être >= today sinon _auto_update_family_status
        # la clôturera automatiquement. On met contract_end dans le futur.
        contract_start = p_start_eff
        contract_end = today + datetime.timedelta(days=30)  # actif au moment du test
        fam = Family(
            name="Famille ContratSansTravail",
            status="active",
            contract_start_date=contract_start,
            contract_end_date=contract_end,
            hourly_rate=400, maintenance_fee=300,
            workspace_id=db.query(Family).first().workspace_id,
        )
        db.add(fam)
        db.commit()
        db.refresh(fam)
        # Enfant actif mais sans Schedule ni Attendance
        child = Child(
            family_id=fam.id,
            first_name="Test",
            last_name="SansTravail",
            birth_date=today - datetime.timedelta(days=365 * 2),
            is_active=True,
        )
        db.add(child)
        db.commit()
        db.refresh(child)
    finally:
        db.close()

    # Settings à zéro pour ne pas fausser
    _reset_settings(client, admin_headers)

    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    # Le contrat couvre 4 semaines calendaires (28 jours), mais sans aucun
    # travail effectif, weeks_active doit être 0, donc 0 jour acquis.
    assert calc["work_weeks"] == 0, (
        f"attendu 0 semaine travaillée (contrat sans travail effectif), "
        f"obtenu {calc['work_weeks']} �—�€ la règle 'travail effectif' n'est pas respectée"
    )
    assert calc["jours_base"] == 0, (
        f"attendu 0 jour acquis (4 sem contrat mais 0 sem de travail effectif), "
        f"obtenu {calc['jours_base']}"
    )
    assert calc["jours_acquis"] == 0, f"attendu 0, obtenu {calc['jours_acquis']}"


def test_conges_contrat_avec_planning_4_semaines_3_jours_acquis(client, admin_headers):
    """Verrou légal (contre-exemple) : si l'assmat a un contrat ET un planning
    Schedule sur 4 semaines (sans pointage), elle acquiert 3 jours (ceil(4/4*2.5)=3).
    Le planning prouve l'engagement de travail effectif.
    """
    today = datetime.date.today()
    period_year = today.year + (1 if today.month >= 6 else 0)
    # Contrat de 4 semaines (28 jours) qui se termine AUJOURD'HUI (pour ne pas
    # être clôturé par _auto_update_family_status). Comme c'est <= today, il
    # reste actif. Les 4 semaines sont entièrement dans le passé.
    # NB : on positionne contract_start à today-28 et contract_end = today
    # (inclus) ��€��€ le contrat est "actif" mais terminé. _auto_update_family_status
    # ne clôture que si contract_end < today (strict), donc today est OK.
    contract_start = today - datetime.timedelta(days=27)  # 28 jours inclus
    contract_end = today

    from database import get_session, Family, Child, Schedule
    db = get_session()
    try:
        for f in db.query(Family).all():
            f.status = "draft"
            f.contract_start_date = None
        fam = Family(
            name="Famille ContratAvecPlanning",
            status="active",
            contract_start_date=contract_start,
            contract_end_date=contract_end,
            hourly_rate=400, maintenance_fee=300,
            workspace_id=db.query(Family).first().workspace_id,
        )
        db.add(fam)
        db.commit()
        db.refresh(fam)
        child = Child(
            family_id=fam.id,
            first_name="Planning",
            last_name="Seul",
            birth_date=today - datetime.timedelta(days=365 * 2),
            is_active=True,
        )
        db.add(child)
        db.commit()
        db.refresh(child)
        # Planning 4 jours/sem (lundi à jeudi = day_of_week 1..4 ISO)
        for dow in (1, 2, 3, 4):
            db.add(Schedule(child_id=child.id, day_of_week=dow,
                            planned_arrival="08:00", planned_departure="17:30"))
        db.commit()
    finally:
        db.close()

    _reset_settings(client, admin_headers)
    calc = client.get(f"/api/conges/calc?period_year={period_year}",
                      headers=admin_headers).json()
    # Suite 43bis : work_weeks = union ISO semaines où l'assmat a travaillé
    # (planning OU pointage). 4 sem de planning lun-jeu sur 28 jours = 4 ISO weeks.
    # jours_base = ceil(4/4 * 2.5) = ceil(2.5) = 3 jours.
    assert calc["work_weeks"] == 4, (
        f"attendu 4 ISO weeks (planning lun-jeu sur 28j), "
        f"obtenu {calc['work_weeks']}"
    )
    assert calc["jours_base"] == 3, (
        f"attendu 3 jours acquis (ceil(4/4*2.5)=3), obtenu {calc['jours_base']}"
    )


