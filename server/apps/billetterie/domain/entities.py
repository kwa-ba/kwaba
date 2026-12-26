"""An event and its moments (ceremony, reception, concert…). Tickets and invitations will both point to a moment."""
import uuid
from dataclasses import dataclass, field
from datetime import datetime

PUBLIC, PRIVATE = 'public', 'private'
KINDS = (PUBLIC, PRIVATE)
DRAFT, PUBLISHED, CANCELLED = 'draft', 'published', 'cancelled'
STATUSES = (DRAFT, PUBLISHED, CANCELLED)


@dataclass
class Moment:
    name: str
    starts_at: datetime
    ends_at: datetime
    place: str
    capacity: int
    # Places kept back: never sold nor given, used for the exceptions at the entrance
    reserve: int = 0
    # Checked with a QR code or a name; otherwise the answers are only counted
    entry_control: bool = True
    id: uuid.UUID | None = None

    @property
    def available(self) -> int:
        """Places that can be sold or given (R1)."""
        return self.capacity - self.reserve


@dataclass
class Event:
    kind: str
    title: str
    status: str = DRAFT
    description: str = ''
    moments: list[Moment] = field(default_factory=list)
    cancelled_at: datetime | None = None
    cancellation_reason: str = ''
    force_majeure: bool = False
    created_by_id: uuid.UUID | None = None
    id: uuid.UUID | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
