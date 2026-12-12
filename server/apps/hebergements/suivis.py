"""Modules told when a listing is saved (ADR-060): Kwa-Ba Évasion rereads its type and its place. They register here
at start-up, so this module never depends on them. Called once the transaction is committed; a failing listener never
stops the save of the listing."""
import logging
import uuid
from collections.abc import Callable

from django.db import transaction

logger = logging.getLogger(__name__)

Suivi = Callable[[uuid.UUID], None]
_suivis: list[Suivi] = []


def enregistrer(suivi: Suivi) -> None:
    if suivi not in _suivis:
        _suivis.append(suivi)


def _prevenir(hebergement_id: uuid.UUID) -> None:
    for suivi in _suivis:
        try:
            suivi(hebergement_id)
        except Exception:
            logger.exception("Suivi d'annonce en échec")


def annonce_enregistree(hebergement_id: uuid.UUID) -> None:
    if _suivis:
        transaction.on_commit(lambda: _prevenir(hebergement_id))
