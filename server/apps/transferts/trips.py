"""How a ride is named, whatever its type (ADR-083): the only place that chooses the words between an arrival at the
airport and a return from an event. In French, for the team, the drivers and the documents."""
from zoneinfo import ZoneInfo

from shared.language.api import day_and_time

from . import tarifs
from .models import TransfertModel, TripType

# Default, only if the steered parameter cannot be read (finance referential): retour_evenement_attente_minutes
RETURN_WAITING_MINUTES = 30


def is_event_return(transfer: TransfertModel) -> bool:
    return transfer.trip_type == TripType.EVENT_RETURN


def pickup(transfer: TransfertModel) -> str:
    """Where the driver meets the traveller."""
    return transfer.pickup_address if is_event_return(transfer) else f'Aéroport de {transfer.aeroport.ville}'


def waiting_minutes(transfer: TransfertModel) -> int:
    """Waiting of the driver included in the price."""
    return return_waiting_minutes() if is_event_return(transfer) else tarifs.ATTENTE_INCLUSE_MINUTES


def return_waiting_minutes() -> int:
    return tarifs.parametre('retour_evenement_attente_minutes', RETURN_WAITING_MINUTES)


def local_time(transfer: TransfertModel) -> str:
    """Day and time of the ride where it takes place, in the language being used."""
    return day_and_time(transfer.arrivee.astimezone(ZoneInfo(transfer.aeroport.fuseau)))


def summary(transfer: TransfertModel) -> str:
    """Where and when the ride starts, on one line of an email."""
    when = local_time(transfer)
    if is_event_return(transfer):
        return f"Retour d'événement : {transfer.pickup_address}, départ {when}"
    airport = transfer.aeroport
    return f'Aéroport : {airport.nom} ({airport.code}), arrivée {when} (vol {transfer.numero_vol})'


def mission(transfer: TransfertModel) -> str:
    """The ride in the list of a driver."""
    reason = "retour d'événement" if is_event_return(transfer) else f'vol {transfer.numero_vol}'
    return f'{tarifs.nom(transfer.categorie)} · {reason}'


def checkout_label(transfer: TransfertModel) -> str:
    """What the traveller reads on the payment page of the provider."""
    kind = "retour d'événement" if is_event_return(transfer) else 'transfert aéroport'
    return f'{kind} {transfer.aeroport.ville}'


def payment_label(transfer: TransfertModel) -> str:
    if is_event_return(transfer):
        return f"Retour d'événement à {transfer.aeroport.ville}"
    return f"Transfert depuis l'aéroport {transfer.aeroport.ville}"


def invoice_label(transfer: TransfertModel) -> str:
    vehicle = tarifs.nom(transfer.categorie)
    if is_event_return(transfer):
        return f"Retour d'événement à {transfer.aeroport.ville}, {vehicle}"
    night = ' (nuit)' if transfer.majoration_nuit else ''
    return f'Transfert aéroport {transfer.aeroport.ville}, {vehicle}{night}, vol {transfer.numero_vol}'
