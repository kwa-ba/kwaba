"""Tokens of a session.

- Mobile app (ADR-043): a refresh token marked "long session" lasts MOBILE_REFRESH_DAYS and starts again at every
  renewal; the site keeps JWT_REFRESH_DAYS.
- Connected devices (ADR-054): the `sid` claim names the session, kept at every rotation and copied into every access
  token. The tokens of a closed session are refused.
"""
import datetime

from django.conf import settings
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from apps.users.infrastructure import user_sessions
from apps.users.infrastructure.http.device import Device
from shared.securite.sessions import SESSION_CLAIM

LONG_SESSION_CLAIM = 'long_session'
MOBILE_CLIENT_PREFIX = 'mobile-'


class SessionRefreshToken(RefreshToken):
    def set_exp(self, claim='exp', from_time=None, lifetime=None):
        if lifetime is None and self.payload.get(LONG_SESSION_CLAIM):
            lifetime = datetime.timedelta(days=settings.MOBILE_REFRESH_DAYS)
        super().set_exp(claim, from_time, lifetime)

    def verify(self):
        super().verify()
        if session_closed(self.payload):
            raise TokenError('Session closed')

    @property
    def expires_at(self) -> datetime.datetime:
        return datetime.datetime.fromtimestamp(self['exp'], tz=datetime.timezone.utc)


def session_closed(payload) -> bool:
    session_id = payload.get(SESSION_CLAIM)
    return bool(session_id) and user_sessions.is_closed(session_id)


def asks_long_session(request) -> bool:
    """Signing in from the app. The header can be forged: it grants no right, only a longer session to someone who
    has just proved who they are (ADR-043)."""
    return request.headers.get('X-Kwaba-Client', '').startswith(MOBILE_CLIENT_PREFIX)


def tokens_for(user, device: Device, *, long_session: bool = False) -> dict:
    """Opens a session on this device and returns its first pair of tokens."""
    refresh = SessionRefreshToken.for_user(user)
    if long_session:
        refresh[LONG_SESSION_CLAIM] = True
        refresh.set_exp()
        # The token was recorded with the default lifetime: kept until its real end, or the nightly cleanup
        # (flushexpiredtokens) would forget it and a revocation would miss it
        OutstandingToken.objects.filter(jti=refresh['jti']).update(expires_at=refresh.expires_at)
    return _pair_of(_with_new_session(refresh, user.pk, device))


def attach_new_session(pair: dict, user_id, device: Device) -> dict:
    """A pair renewed from a refresh token issued before ADR-054, without a session: one is opened for it."""
    return _pair_of(_with_new_session(SessionRefreshToken(pair['refresh']), user_id, device))


def _with_new_session(refresh: SessionRefreshToken, user_id, device: Device) -> SessionRefreshToken:
    refresh[SESSION_CLAIM] = str(user_sessions.open_session(user_id, device, refresh.expires_at))
    return refresh


def _pair_of(refresh: SessionRefreshToken) -> dict:
    return {'access': str(refresh.access_token), 'refresh': str(refresh)}


def was_renewed_already(payload: dict) -> bool:
    """A long-session refresh token already replaced by a renewal (blacklisted at rotation)."""
    return bool(payload.get(LONG_SESSION_CLAIM)) and BlacklistedToken.objects.filter(
        token__jti=payload.get('jti')).exists()
