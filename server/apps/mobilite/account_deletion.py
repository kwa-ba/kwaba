"""Account deletion (ADR-039): the drafts of the partners' wizards are erased. The partner records themselves belong to
the modules transferts and locations."""
import uuid

from .models import BrouillonParcoursModel


def erase(user_id: uuid.UUID) -> None:
    BrouillonParcoursModel.objects.filter(compte_id=user_id).delete()
