"""FedaPay seen by the payments: Mobile Money and cards collected, Mobile Money payouts. FedaPay refunds nothing by
itself: a refund leaves as a payout."""
from decimal import Decimal

from django.conf import settings

from apps.paiements.application.ports import (
    Beneficiary, CollectionRequest, CollectionState, CollectionStatus, StartedCollection, TransferState,
    TransferStatus,
)
from apps.paiements.application.providers import Configuration, Provider

from . import http_client

PAYOUT_STATUSES = {'envoye': TransferStatus.SENT, 'echoue': TransferStatus.FAILED}


def _status(data: dict) -> str:
    return str(data.get('status', '')).lower()


def _charged_phone(data: dict) -> tuple[str, str]:
    """(number, country) charged, when FedaPay gives them."""
    for source in (data.get('payment_method'), (data.get('customer') or {}).get('phone_number')):
        if isinstance(source, dict) and source.get('number'):
            return str(source['number']), str(source.get('country') or '')[:2].upper()
    return '', ''


class FedaPayCollection:
    def is_active(self) -> bool:
        return bool(settings.FEDAPAY['SECRET_KEY'])

    def start(self, request: CollectionRequest) -> StartedCollection:
        payer = request.payer
        transaction_id, url = http_client.client().creer_transaction(
            montant=request.amount, description=request.description, callback_url=request.return_url,
            client={'firstname': payer.first_name, 'lastname': payer.last_name, 'email': payer.email})
        return StartedCollection(transaction_id, url)

    def read(self, transaction_id: str, *, amount: int, amount_eur: Decimal | None) -> CollectionState:
        data = http_client.client().lire_transaction(transaction_id)
        phone, country = _charged_phone(data)
        return CollectionState(
            CollectionStatus(http_client.STATUTS_TRANSACTION.get(_status(data), CollectionStatus.WAITING)),
            method=str(data.get('mode') or ''), phone=phone, phone_country=country)


class FedaPayPayouts:
    def is_active(self) -> bool:
        return bool(settings.FEDAPAY['SECRET_KEY'])

    def create(self, *, amount: int, operator: str, beneficiary: Beneficiary) -> str:
        # The operator codes of operateurs.py are FedaPay's own « modes »: nothing to translate
        return http_client.client().creer_payout(montant=amount, mode=operator, client={
            'firstname': beneficiary.first_name, 'lastname': beneficiary.last_name, 'email': beneficiary.email,
            'phone_number': {'number': beneficiary.number, 'country': beneficiary.country.lower()}})

    def start(self, payout_id: str) -> None:
        http_client.client().lancer_payout(payout_id)

    def read(self, payout_id: str) -> TransferState:
        data = http_client.client().lire_versement(payout_id)
        if _status(data) == http_client.PAYOUT_NON_LANCE:
            status = TransferStatus.NOT_STARTED
        else:
            status = PAYOUT_STATUSES.get(http_client.STATUTS_PAYOUT.get(_status(data)), TransferStatus.IN_PROGRESS)
        return TransferState(status, payout_id, error=str(data.get('last_error_code') or ''))


def configuration() -> Configuration:
    missing = tuple(f'FEDAPAY_{name}' for name in ('SECRET_KEY', 'WEBHOOK_SECRET') if not settings.FEDAPAY[name])
    return Configuration(settings.FEDAPAY['ENV'] if settings.FEDAPAY['SECRET_KEY'] else 'off', missing)


FEDAPAY = Provider(name='fedapay', label='FedaPay', methods=('mobile_money', 'carte'), collection=FedaPayCollection(),
                   configuration=configuration, payouts=FedaPayPayouts(), default_payouts=True)
