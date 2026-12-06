from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from apps.users.admins import retirer_si_expire
from apps.users.infrastructure.http.session_tokens import session_closed


class AuthentificationJWT(JWTAuthentication):
    """Every role check of the API then sees a temporary admin as expired, wherever it is written. The access tokens
    of a closed session are refused at once, not at their expiry (ADR-054)."""

    def get_validated_token(self, raw_token):
        token = super().get_validated_token(raw_token)
        if session_closed(token.payload):
            raise InvalidToken({'detail': 'Session closed', 'code': 'session_closed'})
        return token

    def get_user(self, validated_token):
        utilisateur = super().get_user(validated_token)
        retirer_si_expire(utilisateur)
        return utilisateur
