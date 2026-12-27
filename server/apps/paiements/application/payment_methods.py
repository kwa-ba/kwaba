"""Payment methods open to the travellers, and the time given to pay."""
from datetime import timedelta

from django.conf import settings


class PaiementErreur(Exception):
    """Error whose message can be shown as is to the user."""


INDISPONIBLE = "Le paiement en ligne est momentanément indisponible : la réservation n'est pas possible pour l'instant. Réessayez un peu plus tard."
# Method chosen by the traveller → provider that collects
MOYENS = {
    'mobile_money': 'fedapay',
    'carte': 'fedapay',
    'paypal': 'paypal',
}


def delai_paiement() -> timedelta:
    """Time given to pay a booking, a transfer or a rental: their dates are held meanwhile."""
    return timedelta(minutes=settings.FEDAPAY['EXPIRATION_MINUTES'])


def fedapay_actif() -> bool:
    return bool(settings.FEDAPAY['SECRET_KEY'])


def paypal_actif() -> bool:
    # PayPal is not open at launch: offered only with the switch of the not-yet-open methods
    return bool(settings.PAYPAL['CLIENT_ID'] and settings.PAYPAL['CLIENT_SECRET']
                and settings.MODULES['paiements_non_ouverts'])


def moyens_actifs() -> list[str]:
    actifs = {'fedapay': fedapay_actif(), 'paypal': paypal_actif()}
    return [moyen for moyen, prestataire in MOYENS.items() if actifs[prestataire]]


def paiement_actif() -> bool:
    return fedapay_actif() or paypal_actif()


def reservation_possible() -> bool:
    """A booking is paid online; without a configured provider, only in development (PAIEMENT_HORS_LIGNE)."""
    return paiement_actif() or settings.PAIEMENT_HORS_LIGNE
