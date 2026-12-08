"""The collections of Evasion (ADR-058): created by the team, shown to travellers once active."""
import uuid
from dataclasses import dataclass, field
from datetime import datetime

from shared.language import translated

DRAFT = 'draft'
ACTIVE = 'active'
STATES = (DRAFT, ACTIVE)


@dataclass
class Collection:
    code: str
    name: dict[str, str]
    tagline: dict[str, str]
    presentation: dict[str, str]
    accepted_listing_types: list[str]
    icon: str = ''
    position: int = 0
    state: str = DRAFT
    internal_note: str = ''
    internal_note_updated_at: datetime | None = None
    internal_note_updated_by_id: uuid.UUID | None = None
    opened_zones: list[str] = field(default_factory=list)

    @property
    def is_active(self) -> bool:
        return self.state == ACTIVE

    def accepts(self, listing_type: str) -> bool:
        return listing_type in self.accepted_listing_types


def missing_to_activate(collection: Collection) -> list[str]:
    """What a collection lacks to become active: its name, tagline and presentation in French, at least one type of
    listing. Empty when it can be activated."""
    missing = [name for name in ('name', 'tagline', 'presentation')
               if not translated.has_reference(getattr(collection, name))]
    if not collection.accepted_listing_types:
        missing.append('accepted_listing_types')
    return missing
