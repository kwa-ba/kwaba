import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterable
from datetime import datetime

from apps.evasion.domain.catalog import Collection
from apps.evasion.domain.entities import Offer
from apps.evasion.domain.places import Notice, Opening, Zone


class Clock(ABC):
    @abstractmethod
    def now(self) -> datetime:
        pass


class OfferRepository(ABC):
    @abstractmethod
    def for_listing(self, listing_id: uuid.UUID) -> Offer | None:
        pass

    @abstractmethod
    def in_collection(self, listing_ids: Iterable[uuid.UUID], zones: Iterable[str]) -> list[Offer]:
        """Offers of these listings in these zones, not taken out by the team (one query)."""

    @abstractmethod
    def save(self, offer: Offer) -> Offer:
        """Creates or replaces the offer of its listing; returns it as stored."""

    @abstractmethod
    def delete_for_listing(self, listing_id: uuid.UUID) -> None:
        pass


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
    def listing_types(self) -> list[str]:
        """Codes of the listing types (chambre_hotel, villa…)."""
