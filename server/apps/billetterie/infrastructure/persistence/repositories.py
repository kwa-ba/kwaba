import uuid
from collections.abc import Callable

from django.db import transaction

from apps.billetterie.application.ports import EventRepository
from apps.billetterie.domain.entities import Event, Moment

from .models import EventModel, EventMomentModel

EVENT_FIELDS = ('kind', 'title', 'description', 'status', 'cancelled_at', 'cancellation_reason', 'force_majeure',
                'created_by_id')
MOMENT_FIELDS = ('name', 'starts_at', 'ends_at', 'place', 'capacity', 'reserve', 'entry_control')


def to_event(model: EventModel) -> Event:
    return Event(id=model.pk, created_at=model.created_at, updated_at=model.updated_at,
                 moments=[Moment(id=m.pk, **{name: getattr(m, name) for name in MOMENT_FIELDS})
                          for m in model.moments.all()],
                 **{name: getattr(model, name) for name in EVENT_FIELDS})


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
        else:
            EventMomentModel.objects.create(event=model, **values)


class DjangoEventRepository(EventRepository):
    def get(self, event_id: uuid.UUID) -> Event | None:
        model = EventModel.objects.prefetch_related('moments').filter(pk=event_id).first()
        return to_event(model) if model else None

    @transaction.atomic
    def add(self, event: Event) -> Event:
        model = EventModel.objects.create(**{name: getattr(event, name) for name in EVENT_FIELDS})
        _save_moments(model, event.moments)
        return self.get(model.pk)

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
