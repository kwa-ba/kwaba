"""Entrance of an event: the phones of the reception, then the people."""
import uuid
from dataclasses import dataclass, field
from datetime import datetime

from apps.billetterie.application.ports import Clock, EntryRepository
from apps.billetterie.domain import entry, seating
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.entry import Device, Entry, Pass
from apps.billetterie.domain.exceptions import EntryRefused


@dataclass
class Reading:
    result: str
    found: Pass | None = None
    entry: Entry | None = None
    # Earlier entries of the same pass, with the name of the phone
    before: list[tuple[Entry, str]] = field(default_factory=list)


@dataclass
class Sync:
    """Entries made without network: all are kept, since the people are in."""
    done: list[uuid.UUID] = field(default_factory=list)
    # Pass, people beyond its places: let in elsewhere just before the cut
    over: list[tuple[Pass, int]] = field(default_factory=list)


class EntryService:
    def __init__(self, entries: EntryRepository, clock: Clock):
        self.entries = entries
        self.clock = clock

    # Phones

    def join(self, link: str, person: str) -> Device | None:
        event = self.entries.event_of_link(link)
        if event is None:
            return None
        entry.check_open(event, self.clock.now())
        with self.entries.atomic():
            self.entries.event(event.id, lock=True)
            label = f'Accueil {len(self.entries.devices(event.id)) + 1}'
            return self.entries.add_device(Device(event_id=event.id, person=person, label=label))

    def set_status(self, event_id: uuid.UUID, device_id: uuid.UUID, status: str, role: str | None = None) -> bool:
        with self.entries.atomic():
            self.entries.event(event_id, lock=True)
            if not self.entries.set_device_status(event_id, device_id, status, role):
                return False
            devices = self.entries.devices(event_id)
            device = next(d for d in devices if d.id == device_id)
            helps = device.status == entry.AUTHORIZED and device.role == entry.RECEPTION
            if device.is_main and not helps:
                self.entries.set_main(event_id, None)
            # The first phone of the reception is the main one until the manager chooses another
            elif helps and not any(d.is_main for d in devices):
                self.entries.set_main(event_id, device_id)
            return True

    def set_main(self, event_id: uuid.UUID, device_id: uuid.UUID, stopped: bool = False) -> bool:
        with self.entries.atomic():
            self.entries.event(event_id, lock=True)
            devices = self.entries.devices(event_id)
            device = next((d for d in devices if d.id == device_id), None)
            if device is None:
                return False
            entry.check_new_main(device, next((d for d in devices if d.is_main), None), self.clock.now(), stopped)
            self.entries.set_main(event_id, device_id)
            return True

    def main_of(self, event_id: uuid.UUID) -> Device | None:
        return next((d for d in self.entries.devices(event_id) if d.is_main), None)

    def seen(self, device: Device) -> None:
        self.entries.touch(device.id, self.clock.now())

    def session(self, token: str) -> tuple[Device, Event] | None:
        device = self.entries.device(token)
        return (device, self.entries.event(device.event_id)) if device else None

    def _reception(self, token: str) -> tuple[Device, Event]:
        """Phone allowed to let people in, now."""
        found = self.session(token)
        if found is None:
            raise EntryRefused(entry.NOT_AUTHORIZED)
        device, event = found
        entry.check_device(device)
        entry.check_open(event, self.clock.now())
        return device, event

    # Without network

    def offline_list(self, token: str) -> tuple[list[Pass], list[tuple[str, uuid.UUID]]]:
        """Every ticket of the event, and the codes replaced since, for the main phone only."""
        device, event = self._reception(token)
        if not device.is_main:
            raise EntryRefused(entry.NOT_MAIN)
        controlled = [m.id for m in event.moments if m.entry_control]
        found = self.entries.all_passes(controlled)
        for p in found:
            self._place(event, p)
        self.entries.list_kept(device.id, self.clock.now(), sum(1 for p in found if not p.cancelled))
        return found, self.entries.retired_codes(controlled)

    def sync(self, token: str, sent_at: datetime, sent: list[dict]) -> Sync:
        """Entries of the main phone, in the order of the door. Accepted after another main phone was chosen: the
        people are in. Never from a phone whose access was taken away."""
        found = self.session(token)
        if found is None:
            raise EntryRefused(entry.NOT_AUTHORIZED)
        device, event = found
        entry.check_device(device)
        if device.list_at is None:
            raise EntryRefused(entry.NOT_MAIN)
        answer = Sync()
        for one in sent:
            with self.entries.atomic():
                ticket = self.entries.pass_to_enter(pass_id=one['pass_id'])
                known = ticket is not None and ticket.event_id == event.id
                # Already received, by the network or by an earlier sending
                if known and self.entries.entry_of_attempt(one['attempt']) is None:
                    count = min(one['count'], ticket.places)
                    beyond = max(0, count - ticket.left)
                    self.entries.add_entry(Entry(
                        event_id=event.id, moment_id=ticket.moment_id, device_id=device.id, count=count,
                        how=one['how'], at=entry.offline_time(event, one['at'], sent_at, self.clock.now()),
                        attempt=one['attempt'], pass_id=ticket.id, offline=True))
                    if beyond:
                        answer.over.append((ticket, beyond))
                answer.done.append(one['attempt'])
        return answer

    def over_full(self, event_id: uuid.UUID) -> list[Pass]:
        return self.entries.over_full(event_id)

    # People

    def read(self, token: str, moment_id: uuid.UUID, code: str, attempt: uuid.UUID) -> Reading:
        """A ticket for one person enters at once; for several, the reception says how many are there."""
        device, event = self._reception(token)
        entry.find_moment(event, moment_id)
        with self.entries.atomic():
            found = self.entries.pass_to_enter(code=code)
            again = self._same_attempt(attempt, found)
            if again:
                return again
            result = entry.read(found, event.id, moment_id)
            if result == entry.UNKNOWN:
                return Reading(result)
            if self._hidden(device, found):
                return Reading(entry.HONOUR)
            self._place(event, found)
            before = self.entries.last_entries(found.id)
            if result == entry.ENTERED:
                return Reading(result, found, self._enter(device, found, 1, entry.BY_CODE, attempt), before)
            return Reading(result, found, before=before)

    def enter(self, token: str, moment_id: uuid.UUID, pass_id: uuid.UUID, count: int, how: str,
              attempt: uuid.UUID) -> Reading:
        device, event = self._reception(token)
        entry.find_moment(event, moment_id)
        with self.entries.atomic():
            found = self.entries.pass_to_enter(pass_id=pass_id)
            again = self._same_attempt(attempt, found)
            if again:
                return again
            result = entry.read(found, event.id, moment_id)
            if result != entry.UNKNOWN:
                if self._hidden(device, found):
                    return Reading(entry.HONOUR)
                self._place(event, found)
            if result not in (entry.ENTERED, entry.CHOOSE):
                return Reading(result, None if result == entry.UNKNOWN else found,
                               before=[] if result == entry.UNKNOWN else self.entries.last_entries(found.id))
            entry.check_count(found, count)
            before = self.entries.last_entries(found.id)
            return Reading(entry.ENTERED, found, self._enter(device, found, count, how, attempt), before)

    def _same_attempt(self, attempt: uuid.UUID, found: Pass | None) -> Reading | None:
        """The answer was lost on the network and the phone asks again: the first one is given back."""
        done = self.entries.entry_of_attempt(attempt)
        if done is None or found is None or done.pass_id != found.id:
            return None
        return Reading(entry.ENTERED, found, done)

    def _enter(self, device: Device, found: Pass, count: int, how: str, attempt: uuid.UUID) -> Entry:
        done = self.entries.add_entry(Entry(event_id=found.event_id, moment_id=found.moment_id, device_id=device.id,
                                            count=count, how=how, at=self.clock.now(), attempt=attempt,
                                            pass_id=found.id))
        found.entered += count
        return done

    def search(self, token: str, moment_id: uuid.UUID, text: str) -> list[Pass]:
        """A guest of honour found by the reception keeps only `honour`: the caller shows nothing else."""
        device, event = self._reception(token)
        found = [p for p in self.entries.search(entry.find_moment(event, moment_id).id, text)
                 if device.role == entry.PROTOCOL or entry.for_reception(p, text)]
        for p in found:
            self._place(event, p)
        return found

    def honour(self, token: str, moment_id: uuid.UUID) -> list[Pass]:
        """Guests of honour, for the protocol only."""
        device, event = self._reception(token)
        if device.role != entry.PROTOCOL:
            raise EntryRefused(entry.NOT_AUTHORIZED)
        found = self.entries.honour(entry.find_moment(event, moment_id).id)
        for p in found:
            self._place(event, p)
        return found

    @staticmethod
    def _hidden(device: Device, found: Pass) -> bool:
        return found.honour and device.role != entry.PROTOCOL

    @staticmethod
    def _place(event: Event, found: Pass) -> None:
        """The table is the one of the reception: not told at the other moments."""
        moment = seating.seated_moment(event)
        if moment is None or moment.id != found.moment_id:
            found.table = None

    def exception(self, token: str, moment_id: uuid.UUID, name: str, count: int, reason: str,
                  attempt: uuid.UUID) -> Entry:
        """The code of the manager was checked by the caller."""
        device, _ = self._reception(token)
        with self.entries.atomic():
            event = self.entries.event(device.event_id, lock=True)
            done = self.entries.entry_of_attempt(attempt)
            if done and done.device_id == device.id:
                return done
            name, reason = ' '.join(name.split()), ' '.join(reason.split())
            moment = entry.find_moment(event, moment_id)
            entry.check_exception(moment, self.entries.exceptions(moment_id), count, name, reason)
            return self.entries.add_entry(Entry(event_id=event.id, moment_id=moment_id, device_id=device.id,
                                                count=count, how=entry.EXCEPTION, at=self.clock.now(),
                                                attempt=attempt, name=name, reason=reason))

    def undo(self, token: str, entry_id: uuid.UUID) -> bool:
        device, event = self._reception(token)
        return self.entries.undo(event.id, entry_id, self.clock.now())

    def by_hand(self, event_id: uuid.UUID, limit: int = 50) -> list[dict]:
        return self.entries.by_hand(event_id, limit)

    def counts(self, moment_id: uuid.UUID) -> tuple[int, int]:
        return self.entries.counts(moment_id)

    # Tickets

    def ticket(self, token: str) -> tuple[Pass, Event] | None:
        found = self.entries.pass_of_link(token)
        return (found, self.entries.event(found.event_id)) if found else None

    def numbers_of(self, order_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
        return self.entries.numbers_of_orders(order_ids)

    def tickets_of(self, order_id: uuid.UUID) -> list[Pass]:
        return self.entries.passes_of_order(order_id)

    def devices(self, event_id: uuid.UUID) -> list[Device]:
        return self.entries.devices(event_id)
