"""Sending money to a Mobile Money account."""
from dataclasses import dataclass
from typing import Protocol

from .transfer import TransferState


@dataclass(frozen=True)
class Beneficiary:
    first_name: str
    last_name: str
    email: str
    number: str  # local number, without the country code
    country: str  # two letters


class PayoutProvider(Protocol):
    """Two steps, so that a lost answer never pays twice: the id is saved between `create` and `start`."""

    def is_active(self) -> bool:
        """Is it configured?"""

    def create(self, *, amount: int, operator: str, beneficiary: Beneficiary) -> str:
        """Prepares the payout and returns its id: no money leaves yet. `operator`: code of operateurs.py. Raises
        ProviderError."""

    def start(self, payout_id: str) -> None:
        """The money leaves. Raises ProviderError."""

    def read(self, payout_id: str) -> TransferState:
        """The payout as the provider sees it now. Raises ProviderError."""
