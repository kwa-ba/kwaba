"""Public events, for anyone. A private event, a draft or a cancelled event answers 404, like an unknown one."""
from django.db.models import Max, Min
from django.utils import timezone
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.invitation import LANGUAGES
from apps.billetterie.domain.orders import remaining
from apps.billetterie.infrastructure.container import event_service, order_service
from apps.billetterie.infrastructure.persistence.invitation_models import VoiceModel
from apps.billetterie.infrastructure.persistence.repositories import public_events, to_event
from config.site import exiger_module
from shared.backoffice_kit.views import introuvable, paginer


def poster_address(request, event: Event) -> str | None:
    return request.build_absolute_uri(event.poster_url) if event.poster_url else None


def voices_json(request, event_id) -> list[dict]:
    return [{'language': v.language, 'name': LANGUAGES[v.language], 'url': request.build_absolute_uri(v.file.url)}
            for v in VoiceModel.objects.filter(event_id=event_id)]


def public_json(request, event: Event, taken: dict) -> dict:
    """Without the capacity, the reserve nor the number of tickets: they belong to the organizer."""
    return {
        'id': event.id, 'title': event.title, 'description': event.description,
        'poster': poster_address(request, event),
        'moments': [{'id': m.id, 'name': m.name, 'starts_at': m.starts_at, 'ends_at': m.ends_at, 'place': m.place,
                     'categories': [{'id': c.id, 'name': c.name, 'price': c.price, 'places': c.places,
                                     # What one order can take now, not what is left in all
                                     'max_per_order': min(c.max_per_order, remaining(c, taken.get(c.id, 0))), 'perks': c.perks} for c in m.categories]}
                    for m in event.moments],
    }


def _shown(request, events: list[Event]) -> list[dict]:
    taken = order_service().taken([c.id for e in events for m in e.moments for c in m.categories])
    return [public_json(request, event, taken) for event in events]


class PublicView(APIView):
    permission_classes = [AllowAny]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        exiger_module('billetterie')


class PublicEventsView(PublicView):
    """GET ?page=: the events not over yet, the next one first."""

    def get(self, request):
        events = (public_events().annotate(first=Min('moments__starts_at'), last=Max('moments__ends_at'))
                  .filter(last__gt=timezone.now()).order_by('first', 'title'))
        return paginer(request, events, lambda models: _shown(request, [to_event(m) for m in models]), en_lot=True)


class PublicEventView(PublicView):
    def get(self, request, event_id):
        event = event_service().get_public(event_id)
        return Response(_shown(request, [event])[0]) if event else introuvable('Événement')
