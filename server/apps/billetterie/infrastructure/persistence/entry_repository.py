import uuid
from dataclasses import replace
from collections.abc import Iterable

from django.db import transaction
from django.db.models import F, Q, Sum
from django.db.models.functions import Coalesce

from apps.billetterie.application.ports import EntryRepository
from apps.billetterie.domain import entry
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.entry import EXCEPTION, Device, Entry, Pass

from .entry_models import EntryDeviceModel, EntryModel, PassModel
from .invitation_models import RetiredCodeModel
from .models import EventModel
from .repositories import to_event

PASS_FIELDS = ('event_id', 'moment_id', 'order_id', 'household_id', 'code', 'token', 'number', 'label', 'holder', 'places',
               'cancelled')
DEVICE_FIELDS = ('event_id', 'token', 'number', 'person', 'label', 'status', 'role', 'is_main', 'seen_at', 'list_at',
                 'list_count')
ENTRY_FIELDS = ('event_id', 'moment_id', 'device_id', 'attempt', 'count', 'how', 'name', 'reason', 'at', 'undone_at', 'offline')
SEARCH_MAX = 20


def _people(entries) -> int:
    return entries.filter(undone_at=None).aggregate(n=Sum('count'))['n'] or 0


def _with_people(passes):
    """People in, counted in one query for a whole list."""
    return passes.annotate(people=Coalesce(Sum('entries__count', filter=Q(entries__undone_at=None)), 0))


def to_pass(model: PassModel) -> Pass:
    home = model.household
    seen = {'table': home.table.number if home.table else None, 'escort': home.no_smartphone, 'honour': home.honour,
            'title': home.title, 'phone_end': (home.phone or home.helper_phone)[-entry.PHONE_END:]} if home else {}
    entered = model.people if hasattr(model, 'people') else _people(model.entries)
    return Pass(id=model.pk, entered=entered, **seen, **{name: getattr(model, name) for name in PASS_FIELDS})


def _to_device(model: EntryDeviceModel) -> Device:
    return Device(id=model.pk, **{name: getattr(model, name) for name in DEVICE_FIELDS})


def _to_entry(model: EntryModel) -> Entry:
    return Entry(id=model.pk, pass_id=model.ticket_id, **{name: getattr(model, name) for name in ENTRY_FIELDS})


