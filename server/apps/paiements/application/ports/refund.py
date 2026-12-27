"""Refunding a payment through the provider that collected it. A provider that cannot do it has no such port: its
refunds leave as payouts."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from .transfer import TransferState


@dataclass(frozen=True)
class RefundRequest:
    refund_id: str  # sent as idempotency key: the same refund asked twice is paid once
    amount: int  # FCFA
    capture_id: str
    paid_amount: int  # FCFA
    paid_amount_eur: Decimal | None


class RefundProvider(Protocol):
    def is_active(self) -> bool:
        """Is it configured and open?"""

    def refund(self, request: RefundRequest) -> TransferState:
        """Refunds, with the id of the refund at the provider. Raises ProviderError."""

    def read(self, refund_id: str) -> TransferState:
        """The refund as the provider sees it now. Raises ProviderError."""
