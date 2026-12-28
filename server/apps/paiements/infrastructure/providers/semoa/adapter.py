"""Semoa (CashPay) seen by the payments: Mobile Money and cards collected on its page. Its payouts are another product
(Semoa Pro), and its refunds are asked to its support (ADR-084)."""
import logging
from decimal import Decimal

from django.conf import settings
from django.urls import reverse

from apps.paiements.application.ports import (
    CollectionIssue, CollectionRequest, CollectionState, CollectionStatus, PayerPhoneRequired, StartedCollection,
)
from apps.paiements.application.providers import Configuration, Provider

from . import http_client

logger = logging.getLogger('apps.paiements.semoa')

WAITING = CollectionState(CollectionStatus.WAITING)
PAID_STATES = {'paid', 'excess', 'excess refunded'}
OVERPAID_STATES = {'excess', 'excess refunded'}
PARTIAL_STATES = {'partial'}
CLOSED_STATES = {'canceled', 'expired', 'refunded'}
# « error »: the payer may try again on the same order. Closing the payment here would leave a later success unread.
OPEN_STATES = {'pending', 'canceling', 'error'}
# Semoa's gateway → what the ledger and the receipt recognise
METHODS = (('flooz', 'flooz'), ('moov', 'flooz'), ('mixx', 'mixx'), ('tmoney', 'mixx'), ('ngenius', 'card'))


def _method(order: dict) -> str:
    payments = order.get('payments')
    last = payments[-1] if isinstance(payments, list) and payments else {}
    gateway = last.get('gateway') if isinstance(last, dict) else None
    label = str(gateway.get('libelle') or '') if isinstance(gateway, dict) else ''
    return next((method for name, method in METHODS if name in label.lower()), label)


def _is_expected_amount(order: dict, amount: int) -> bool:
    try:
        return order.get('currency') == 'XOF' and Decimal(str(order.get('billed_amount'))) == amount
    except ArithmeticError:
        return False


class SemoaCollection:
    def is_active(self) -> bool:
        return settings.SEMOA['MODE'] != 'off' and not http_client.missing_settings()

    def start(self, request: CollectionRequest) -> StartedCollection:
        payer = request.payer
        if not payer.phone:
            raise PayerPhoneRequired('Semoa demande le téléphone du payeur.')
        order_reference, url = http_client.client().create_order(
            amount=request.amount, reference=request.payment_id, description=request.description,
            client={'lastname': payer.last_name, 'firstname': payer.first_name, 'email': payer.email,
                    'phone': payer.phone},
            callback_url=settings.BACKEND_URL.rstrip('/') + reverse('paiements-webhook-semoa'),
            redirect_url=request.return_url, expires_at=request.expires_at)
        return StartedCollection(order_reference, url)

    def read(self, transaction_id: str, *, amount: int, amount_eur: Decimal | None) -> CollectionState:
        order = http_client.client().read_order(transaction_id)
        state = str(order.get('state') or '').strip().lower()
        if state in CLOSED_STATES:
            return CollectionState(CollectionStatus.CANCELLED)
        if state not in PAID_STATES:
            if state not in OPEN_STATES:
                # Partly paid, in review, being refunded, or unknown: never confirmed, the team looks at it
                logger.warning('Facture Semoa %s à suivre : état « %s »', transaction_id, state)
                return CollectionState(CollectionStatus.WAITING, issue=(
                    CollectionIssue.PARTIAL if state in PARTIAL_STATES else CollectionIssue.UNKNOWN_STATE))
            return WAITING
        if not _is_expected_amount(order, amount):
            logger.error("Facture Semoa %s payée pour un autre montant que les %s FCFA demandés : à vérifier",
                         transaction_id, amount)
            return CollectionState(CollectionStatus.WAITING, issue=CollectionIssue.AMOUNT_MISMATCH)
        if state in OVERPAID_STATES:
            logger.error('Facture Semoa %s payée en trop (« %s ») : trop-perçu à traiter', transaction_id, state)
            return CollectionState(CollectionStatus.PAID, method=_method(order), issue=CollectionIssue.OVERPAID)
        return CollectionState(CollectionStatus.PAID, method=_method(order))


def configuration() -> Configuration:
    return Configuration(settings.SEMOA['MODE'], tuple(f'SEMOA_{name}' for name in http_client.missing_settings()))


SEMOA = Provider(name='semoa', label='Semoa', methods=('mobile_money', 'carte'), collection=SemoaCollection(),
                 configuration=configuration, refunds_by_hand=True)
