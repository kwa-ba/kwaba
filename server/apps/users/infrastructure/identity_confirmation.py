"""Confirming who asks for a sensitive action (ADR-056): the password again, or for an account without one (Google,
Apple), a 6-digit code sent by email, valid CODE_LIFETIME and MAX_FAILED_ATTEMPTS tries."""
import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from apps.users.infrastructure.persistence.confirmation_code_models import ConfirmationCodeModel
from apps.users.infrastructure.persistence.models import UserModel, hacher_code
from shared.language.api import in_language, t
from shared.notifications.api import send_mail

logger = logging.getLogger('apps.users')

CODE_LIFETIME = timedelta(minutes=10)
MAX_FAILED_ATTEMPTS = 5


def has_password(user_id) -> bool:
    return UserModel.objects.get(pk=user_id).has_usable_password()


def confirm_identity(user_id, *, password: str = '', code: str = '') -> bool:
    """The account's password, or the emailed code when it has none."""
    user = UserModel.objects.get(pk=user_id)
    if user.has_usable_password():
        return bool(password) and check_password(password, user.password)
    return bool(code) and _accept_code(user_id, code)


def send_confirmation_code(user_id) -> None:
    user = UserModel.objects.get(pk=user_id)
    code = f'{secrets.randbelow(900000) + 100000}'
    ConfirmationCodeModel.objects.update_or_create(user=user, defaults={
        'code_hash': hacher_code(user.pk, code), 'expires_at': timezone.now() + CODE_LIFETIME, 'failed_attempts': 0})
    with in_language(user.language or 'fr'):
        subject = t('users.subject_confirmation_code')
        body = render_to_string('emails/users/confirmation_code.txt', {
            'first_name': user.first_name, 'code': code, 'minutes': int(CODE_LIFETIME.total_seconds() // 60)})
    transaction.on_commit(lambda: _send(subject, body, user.email))


def _accept_code(user_id, code: str) -> bool:
    with transaction.atomic():
        current = ConfirmationCodeModel.objects.select_for_update().filter(
            user_id=user_id, expires_at__gt=timezone.now()).first()
        if current is None:
            return False
        if secrets.compare_digest(current.code_hash, hacher_code(user_id, str(code).strip())):
            current.delete()
            return True
        current.failed_attempts += 1
        if current.failed_attempts >= MAX_FAILED_ATTEMPTS:
            current.delete()
        else:
            current.save(update_fields=['failed_attempts'])
        return False


def _send(subject: str, body: str, email: str) -> None:
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [email])
    except Exception:
        logger.exception('Code de confirmation non envoyé')
