"""Guaranteed return after an event (ADR-083): the offer of an event, then its booking. The ride is then followed, paid
and cancelled like any transfer (views.py)."""
from datetime import datetime

from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.mobilite import api as mobilite
from config.prelancement import verifier_ouverture
from config.site import exiger_module
from shared.language.api import t

from . import event_returns, services, tarifs
from .models import AeroportModel
from .views import TransfertSerializer

MAX_PASSENGERS = 7


def _airport() -> AeroportModel:
    return AeroportModel.objects.get(pk=event_returns.BASE_AIRPORT)


def _local(moment: datetime) -> str:
    """Time in Lomé, without offset: what the traveller reads and types."""
    return moment.astimezone(services.ZoneInfo(_airport().fuseau)).strftime('%Y-%m-%dT%H:%M')


class ReturnBookingSerializer(serializers.Serializer):
    departure = serializers.DateTimeField(help_text='Local time in Lomé, without offset (2026-11-02T23:30)')
    passengers = serializers.IntegerField(min_value=1, max_value=MAX_PASSENGERS)
    category = serializers.CharField(max_length=20)
    destination = serializers.CharField(max_length=255)
    phone = serializers.RegexField(r'^\+?[\d\s]{8,20}$')
    message = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['phone'].error_messages['invalid'] = t('transferts.return_phone_invalid')

    def validate_departure(self, value):
        naive = timezone.make_naive(value) if timezone.is_aware(value) else value
        return services.heure_locale(_airport(), naive)

    def validate_category(self, value):
        code = mobilite.normaliser(value)
        if code not in tarifs.categories():
            raise serializers.ValidationError(t('transferts.return_vehicle_unknown'))
        return code


class EventReturnView(APIView):
    """GET ?departure=2026-11-02T23:30&passengers=2: the offer of the event, with the vehicles and their price once a
    departure is chosen. `offered` is false when the event has no return. POST: books one, to pay within 30 minutes."""

    def get_permissions(self):
        return [IsAuthenticated()] if self.request.method == 'POST' else [AllowAny()]

    def initial(self, request, *args, **kwargs):
        exiger_module('billetterie')
        super().initial(request, *args, **kwargs)

    def get(self, request, event_id):
        offer = event_returns.offer(event_id)
        if offer is None:
            return Response({'offered': False})
        offer.update(offered=True, first_departure=_local(offer['first_departure']),
                     last_departure=_local(offer['last_departure']), options=[])
        if request.query_params.get('departure'):
            try:
                departure = datetime.fromisoformat(request.query_params['departure']).replace(tzinfo=None)
                passengers = int(request.query_params.get('passengers', 1))
            except ValueError:
                return Response({'detail': t('transferts.return_quote_invalid')}, status=status.HTTP_400_BAD_REQUEST)
            offer['options'] = event_returns.quote(services.heure_locale(_airport(), departure), passengers)
        return Response(offer)

    def post(self, request, event_id):
        verifier_ouverture()
        data = ReturnBookingSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            transfer = event_returns.book(traveller=request.user, event_id=event_id, **data.validated_data)
        except services.TransfertErreur as refusal:
            return Response({'detail': str(refusal)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(TransfertSerializer(transfer).data, status=status.HTTP_201_CREATED)
