"""« Ce n'était pas moi » (ADR-055): POST auth/not-me/ {token}, from the page the security email links to."""
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.users.infrastructure.account_alerts import use_alert
from apps.users.infrastructure.compromise import report_compromise
from shared.language.api import t
from shared.securite.limites import limite_ip

LimiteCeNEtaitPasMoi = limite_ip('not_me', 20, 3600)


class NotMeView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [LimiteCeNEtaitPasMoi]

    def post(self, request):
        user_id = use_alert(str(request.data.get('token', '')))
        if user_id is None:
            return Response({'detail': t('users.not_me_link_invalid'), 'code': 'invalid_link'},
                            status=status.HTTP_400_BAD_REQUEST)
        report_compromise(user_id, request)
        return Response({'detail': t('users.not_me_done')})
