"""What a cancelled ride gives back, whoever decides it: the usual rules of the transfers, or the ticketing module."""
from dataclasses import dataclass


@dataclass(frozen=True)
class CancellationTerms:
    refund: int
    # The driver kept their time for the ride: their payout, already scheduled, stays due
    driver_paid: bool
    # Written on the refund, for the team
    reason: str
