"""Page of the host (ADR-076), opened by a secret link the team can close. It follows the list without changing it, and
decides on the other phones. Neither the numbers of the guests, nor their links, nor their QR codes are sent."""
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.billetterie.domain import guests
from apps.billetterie.domain.entities import PRIVATE, Event
from apps.billetterie.domain.exceptions import TransitionRefused
from apps.billetterie.domain.guests import Household
from apps.billetterie.infrastructure.container import entry_service, event_service, guest_service, invitation_service
from shared.backoffice_kit.views import introuvable
from shared.securite.limites import limite_ip

from .guest_views import counts_json, groups_json, requests_json
from .public_views import PublicView, voices_json


def _household_json(h: Household, arrived: dict) -> dict:
    return {'id': h.id, 'name': h.name, 'places': h.places, 'moments': h.moment_ids, 'coming': h.coming, 'people': h.people,
            'children': h.children, 'honour': h.honour, 'arrived': arrived.get(h.id, 0),
            'group': h.group_id}


def host_json(request, event: Event) -> dict:
    households = guest_service().read(event.id)[1]
    arrived: dict = {}
    for found in guest_service().codes(event.id):
        arrived[found.household_id] = max(arrived.get(found.household_id, 0), found.entered)
    counts = {c['id']: c for c in counts_json(event, households)}
    return {
        'status': event.status, 'title': event.title, 'style': event.style or None, 'card': event.card or None,
        'voices': voices_json(request, event), 'answers_until': guests.answers_until(event),
        'moments': [{**counts[m.id], 'starts_at': m.starts_at, 'ends_at': m.ends_at, 'place': m.place,
                     'entered': entry_service().counts(m.id)[0] if m.entry_control else None} for m in event.moments],
        'households': [_household_json(h, arrived) for h in households],
        'groups': groups_json(event.id, households),
        'requests': requests_json(event.id, households),
        # Households that still believe the former date or place, or that it takes place
        'to_warn': len(guest_service().to_warn(event, households)),
    }


class HostView(PublicView):
    throttle_classes = [limite_ip('billetterie_hote', 600, 3600)]

    def get(self, request, link):
        event = self.event(link)
        return Response(host_json(request, event)) if event else introuvable('Événement')

    @staticmethod
    def event(link: str) -> Event | None:
        event = event_service().events.of_host_link(link)
        return event if event and event.kind == PRIVATE else None

    def handle_exception(self, exc):
        if isinstance(exc, TransitionRefused):
            return Response({'detail': str(exc)}, status=status.HTTP_409_CONFLICT)
        return super().handle_exception(exc)

    def finalize_response(self, request, response, *args, **kwargs):
        response = super().finalize_response(request, response, *args, **kwargs)
        response['Cache-Control'] = 'no-store'
        return response


class HostPhoneView(HostView):
    """PATCH {accepted}: another phone may show the card of a household, or not."""
    http_method_names = ['patch', 'options']

    def patch(self, request, link, phone_id):
        event = self.event(link)
        accepted = serializers.BooleanField().to_internal_value(request.data.get('accepted'))
        if event is None or not invitation_service().decide(event.id, phone_id, accepted):
            return introuvable('Demande')
        return Response(host_json(request, event))
