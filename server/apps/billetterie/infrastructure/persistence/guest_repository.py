import uuid
from collections.abc import Iterable
from datetime import datetime

from django.db import transaction
from django.db.models import Max

from apps.billetterie.application.ports import GuestRepository
from apps.billetterie.domain.entry import Pass
from apps.billetterie.domain.guests import Household

from .entry_models import EntryModel, PassModel
from .entry_repository import PASS_FIELDS, to_pass
from .guest_models import HouseholdModel, HouseholdMomentModel
from .invitation_repository import erase_voices
from .models import EventModel

FIELDS = ('event_id', 'name', 'places', 'phone', 'no_smartphone', 'helper_name', 'helper_phone', 'note', 'token', 'sent_at',
          'reminded_at', 'people', 'children', 'answered_at', 'answered_how',
          'call_asked_at')


def _to_household(model: HouseholdModel) -> Household:
    invited = list(model.invited.all())
    return Household(id=model.pk, moment_ids=[i.moment_id for i in invited],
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
        return erased
