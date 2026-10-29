"""Jours fériés français : calendriers configurables (métropole, Alsace-Moselle)."""
import datetime

JOURS_FERIES_METROPOLE = [
    (1, 1),   # Jour de l'An
    (5, 1),   # Fête du Travail
    (5, 8),   # Victoire 1945
    (7, 14),  # Fête nationale
    (8, 15),  # Assomption
    (11, 1),  # Toussaint
    (11, 11), # Armistice 1918
    (12, 25), # Noel
]

JOURS_FERIES_ALSACE = JOURS_FERIES_METROPOLE + [
    (12, 26), # Saint-àtienne
]

CALENDARS = {
    "metropole": JOURS_FERIES_METROPOLE,
    "alsace": JOURS_FERIES_ALSACE,
}


def _paques(year: int) -> datetime.date:
    """Algorithme de Gauss pour le dimanche de Paques."""
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return datetime.date(year, month, day)


def jours_feries(year: int, calendar: str = "metropole") -> list:
    """Retourne la liste des jours fériés pour l'année donnée."""
    fixed = CALENDARS.get(calendar, JOURS_FERIES_METROPOLE)
    ferie = [datetime.date(year, m, d) for m, d in fixed]
    paques = _paques(year)
    ferie.append(paques + datetime.timedelta(days=1))  # Lundi de Paques
    if calendar == "alsace":
        ferie.append(paques - datetime.timedelta(days=2))  # Vendredi Saint
    return sorted(ferie)


def est_ferie(date: datetime.date, calendar: str = "metropole") -> bool:
    """Vérifie si un jour est férié."""
    return date in jours_feries(date.year, calendar)
