"""An account reported as taken over (ADR-055): the "it was not me" link of a security email.

Every session is closed, the password can no longer be used (a new one is chosen with "forgotten password"), the
known devices are forgotten, and the modules registered here are told: payments freeze a pending change of the Mobile
Money number (ADR-056), for instance. The users module knows none of them.
"""
import logging
from collections.abc import Callable

from django.db import transaction

from apps.users.infrastructure.known_devices import forget_devices
from apps.users.infrastructure.persistence.models import UserModel
from shared.activity import api as activity

logger = logging.getLogger('apps.users')

_handlers: dict[str, Callable] = {}


def register_compromise_handler(module: str, handler: Callable) -> None:
    """`handler(user_id)`, called inside the report's transaction. Registered in the module's AppConfig.ready."""
    _handlers[module] = handler


def report_compromise(user_id, request=None) -> None:
    from apps.users.api import revoquer_jetons  # the users API loads this module

    with transaction.atomic():
        user = UserModel.objects.select_for_update().get(pk=user_id)
        user.set_unusable_password()
        user.save(update_fields=['password'])
        revoquer_jetons(user_id)
        forget_devices(user_id)
        for handler in _handlers.values():
            handler(user_id)
        activity.record('account_compromise_reported', request, actor=user)
