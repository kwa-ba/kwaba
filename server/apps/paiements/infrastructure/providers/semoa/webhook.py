"""Notifications Semoa sends at every change of an order: a JWT signed with the API key. Only the order reference it
carries is used: the order is read again at Semoa (ADR-033)."""
import re

import jwt

from apps.paiements.application.webhook import collection_changed

from .adapter import SEMOA

# The documentation does not say how the token is placed in the body (alone, JSON or form): looked for anywhere. The
# header of a JWT always starts with « eyJ », and the signature decides.
TOKEN = re.compile(r'eyJ[\w-]+\.[\w-]+\.[\w-]+')
CLOCK_SKEW = 60  # seconds


class InvalidNotification(Exception):
    """Not a notification signed by Semoa."""


def order_reference(body: bytes, api_key: str) -> str:
    found = TOKEN.search(body.decode('utf-8', errors='ignore'))
    if not found:
        raise InvalidNotification('jeton absent')
    try:
        payload = jwt.decode(found.group(), api_key, algorithms=['HS256'], leeway=CLOCK_SKEW,
                             options={'verify_aud': False})
    except jwt.InvalidTokenError as error:
        raise InvalidNotification(type(error).__name__) from error
    reference = str(payload.get('order_reference') or '')
    if not reference:
        raise InvalidNotification('order_reference absent')
    return reference


def handle_notification(reference: str) -> None:
    collection_changed(SEMOA.name, reference)
