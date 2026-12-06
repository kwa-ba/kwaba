"""Security emails of an account and their "it was not me" link (ADR-055).

The link points to a page of the site and carries a signed id, valid ALERT_LINK_HOURS and usable once.
"""
import datetime
import logging
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core import signing
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from apps.users.infrastructure.http.device import Device
from apps.users.infrastructure.persistence.known_device_models import AccountAlertModel
from shared.language.api import in_language, t
from shared.notifications.api import send_mail

logger = logging.getLogger('apps.users')

ALERT_LINK_HOURS = 24
SIGNING_SALT = 'users.account_alert'
# Times in the email: Kwa-Ba's time zone
DISPLAY_TIME_ZONE = ZoneInfo('Africa/Lome')


def alert_new_sign_in(user, device: Device) -> None:
    alert = AccountAlertModel.objects.create(user=user)
    language = user.language or 'fr'
    with in_language(language):
        context = {
            'first_name': user.first_name,
            'device': _device_label(device),
            'time': timezone.localtime(alert.created_at, DISPLAY_TIME_ZONE).strftime('%d/%m/%Y %H:%M'),
            'url': not_me_link(alert, language),
            'hours': ALERT_LINK_HOURS,
        }
        subject = t('users.subject_new_sign_in')
        body = render_to_string('emails/users/new_sign_in.txt', context)
    transaction.on_commit(lambda: _send(subject, body, user.email))


def security_alert_link(user) -> str:
    """A new "it was not me" link, for a security email written by another module (change of payout number)."""
    return not_me_link(AccountAlertModel.objects.create(user=user), user.language or 'fr')


def not_me_link(alert: AccountAlertModel, language: str) -> str:
    token = signing.dumps(str(alert.id), salt=SIGNING_SALT)
    prefix = '/en' if language == 'en' else ''
    return f"{settings.FRONTEND_URL.rstrip('/')}{prefix}/securite/ce-n-etait-pas-moi/{token}"


def use_alert(token: str):
    """The account of a valid, unused link, which can no longer be used; None otherwise."""
    try:
        alert_id = signing.loads(token, salt=SIGNING_SALT, max_age=datetime.timedelta(hours=ALERT_LINK_HOURS))
    except signing.BadSignature:
        return None
    used = AccountAlertModel.objects.filter(pk=alert_id, used_at__isnull=True).update(used_at=timezone.now())
    return AccountAlertModel.objects.get(pk=alert_id).user_id if used else None


def _device_label(device: Device) -> str:
    """"Pixel 7 (application Android)", "Chrome · Windows" or "appareil inconnu"."""
    if device.client != 'web':
        app = t(f'users.device_app_{device.client}')
        return f'{device.device_name} ({app})' if device.device_name else app
    known = ' · '.join(part for part in (device.browser, device.operating_system) if part)
    return known or t('users.device_unknown')


def _send(subject: str, body: str, email: str) -> None:
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [email])
    except Exception:
        logger.exception('Email « nouvelle connexion » non envoyé')
