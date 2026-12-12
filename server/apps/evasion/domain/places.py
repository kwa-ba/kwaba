"""Zones, their localities and their openings by collection (ADR-058)."""
import unicodedata
import uuid
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime

INFO = 'info'
VIGILANCE = 'vigilance'
NOTICE_KINDS = (INFO, VIGILANCE)


def normalize_locality(text: str) -> str:
    """Lower case, without accents, hyphens as spaces: « Kpalimé-Centre » gives « kpalime centre ». Same rule as the
    cities of the agenda (agenda/domain/rules.py, normalize_city), kept here so that the modules stay apart."""
    without_accents = ''.join(c for c in unicodedata.normalize('NFKD', text) if not unicodedata.combining(c))
    return ' '.join(without_accents.casefold().replace('-', ' ').split())


@dataclass
class Notice:
    """What travellers read about a zone, on the listing page and before paying."""
    kind: str
    text: dict[str, str]
    updated_at: datetime | None = None
    updated_by_id: uuid.UUID | None = None


@dataclass
class Zone:
    code: str
    country: str
    name: dict[str, str]
    position: int = 0
    localities: list[str] = field(default_factory=list)
    notice: Notice | None = None


@dataclass
class Opening:
    """Whether a zone is open for a collection; a zone without opening is closed. Switched by a super administrator."""
    collection: str
    zone: str
    is_open: bool
    updated_at: datetime | None = None
    updated_by_id: uuid.UUID | None = None

    def switch(self, is_open: bool, by_id: uuid.UUID, at: datetime) -> None:
        self.is_open, self.updated_by_id, self.updated_at = is_open, by_id, at


def zone_of(city: str, place: str, localities: Mapping[str, Iterable[str]]) -> str | None:
    """The zone whose localities contain the city, else the place (neighbourhood, landmark) of the listing; None when
    neither matches, and the host then picks a zone. `localities` maps a zone code to its normalized localities."""
    for text in (city, place):
        wanted = normalize_locality(text or '')
        if not wanted:
            continue
        for zone, names in localities.items():
            if wanted in set(names):
                return zone
    return None
