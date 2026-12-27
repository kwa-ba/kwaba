"""Rides added to the tickets of an event: recorded, then settled when they end."""
import uuid

from apps.billetterie.application.ports import Clock, RideRepository
from apps.billetterie.domain import rides
from apps.billetterie.domain.entities import PUBLISHED, Event
from apps.billetterie.domain.exceptions import EventRefused, TransitionRefused
from apps.billetterie.domain.rides import Ride


class RideService:
    def __init__(self, rides: RideRepository, clock: Clock):
        self.rides = rides
        self.clock = clock

    def of_event(self, event_id: uuid.UUID) -> list[Ride]:
        return self.rides.of_event(event_id)

    def of_bookings(self, provider: str, booking_ids: list[uuid.UUID]) -> list[Ride]:
        return self.rides.of_bookings(provider, booking_ids)

    def unsettled_bookings(self, provider: str) -> list[uuid.UUID]:
        return self.rides.unsettled_bookings(provider)

    def add(self, ride: Ride) -> Ride | None:
        if ride.direction not in rides.DIRECTIONS or ride.provider not in rides.PROVIDERS:
            raise ValueError('Unknown direction or provider')
        if not 0 <= ride.driver_share <= ride.price:
            raise ValueError('The share of the driver is between 0 and the price')
        if ride.starts_at <= self.clock.now():
            raise TransitionRefused('Un trajet se réserve avant son départ.')

        def check(event: Event) -> None:
            if event.status != PUBLISHED:
                raise TransitionRefused("L'événement n'est pas ouvert.")

        return self.rides.add(ride, check)

    def report(self, ride_id: uuid.UUID, what: str, by: uuid.UUID) -> Ride | None:
        if what not in rides.REPORTED:
            raise EventRefused({'cause': ['Indiquez comment le trajet a fini.']})
        now = self.clock.now()
        return self.rides.change(ride_id, lambda event, ride, journey: rides.report(event, ride, journey, what, now, by))

    def settle_booking(self, provider: str, booking_id: uuid.UUID, what: str) -> Ride | None:
        """The module of the booking says how it ended. A ride already settled, by the team or with the event, keeps
        its first settlement. None if the booking is not linked to an event."""
        found = self.rides.of_bookings(provider, [booking_id])
        if not found:
            return None
        now = self.clock.now()

        def settle_once(event: Event, ride: Ride, journey: list[Ride]) -> None:
            if ride.is_settled:
                return
            cause = rides.DECLINED if ride.kept and what == rides.CLIENT_CANCELS else what
            rides.report(event, ride, journey, cause, now, None)

        return self.rides.change(found[0].id, settle_once)
