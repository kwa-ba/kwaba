"""Tries of the mission end code (ADR-087): it frees the payouts, so it must not be guessed."""
import logging

from django.conf import settings

from apps.paiements import api as paiements
from shared.language.api import t
from shared.notifications.api import send_mail
from shared.securite.limites import Tentatives

logger = logging.getLogger('apps.mobilite')

MAX_TRIES = 5
# Far beyond the automatic closing of a ride (24 h after its planned end)
WINDOW_SECONDS = 90 * 24 * 3600


class EndCodeBlocked(Exception):
    """Too many wrong codes: only an agent ends this booking. Its text is shown to the driver or the owner."""


def is_right(booking_id, reference: str, expected: str, entered) -> bool:
    """Counts a try of the driver or the owner, then checks the code. Raises EndCodeBlocked once the tries are used.

    To call outside the transaction that ends the booking: a rollback would forget the try.
    """
    from .api import code_fin_valide  # local import: the interface of the module exposes this function

    tries = Tentatives(f'mission_end_code:{booking_id}', MAX_TRIES, WINDOW_SECONDS)
    if not tries.essayer():
        raise EndCodeBlocked(t('mobilite.end_code_blocked'))
    if code_fin_valide(expected, entered):
        return True
    if tries.valeur >= MAX_TRIES:
        _alert_team(reference)
        raise EndCodeBlocked(t('mobilite.end_code_blocked'))
    return False


def _alert_team(reference: str) -> None:
    logger.warning("%s : %s codes de fin de mission faux, saisie bloquée", reference, MAX_TRIES)
    body = (f"Le code de fin de mission de {reference} a été saisi {MAX_TRIES} fois sans succès. La saisie est bloquée "
            f"pour le chauffeur ou le propriétaire.\n\nAppelez le voyageur : s'il confirme que la mission est faite, "
            f"terminez-la avec son code depuis le back-office.\n\nOuvrir le back-office : "
            f"{settings.FRONTEND_URL}/backoffice")
    try:
        send_mail(f"[Kwa-Ba] Code de fin de mission bloqué : {reference}", body, None, paiements.emails_admins())
    except Exception:
        logger.exception("Alerte du code de fin de mission de %s en échec", reference)
