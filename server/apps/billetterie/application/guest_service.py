"""Guest list of a private event. Every change holds the event: two answers never count together."""
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from apps.billetterie.application.ports import Clock, EntryRepository, EventRepository, GuestRepository
from apps.billetterie.domain import changes, groups, guests, seating
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.exceptions import EventRefused, TransitionRefused
from apps.billetterie.domain.entry import Pass
from apps.billetterie.domain.groups import Group
from apps.billetterie.domain.guests import Household
from apps.billetterie.domain.seating import Table

EDITABLE = ('name', 'places', 'moment_ids', 'phone', 'no_smartphone', 'helper_name', 'helper_phone', 'note', 'honour', 'title',
            'group_id')


@dataclass
class Row:
    """A line of the imported file."""
    line: int
    values: dict
    errors: list[str] = field(default_factory=list)
    # Same name or same phone as another household
    duplicate: bool = False


class GuestService:
    def __init__(self, events: EventRepository, entries: EntryRepository, guests: GuestRepository, clock: Clock):
        self.events = events
        self.entries = entries
        self.guests = guests
        self.clock = clock

    def read(self, event_id: uuid.UUID) -> tuple[Event, list[Household]] | None:
        event = self.events.get(event_id)
        if event is None:
            return None
        return event, self.guests.of_event(event_id)

    def set_answers_until(self, event_id: uuid.UUID, until) -> Event | None:
        return self.events.change(event_id, lambda event: guests.set_answers_until(event, until))

    def add(self, event_id: uuid.UUID, values: dict, *, same_name: bool = False) -> bool:
        """`same_name`: the team knows that two households have the same name."""
        with self.entries.atomic():
            found = self._locked(event_id)
            if found is None:
                return False
            event, others = found
            household = Household(event_id=event_id, **{k: v for k, v in values.items() if k in EDITABLE})
            guests.check(household, event)
            groups.check_member(household, self.guests.groups(event_id))
            if not same_name and guests.same_name(household.name) in {guests.same_name(h.name) for h in others}:
                raise EventRefused({'same_name': ['Un foyer porte déjà ce nom.']})
            self._add(event, others, [household])
            return True

    def change(self, event_id: uuid.UUID, household_id: uuid.UUID, values: dict) -> bool:
        def action(household: Household, event: Event) -> None:
            before = household.group_id
            for name in EDITABLE:
                if name in values:
                    setattr(household, name, values[name])
            guests.check(household, event)
            # A household older than the groups can be corrected without choosing one
            if household.group_id != before:
                groups.check_member(household, self.guests.groups(event_id))

        return self.apply(event_id, household_id, action)

    def answer(self, event_id: uuid.UUID, household_id: uuid.UUID, coming: list[uuid.UUID] | None, people: int,
               children: int, how: str) -> bool:
        return self.apply(event_id, household_id, lambda household, event: guests.answer(
            household, event, coming, people, children, how, self.clock.now()))

    def mark_sent(self, event_id: uuid.UUID, household_id: uuid.UUID) -> bool:
        return self.apply(event_id, household_id,
                            lambda household, event: guests.mark_sent(household, event, self.clock.now()))

    def to_warn(self, event: Event, households: list[Household]) -> set[uuid.UUID]:
        """Households that still believe the former date or place, or that the event takes place."""
        made = self.events.changes(event.id)
        return {h.id for h in households if changes.must_tell(event, made, h.last_told, h.moment_ids)}

    def mark_warned(self, event_id: uuid.UUID, household_id: uuid.UUID) -> bool:
        """Also once cancelled: this is when they must be told."""
        found = self.read(event_id)
        if found is None or not any(h.id == household_id for h in found[1]):
            return False
        return self.guests.set_warned(household_id, self.clock.now())

    def remove(self, event_id: uuid.UUID, household_id: uuid.UUID) -> bool:
        with self.entries.atomic():
            found = self._locked(event_id)
            if found is None or not any(h.id == household_id for h in found[1]):
                return False
            if any(p.entered for p in self.guests.passes(household_id)):
                raise TransitionRefused('Des personnes de ce foyer sont déjà entrées.')
            self.guests.remove(household_id)
            return True

    def import_rows(self, event_id: uuid.UUID, rows: list[Row], *, save: bool) -> list[str] | None:
        """Checks the rows, then adds the correct ones when `save`. Returns why they cannot be added together. A duplicate is never added: the team does it by
        hand if they really are two households."""
        with self.entries.atomic():
            found = self._locked(event_id)
            if found is None:
                return None
            event, others = found
            names = {guests.same_name(h.name) for h in others}
            phones = {h.phone for h in others if h.phone}
            correct = []
            for row in rows:
                if row.errors:
                    continue
                household = Household(event_id=event_id, **row.values)
                try:
                    guests.check(household, event)
                except EventRefused as refusal:
                    row.errors = [text for texts in refusal.errors.values() for text in texts]
                    continue
                name = guests.same_name(household.name)
                row.duplicate = name in names or household.phone in phones
                if not row.duplicate:
                    names.add(name)
                    phones.update({household.phone} - {''})
                    correct.append(household)
            if save:
                self._add(event, others, correct)
                return []
            try:
                self._check_added(event, others, correct)
            except EventRefused as refusal:
                return [text for texts in refusal.errors.values() for text in texts]
            return []

    # Groups

    def groups(self, event_id: uuid.UUID) -> list[Group]:
        return self.guests.groups(event_id)

    def set_groups(self, event_id: uuid.UUID, wanted: list[Group]) -> bool:
        with self.entries.atomic():
            found = self._locked(event_id)
            if found is None:
                return False
            groups.check_groups(wanted, found[1])
            self.guests.save_groups(event_id, wanted)
            return True

    def join_group(self, event_id: uuid.UUID, household_ids: list[uuid.UUID], group_id: uuid.UUID) -> bool:
        with self.entries.atomic():
            found = self._locked(event_id)
            known = self.guests.groups(event_id)
            if found is None or not set(household_ids) <= {h.id for h in found[1]} or group_id not in {g.id for g in known}:
                return False
            for household in found[1]:
                if household.id in household_ids:
                    household.group_id = group_id
            groups.check_quotas([g for g in known if g.id == group_id], found[1])
            self.guests.set_group(event_id, household_ids, group_id)
            return True

    # Tables

    def tables(self, event_id: uuid.UUID) -> list[Table]:
        return self.guests.tables(event_id)

    def set_plan(self, event_id: uuid.UUID, tables: list[Table], zones: list[dict]) -> bool:
        with self.entries.atomic():
            if self._locked(event_id) is None:
                return False
            kept = seating.check_plan(tables, zones)
            self.guests.save_tables(event_id, tables)
            self.events.change(event_id, lambda event: setattr(event, 'zones', kept))
            return True

    def seat(self, event_id: uuid.UUID, household_ids: list[uuid.UUID], table_id: uuid.UUID | None) -> bool:
        """`table_id` None: no longer placed."""
        with self.entries.atomic():
            found = self._locked(event_id)
            if found is None or not set(household_ids) <= {h.id for h in found[1]}:
                return False
            if table_id and table_id not in {t.id for t in self.guests.tables(event_id)}:
                return False
            self.guests.seat(event_id, dict.fromkeys(household_ids, table_id))
            return True

    def propose_seats(self, event_id: uuid.UUID) -> list[uuid.UUID] | None:
        """Places the households that confirmed; returns the ones placed, so that it can be undone."""
        with self.entries.atomic():
            found = self._locked(event_id)
            if found is None:
                return None
            moment = seating.seated_moment(found[0])
            chosen = seating.propose(self.guests.tables(event_id), found[1], moment) if moment else {}
            self.guests.seat(event_id, chosen)
            return list(chosen)

    def codes(self, event_id: uuid.UUID) -> list[Pass]:
        return self.guests.codes(event_id)

    def erase_old(self) -> int:
        return self.guests.erase(self.clock.now() - guests.KEPT)

    def _locked(self, event_id: uuid.UUID) -> tuple[Event, list[Household]] | None:
        if self.events.get(event_id) is None:
            return None
        event = self.entries.event(event_id, lock=True)
        guests.check_private(event)
        return event, self.guests.of_event(event_id)

    def _check_added(self, event: Event, others: list[Household], added: list[Household]) -> None:
        if len(others) + len(added) > guests.HOUSEHOLDS_MAX:
            raise EventRefused({'guests': [f'{guests.HOUSEHOLDS_MAX} foyers au maximum.']})
        guests.check_capacity(event, others + added)
        groups.check_quotas(self.guests.groups(event.id), others + added)

    def _add(self, event: Event, others: list[Household], added: list[Household]) -> None:
        self._check_added(event, others, added)
        self.guests.add(added)
        for household in added:
            if household.honour:
                self.guests.save_passes(guests.update_passes(household, event, []))

    def apply(self, event_id: uuid.UUID, household_id: uuid.UUID,
              action: Callable[[Household, Event], None]) -> bool:
        """Changes a household with its event locked, then its rights to enter."""
        with self.entries.atomic():
            found = self._locked(event_id)
            if found is None:
                return False
            event, households = found
            household = next((h for h in households if h.id == household_id), None)
            if household is None:
                return False
            before = {m.id: household.held(m.id) for m in event.moments}
            group_id, taken = household.group_id, groups.taken(household)
            action(household, event)
            # A list already too long (moment made smaller) can still be corrected, never grow
            if any(household.held(m) > places for m, places in before.items()):
                guests.check_capacity(event, households)
            if household.group_id and (household.group_id != group_id or groups.taken(household) > taken):
                groups.check_quotas([g for g in self.guests.groups(event_id) if g.id == household.group_id], households)
            self.guests.save(household)
            self.guests.save_passes(guests.update_passes(household, event, self.guests.passes(household_id)))
            return True
