"""Interface of the ticketing module (ADR-068): public and private events, hidden while MODULE_BILLETTERIE is off."""
import uuid
from datetime import datetime

from apps.billetterie.domain.entities import PUBLISHED
from apps.billetterie.domain.rides import Ride
from apps.billetterie.infrastructure.container import event_service, guest_service, order_service, ride_service
from apps.billetterie.infrastructure.tickets_mail import send_tickets
from apps.billetterie.infrastructure.warnings import warn_buyers
from config.site import module_actif

__all__ = ['add_ride', 'event_for_return', 'is_active', 'passe']


def is_active() -> bool:
    return module_actif('billetterie')


def event_for_return(event_id: uuid.UUID) -> dict | None:
    """What the transfers module needs to bring people home from a public event on sale (ADR-083): {title, place,
    starts_at, ends_at}. They leave from the place of the moment that ends last. None if there is no such event."""
    event = event_service().get_public(event_id) if is_active() else None
    if event is None or event.status != PUBLISHED or not event.moments:
        return None
    last = max(event.moments, key=lambda moment: moment.ends_at)
    return {'title': event.title, 'place': last.place, 'starts_at': min(m.starts_at for m in event.moments),
            'ends_at': last.ends_at}


def add_ride(*, event_id: uuid.UUID, journey_id: uuid.UUID, direction: str, provider: str, booking_id: uuid.UUID,
             starts_at: datetime, price: int, driver_share: int) -> uuid.UUID | None:
    """Links a paid booking of the transfers or rentals module to an event; None if the event does not exist."""
    ride = ride_service().add(Ride(event_id=event_id, journey_id=journey_id, direction=direction, provider=provider,
                                   booking_id=booking_id, starts_at=starts_at, price=price,
                                   driver_share=driver_share))
    return ride.id if ride else None


def passe() -> dict:
    """Regular pass of the worker: erases the old unpaid orders and the guests of the past events, then sends
    the tickets and tells the buyers about the events moved or cancelled."""
    return {'commandes_billetterie_effacees': order_service().purge(),
            'foyers_billetterie_effaces': guest_service().erase_old(),
            'billets_envoyes': send_tickets(),
            'acheteurs_billetterie_prevenus': warn_buyers()}
