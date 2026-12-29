"""Signed-in sessions (ADR-054): opened at sign-in, renewed with their tokens, closed one by one or all at once.

A closed session is refused at its next renewal and at its next request (access tokens carry its id), and its phone no
longer receives the notifications of the account.
"""
import datetime
import uuid

from django.db.models import Q
from django.utils import timezone

from shared.notifications import api as notifications

from .http.device import Device
from .persistence.session_models import UserSessionModel

# Sessions ended for this long are deleted when the account opens a new one
KEPT_AFTER_END = datetime.timedelta(days=30)


def open_session(user_id, device: Device, expires_at: datetime.datetime) -> uuid.UUID:
    now = timezone.now()
    UserSessionModel.objects.filter(user_id=user_id).filter(
        Q(expires_at__lt=now - KEPT_AFTER_END) | Q(closed_at__lt=now - KEPT_AFTER_END)).delete()
    session = UserSessionModel.objects.create(
        user_id=user_id, client=device.client, browser=device.browser, operating_system=device.operating_system,
        device_name=device.device_name, last_seen_at=now, expires_at=expires_at)
    return session.id


def is_closed(session_id) -> bool:
    """Closed, or no longer known (deleted after its end): its tokens are refused either way."""
    return not UserSessionModel.objects.filter(pk=session_id, closed_at__isnull=True).exists()


def renewed(session_id, expires_at: datetime.datetime) -> None:
    UserSessionModel.objects.filter(pk=session_id).update(last_seen_at=timezone.now(), expires_at=expires_at)


def open_sessions(user_id) -> list[UserSessionModel]:
    """Sessions still usable, the most recently active first."""
    return list(UserSessionModel.objects.filter(user_id=user_id, closed_at__isnull=True,
                                                expires_at__gt=timezone.now()).order_by('-last_seen_at'))


def close(user_id, session_id) -> bool:
    """False if the account has no such open session."""
    closed = bool(UserSessionModel.objects.filter(user_id=user_id, pk=session_id, closed_at__isnull=True)
                  .update(closed_at=timezone.now()))
    if closed:
        notifications.forget_session(session_id)
    return closed


def close_others(user_id, kept_session_id) -> int:
    notifications.forget_other_sessions(user_id, kept_session_id)
    return UserSessionModel.objects.filter(user_id=user_id, closed_at__isnull=True).exclude(
        pk=kept_session_id).update(closed_at=timezone.now())


def close_all(user_id) -> None:
    notifications.forget_other_sessions(user_id)
    UserSessionModel.objects.filter(user_id=user_id, closed_at__isnull=True).update(closed_at=timezone.now())
