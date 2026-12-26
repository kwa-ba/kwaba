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
