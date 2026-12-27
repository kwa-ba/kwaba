"""How a ride is named, whatever its type (ADR-083): the only place that chooses the words between an arrival at the
airport and a return from an event. In French, for the team, the drivers and the documents."""
from . import tarifs
from .models import TransfertModel, TripType


def is_event_return(transfer: TransfertModel) -> bool:
    return transfer.trip_type == TripType.EVENT_RETURN


def pickup(transfer: TransfertModel) -> str:
    """Where the driver meets the traveller."""
    return transfer.pickup_address if is_event_return(transfer) else f'Aéroport de {transfer.aeroport.ville}'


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
