"""PayPal seen by the payments: collects in euros, refunds on the account or card used. It sends no payout."""
import logging
from decimal import Decimal, InvalidOperation

from django.conf import settings

from apps.paiements.application.ports import (
    CollectionRequest, CollectionState, CollectionStatus, RefundRequest, StartedCollection, TransferState,
    TransferStatus,
)
from apps.paiements.application.providers import Configuration, Provider

from . import http_client

logger = logging.getLogger('apps.paiements')

WAITING = CollectionState(CollectionStatus.WAITING)
REFUND_STATUSES = {
    'COMPLETED': TransferStatus.SENT,
    'FAILED': TransferStatus.FAILED,
    'CANCELLED': TransferStatus.FAILED,
}


def is_active() -> bool:
    # PayPal is not open at launch: offered only with the switch of the not-yet-open methods
    return bool(settings.PAYPAL['CLIENT_ID'] and settings.PAYPAL['CLIENT_SECRET']
                and settings.MODULES['paiements_non_ouverts'])


def _is_expected_amount(capture: dict, amount_eur: Decimal | None) -> bool:
    amount = capture.get('amount')
    if not amount or amount_eur is None:
        return True  # nothing to compare: the order was created by the server with this amount
    try:
        return amount.get('currency_code') == 'EUR' and Decimal(str(amount.get('value'))) == amount_eur
    except InvalidOperation:
        return False


class PayPalCollection:
    def is_active(self) -> bool:
        return is_active()

    def start(self, request: CollectionRequest) -> StartedCollection:
        amount_eur = http_client.en_euros(request.amount)
        order_id, url = http_client.client().creer_commande(
            montant_eur=amount_eur, description=request.description, reference=request.payment_id,
            url_retour=request.return_url, url_annulation=f'{request.return_url}?annule=1')
        return StartedCollection(order_id, url, amount_eur)

    def read(self, transaction_id: str, *, amount: int, amount_eur: Decimal | None) -> CollectionState:
        """Order approved by the traveller (APPROVED) → it is captured; COMPLETED → read its capture."""
        api = http_client.client()
        order = api.lire_commande(transaction_id)
        if order.get('status') == 'APPROVED':
            order = api.capturer(transaction_id)
        status = CollectionStatus(http_client.STATUTS_COMMANDE.get(order.get('status'), CollectionStatus.WAITING))
        return self._read_capture(order, amount_eur) if status == CollectionStatus.PAID else CollectionState(status)

    def _read_capture(self, order: dict, amount_eur: Decimal | None) -> CollectionState:
        """An order completed is not the money received: its capture can wait for a review at PayPal (PENDING), then be
        refused. Only a completed capture, of the amount asked for, confirms the payment; meanwhile the payment stays
        pending and is read again at the next pass."""
        capture = http_client.capture(order)
        if capture.get('status') in ('DECLINED', 'FAILED'):
            return CollectionState(CollectionStatus.FAILED)
        if capture.get('status') != 'COMPLETED':
            return WAITING
        if not _is_expected_amount(capture, amount_eur):
            logger.error("Capture PayPal %s d'un autre montant que la commande %s : à vérifier", capture.get('id'),
                         order.get('id'))
            return WAITING
        return CollectionState(CollectionStatus.PAID, method='paypal', capture_id=http_client.id_capture(order))


class PayPalRefunds:
    def is_active(self) -> bool:
        return is_active()

    def refund(self, request: RefundRequest) -> TransferState:
        """Pro rata in euros, never more than what was charged."""
        ceiling = request.paid_amount_eur or http_client.en_euros(request.paid_amount)
        amount_eur = min(http_client.en_euros(request.amount), ceiling)
        answer = http_client.client().rembourser(request.capture_id, amount_eur, reference=request.refund_id)
        status = TransferStatus.SENT if answer.get('status') == 'COMPLETED' else TransferStatus.IN_PROGRESS
        return TransferState(status, answer.get('id', ''))

    def read(self, refund_id: str) -> TransferState:
        status = http_client.client().lire_remboursement(refund_id).get('status')
        return TransferState(REFUND_STATUSES.get(status, TransferStatus.IN_PROGRESS), refund_id,
                             error=f'Remboursement PayPal {status}')


def configuration() -> Configuration:
    missing = tuple(f'PAYPAL_{name}' for name in ('CLIENT_ID', 'CLIENT_SECRET') if not settings.PAYPAL[name])
    return Configuration(settings.PAYPAL['ENV'] if is_active() else 'off', missing)


PAYPAL = Provider(name='paypal', label='PayPal', methods=('paypal',), collection=PayPalCollection(),
                  configuration=configuration, refunds=PayPalRefunds(), unavailable_message='paiements.paypal_unavailable')
