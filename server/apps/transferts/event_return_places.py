"""Places of the returns opened for an event (ADR-083): one per confirmed driver, minus the driver kept in reserve."""
import uuid

from .models import EventReturnOfferModel, TransfertModel


def booked(event_id: uuid.UUID):
    """Returns that hold a place: paid, or still within the time to pay."""
    return TransfertModel.objects.filter(event_id=event_id).exclude(statut='annule')


def locked_offer(event_id: uuid.UUID) -> EventReturnOfferModel | None:
    """The offer, locked while a place is taken: the last one is never sold twice."""
    return EventReturnOfferModel.objects.select_for_update().filter(pk=event_id).first()


def places_left(event_id: uuid.UUID) -> int:
    offer = EventReturnOfferModel.objects.filter(pk=event_id).first()
    return max(0, offer.seats - booked(event_id).count()) if offer else 0
