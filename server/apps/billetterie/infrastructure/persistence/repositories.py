import uuid
from collections.abc import Callable
from datetime import datetime

from django.db import transaction

from apps.billetterie.application.ports import EventRepository
from apps.billetterie.domain.changes import Change, Former
from apps.billetterie.domain.entities import PUBLIC, PUBLISHED, Category, Event, Moment

from .models import EventChangeModel, EventModel, EventMomentModel, TicketCategoryModel

EVENT_FIELDS = ('kind', 'title', 'description', 'status', 'cancelled_at', 'cancellation_reason', 'force_majeure', 'partners', 'style',
                'card', 'answers_until', 'zones', 'protocol_name', 'protocol_phone', 'host_link', 'created_by_id')
MOMENT_FIELDS = ('name', 'starts_at', 'ends_at', 'place', 'capacity', 'reserve', 'entry_control')
CATEGORY_FIELDS = ('name', 'price', 'quantity', 'places', 'max_per_order', 'perks')
WITH_ALL = 'moments__categories'


def public_events():
    """Events anyone may see: public and published."""
    return EventModel.objects.filter(kind=PUBLIC, status=PUBLISHED).prefetch_related(WITH_ALL)


def _to_category(model: TicketCategoryModel) -> Category:
    return Category(id=model.pk, **{name: getattr(model, name) for name in CATEGORY_FIELDS})


def to_event(model: EventModel) -> Event:
    return Event(id=model.pk, poster_url=model.poster.url if model.poster else '', created_at=model.created_at, updated_at=model.updated_at,
                 moments=[Moment(id=m.pk, categories=[_to_category(c) for c in m.categories.all()],
                                 **{name: getattr(m, name) for name in MOMENT_FIELDS})
                          for m in model.moments.all()],
                 **{name: getattr(model, name) for name in EVENT_FIELDS})


def _save_categories(moment: EventMomentModel, categories: list[Category]) -> None:
    known = set(moment.categories.values_list('pk', flat=True))
    kept = {c.id for c in categories if c.id in known}
    moment.categories.exclude(pk__in=kept).delete()
    for position, category in enumerate(categories):
        values = {'position': position, **{name: getattr(category, name) for name in CATEGORY_FIELDS}}
        if category.id in kept:
            kept.discard(category.id)
            TicketCategoryModel.objects.filter(pk=category.id).update(**values)
        else:
            TicketCategoryModel.objects.create(moment=moment, **values)


def _save_moments(model: EventModel, moments: list[Moment]) -> None:
    """A moment sent with its id keeps it; the ones no longer sent are deleted."""
    known = set(model.moments.values_list('pk', flat=True))
    kept = {m.id for m in moments if m.id in known}
    model.moments.exclude(pk__in=kept).delete()
    for moment in moments:
        values = {name: getattr(moment, name) for name in MOMENT_FIELDS}
        if moment.id in kept:
            kept.discard(moment.id)
            EventMomentModel.objects.filter(pk=moment.id).update(**values)
            saved = EventMomentModel(pk=moment.id)
        else:
            saved = EventMomentModel.objects.create(event=model, **values)
        _save_categories(saved, moment.categories)


class DjangoEventRepository(EventRepository):
    def get(self, event_id: uuid.UUID) -> Event | None:
        model = EventModel.objects.prefetch_related(WITH_ALL).filter(pk=event_id).first()
        return to_event(model) if model else None

    def of_host_link(self, link: str) -> Event | None:
        model = EventModel.objects.prefetch_related(WITH_ALL).filter(host_link=link).first()
        return to_event(model) if model else None

    def get_public(self, event_id: uuid.UUID) -> Event | None:
        model = public_events().filter(pk=event_id).first()
        return to_event(model) if model else None

    @transaction.atomic
    def add(self, event: Event) -> Event:
        model = EventModel.objects.create(**{name: getattr(event, name) for name in EVENT_FIELDS})
        _save_moments(model, event.moments)
        return self.get(model.pk)

    @transaction.atomic
    def set_poster(self, event_id: uuid.UUID, image) -> Event | None:
        model = EventModel.objects.select_for_update().filter(pk=event_id).first()
        if model is None:
            return None
        previous = model.poster.name
        if image is None:
            model.poster = ''
        else:
            model.poster.save(f'{uuid.uuid4().hex}.jpg', image, save=False)
        model.save(update_fields=['poster', 'updated_at'])
        if previous:
            # Once the change is certain: an error would otherwise leave an event without its file
            transaction.on_commit(lambda: model.poster.storage.delete(previous))
        return self.get(event_id)

    @transaction.atomic
    def change(self, event_id: uuid.UUID, action: Callable[[Event], None]) -> Event | None:
        model = EventModel.objects.select_for_update().filter(pk=event_id).first()
        if model is None:
            return None
        event = to_event(model)
        action(event)
        for name in EVENT_FIELDS:
            setattr(model, name, getattr(event, name))
        model.save()
        _save_moments(model, event.moments)
        return self.get(event_id)

    def add_change(self, change: Change) -> None:
        EventChangeModel.objects.create(
            event_id=change.event_id, made_at=change.made_at, made_by_id=change.made_by_id,
            former=[{'moment': str(f.moment_id), 'starts_at': f.starts_at.isoformat(), 'ends_at': f.ends_at.isoformat(),
                     'place': f.place} for f in change.former])

    def changes(self, event_id: uuid.UUID) -> list[Change]:
        return [Change(id=m.pk, event_id=m.event_id, made_at=m.made_at, made_by_id=m.made_by_id, former=[
            Former(uuid.UUID(f['moment']), datetime.fromisoformat(f['starts_at']), datetime.fromisoformat(f['ends_at']),
                   f['place']) for f in m.former]) for m in EventChangeModel.objects.filter(event_id=event_id)]
