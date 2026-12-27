from django.utils import timezone

from apps.billetterie.application.ports import Clock
from apps.billetterie.application.entry_service import EntryService
from apps.billetterie.application.guest_service import GuestService
from apps.billetterie.application.invitation_service import InvitationService
from apps.billetterie.application.order_service import OrderService
from apps.billetterie.application.ride_service import RideService
from apps.billetterie.application.service import EventService
from apps.billetterie.infrastructure.persistence.entry_repository import DjangoEntryRepository
from apps.billetterie.infrastructure.persistence.guest_repository import DjangoGuestRepository
from apps.billetterie.infrastructure.persistence.invitation_repository import DjangoInvitationRepository
from apps.billetterie.infrastructure.persistence.order_repository import DjangoOrderRepository
from apps.billetterie.infrastructure.persistence.repositories import DjangoEventRepository
from apps.billetterie.infrastructure.persistence.ride_repository import DjangoRideRepository


class DjangoClock(Clock):
    def now(self):
        return timezone.now()


def event_service() -> EventService:
    return EventService(events=DjangoEventRepository(), rides=DjangoRideRepository(), orders=DjangoOrderRepository(),
                        entries=DjangoEntryRepository(), guest_list=DjangoGuestRepository(), clock=DjangoClock())


def guest_service() -> GuestService:
    return GuestService(events=DjangoEventRepository(), entries=DjangoEntryRepository(), guests=DjangoGuestRepository(),
                        clock=DjangoClock())


def invitation_service() -> InvitationService:
    return InvitationService(events=DjangoEventRepository(), invitations=DjangoInvitationRepository(),
                             guest_list=guest_service(), clock=DjangoClock())


def ride_service() -> RideService:
    return RideService(rides=DjangoRideRepository(), clock=DjangoClock())


def order_service() -> OrderService:
    return OrderService(events=DjangoEventRepository(), orders=DjangoOrderRepository(), entries=DjangoEntryRepository(), clock=DjangoClock())


def entry_service() -> EntryService:
    return EntryService(entries=DjangoEntryRepository(), clock=DjangoClock())
