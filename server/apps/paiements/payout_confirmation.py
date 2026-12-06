"""Confirmation of a change of payout number by the person asking it (ADR-056): their password again, or the code
emailed by users/me/confirmation-code/ for an account without one. Shared by every beneficiary's screen."""
from rest_framework import status
from rest_framework.response import Response

from apps.users import api as users
from shared.language.api import t
from shared.securite.limites import Tentatives

# Same budget as a password change: a stolen session cannot try passwords endlessly
MAX_TRIES = 10
WINDOW_SECONDS = 15 * 60


def refused_confirmation(request) -> Response | None:
    """None when the requester confirmed who they are; otherwise the answer to send (403 with the method to use)."""
    user_id = request.user.pk
    password = str(request.data.get('password') or '')
    code = str(request.data.get('code') or '').strip()
    method = 'password' if users.has_password(user_id) else 'code'
    if not (password or code):
        detail = t('paiements.confirmation_required' if method == 'password' else 'paiements.confirmation_code_required')
        return Response({'detail': detail, 'code': 'confirmation_required', 'method': method},
                        status=status.HTTP_403_FORBIDDEN)
    tries = Tentatives(f'confirmation_versement:{user_id}', MAX_TRIES, WINDOW_SECONDS)
    if not tries.essayer():
        return Response({'detail': t('users.too_many_attempts'), 'code': 'too_many_attempts',
                         'retry_after': tries.attente}, status=status.HTTP_429_TOO_MANY_REQUESTS)
    if not users.confirm_identity(user_id, password=password, code=code):
        return Response({'detail': t('paiements.confirmation_refused'), 'code': 'confirmation_refused',
                         'method': method}, status=status.HTTP_403_FORBIDDEN)
    tries.reussite()
    return None
