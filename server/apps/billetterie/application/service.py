"""Use cases of the team: creates, corrects, publishes and cancels an event."""
import uuid

from apps.billetterie.application.ports import (
    Clock,
    EntryRepository,
    EventRepository,
    GuestRepository,
    OrderRepository,
    RideRepository,
)
from apps.billetterie.domain import guests, orders, rides, rules, style
from apps.billetterie.domain.entities import DRAFT, PRIVATE, Event
from apps.billetterie.domain.exceptions import TransitionRefused

EDITABLE = ('kind', 'title', 'description', 'moments')


class EventService:
    def __init__(self, events: EventRepository, rides: RideRepository, orders: OrderRepository, entries: EntryRepository,
                 guest_list: GuestRepository, clock: Clock):
        self.events = events
        self.orders = orders
        self.entries = entries
        self.rides = rides
        self.guest_list = guest_list
        self.clock = clock

    def get(self, event_id: uuid.UUID) -> Event | None:
        return self.events.get(event_id)

    def get_public(self, event_id: uuid.UUID) -> Event | None:
        return self.events.get_public(event_id)

    def create(self, data: dict, author_id: uuid.UUID | None) -> Event:
        event = Event(created_by_id=author_id, **{k: v for k, v in data.items() if k in EDITABLE})
        rules.check(event)
        return self.events.add(event)

    def update(self, event_id: uuid.UUID, data: dict) -> Event | None:
        def change(event: Event) -> None:
            # Once published, a change must warn the buyers or guests (R11): not possible before they exist
            if event.status != DRAFT:
                raise TransitionRefused('Seul un brouillon peut être modifié.')
            for name in EDITABLE:
                if name in data:
                    setattr(event, name, data[name])
            rules.check(event)
            if event.kind != PRIVATE and self.guest_list.of_event(event_id):
                raise TransitionRefused('Cet événement a des invités : il reste privé.')

        return self.events.change(event_id, change)

    def set_poster(self, event_id: uuid.UUID, image) -> Event | None:
        """Also once published: a poster changes nothing to what was bought."""
        return self.events.set_poster(event_id, image)

    def set_style(self, event_id: uuid.UUID, data: dict) -> Event | None:
        """Also once published: the look changes neither the number nor the validity of a code (R21)."""
        checked = style.check(data)
        return self.events.change(event_id, lambda event: setattr(event, 'style', checked))

    def publish(self, event_id: uuid.UUID) -> Event | None:
        def change(event: Event) -> None:
            rules.publish(event, self.clock.now())
            if event.kind == PRIVATE:
                households = self.guest_list.of_event(event_id)
                guests.check_publication(event, households)
                # Expected without an answer
                for h in households:
                    if h.honour:
                        self.guest_list.save_passes(guests.update_passes(h, event, self.guest_list.passes(h.id)))

        return self.events.change(event_id, change)

    def cancel(self, event_id: uuid.UUID, reason: str, by: uuid.UUID, force_majeure: bool = False) -> Event | None:
        now = self.clock.now()

        def change(event: Event) -> None:
            # In the transaction that holds the event: both are saved, or neither
            rules.cancel(event, reason, now, force_majeure)
            found = self.rides.of_event(event_id)
            rides.apply_cancellation(event, found, now, by)
            self.rides.save_all(found)
            self.orders.cancel_of_event(event_id, orders.cancel_with_event)
            self.entries.cancel_passes(event_id)

        return self.events.change(event_id, change)
