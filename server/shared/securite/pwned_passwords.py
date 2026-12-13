"""Refuses passwords already seen in a data breach (ADR-052), through Have I Been Pwned's k-anonymity range API.

Only the first 5 characters of the SHA-1 hash leave the server; the rest of the hash is compared here. The service
being down never blocks anyone: the password is accepted and the failure is logged.
"""
import hashlib
import logging

import requests
from django.conf import settings
from django.core.exceptions import ValidationError

from shared.language.api import t

logger = logging.getLogger('shared.securite')

TIMEOUT_SECONDS = 2
PREFIX_LENGTH = 5


def appears_in_breach(password: str) -> bool:
    """True if the service lists this password. False when it does not, or when it cannot be asked."""
    if not settings.PWNED_PASSWORDS_URL:
        return False
    # SHA-1 is imposed by the range API: it is a lookup key, not a protection of the password
    sha1 = hashlib.sha1(password.encode('utf-8'), usedforsecurity=False).hexdigest().upper()  # nosemgrep
    prefix, suffix = sha1[:PREFIX_LENGTH], sha1[PREFIX_LENGTH:]
    try:
        response = requests.get(f'{settings.PWNED_PASSWORDS_URL}{prefix}', timeout=TIMEOUT_SECONDS,
                                headers={'Add-Padding': 'true', 'User-Agent': 'kwa-ba-password-check'})
        response.raise_for_status()
    except requests.RequestException:
        logger.warning('Have I Been Pwned injoignable : mot de passe non contrôlé', exc_info=True)
        return False
    return suffix in _listed_suffixes(response.text)


def _listed_suffixes(body: str) -> set[str]:
    """Suffixes seen at least once. Padding lines have a count of 0: they are ignored."""
    listed = set()
    for line in body.splitlines():
        suffix, _, count = line.strip().partition(':')
        if count.strip().isdigit() and int(count) > 0:
            listed.add(suffix.upper())
    return listed


class PwnedPasswordValidator:
    def validate(self, password, user=None):
        if appears_in_breach(password):
            raise ValidationError(t('securite.password_breached'), code='password_breached')

    def get_help_text(self):
        return t('securite.password_breached_help')
