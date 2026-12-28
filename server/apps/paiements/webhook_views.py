"""Notifications sent by the payment providers. They confirm nothing: the object they name is read again there."""
import json
import logging

from django.conf import settings
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.paiements.infrastructure.providers.fedapay import http_client as fedapay
from apps.paiements.infrastructure.providers.fedapay.webhook import handle_event
from apps.paiements.infrastructure.providers.semoa import webhook as semoa
from shared.activity import api as activity

from . import notification_health

logger = logging.getLogger('apps.paiements')


@method_decorator(csrf_exempt, name='dispatch')
class WebhookFedaPayView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        corps = request.body
        secret = settings.FEDAPAY['WEBHOOK_SECRET']
        if not secret and not settings.DEBUG:
            # Without a secret, anyone could call this endpoint: refused outside development
            logger.error("Webhook FedaPay refusé : FEDAPAY_WEBHOOK_SECRET n'est pas configurée")
            activity.record('webhook_refuse', request, motif='secret_absent')
            notification_health.refused('fedapay', 'secret_absent')
            return Response({'detail': 'Webhook non configuré.'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        if secret and not fedapay.signature_valide(corps, request.headers.get('X-FEDAPAY-SIGNATURE', ''), secret):
            logger.warning("Webhook FedaPay rejeté : signature invalide")
            activity.record('webhook_refuse', request, motif='signature_invalide')
            notification_health.refused('fedapay', 'signature_invalide')
            return Response({'detail': 'Signature invalide.'}, status=status.HTTP_400_BAD_REQUEST)
        notification_health.received('fedapay')
        try:
            evenement = json.loads(corps or b'{}')
        except ValueError:
            return Response({'detail': 'Corps invalide.'}, status=status.HTTP_400_BAD_REQUEST)
        try:
            handle_event(evenement)
        except Exception:
            # 500: FedaPay will send the event again later
            logger.exception("Erreur pendant le traitement du webhook %s", evenement.get('name'))
            return Response(status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return Response({'recu': True})


@method_decorator(csrf_exempt, name='dispatch')
class SemoaWebhookView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        api_key = settings.SEMOA['API_KEY']
        if not api_key:
            # Without the key no signature can be checked: refused, in development too
            logger.error("Webhook Semoa refusé : SEMOA_API_KEY n'est pas configurée")
            activity.record('webhook_refuse', request, motif='secret_absent')
            notification_health.refused('semoa', 'secret_absent')
            return Response({'detail': 'Webhook non configuré.'}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
        try:
            reference = semoa.order_reference(request.body, api_key)
        except semoa.InvalidNotification as refusal:
            logger.warning('Webhook Semoa rejeté : %s', refusal)
            activity.record('webhook_refuse', request, motif='signature_invalide')
            notification_health.refused('semoa', 'signature_invalide')
            return Response({'detail': 'Notification invalide.'}, status=status.HTTP_400_BAD_REQUEST)
        notification_health.received('semoa')
        try:
            semoa.handle_notification(reference)
        except Exception:
            logger.exception('Erreur pendant le traitement de la notification Semoa %s', reference)
            return Response(status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        return Response({'recu': True})
