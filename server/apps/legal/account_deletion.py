from .models import LegalNoticeModel


def erase(user_id) -> None:
    """Account deletion (ADR-039): the announcements sent to the account are forgotten."""
    LegalNoticeModel.objects.filter(user_id=user_id).delete()
