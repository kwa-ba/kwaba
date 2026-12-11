import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime

from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.entities import Draft, Offer
from apps.evasion.domain.fields import FormVersion
from apps.evasion.domain.places import Notice, Opening, Zone


class Clock(ABC):
    @abstractmethod
    def now(self) -> datetime:
        pass


class OfferRepository(ABC):
    @abstractmethod
    def get(self, listing_id: uuid.UUID, collection: str) -> Offer | None:
        pass

    @abstractmethod
    def of_listing(self, listing_id: uuid.UUID) -> list[Offer]:
        pass

    @abstractmethod
    def of_listings(self, listing_ids: Iterable[uuid.UUID]) -> list[Offer]:
        """Offers of these listings (one query)."""

    @abstractmethod
    def on_older_versions(self, collection: str, current: int) -> list[Offer]:
        pass

    @abstractmethod
    def of_collection(self, collection: str) -> list[Offer]:
        pass

    @abstractmethod
    def to_check(self) -> list[Offer]:
        """Offers waiting for an agent (declared, neither removed nor to review), oldest change first."""

    @abstractmethod
    def save(self, offer: Offer) -> Offer:
        """Creates or replaces the offer of its listing in its collection; returns it as stored."""

    @abstractmethod
    def delete(self, listing_id: uuid.UUID, collection: str) -> None:
        pass


class DraftRepository(ABC):
    @abstractmethod
    def get(self, listing_id: uuid.UUID, collection: str) -> Draft | None:
        pass

    @abstractmethod
    def of_listing(self, listing_id: uuid.UUID) -> list[Draft]:
        pass

    @abstractmethod
    def save(self, draft: Draft) -> Draft:
        pass

    @abstractmethod
    def delete(self, listing_id: uuid.UUID, collection: str) -> None:
        pass


class FormRepository(ABC):
    @abstractmethod
    def current(self, collection: str) -> FormVersion | None:
        """The last published version of the collection's form."""

    @abstractmethod
    def get(self, collection: str, number: int) -> FormVersion | None:
        pass

    @abstractmethod
    def numbers(self, collection: str) -> list[int]:
        pass

    @abstractmethod
    def publish(self, version: FormVersion) -> FormVersion:
        """Stores a new version with its fields; returns it with its publication date."""


@dataclass
class StoredFile:
    id: uuid.UUID
    listing_id: uuid.UUID
    collection: str
    field: str
    kind: str
    name: str
    url: str = ''


class FileStore(ABC):
    """Photos (public) and documents (private) sent with the answers."""

    @abstractmethod
    def add(self, listing_id: uuid.UUID, collection: str, field: str, kind: str, upload) -> StoredFile:
        """Checks and stores the upload; raises FileRefused."""

    @abstractmethod
    def of_listing(self, listing_id: uuid.UUID, ids: Iterable[str]) -> dict[str, StoredFile]:
        """These files of the listing, by id as text: a file of another listing is not found."""


class CollectionRepository(ABC):
    @abstractmethod
    def all(self) -> list[Collection]:
        """Every collection, by position."""

    @abstractmethod
    def get(self, code: str) -> Collection | None:
        pass

    @abstractmethod
    def save(self, collection: Collection) -> None:
        """Creates or updates the collection."""


class ZoneRepository(ABC):
    @abstractmethod
    def all(self) -> list[Zone]:
        """Every zone, by position, with its localities and its notice."""

    @abstractmethod
    def get(self, code: str) -> Zone | None:
        pass

    @abstractmethod
    def save(self, zone: Zone) -> None:
        """Creates or updates the zone (not its localities nor its notice)."""

    @abstractmethod
    def set_localities(self, code: str, labels: list[str]) -> None:
        """Replaces the localities of the zone by these normalized labels."""

    @abstractmethod
    def set_notice(self, code: str, notice: Notice | None) -> None:
        """Replaces the notice of the zone; None removes it."""

    @abstractmethod
    def localities(self) -> dict[str, list[str]]:
        """Zone code → its normalized localities."""


class OpeningRepository(ABC):
    @abstractmethod
    def get(self, collection: str, zone: str) -> Opening | None:
        pass

    @abstractmethod
    def for_collection(self, collection: str) -> list[Opening]:
        pass

    @abstractmethod
    def open_pairs(self) -> set[tuple[str, str]]:
        """(collection, zone) of every open opening."""

    @abstractmethod
    def save(self, opening: Opening) -> None:
        pass


class ListingLookup(ABC):
    """The listings of the hebergements module, as plain data."""

    @abstractmethod
    def listing(self, listing_id: uuid.UUID) -> dict | None:
        """id, host_id, type, petit_dejeuner… or None."""

    @abstractmethod
    def is_published(self, listing_id: uuid.UUID) -> bool:
        pass

    @abstractmethod
    def listings(self, listing_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, dict]:
        """id, host_id, type… of these listings (one query)."""

    @abstractmethod
    def published(self, listing_ids: Iterable[uuid.UUID]) -> set[uuid.UUID]:
        """Those of these listings travellers can book."""

    @abstractmethod
    def listing_types(self) -> list[str]:
        """Codes of the listing types (chambre_hotel, villa…)."""

    @abstractmethod
    def listings_of_host(self, host_id: uuid.UUID) -> list[dict]:
        """id, type, city, location… of the host's listings (archived ones included)."""


class OfferSearch(ABC):
    """Listings whose offer travellers may find (ADR-061)."""

    @abstractmethod
    def listing_ids(self, *, open_pairs: set[tuple[str, str]], country: str, filters: list) -> Iterable:
        """Listings with a verified offer, neither to review nor removed, in one of these (collection, zone) pairs,
        whose answers match every filter (domain.search.AnswerFilter). Lazy: the listing search filters on it."""
