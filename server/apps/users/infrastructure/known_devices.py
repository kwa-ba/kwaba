"""Recognising the device of a sign-in (ADR-055).

The server creates the device token; the app keeps it in the phone's keychain, the site in an HttpOnly cookie, and
both present it in X-Kwaba-Device at every sign-in. A device never seen on an account that already knows another one
triggers the "new sign-in" email.

Without the X-Kwaba-Device header (an older version of the app, which cannot keep a token), nothing is recorded and no
email leaves: otherwise it would leave at every sign-in.
"""
import hashlib
import secrets

from django.utils import timezone

from apps.users.infrastructure.account_alerts import alert_new_sign_in
from apps.users.infrastructure.http.device import device_of
from apps.users.infrastructure.persistence.known_device_models import KnownDeviceModel
from shared.activity import api as activity

DEVICE_HEADER = 'X-Kwaba-Device'
TOKEN_MAX_LENGTH = 100


def recognise_device(user, request, *, alert: bool = True) -> str | None:
    """The device token to give back to the client, or None for a client that does not keep one. `alert=False`: the
    device is recorded without an email (the code that follows the sign-up)."""
    if DEVICE_HEADER not in request.headers:
        return None
    token = _presented_token(request) or secrets.token_urlsafe(32)
    token_hash = _fingerprint(token)
    if KnownDeviceModel.objects.filter(user=user, token_hash=token_hash).update(last_seen_at=timezone.now()):
        return token
    first_device = not KnownDeviceModel.objects.filter(user=user).exists()
    KnownDeviceModel.objects.create(user=user, token_hash=token_hash)
    if alert and not first_device:
        alert_new_sign_in(user, device_of(request))
        activity.record('new_device_sign_in', request, actor=user, email=user.email)
    return token


def forget_devices(user_id) -> None:
    KnownDeviceModel.objects.filter(user_id=user_id).delete()


def _presented_token(request) -> str | None:
    """A token this server created, possibly for another account of the same device. Anything else (forged, from a
    database since emptied) gets a new token."""
    token = request.headers.get(DEVICE_HEADER, '').strip()
    if not token or len(token) > TOKEN_MAX_LENGTH:
        return None
    return token if KnownDeviceModel.objects.filter(token_hash=_fingerprint(token)).exists() else None


def _fingerprint(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
