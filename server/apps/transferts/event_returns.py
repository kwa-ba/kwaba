"""Guaranteed return after an event (ADR-083): the team opens as many returns as confirmed drivers minus one, kept in
reserve, and a traveller books one of them. The ride is then an ordinary transfer: payment, driver, payouts.

The offer of the event is locked while a return is booked or the offer changed, so the last one is never sold twice."""
import uuid
from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from apps.billetterie import api as billetterie
from shared.language.api import t

from . import event_return_places as places, event_return_rides, night, return_guarantee, services, tarifs, trips
from .event_return_places import places_left
from .models import AeroportModel, EventReturnOfferModel, TransfertModel, TripType

# Airport whose fares, time zone and drivers serve the returns: Lomé only for now
BASE_AIRPORT = 'LFW'
# Defaults, only if a steered parameter cannot be read (finance referential): retour_evenement_*
LEAD_HOURS = 24
HOURS_AFTER_END = 3

__all__ = ['book', 'offer', 'open_returns', 'places_left', 'quote']


@transaction.atomic
def open_returns(event_id: uuid.UUID, *, confirmed_drivers: int, by: uuid.UUID | None) -> EventReturnOfferModel:
    """The team says how many drivers confirmed for this event; also changes or closes (0) the offer. For the team, in
    French."""
    if billetterie.event_for_return(event_id) is None:
        raise services.TransfertErreur("Cet événement n'est pas publié : ses retours ne peuvent pas être ouverts.")
    EventReturnOfferModel.objects.get_or_create(pk=event_id, defaults={'confirmed_drivers': 0})
    offer = places.locked_offer(event_id)
    offer.confirmed_drivers, offer.opened_by_id = confirmed_drivers, by
    booked = places.booked(event_id).count()
    if confirmed_drivers and offer.seats < booked or not confirmed_drivers and booked:
        raise services.TransfertErreur(
            f'{booked} retour(s) déjà réservé(s) : il faut au moins {booked + 1} chauffeurs confirmés.')
    offer.save()
    return offer


def _departures(event: dict, lead: int) -> tuple[datetime, datetime]:
    """First and last departures that can still be booked."""
    after = tarifs.parametre('retour_evenement_apres_fin_heures', HOURS_AFTER_END)
    return (max(event['starts_at'], timezone.now() + timedelta(hours=lead)), event['ends_at'] + timedelta(hours=after))


def _check_departure(event: dict, departure: datetime) -> None:
    lead = tarifs.parametre('retour_evenement_delai_heures', LEAD_HOURS)
    if departure - timezone.now() < timedelta(hours=lead):
        raise services.TransfertErreur(t('transferts.return_too_late', hours=lead))
    after = tarifs.parametre('retour_evenement_apres_fin_heures', HOURS_AFTER_END)
    if not event['starts_at'] <= departure <= event['ends_at'] + timedelta(hours=after):
        raise services.TransfertErreur(t('transferts.return_outside_event', hours=after))


def offer(event_id: uuid.UUID) -> dict | None:
    """What a traveller sees before choosing; None if the event has no return on sale. Times are those of Lomé."""
    event, opened = billetterie.event_for_return(event_id), EventReturnOfferModel.objects.filter(pk=event_id).first()
    if event is None or opened is None or not opened.seats:
        return None
    lead = tarifs.parametre('retour_evenement_delai_heures', LEAD_HOURS)
    first, last = _departures(event, lead)
    return {'place': event['place'], 'places_left': places_left(event_id), 'first_departure': first,
            'last_departure': last, 'lead_hours': lead, 'waiting_minutes': trips.return_waiting_minutes(),
            'too_late': first > last,
            'guarantee': {'late_minutes': return_guarantee.late_minutes(), 'taxi_cap': return_guarantee.taxi_cap()}}


def quote(departure: datetime, passengers: int) -> list[dict]:
    """The vehicles of a return leaving at `departure` (timezone-aware), night bonus included in the price."""
    airport = AeroportModel.objects.get(pk=BASE_AIRPORT)
    bonus = night.bonus_for(airport, departure)
    return [{**option, 'prix': option['prix'] + bonus, 'night_bonus': bonus}
            for option in services.devis(airport, departure, passengers, 0)]


@transaction.atomic
def book(*, traveller, event_id: uuid.UUID, departure: datetime, category: str, passengers: int, destination: str,
         phone: str, message: str = '') -> TransfertModel:
    """Books a return leaving the event at `departure` (timezone-aware), to an address in Greater Lomé."""
    event = billetterie.event_for_return(event_id)
    offer = places.locked_offer(event_id)
    if event is None or offer is None or not offer.seats:
        raise services.TransfertErreur(t('transferts.return_not_offered'))
    _check_departure(event, departure)
    booked = places.booked(event_id)
    if booked.filter(voyageur_id=traveller.pk).exists():
        raise services.TransfertErreur(t('transferts.return_already_booked'))
    if booked.count() >= offer.seats:
        raise services.TransfertErreur(t('transferts.return_full'))
    airport = AeroportModel.objects.get(pk=BASE_AIRPORT)
    transfer = services.creer(
        voyageur=traveller, aeroport=airport, arrivee=departure, categorie=category, passagers=passengers, bagages=0,
        night_bonus=night.bonus_for(airport, departure), trip_type=TripType.EVENT_RETURN, event_id=event_id,
        pickup_address=event['place'], destination=destination, telephone=phone, message=message)
    if transfer.statut == 'confirme':  # online payment off: nothing to wait for
        event_return_rides.link_to_event(transfer)
    return transfer
