"""Back-office: the returns opened for an event (ADR-083)."""
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from shared.activity import api as activity
from shared.securite.permissions import EstAdministrateur

from . import event_return_places as places, event_returns, services
from .models import EventReturnOfferModel


class ConfirmedDriversSerializer(serializers.Serializer):
    confirmed_drivers = serializers.IntegerField(min_value=0, max_value=500, error_messages={
        'invalid': 'Indiquez un nombre de chauffeurs.', 'required': 'Indiquez un nombre de chauffeurs.',
        'min_value': 'Indiquez 0 ou plus.', 'max_value': 'Au plus 500 chauffeurs.'})


class EventReturnOfferView(APIView):
    """GET: the returns of the event. PUT {confirmed_drivers}: how many drivers confirmed for that night; as many
    returns are sold, minus one kept in reserve. 0 closes the offer."""
    permission_classes = [EstAdministrateur]

    def get(self, request, event_id):
        offer = EventReturnOfferModel.objects.filter(pk=event_id).first()
        return Response({'confirmed_drivers': offer.confirmed_drivers if offer else 0,
                         'seats': offer.seats if offer else 0, 'booked': places.booked(event_id).count(),
                         'places_left': places.places_left(event_id)})

    def put(self, request, event_id):
        data = ConfirmedDriversSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        drivers = data.validated_data['confirmed_drivers']
        try:
            event_returns.open_returns(event_id, confirmed_drivers=drivers, by=request.user.pk)
        except services.TransfertErreur as refusal:
            raise serializers.ValidationError({'detail': str(refusal)}) from refusal
        activity.record('backoffice_modification', request, actor=request.user, objet='event_returns', id=str(event_id),
                        libelle="Retours d'un événement", confirmed_drivers=drivers)
        return self.get(request, event_id)
