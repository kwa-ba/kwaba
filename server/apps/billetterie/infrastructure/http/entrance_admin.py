"""Entrance of an event in the back-office: link and code for the reception, phones, people in."""
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.billetterie.domain import entry
from apps.billetterie.domain.exceptions import EntryRefused, EventRefused
from apps.billetterie.domain.guests import phone
from apps.billetterie.infrastructure.container import entry_service
from apps.billetterie.infrastructure.persistence.models import EventModel
from shared.activity import api as activity
from shared.backoffice_kit.views import introuvable

from .admin_views import EventView


class DeviceInput(serializers.Serializer):
    status = serializers.ChoiceField([entry.AUTHORIZED, entry.REVOKED])
    role = serializers.ChoiceField([entry.RECEPTION, entry.PROTOCOL], required=False)


class MainInput(serializers.Serializer):
    stopped = serializers.BooleanField(default=False)


class ProtocolInput(serializers.Serializer):
    protocol_name = serializers.CharField(max_length=80, allow_blank=True)
    protocol_phone = serializers.CharField(max_length=40, allow_blank=True)


def _entrance(event: EventModel) -> dict:
    service = entry_service()
    moments = []
    for moment in event.moments.filter(entry_control=True):
        entered, expected = service.counts(moment.pk)
        moments.append({'id': moment.pk, 'name': moment.name, 'entered': entered, 'expected': expected})
    return {
        'link': event.entry_link, 'manager_code': event.manager_code, 'moments': moments,
        'by_hand': service.by_hand(event.pk),
        # More people in than places, after a cut
        'over': [{'id': p.id, 'name': p.holder, 'places': p.places, 'entered': p.entered}
                 for p in service.over_full(event.pk)],
        'protocol_name': event.protocol_name, 'protocol_phone': event.protocol_phone,
        'devices': [{'id': d.id, 'label': d.label, 'person': d.person, 'number': d.number, 'status': d.status,
                     'role': d.role, 'is_main': d.is_main, 'seen_at': d.seen_at, 'list_at': d.list_at,
                     'list_count': d.list_count}
                    for d in service.devices(event.pk)],
    }


class EntranceView(EventView):
    def get(self, request, event_id):
        event = EventModel.objects.filter(pk=event_id).first()
        return Response(_entrance(event)) if event else introuvable('Événement')

    def patch(self, request, event_id):
        """Who receives the guests of honour."""
        data = ProtocolInput(data=request.data)
        data.is_valid(raise_exception=True)
        given = data.validated_data['protocol_phone'].strip()
        if given and not phone(given):
            raise EventRefused({'protocol_phone': ['Ce numéro est incomplet. Hors du Togo, commencez par l’indicatif, par exemple +33.']})
        event = EventModel.objects.filter(pk=event_id).first()
        if event is None:
            return introuvable('Événement')
        event.protocol_name, event.protocol_phone = data.validated_data['protocol_name'].strip(), phone(given)
        event.save(update_fields=['protocol_name', 'protocol_phone', 'updated_at'])
        return Response(_entrance(event))


class EntranceDeviceView(EventView):
    """PATCH {status}: accepts a phone, or takes its access away."""

    def patch(self, request, event_id, device_id):
        data = DeviceInput(data=request.data)
        data.is_valid(raise_exception=True)
        event = EventModel.objects.filter(pk=event_id).first()
        if event is None or not entry_service().set_status(event_id, device_id, **data.validated_data):
            return introuvable('Téléphone')
        activity.record('billetterie_entry_device', request, actor=request.user, id=str(event_id), libelle=event.title,
                        statut=data.validated_data['status'])
        return Response(_entrance(event))


class EntranceMainView(EventView):
    """POST {stopped}: chooses the only phone that goes on without network (R29)."""

    def post(self, request, event_id, device_id):
        data = MainInput(data=request.data)
        data.is_valid(raise_exception=True)
        event = EventModel.objects.filter(pk=event_id).first()
        try:
            if event is None or not entry_service().set_main(event_id, device_id, data.validated_data['stopped']):
                return introuvable('Téléphone')
        except EntryRefused as refused:
            return Response({'code': refused.code, **refused.details}, status=status.HTTP_409_CONFLICT)
        activity.record('billetterie_entry_device', request, actor=request.user, id=str(event_id), libelle=event.title,
                        statut='main')
        return Response(_entrance(event))
