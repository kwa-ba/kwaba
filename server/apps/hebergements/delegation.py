"""Who may act on a host's listings besides the host (ADR-051, lot 1b): the team of an establishment.

The rule belongs to the module that keeps the teams (apps.etablissements). It registers itself here at start-up, so
this module never depends on it, like the collections of the search. Only listings whose type makes an establishment
(hotel room, residence, hostel) can be handled by a team: a holder's villa stays theirs alone.

Actions:
- ANNONCES: change the listing (texts, photos, rules), its unit types and their prices;
- FERMETURES: read the calendar with its details, close and reopen dates.
Archiving a listing stays the host's own decision.
"""
import logging
import uuid
from collections.abc import Callable

from .models import HebergementModel

logger = logging.getLogger(__name__)

ANNONCES, FERMETURES = 'annonces', 'fermetures'
ACTIONS = (ANNONCES, FERMETURES)

# (user, host id or None for "any host", action) -> may act. None: does the person act for at least one host?
Verificateur = Callable[[object, uuid.UUID | None, str], bool]
_verificateurs: list[Verificateur] = []


def enregistrer(verificateur: Verificateur) -> None:
    if verificateur not in _verificateurs:
        _verificateurs.append(verificateur)


def _par_delegation(user, hote_id, action: str) -> bool:
    for verificateur in _verificateurs:
        try:
            if verificateur(user, hote_id, action):
                return True
        except Exception:
            # A failing rule never opens an access
            logger.exception('Règle de délégation en échec')
    return False


def peut_agir(user, hebergement: HebergementModel, action: str) -> bool:
    """The host, or a member of their establishment's team whose role allows the action on this listing."""
    if not getattr(user, 'is_authenticated', False):
        return False
    if user.pk == hebergement.host_id:
        return True
    return hebergement.type in HebergementModel.ETABLISSEMENTS and _par_delegation(user, hebergement.host_id, action)


def par_equipe(user, hebergement: HebergementModel) -> bool:
    """The person acts on this listing for its host (to record it in the activity journal)."""
    return getattr(user, 'is_authenticated', False) and user.pk != hebergement.host_id


def agit_pour_un_hote(user, action: str) -> bool:
    """The person belongs to a team allowed this action for at least one host (photo uploads)."""
    return getattr(user, 'is_authenticated', False) and _par_delegation(user, None, action)
