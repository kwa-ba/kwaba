"""Events in the back-office (ADR-068). Every route answers 404 while MODULE_BILLETTERIE is off."""
from rest_framework import serializers, status
from rest_framework.response import Response

from apps.billetterie.domain.entities import KINDS, STATUSES, Category, Event, Moment
from apps.billetterie.domain.exceptions import EventRefused, TransitionRefused
from apps.billetterie.infrastructure.container import event_service
from apps.billetterie.infrastructure.persistence.models import EventModel
from apps.billetterie.infrastructure.persistence.repositories import WITH_ALL, to_event
from config.site import exiger_module
from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin, introuvable, motif, paginer


class CategoryInput(serializers.Serializer):
    id = serializers.UUIDField(required=False)
    name = serializers.CharField()
    price = serializers.IntegerField()
    quantity = serializers.IntegerField()
    places = serializers.IntegerField(default=1)
    max_per_order = serializers.IntegerField(default=10)
    perks = serializers.ListField(child=serializers.CharField(), default=list)


class MomentInput(serializers.Serializer):
    id = serializers.UUIDField(required=False)
    name = serializers.CharField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    place = serializers.CharField()
    capacity = serializers.IntegerField()
    reserve = serializers.IntegerField(default=0)
    entry_control = serializers.BooleanField(default=True)
    categories = CategoryInput(many=True, default=list)


class EventInput(serializers.Serializer):
    kind = serializers.CharField()
    title = serializers.CharField()
    description = serializers.CharField(required=False, allow_blank=True)
    moments = MomentInput(many=True, required=False)

    def values(self) -> dict:
        data = dict(self.validated_data)
        if 'moments' in data:
            data['moments'] = [Moment(**{**m, 'categories': [Category(**c) for c in m['categories']]})
                               for m in data['moments']]
        return data


class EventChange(EventInput):
    """Only the fields sent change; a moment sent is always complete (so not `partial=True`)."""
    kind = serializers.CharField(required=False)
    title = serializers.CharField(required=False)


def category_json(category: Category) -> dict:
    return {'id': category.id, 'name': category.name, 'price': category.price, 'quantity': category.quantity,
            'places': category.places, 'max_per_order': category.max_per_order, 'perks': category.perks}


def event_json(event: Event) -> dict:
    return {
        'id': event.id, 'kind': event.kind, 'title': event.title, 'description': event.description,
        'status': event.status, 'cancelled_at': event.cancelled_at, 'cancellation_reason': event.cancellation_reason,
        'force_majeure': event.force_majeure,
        'created_at': event.created_at, 'updated_at': event.updated_at,
        'moments': [{'id': m.id, 'name': m.name, 'starts_at': m.starts_at, 'ends_at': m.ends_at, 'place': m.place,
                     'capacity': m.capacity, 'reserve': m.reserve, 'available': m.available,
                     'entry_control': m.entry_control,
                     'categories': [category_json(c) for c in m.categories]} for m in event.moments],
    }


class EventView(VueAdmin):
    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        exiger_module('billetterie')

    def handle_exception(self, exc):
        if isinstance(exc, EventRefused):
            return Response(exc.errors, status=status.HTTP_400_BAD_REQUEST)
        if isinstance(exc, TransitionRefused):
            return Response({'detail': str(exc)}, status=status.HTTP_409_CONFLICT)
        return super().handle_exception(exc)

    def answer(self, request, event: Event | None, action: str, **details) -> Response:
        if event is None:
            return introuvable('Événement')
        activity.record(action, request, actor=request.user, id=str(event.id), libelle=event.title, **details)
        return Response(event_json(event))


class EventsAdminView(EventView):
    """GET ?kind=&status=&page=: the events, newest first. POST: creates a draft."""

    def get(self, request):
        events = EventModel.objects.prefetch_related(WITH_ALL)
        for name, allowed in (('kind', KINDS), ('status', STATUSES)):
            if request.query_params.get(name) in allowed:
                events = events.filter(**{name: request.query_params[name]})
        return paginer(request, events, lambda model: event_json(to_event(model)))

    def post(self, request):
        entry = EventInput(data=request.data)
        entry.is_valid(raise_exception=True)
        response = self.answer(request, event_service().create(entry.values(), request.user.pk),
                               'billetterie_event_saved')
        response.status_code = status.HTTP_201_CREATED
        return response


class EventAdminView(EventView):
    """GET: an event. PATCH: corrects a draft; `moments`, when sent, replaces the whole list."""

    def get(self, request, event_id):
        event = event_service().get(event_id)
        return Response(event_json(event)) if event else introuvable('Événement')

    def patch(self, request, event_id):
        entry = EventChange(data=request.data)
        entry.is_valid(raise_exception=True)
        return self.answer(request, event_service().update(event_id, entry.values()), 'billetterie_event_saved')


class EventPublicationView(EventView):
    def post(self, request, event_id):
        return self.answer(request, event_service().publish(event_id), 'billetterie_event_published')


class EventCancellationView(EventView):
    """POST {motif, force_majeure}: cancels the event and settles its rides. The amounts are recorded, not sent."""

    def post(self, request, event_id):
        reason, refused = motif(request.data.get('motif'))
        if refused:
            return refused
        force_majeure = request.data.get('force_majeure', False)
        if not isinstance(force_majeure, bool):
            raise EventRefused({'force_majeure': ['Répondez par oui ou par non.']})
        event = event_service().cancel(event_id, reason, request.user.pk, force_majeure)
        return self.answer(request, event, 'billetterie_event_cancelled', motif=reason, force_majeure=force_majeure)
