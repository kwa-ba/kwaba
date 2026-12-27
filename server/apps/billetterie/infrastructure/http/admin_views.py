"""Events in the back-office (ADR-068). Every route answers 404 while MODULE_BILLETTERIE is off."""
from datetime import timedelta

from rest_framework import serializers, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from apps.billetterie.domain.changes import Wanted, news
from apps.billetterie.domain.entities import CANCELLED, KINDS, PUBLIC, STATUSES, Category, Event, Moment
from apps.billetterie.domain.exceptions import EventRefused, TransitionRefused
from apps.billetterie.domain.orders import FAILURES_MAX
from apps.billetterie.domain.guests import check_private
from apps.billetterie.domain.invitation import LANGUAGES, VOICE_SIZE_MAX, voice_kind
from apps.billetterie.infrastructure.container import event_service, guest_service, invitation_service, order_service, ride_service
from apps.billetterie.infrastructure.persistence.invitation_repository import set_voice
from apps.billetterie.infrastructure.persistence.models import EventModel
from apps.billetterie.infrastructure.persistence.repositories import WITH_ALL, to_event
from config.site import exiger_module
from shared.activity import api as activity
from shared.backoffice_kit.views import VueAdmin, introuvable, motif, paginer
from shared.media.photos import InvalidPhoto, normalize_photo

from .public_views import news_json, poster_address, voices_json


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


def category_json(category: Category, taken: dict) -> dict:
    return {'id': category.id, 'name': category.name, 'price': category.price, 'quantity': category.quantity,
            'places': category.places, 'max_per_order': category.max_per_order, 'perks': category.perks,
            # Tickets paid, or held by an order being paid
            'taken': taken.get(category.id, 0)}


def _taken(events: list[Event]) -> dict:
    return order_service().taken([c.id for e in events for m in e.moments for c in m.categories])


def event_json(request, event: Event, taken: dict) -> dict:
    return {
        'id': event.id, 'kind': event.kind, 'title': event.title, 'description': event.description,
        'status': event.status, 'cancelled_at': event.cancelled_at, 'cancellation_reason': event.cancellation_reason,
        'force_majeure': event.force_majeure, 'poster': poster_address(request, event),
        'partners': event.partners,
        'style': event.style or None, 'card': event.card or None, 'host_link': event.host_link, 'voices': voices_json(request, event, outdated=True),
        'created_at': event.created_at, 'updated_at': event.updated_at,
        'moments': [{'id': m.id, 'name': m.name, 'starts_at': m.starts_at, 'ends_at': m.ends_at, 'place': m.place,
                     'capacity': m.capacity, 'reserve': m.reserve, 'available': m.available,
                     'entry_control': m.entry_control,
                     'categories': [category_json(c, taken) for c in m.categories]} for m in event.moments],
    }


