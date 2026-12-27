"""A return from an event is also a ride of the ticketing module, which decides who gets what when it does not go as
planned (ADR-068, ADR-083). Here the two are kept in step; the money itself is moved by `services`."""
import logging

from apps.billetterie import api as billetterie
from shared.language.api import t

from . import event_return_places as places
from .cancellation import CancellationTerms
from .exceptions import TransfertErreur
from .models import TransfertModel, TripType

logger = logging.getLogger('apps.transferts')

PROVIDER = 'transfer'
DONE = 'done'
CLIENT_CANCELS = 'client_cancels'
DRIVER_FAILS = 'driver_fails'
# Causes of the ticketing module, as written on the refund, for the team
REASONS = {
    CLIENT_CANCELS: 'Annulation par le voyageur',
    'client_absent': 'Voyageur absent au départ',
    DRIVER_FAILS: "Aucun chauffeur n'a pu faire le retour",
    'event_cancelled': 'Événement annulé',
    'force_majeure': 'Événement annulé (force majeure)',
}


def _terms(settlement: dict) -> CancellationTerms:
    return CancellationTerms(refund=settlement['client_refund'], driver_paid=settlement['driver_due'] > 0,
                             reason=REASONS.get(settlement['cause'], 'Annulation par Kwa-Ba'))


# --- Payment -----------------------------------------------------------------------------------------------------

def is_event_open(transfer: TransfertModel) -> bool:
    return billetterie.event_for_return(transfer.event_id) is not None


def _place_lost(transfer: TransfertModel) -> bool:
    """Paid after the time to pay: its place went back on sale, and may have been taken since."""
    if transfer.statut != 'annule':
        return False
    offer, booked = places.locked_offer(transfer.event_id), places.booked(transfer.event_id)
    return (offer is None or booked.count() >= offer.seats
            or booked.filter(voyageur_id=transfer.voyageur_id).exists())


def link_to_event(transfer: TransfertModel) -> str | None:
    """Records the booked return in the ticketing module. Returns why it cannot take place any more, or None."""
    if _place_lost(transfer):
        return 'Paiement reçu trop tard : la place du retour a été reprise'
    try:
        ride = billetterie.add_ride(
            event_id=transfer.event_id, journey_id=transfer.pk, direction='return', provider=PROVIDER,
            booking_id=transfer.pk, starts_at=transfer.arrivee, price=transfer.prix,
            driver_share=transfer.prix - transfer.commission)
    except billetterie.TransitionRefused as refusal:
        logger.info('Return %s refused by the ticketing module: %s', transfer.reference, refusal)
        ride = None
    return None if ride else "L'événement n'est plus ouvert, ou l'heure du retour est passée"


# --- Cancellation ------------------------------------------------------------------------------------------------

def cancellation_terms(transfer: TransfertModel, by: str) -> CancellationTerms:
    """What a paid return cancelled now gives back. If the event was cancelled first, its settlement applies."""
    by_traveller = by == 'voyageur'
    try:
        settlement = billetterie.settle_ride(PROVIDER, transfer.pk, CLIENT_CANCELS if by_traveller else DRIVER_FAILS)
    except billetterie.TransitionRefused as refusal:
        raise TransfertErreur(t('transferts.cannot_cancel')) from refusal
    if settlement is None:
        raise TransfertErreur(t('transferts.cannot_cancel'))
    terms = _terms(settlement)
    # Cancelled by the team: always refunded in full, whatever was reported before
    return terms if by_traveller else CancellationTerms(transfer.prix, terms.driver_paid, terms.reason)


# --- Worker ------------------------------------------------------------------------------------------------------

def cancel_settled() -> int:
    """Really cancels the returns whose ride was settled in the ticketing module: event cancelled, or the client or the
    driver reported absent by the team."""
    from . import services  # local import: services uses this module

    running = TransfertModel.objects.filter(trip_type=TripType.EVENT_RETURN, statut__in=('confirme', 'chauffeur_assigne'))
    transfers = {transfer.pk: transfer for transfer in running}
    cancelled = 0
    for booking_id, settlement in billetterie.settled_rides(PROVIDER, list(transfers)).items():
        if settlement['cause'] == DONE:
            continue  # the ride ends here with its code, which frees the payouts
        try:
            services.annuler(transfers[booking_id], par='plateforme', terms=_terms(settlement))
            cancelled += 1
        except Exception:
            logger.exception('Return %s not cancelled (tried again at the next pass)', transfers[booking_id].reference)
    return cancelled


def report_done() -> int:
    """Tells the ticketing module about the returns that are over, once their payouts are confirmed."""
    over = TransfertModel.objects.filter(pk__in=billetterie.unsettled_bookings(PROVIDER), statut='termine',
                                         fin_a_confirmer=False)
    reported = 0
    for transfer in over:
        try:
            billetterie.settle_ride(PROVIDER, transfer.pk, DONE)
            reported += 1
        except billetterie.TransitionRefused:
            continue  # ended before its planned departure: accepted once that time has come
    return reported


def passe() -> dict:
    return {'retours_annules': cancel_settled(), 'retours_termines': report_done()}
