"""Collecting a payment on the provider's page."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum
from typing import Protocol


class CollectionStatus(StrEnum):
    """The values are the statuses of PaiementModel."""
    WAITING = 'en_attente'
    PAID = 'reussi'
    FAILED = 'echoue'
    CANCELLED = 'annule'


class CollectionIssue(StrEnum):
    """What the team must look at on a payment. The values are kept in PaiementModel.issue."""
    AMOUNT_MISMATCH = 'amount_mismatch'  # paid, for another amount than the one asked
    PARTIAL = 'partial'
    OVERPAID = 'overpaid'
    UNKNOWN_STATE = 'unknown_state'  # a state the provider did not document, or under its review


@dataclass(frozen=True)
class Payer:
    first_name: str
    last_name: str
    email: str
    phone: str = ''  # international format; optional on an account


@dataclass(frozen=True)
class CollectionRequest:
    payment_id: str
    amount: int  # FCFA
    description: str
    return_url: str
    payer: Payer
    expires_at: datetime  # after that, the provider should no longer accept the payment


@dataclass(frozen=True)
class StartedCollection:
    transaction_id: str
    payment_url: str
    amount_eur: Decimal | None = None  # amount really charged, for a provider that does not take the CFA franc


@dataclass(frozen=True)
class CollectionState:
    status: CollectionStatus
    method: str = ''  # Mobile Money operator or kind of card
    phone: str = ''  # number charged, when the provider gives it: a refund can go back there
    phone_country: str = ''
    capture_id: str = ''  # what the provider refunds, when it refunds by itself
    issue: CollectionIssue | None = None  # to look at by the team, whatever the status


class CollectionProvider(Protocol):
    def is_active(self) -> bool:
        """Is it configured and open to the travellers?"""

    def start(self, request: CollectionRequest) -> StartedCollection:
        """Creates the transaction and its payment page. Raises ProviderError, or PayerPhoneRequired."""

    def read(self, transaction_id: str, *, amount: int, amount_eur: Decimal | None) -> CollectionState:
        """The transaction as the provider sees it now. PAID only when the money is really received, for the amount
        asked (`amount` in FCFA). Raises ProviderError."""
