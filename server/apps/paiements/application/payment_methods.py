"""Payment methods open to the travellers, and the time given to pay."""
from datetime import timedelta

from django.conf import settings

from apps.paiements.application import providers
from shared.language.api import t_lazy


class PaiementErreur(Exception):
    """Error whose message can be shown as is to the user."""


# No provider configured yet: shown at the moment of paying, nothing is booked
INDISPONIBLE = t_lazy('paiements.online_soon')


def delai_paiement() -> timedelta:
    """Time given to pay a booking, a transfer or a rental: their dates are held meanwhile."""
    return timedelta(minutes=settings.FEDAPAY['EXPIRATION_MINUTES'])


def moyens_actifs() -> list[str]:
    """Each method once, even when several active providers collect it."""
    active = (p for p in providers.PROVIDERS.values() if p.collection.is_active())
    return list(dict.fromkeys(method for p in active for method in p.methods))


def paiement_actif() -> bool:
    return bool(moyens_actifs())


def payouts_active() -> bool:
    """Can money be sent to the partners, and to the travellers refunded by a payout?"""
    return providers.payout_provider().payouts.is_active()


def reservation_possible() -> bool:
    """A booking is paid online; without a configured provider, only in development (PAIEMENT_HORS_LIGNE)."""
    return paiement_actif() or settings.PAIEMENT_HORS_LIGNE
