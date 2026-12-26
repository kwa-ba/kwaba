"""Rides added to a ticket: who gets what when they do not go as planned (ADR-068).

A ride belongs to Kwa-Ba, through the transfers or the rentals module: the organizer never pays nor receives anything
for it. In CFA francs; the amounts are computed here, not refunded nor paid. Each ride is settled alone, except that
the return ride of someone already at the event is kept when the event is cancelled: they must be able to go home.
"""
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta

from .entities import CANCELLED, Event
from .exceptions import TransitionRefused

OUTWARD, RETURN = 'outward', 'return'
DIRECTIONS = (OUTWARD, RETURN)
# Module that provides the driver
TRANSFER, RENTAL = 'transfer', 'rental'
PROVIDERS = (TRANSFER, RENTAL)

DONE = 'done'
CLIENT_CANCELS = 'client_cancels'
CLIENT_ABSENT = 'client_absent'
DRIVER_FAILS = 'driver_fails'
EVENT_CANCELLED = 'event_cancelled'
FORCE_MAJEURE = 'force_majeure'
CAUSES = (DONE, CLIENT_CANCELS, CLIENT_ABSENT, DRIVER_FAILS, EVENT_CANCELLED, FORCE_MAJEURE)
# The client no longer wants the return ride kept after the cancellation of the event
DECLINED = 'declined'
REPORTED = (DONE, CLIENT_CANCELS, CLIENT_ABSENT, DRIVER_FAILS, DECLINED)

# An event cancelled later than this: the driver kept their evening, Kwa-Ba pays them
LATE = timedelta(hours=24)
# Refund when the client cancels (terms of sale, annex 1): time left → percentage, first line reached
CLIENT_SCALES = {
    TRANSFER: ((timedelta(hours=24), 100),),
    RENTAL: ((timedelta(hours=48), 100), (timedelta(hours=24), 50)),
}


@dataclass(frozen=True)
class Settlement:
    client_refund: int
    # Shared between the driver and the owner of the vehicle by the module that provides the ride
    driver_due: int
    # What Kwa-Ba pays beyond the money of the client
    kwaba_cost: int = 0


@dataclass
class Ride:
    event_id: uuid.UUID
    # Groups the outward and the return rides of the same clients
    journey_id: uuid.UUID
    direction: str
    provider: str
    # Booking in the module that provides the ride
    booking_id: uuid.UUID
    starts_at: datetime
    price: int
    driver_share: int
    # Kept after the cancellation of the event: the driver comes earlier, unless the client declines
    kept: bool = False
    cause: str = ''
    settlement: Settlement | None = None
    settled_at: datetime | None = None
    settled_by_id: uuid.UUID | None = None
    id: uuid.UUID | None = None

    @property
    def is_settled(self) -> bool:
        return self.settlement is not None


def settle(cause: str, provider: str, price: int, driver_share: int, notice: timedelta) -> Settlement:
    """`notice`: time left before the ride (negative once started)."""
    if cause not in CAUSES or provider not in PROVIDERS:
        raise ValueError(f'Unknown cause or provider: {cause}, {provider}')
    if not 0 <= driver_share <= price:
        raise ValueError('The share of the driver is between 0 and the price')
    refund, due = price, 0
    if cause in (DONE, CLIENT_ABSENT):
        refund, due = 0, driver_share
    elif cause == CLIENT_CANCELS:
        rate = next((rate for limit, rate in CLIENT_SCALES[provider] if notice >= limit), 0)
        refund, due = price * rate // 100, driver_share * (100 - rate) // 100
    elif cause == EVENT_CANCELLED and notice < LATE:
        due = driver_share
    return Settlement(client_refund=refund, driver_due=due, kwaba_cost=max(0, refund + due - price))


def _close(ride: Ride, cause: str, now: datetime, by: uuid.UUID | None) -> None:
    ride.settlement = settle(cause, ride.provider, ride.price, ride.driver_share, ride.starts_at - now)
    ride.cause, ride.settled_at, ride.settled_by_id = cause, now, by


def _event_cause(event: Event) -> str:
    return FORCE_MAJEURE if event.force_majeure else EVENT_CANCELLED


def _is_on_site(event: Event, journey: list[Ride], now: datetime) -> bool:
    """The client is at the event, or on the way: brought by the outward ride, or on their own once it started."""
    outward = next((r for r in journey if r.direction == OUTWARD), None)
    if outward and (outward.cause == DONE or not outward.is_settled and outward.starts_at <= now):
        return True
    return any(m.starts_at <= now for m in event.moments)


def apply_cancellation(event: Event, rides: list[Ride], now: datetime, by: uuid.UUID | None) -> None:
    """The event was just cancelled. A ride already started goes to its end and is reported by the team."""
    for ride in rides:
        if ride.is_settled or ride.starts_at <= now:
            continue
        journey = [r for r in rides if r.journey_id == ride.journey_id]
        if ride.direction == RETURN and _is_on_site(event, journey, now):
            ride.kept = True
        else:
            _close(ride, _event_cause(event), now, by)


def report(event: Event, ride: Ride, journey: list[Ride], what: str, now: datetime, by: uuid.UUID | None) -> None:
    """The team says how a ride ended. `journey`: every ride of the same clients, this one included."""
    if ride.is_settled:
        raise TransitionRefused('Ce trajet est déjà réglé.')
    started = ride.starts_at <= now
    if what == DECLINED:
        if not ride.kept:
            raise TransitionRefused("Seul un retour gardé après l'annulation de l'événement peut être refusé.")
        _close(ride, _event_cause(event), now, by)
        return
    if what == CLIENT_CANCELS and ride.kept:
        raise TransitionRefused("L'événement est annulé : indiquez que le client refuse le retour.")
    if what == CLIENT_CANCELS and started:
        raise TransitionRefused('Ce trajet a déjà commencé : il ne peut plus être annulé.')
    if what in (DONE, CLIENT_ABSENT) and not (started or ride.kept):
        raise TransitionRefused("Ce trajet n'a pas encore commencé.")
    _close(ride, what, now, by)
    if event.status == CANCELLED and ride.direction == OUTWARD and what != DONE and not _is_on_site(event, journey, now):
        # The client never reached the event: nobody to bring home
        for other in journey:
            if other.direction == RETURN and other.kept and not other.is_settled:
                other.kept = False
                _close(other, _event_cause(event), now, by)
