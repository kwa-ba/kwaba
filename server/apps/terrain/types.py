"""What field agents check, type by type.

Each type says where to find what waits for an agent (the "to do" queue), how to summarise it in a list and
detail it in its page. The modules that need field checks register their types at start-up (verifications for
listings and identity documents). Decisions stay in those modules: the mission only keeps their outcome.
"""
from dataclasses import dataclass
from datetime import timedelta
from typing import Callable


@dataclass(frozen=True)
class TypeMission:
    code: str
    libelle: str            # "Listings to visit"
    a_faire: Callable[[], list]
    identifiant: Callable[[object], object]  # identifies the checked object (the target of the mission)
    resume: Callable[[object], dict]
    detail: Callable[[object], dict]
    # Hours from the request (the summary's `date`) to the deadline; the team changes it in Finance → Paramètres
    # (`terrain_delai_<code>_heures`), this value is used when the parameter is missing
    delai_heures: int = 72


TYPES: dict[str, TypeMission] = {}


def enregistrer(type_mission: TypeMission) -> None:
    TYPES[type_mission.code] = type_mission


def nom(utilisateur) -> str:
    """First name and last name, or the email otherwise."""
    if utilisateur is None:
        return 'Un agent'
    return f"{utilisateur.first_name} {utilisateur.last_name}".strip() or utilisateur.email


def delai_heures(type_mission: TypeMission) -> int:
    """Hours given to handle a mission of this type: the steered parameter, else the type's default."""
    from apps.finance import api as finance  # local import: finance is read at the call only

    try:
        return int(finance.parametre(f'terrain_delai_{type_mission.code}_heures'))
    except ValueError:
        return type_mission.delai_heures


def urgence(date, heures: int, maintenant) -> dict:
    """Deadline of a mission and whether it is overdue."""
    if not date:
        return {'echeance': None, 'en_retard': False}
    echeance = date + timedelta(hours=heures)
    return {'echeance': echeance, 'en_retard': maintenant > echeance}


def cle(type_mission: TypeMission, objet) -> str:
    return str(type_mission.identifiant(objet))


def a_faire(type_mission: TypeMission, cible: str):
    """The object if it still waits for an agent, otherwise None (already checked, removed, or invalid id)."""
    return next((objet for objet in type_mission.a_faire() if cle(type_mission, objet) == str(cible)), None)
