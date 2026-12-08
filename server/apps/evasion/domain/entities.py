import uuid
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class Offer:
    """The seaside offer of a listing (ADR-049). Taken out of the collection by the team (ADR-050), it keeps what its
    host entered and leaves the search and the listing page."""
    listing_id: uuid.UUID
    coastal_zone: str
    board_type: str
    view: str = ''
    inclusions: list[str] = field(default_factory=list)
    supervised_beach: bool | None = None
    swimming_rules: str = ''
    removed_at: datetime | None = None
    removed_by_id: uuid.UUID | None = None
    removal_reason: str = ''
    updated_at: datetime | None = None

    @property
    def is_removed(self) -> bool:
        return self.removed_at is not None

    def remove(self, reason: str, by_id: uuid.UUID, at: datetime) -> None:
        self.removed_at, self.removed_by_id, self.removal_reason = at, by_id, reason

    def restore(self) -> None:
        self.removed_at, self.removed_by_id, self.removal_reason = None, None, ''


@dataclass
class Zone:
    """A seaside zone, switched open or closed by a super administrator (ADR-050)."""
    code: str
    is_open: bool
    updated_at: datetime | None = None
    updated_by_id: uuid.UUID | None = None

    def switch(self, is_open: bool, by_id: uuid.UUID, at: datetime) -> None:
        self.is_open, self.updated_by_id, self.updated_at = is_open, by_id, at
