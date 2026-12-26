from django.utils import timezone

from apps.billetterie.application.ports import Clock
from apps.billetterie.application.ride_service import RideService
from apps.billetterie.application.service import EventService
from apps.billetterie.infrastructure.persistence.repositories import DjangoEventRepository
from apps.billetterie.infrastructure.persistence.ride_repository import DjangoRideRepository


class DjangoClock(Clock):
    def now(self):
        return timezone.now()


def event_service() -> EventService:
    return EventService(events=DjangoEventRepository(), rides=DjangoRideRepository(), clock=DjangoClock())


def ride_service() -> RideService:
    return RideService(rides=DjangoRideRepository(), clock=DjangoClock())
