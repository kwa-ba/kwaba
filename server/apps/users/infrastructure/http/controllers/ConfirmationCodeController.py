"""POST users/me/confirmation-code/: emails a code confirming a sensitive action, for an account without a password
(ADR-056)."""
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.infrastructure.identity_confirmation import has_password, send_confirmation_code
from shared.language.api import t
from shared.securite.limites import limite_ip

LimiteEnvoiCodeConfirmation = limite_ip('envoi_code_confirmation', 10, 3600)


class ConfirmationCodeView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [LimiteEnvoiCodeConfirmation]

    def post(self, request):
        if has_password(request.user.pk):
            return Response({'detail': t('users.confirm_with_password'), 'code': 'has_password'},
                            status=status.HTTP_400_BAD_REQUEST)
        send_confirmation_code(request.user.pk)
        return Response({'detail': t('users.confirmation_code_sent')})