def warnings_json(event: Event) -> dict | None:
    """Who still has to be told of the last change or of the cancellation; None if nothing changed."""
    made = event_service().changes(event.id)
    if not made and event.status != CANCELLED:
        return None
    service = order_service()
    waiting = ([o for o in service.orders.bought(event.id) if service.must_warn(o, event, made)]
               if event.kind == PUBLIC else [])
    before = made[-1].made_at - timedelta(microseconds=1) if made else None
    return {
        'at': event.cancelled_at or made[-1].made_at,
        # What the last change replaced
        'moments': [news_json(n) for n in news(event, made, before)],
        'households': len(guest_service().to_warn(event, guest_service().read(event.id)[1])) if event.kind != PUBLIC else 0,
        'buyers': len(waiting),
        # Their e-mail does not arrive: the team calls them
        'to_call': [{'name': o.name, 'phone': o.phone, 'email': o.email} for o in waiting
                    if o.warning_failures >= FAILURES_MAX],
        # Booked for the former hour
        'rides': sum(not r.is_settled for r in ride_service().of_event(event.id)),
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
        return Response(self.shown(event))

    def shown(self, event: Event) -> dict:
        return {**event_json(self.request, event, _taken([event])), 'warnings': warnings_json(event)}


class EventsAdminView(EventView):
    """GET ?kind=&status=&page=: the events, newest first. POST: creates a draft."""

    def get(self, request):
        events = EventModel.objects.prefetch_related(WITH_ALL)
        for name, allowed in (('kind', KINDS), ('status', STATUSES)):
            if request.query_params.get(name) in allowed:
                events = events.filter(**{name: request.query_params[name]})
        return paginer(request, events, self._page, en_lot=True)

    def _page(self, models) -> list[dict]:
        events = [to_event(m) for m in models]
        taken = _taken(events)
        return [event_json(self.request, event, taken) for event in events]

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
        return Response(self.shown(event)) if event else introuvable('Événement')

    def patch(self, request, event_id):
        entry = EventChange(data=request.data)
        entry.is_valid(raise_exception=True)
        return self.answer(request, event_service().update(event_id, entry.values()), 'billetterie_event_saved')


class EventPublicationView(EventView):
    def post(self, request, event_id):
        return self.answer(request, event_service().publish(event_id), 'billetterie_event_published')


class MoveInput(serializers.Serializer):
    id = serializers.UUIDField()
    starts_at = serializers.DateTimeField()
    ends_at = serializers.DateTimeField()
    place = serializers.CharField()


class EventMoveView(EventView):
    """POST {moments: [{id, starts_at, ends_at, place}]}: new date or place of a published event (ADR-078)."""

    def post(self, request, event_id):
        entry = MoveInput(data=request.data.get('moments'), many=True, allow_empty=False, max_length=10)
        entry.is_valid(raise_exception=True)
        wanted = [Wanted(**m) for m in entry.validated_data]
        return self.answer(request, event_service().move(event_id, wanted, request.user.pk), 'billetterie_event_moved')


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


class EventPosterView(EventView):
    """PUT (multipart, `image`): the poster, re-encoded without its metadata. DELETE: takes it out."""
    parser_classes = [MultiPartParser]

    def put(self, request, event_id):
        upload = request.FILES.get('image')
        if upload is None:
            raise EventRefused({'image': ['Choisissez une image.']})
        try:
            image, _, _ = normalize_photo(upload)
        except InvalidPhoto as refusal:
            raise EventRefused({'image': [str(refusal)]}) from None
        return self.answer(request, event_service().set_poster(event_id, image), 'billetterie_event_saved')

    def delete(self, request, event_id):
        return self.answer(request, event_service().set_poster(event_id, None), 'billetterie_event_saved')


class PartnersInput(serializers.Serializer):
    partners = serializers.ListField(child=serializers.CharField(allow_blank=True, max_length=200), allow_empty=True, max_length=50)


class EventPartnersView(EventView):
    """PUT {partners: [names]}: the names engraved on the crown of the public page (ADR-080)."""

    def put(self, request, event_id):
        entry = PartnersInput(data=request.data)
        entry.is_valid(raise_exception=True)
        event = event_service().set_partners(event_id, entry.validated_data['partners'])
        return self.answer(request, event, 'billetterie_event_saved')


class EventStyleView(EventView):
    """PUT: colours, QR code and clothes of the guests, all at once."""

    def put(self, request, event_id):
        if not isinstance(request.data, dict):
            raise EventRefused({'style': ['Ce style est incomplet.']})
        return self.answer(request, event_service().set_style(event_id, request.data), 'billetterie_event_saved')


class EventCardView(EventView):
    """PUT: text of the invitation, and who to call."""

    def put(self, request, event_id):
        if not isinstance(request.data, dict):
            raise EventRefused({'card': ['Ce texte est incomplet.']})
        return self.answer(request, invitation_service().set_card(event_id, request.data), 'billetterie_event_saved')


class EventVoiceView(EventView):
    """PUT (multipart, `file`): the invitation said in one language. DELETE: takes it out."""
    parser_classes = [MultiPartParser]

    def put(self, request, event_id, language):
        upload = request.FILES.get('file')
        if upload is None or upload.size > VOICE_SIZE_MAX:
            raise EventRefused({'file': ['Choisissez un enregistrement de 4 Mo au maximum.']})
        content = upload.read()
        kind = voice_kind(content)
        if kind is None:
            raise EventRefused({'file': ['Envoyez un enregistrement MP3, M4A, OGG ou WebM.']})
        return self._set(request, event_id, language, content, kind)

    def delete(self, request, event_id, language):
        return self._set(request, event_id, language, None)

    def _set(self, request, event_id, language, content, kind=''):
        event = event_service().get(event_id)
        if event is None or language not in LANGUAGES:
            return introuvable('Événement')
        check_private(event)
        set_voice(event_id, language, content, kind)
        return self.answer(request, event, 'billetterie_event_saved')
