"""Account deletion (ADR-039): the reminders sent to the host go; contracts and pre-registrations stay as proof."""
import uuid

from .models import RelanceContratModel


def erase(user_id: uuid.UUID) -> None:
    RelanceContratModel.objects.filter(hote_id=user_id).delete()
