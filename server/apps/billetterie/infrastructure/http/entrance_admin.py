"""Entrance of an event in the back-office: link and code for the reception, phones, people in."""
from rest_framework import serializers
from rest_framework.response import Response

from apps.billetterie.domain import entry
from apps.billetterie.infrastructure.container import entry_service
from apps.billetterie.infrastructure.persistence.models import EventModel
from shared.activity import api as activity
from shared.backoffice_kit.views import introuvable

from .admin_views import EventView


class DeviceInput(serializers.Serializer):
    status = serializers.ChoiceField([entry.AUTHORIZED, entry.REVOKED])


def _entrance(event: EventModel) -> dict:
    service = entry_service()
    moments = []
    for moment in event.moments.filter(entry_control=True):
        entered, expected = service.counts(moment.pk)
        moments.append({'id': moment.pk, 'name': moment.name, 'entered': entered, 'expected': expected})
    return {
        'link': event.entry_link, 'manager_code': event.manager_code, 'moments': moments,
        'devices': [{'id': d.id, 'label': d.label, 'person': d.person, 'number': d.number, 'status': d.status}
                    for d in service.devices(event.pk)],
    }


class EntranceView(EventView):
    def get(self, request, event_id):
        event = EventModel.objects.filter(pk=event_id).first()
        return Response(_entrance(event)) if event else introuvable('Événement')


class EntranceDeviceView(EventView):
    """PATCH {status}: accepts a phone, or takes its access away."""

    def patch(self, request, event_id, device_id):
        data = DeviceInput(data=request.data)
        data.is_valid(raise_exception=True)
        event = EventModel.objects.filter(pk=event_id).first()
        if event is None or not entry_service().set_status(event_id, device_id, data.validated_data['status']):
            return introuvable('Téléphone')
        activity.record('billetterie_entry_device', request, actor=request.user, id=str(event_id), libelle=event.title,
                        statut=data.validated_data['status'])
        return Response(_entrance(event))
