import uuid
from collections.abc import Callable

from django.db import transaction

from apps.billetterie.application.ports import RideRepository
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.rides import Ride, Settlement

from .models import EventModel
from .repositories import to_event
from .ride_models import RideModel

FIELDS = ('event_id', 'journey_id', 'direction', 'provider', 'booking_id', 'starts_at', 'price', 'driver_share',
          'kept', 'cause', 'settled_at', 'settled_by_id')
AMOUNTS = ('client_refund', 'driver_due', 'kwaba_cost')


def to_ride(model: RideModel) -> Ride:
    settlement = None if model.settled_at is None else Settlement(**{name: getattr(model, name) for name in AMOUNTS})
    return Ride(id=model.pk, settlement=settlement, **{name: getattr(model, name) for name in FIELDS})


def _columns(ride: Ride) -> dict:
    return {**{name: getattr(ride, name) for name in FIELDS},
            **{name: getattr(ride.settlement, name, None) for name in AMOUNTS}}


class DjangoRideRepository(RideRepository):
    def of_event(self, event_id: uuid.UUID) -> list[Ride]:
        return [to_ride(m) for m in RideModel.objects.filter(event_id=event_id)]

    def of_bookings(self, provider: str, booking_ids: list[uuid.UUID]) -> list[Ride]:
        return [to_ride(m) for m in RideModel.objects.filter(provider=provider, booking_id__in=booking_ids)]

    def unsettled_bookings(self, provider: str) -> list[uuid.UUID]:
        return list(RideModel.objects.filter(provider=provider, settled_at=None).values_list('booking_id', flat=True))

    def save_all(self, rides: list[Ride]) -> None:
        for ride in rides:
            RideModel.objects.filter(pk=ride.id).update(**_columns(ride))

    @transaction.atomic
    def add(self, ride: Ride, check: Callable[[Event], None]) -> Ride | None:
        event = EventModel.objects.select_for_update().filter(pk=ride.event_id).first()
        if event is None:
            return None
        check(to_event(event))
        return to_ride(RideModel.objects.create(**_columns(ride)))

    @transaction.atomic
    def change(self, ride_id: uuid.UUID, action: Callable[[Event, Ride, list[Ride]], None]) -> Ride | None:
        found = RideModel.objects.filter(pk=ride_id).values('event_id', 'journey_id').first()
        if found is None:
            return None
        # The event first, like its cancellation: the two never settle the same ride at once
        event = to_event(EventModel.objects.select_for_update().get(pk=found['event_id']))
        journey = [to_ride(m) for m in RideModel.objects.filter(event_id=event.id, journey_id=found['journey_id'])]
        ride = next(r for r in journey if r.id == ride_id)
        action(event, ride, journey)
        self.save_all(journey)
        return ride
