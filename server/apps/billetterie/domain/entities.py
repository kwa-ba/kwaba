"""An event, its moments (ceremony, reception, concert…) and the ticket categories sold for each of them."""
import uuid
from dataclasses import dataclass, field
from datetime import datetime

PUBLIC, PRIVATE = 'public', 'private'
KINDS = (PUBLIC, PRIVATE)
DRAFT, PUBLISHED, CANCELLED = 'draft', 'published', 'cancelled'
STATUSES = (DRAFT, PUBLISHED, CANCELLED)


@dataclass
class Category:
    """A kind of ticket: Standard, VIP, a lounge for 8… Its price is in CFA francs, 0 when free."""
    name: str
    price: int
    # Tickets on sale
    quantity: int
    # People let in by one ticket: 1, or the size of the lounge or table
    places: int = 1
    max_per_order: int = 10
    perks: list[str] = field(default_factory=list)
    id: uuid.UUID | None = None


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
    # In the order shown to the buyers; public events only
    categories: list[Category] = field(default_factory=list)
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
    # Address of the poster, empty without one
    poster_url: str = ''
    # Names engraved on the crown of the public page (domain/rules.py)
    partners: list[str] = field(default_factory=list)
    # Colours, QR code and clothes (domain/style.py), empty until chosen
    style: dict = field(default_factory=dict)
    # Text of the invitation (domain/invitation.py), empty until written
    card: dict = field(default_factory=dict)
    # Private events: last day to answer, None for the usual one (domain/guests.py)
    answers_until: datetime | None = None
    # Marks of the table plan: entrance, stage… (domain/seating.py)
    zones: list = field(default_factory=list)
    # Who receives the guests of honour
    protocol_name: str = ''
    protocol_phone: str = ''
    # Secret part of the address of the host's page, None when it is closed
    host_link: str | None = None
    created_by_id: uuid.UUID | None = None
    id: uuid.UUID | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None
