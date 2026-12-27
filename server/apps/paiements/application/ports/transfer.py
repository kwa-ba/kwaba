"""State of money sent to someone: a payout or a refund."""
from dataclasses import dataclass
from enum import StrEnum


class TransferStatus(StrEnum):
    NOT_STARTED = 'not_started'  # created, but no money has left: it can be started again
    IN_PROGRESS = 'in_progress'
    SENT = 'sent'
    FAILED = 'failed'


@dataclass(frozen=True)
class TransferState:
    status: TransferStatus
    transfer_id: str = ''
    error: str = ''  # why it failed, when the provider says so
