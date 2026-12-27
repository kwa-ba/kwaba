import uuid
from collections.abc import Iterable
from datetime import datetime

from django.db import transaction
from django.db.models import Max

from apps.billetterie.application.ports import GuestRepository
from apps.billetterie.domain.entry import Pass
from apps.billetterie.domain.groups import Group
from apps.billetterie.domain.guests import Household
from apps.billetterie.domain.seating import Table

from .entry_models import EntryModel, PassModel
from .entry_repository import PASS_FIELDS, to_pass
from .guest_models import GroupModel, HouseholdModel, HouseholdMomentModel, TableModel
from .invitation_repository import erase_voices
from .models import EventModel

FIELDS = ('event_id', 'name', 'places', 'phone', 'no_smartphone', 'helper_name', 'helper_phone', 'note', 'honour', 'title', 'table_id',
          'group_id', 'token', 'sent_at',
          'reminded_at', 'people', 'children', 'answered_at', 'answered_how',
          'call_asked_at', 'warned_at')


def _to_household(model: HouseholdModel) -> Household:
    invited = list(model.invited.all())
    return Household(id=model.pk, created_at=model.created_at, moment_ids=[i.moment_id for i in invited],
                     coming=[i.moment_id for i in invited if i.coming] if model.answered_at else None,
                     **{name: getattr(model, name) for name in FIELDS})


def _invited(household: Household) -> list[HouseholdMomentModel]:
    return [HouseholdMomentModel(household_id=household.id, moment_id=m, coming=m in (household.coming or []))
            for m in household.moment_ids]


class DjangoGuestRepository(GuestRepository):
    def of_event(self, event_id: uuid.UUID) -> list[Household]:
        return [_to_household(m) for m in HouseholdModel.objects.filter(event_id=event_id).prefetch_related('invited')]

    def of_link(self, token: str) -> Household | None:
        model = HouseholdModel.objects.filter(token=token).first()
        return _to_household(model) if model else None

    @transaction.atomic
    def add(self, households: Iterable[Household]) -> None:
        households = list(households)
        for household in households:
            household.id = uuid.uuid4()
        HouseholdModel.objects.bulk_create(
            HouseholdModel(id=h.id, **{name: getattr(h, name) for name in FIELDS}) for h in households)
        HouseholdMomentModel.objects.bulk_create(i for h in households for i in _invited(h))

    @transaction.atomic
    def save(self, household: Household) -> None:
        HouseholdModel.objects.filter(pk=household.id).update(**{name: getattr(household, name) for name in FIELDS})
        HouseholdMomentModel.objects.filter(household_id=household.id).delete()
        HouseholdMomentModel.objects.bulk_create(_invited(household))

    def set_warned(self, household_id: uuid.UUID, at: datetime) -> bool:
        return bool(HouseholdModel.objects.filter(pk=household_id).update(warned_at=at))

    def tables(self, event_id: uuid.UUID) -> list[Table]:
        return [Table(id=m.pk, number=m.number, seats=m.seats, x=m.x, y=m.y) for m in TableModel.objects.filter(event_id=event_id)]

    @transaction.atomic
    def save_tables(self, event_id: uuid.UUID, tables: list[Table]) -> None:
        known = set(TableModel.objects.filter(event_id=event_id).values_list('pk', flat=True))
        kept = {t.id for t in tables if t.id in known}
        # Its households are only no longer placed
        TableModel.objects.filter(event_id=event_id).exclude(pk__in=kept).delete()
        for table in tables:
            values = {'number': table.number, 'seats': table.seats, 'x': table.x, 'y': table.y}
            if table.id in kept:
                TableModel.objects.filter(pk=table.id).update(**values)
            else:
                TableModel.objects.create(event_id=event_id, **values)

    def groups(self, event_id: uuid.UUID) -> list[Group]:
        return [Group(id=m.pk, name=m.name, quota=m.quota) for m in GroupModel.objects.filter(event_id=event_id)]

    @transaction.atomic
    def save_groups(self, event_id: uuid.UUID, groups: list[Group]) -> None:
        known = set(GroupModel.objects.filter(event_id=event_id).values_list('pk', flat=True))
        kept = {g.id for g in groups if g.id in known}
        GroupModel.objects.filter(event_id=event_id).exclude(pk__in=kept).delete()
        for position, group in enumerate(groups):
            values = {'name': group.name, 'quota': group.quota, 'position': position}
            if group.id in kept:
                GroupModel.objects.filter(pk=group.id).update(**values)
            else:
                GroupModel.objects.create(event_id=event_id, **values)

    def set_group(self, event_id: uuid.UUID, household_ids: list[uuid.UUID], group_id: uuid.UUID) -> None:
        HouseholdModel.objects.filter(event_id=event_id, pk__in=household_ids).update(group_id=group_id)

    def seat(self, event_id: uuid.UUID, places: dict[uuid.UUID, uuid.UUID | None]) -> None:
        for household_id, table_id in places.items():
            HouseholdModel.objects.filter(event_id=event_id, pk=household_id).update(table_id=table_id)

    def codes(self, event_id: uuid.UUID) -> list[Pass]:
        return [to_pass(m) for m in PassModel.objects.filter(event_id=event_id, household__isnull=False, cancelled=False)
                .select_related('household__table')]

    def remove(self, household_id: uuid.UUID) -> None:
        # An entry recorded then undone stays in the history, with its pass
        passes = PassModel.objects.filter(household_id=household_id)
        passes.filter(entries__isnull=True).delete()
        passes.update(cancelled=True)
        HouseholdModel.objects.filter(pk=household_id).delete()

    def passes(self, household_id: uuid.UUID) -> list[Pass]:
        # Locked: a phone of the entrance may be reading one of them
        return [to_pass(m) for m in PassModel.objects.select_for_update().filter(household_id=household_id)]

    def save_passes(self, passes: Iterable[Pass]) -> None:
        for found in passes:
            values = {name: getattr(found, name) for name in PASS_FIELDS}
            if found.id:
                PassModel.objects.filter(pk=found.id).update(**values)
            else:
                PassModel.objects.create(**values)

    @transaction.atomic
    def erase(self, before: datetime) -> int:
        events = list(EventModel.objects.filter(households__isnull=False).annotate(end=Max('moments__ends_at'))
                      .filter(end__lt=before).values_list('pk', flat=True))
        erase_voices(events)
        PassModel.objects.filter(event_id__in=events).update(holder='')
        EntryModel.objects.filter(event_id__in=events).update(name='', reason='')
        found = HouseholdModel.objects.filter(event_id__in=events)
        erased = found.count()
        found.delete()
        # Often the name of a family
        GroupModel.objects.filter(event_id__in=events).delete()
        EventModel.objects.filter(pk__in=events).update(protocol_name='', protocol_phone='', host_link=None)
        return erased