class DjangoEntryRepository(EntryRepository):
    def atomic(self):
        return transaction.atomic()

    def event_of_link(self, link: str) -> Event | None:
        model = EventModel.objects.filter(entry_link=link).first()
        return to_event(model) if model else None

    def event(self, event_id: uuid.UUID, *, lock: bool = False) -> Event:
        events = EventModel.objects.select_for_update() if lock else EventModel.objects
        return to_event(events.get(pk=event_id))

    def add_passes(self, passes: Iterable[Pass]) -> None:
        PassModel.objects.bulk_create(PassModel(**{name: getattr(p, name) for name in PASS_FIELDS}) for p in passes)

    def numbers_of_orders(self, order_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
        found: dict[uuid.UUID, list[str]] = {}
        for order_id, number in PassModel.objects.filter(order_id__in=order_ids).values_list('order_id', 'number'):
            found.setdefault(order_id, []).append(number)
        return found

    def passes_of_order(self, order_id: uuid.UUID) -> list[Pass]:
        return [to_pass(m) for m in PassModel.objects.filter(order_id=order_id)]

    def pass_of_link(self, token: str) -> Pass | None:
        model = PassModel.objects.filter(token=token).first()
        return to_pass(model) if model else None

    def pass_to_enter(self, *, code: str | None = None, pass_id: uuid.UUID | None = None) -> Pass | None:
        # Two phones reading the same code wait for each other here
        found = PassModel.objects.select_for_update().filter(**({'code': code} if code else {'pk': pass_id})).first()
        if found:
            return to_pass(found)
        # Replaced code (R8)
        former = RetiredCodeModel.objects.filter(code=code).select_related('ticket').first() if code else None
        return replace(to_pass(former.ticket), cancelled=True) if former else None

    def search(self, moment_id: uuid.UUID, text: str) -> list[Pass]:
        found = PassModel.objects.filter(moment_id=moment_id, cancelled=False)
        for word in text.split():
            found = found.filter(Q(holder__icontains=word) | Q(number__icontains=word))
        return [to_pass(m) for m in found.select_related('household__table').order_by('holder', 'number')[:SEARCH_MAX]]

    def honour(self, moment_id: uuid.UUID) -> list[Pass]:
        return [to_pass(m) for m in PassModel.objects.filter(moment_id=moment_id, cancelled=False, household__honour=True)
                .select_related('household__table').order_by('holder')]

    def cancel_passes(self, event_id: uuid.UUID) -> None:
        PassModel.objects.filter(event_id=event_id).update(cancelled=True)

    def cancel_passes_of_order(self, order_id: uuid.UUID) -> None:
        PassModel.objects.filter(order_id=order_id).update(cancelled=True)

    def device(self, token: str) -> Device | None:
        model = EntryDeviceModel.objects.filter(token=token).first()
        return _to_device(model) if model else None

    def devices(self, event_id: uuid.UUID) -> list[Device]:
        return [_to_device(m) for m in EntryDeviceModel.objects.filter(event_id=event_id)]

    def add_device(self, device: Device) -> Device:
        return _to_device(EntryDeviceModel.objects.create(**{name: getattr(device, name) for name in DEVICE_FIELDS}))

    def set_device_status(self, event_id: uuid.UUID, device_id: uuid.UUID, status: str, role: str | None = None) -> bool:
        values = {'status': status, **({'role': role} if role else {})}
        return bool(EntryDeviceModel.objects.filter(event_id=event_id, pk=device_id).update(**values))

    def set_main(self, event_id: uuid.UUID, device_id: uuid.UUID | None) -> None:
        devices = EntryDeviceModel.objects.filter(event_id=event_id)
        devices.filter(is_main=True).exclude(pk=device_id).update(is_main=False)
        if device_id:
            devices.filter(pk=device_id).update(is_main=True)

    def touch(self, device_id: uuid.UUID, at) -> None:
        EntryDeviceModel.objects.filter(pk=device_id).update(seen_at=at)

    def list_kept(self, device_id: uuid.UUID, at, count: int) -> None:
        EntryDeviceModel.objects.filter(pk=device_id).update(seen_at=at, list_at=at, list_count=count)

    def all_passes(self, moment_ids: list[uuid.UUID]) -> list[Pass]:
        found = PassModel.objects.filter(moment_id__in=moment_ids).select_related('household__table')
        return [to_pass(m) for m in _with_people(found).order_by('holder', 'number')]

    def retired_codes(self, moment_ids: list[uuid.UUID]) -> list[tuple[str, uuid.UUID]]:
        return list(RetiredCodeModel.objects.filter(ticket__moment_id__in=moment_ids).values_list('code', 'ticket_id'))

    def over_full(self, event_id: uuid.UUID) -> list[Pass]:
        found = PassModel.objects.filter(event_id=event_id).select_related('household__table')
        return [to_pass(m) for m in _with_people(found).filter(people__gt=F('places')).order_by('holder')]

    def entry_of_attempt(self, attempt: uuid.UUID) -> Entry | None:
        model = EntryModel.objects.filter(attempt=attempt).first()
        return _to_entry(model) if model else None

    def add_entry(self, entry: Entry) -> Entry:
        return _to_entry(EntryModel.objects.create(ticket_id=entry.pass_id,
                                                   **{name: getattr(entry, name) for name in ENTRY_FIELDS}))

    def undo(self, event_id: uuid.UUID, entry_id: uuid.UUID, at) -> bool:
        return bool(EntryModel.objects.filter(event_id=event_id, pk=entry_id, undone_at=None).update(undone_at=at))

    def last_entries(self, pass_id: uuid.UUID) -> list[tuple[Entry, str]]:
        found = EntryModel.objects.filter(ticket_id=pass_id, undone_at=None).select_related('device')
        return [(_to_entry(m), m.device.label) for m in found]

    def exceptions(self, moment_id: uuid.UUID) -> int:
        return _people(EntryModel.objects.filter(moment_id=moment_id, how=EXCEPTION))

    def by_hand(self, event_id: uuid.UUID, limit: int) -> list[dict]:
        found = EntryModel.objects.filter(event_id=event_id, undone_at=None).exclude(how=entry.BY_CODE)
        return [{'id': m.pk, 'at': m.at, 'how': m.how, 'count': m.count, 'name': m.ticket.holder if m.ticket else m.name,
                 'reason': m.reason, 'device': m.device.label, 'person': m.device.person}
                for m in found.select_related('ticket', 'device').order_by('-at')[:limit]]

    def counts(self, moment_id: uuid.UUID) -> tuple[int, int]:
        entered = _people(EntryModel.objects.filter(moment_id=moment_id))
        # Ticket by ticket: people beyond the places of one, after a cut, do not take the place of another
        waiting = _with_people(PassModel.objects.filter(moment_id=moment_id, cancelled=False)).filter(people__lt=F('places'))
        return entered, sum(places - people for places, people in waiting.values_list('places', 'people'))
