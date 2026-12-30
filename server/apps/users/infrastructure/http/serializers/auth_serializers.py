# JSON validation, deserialization and serialization
import re
import unicodedata

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.exceptions import TokenBackendError, TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.state import token_backend

from shared.activity import api as activity

from apps.users.infrastructure.http.refresh_lock import locked_refresh, remember_replacing_pair, replacing_pair
from apps.users.infrastructure import user_sessions
from apps.users.infrastructure.http.device import device_of
from apps.users.infrastructure.http.session_tokens import (
    SESSION_CLAIM, SessionRefreshToken, attach_new_session, was_renewed_already,
)
from shared.language.api import t, t_lazy


NOM_REFUSE = t_lazy('users.name_one_line')
# « https: », « www. », « site.com » or « site.com/x »; an initial (« Jean P. Mensah », « J.-P. ») stays allowed
ADDRESS_IN_NAME = re.compile(r'[:/@]|\bwww\.|\w{2,}\.[a-z]{2,}\b', re.IGNORECASE)


def nom_interdit(valeur: str) -> bool:
    """A name is shown in emails and on the site: a line break could make a line of its own, which the HTML emails
    turn into a Kwa-Ba button, and an invisible character (text direction) could disguise it. An address would send the
    reader of an official email to another site."""
    return (any(unicodedata.category(c) in ('Cc', 'Cf', 'Zl', 'Zp') for c in valeur)
            or bool(ADDRESS_IN_NAME.search(valeur)))


class RegisterSerializer(serializers.Serializer):
    email      = serializers.EmailField()
    first_name = serializers.CharField(max_length=150)
    last_name  = serializers.CharField(max_length=150)
    password   = serializers.CharField(min_length=8, write_only=True)
    password_confirm = serializers.CharField(min_length=8, write_only=True)
    phone      = serializers.CharField(max_length=20, required=False, allow_null=True, allow_blank=True)

    def validate_email(self, value):
        return value.strip().lower()

    def validate_first_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(t('users.first_name_required'))
        if nom_interdit(value):
            raise serializers.ValidationError(NOM_REFUSE)
        return value

    def validate_last_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError(t('users.last_name_required'))
        if nom_interdit(value):
            raise serializers.ValidationError(NOM_REFUSE)
        return value

    def validate_phone(self, value):
        if not value:
            return None
        cleaned = re.sub(r'[\s.\-()]', '', value)
        if cleaned.startswith('00'):
            cleaned = '+' + cleaned[2:]
        if not re.match(r'^\+\d{8,15}$', cleaned):
            raise serializers.ValidationError(
                t('users.phone_international')
            )
        return cleaned

    def validate(self, data):
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError({'password_confirm': t('users.passwords_differ')})
        try:
            validate_password(data['password'])
        except DjangoValidationError as e:
            raise serializers.ValidationError({'password': list(e.messages)})
        return data


class LoginSerializer(serializers.Serializer):
    email    = serializers.EmailField()
    password = serializers.CharField(write_only=True)

    def validate_email(self, value):
        return value.strip().lower()


class PasswordResetConfirmSerializer(serializers.Serializer):
    email    = serializers.EmailField()
    code     = serializers.RegexField(r'^\d{6}$', error_messages={'invalid': t_lazy('users.code_six_digits')})
    password = serializers.CharField(min_length=8, write_only=True)
    password_confirm = serializers.CharField(min_length=8, write_only=True)

    def validate_email(self, value):
        return value.strip().lower()

    def validate(self, data):
        if data['password'] != data['password_confirm']:
            raise serializers.ValidationError({'password_confirm': t('users.passwords_differ')})
        try:
            validate_password(data['password'])
        except DjangoValidationError as e:
            raise serializers.ValidationError({'password': list(e.messages)})
        return data


class RefreshWithGracePeriodSerializer(TokenRefreshSerializer):
    """Rotation with blacklist, and grace period for parallel renewals of the same token.

    The first call renews the pair and blacklists the old refresh token. During
    JWT_REFRESH_GRACE_SECONDS, the old token returns this same new pair instead of a 401;
    afterwards it is refused. Simultaneous calls are serialised by a PostgreSQL lock: the blacklist
    and the cache (DatabaseCache) are committed in the same transaction, so the next call finds the pair.
    """

    token_class = SessionRefreshToken

    def validate(self, attrs):
        try:
            return self._renew(attrs)
        except TokenError:
            # Outside the renewal's transaction, which the refusal rolls back
            _close_every_session_if_reused(attrs['refresh'])
            raise

    def _renew(self, attrs):
        with locked_refresh(attrs['refresh']):
            deja_renouvele = replacing_pair(attrs['refresh'])
            if deja_renouvele is not None:
                # Reading the new token fails if it is blacklisted or its session closed: a session closed in the
                # meantime stays closed
                SessionRefreshToken(deja_renouvele['refresh'])
                return deja_renouvele
            data = self._with_session(super().validate(attrs))
            remember_replacing_pair(attrs['refresh'], data)
            return data

    def _with_session(self, pair: dict) -> dict:
        """Records the session's activity (ADR-054); a token issued before sessions existed gets one."""
        refresh = SessionRefreshToken(pair['refresh'])
        session_id = refresh.get(SESSION_CLAIM)
        if session_id is None:
            return attach_new_session(pair, refresh[api_settings.USER_ID_CLAIM], device_of(self.context['request']))
        user_sessions.renewed(session_id, refresh.expires_at)
        return pair


def _close_every_session_if_reused(refresh: str) -> None:
    """A long-session token already renewed, presented after the grace period: a copy of it is going round. Every
    session of the account is closed, the thief's included (ADR-043)."""
    try:
        payload = token_backend.decode(refresh, verify=True)
    except TokenBackendError:
        return
    if was_renewed_already(payload):
        from apps.users.api import revoquer_jetons  # local import: the users API loads the models

        user_id = payload.get(api_settings.USER_ID_CLAIM)
        revoquer_jetons(user_id)
        activity.record('refresh_reused', actor=user_id)


class PasswordChangeSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(min_length=8, write_only=True)

    def validate(self, data):
        if data['new_password'] == data['old_password']:
            raise serializers.ValidationError({'new_password': [t('users.new_password_same')]})
        try:
            validate_password(data['new_password'], user=self.context.get('user'))
        except DjangoValidationError as e:
            raise serializers.ValidationError({'new_password': list(e.messages)})
        return data
