import uuid
from abc import ABC, abstractmethod
from collections.abc import Iterable
from datetime import datetime

from apps.evasion.domain.entities import Offer, Zone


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


class ZoneRepository(ABC):
    @abstractmethod
    def get(self, code: str) -> Zone | None:
        pass

    @abstractmethod
    def open_codes(self) -> list[str]:
        pass

    @abstractmethod
    def save(self, zone: Zone) -> None:
        pass


class ListingLookup(ABC):
    """The listings of the hebergements module, as plain data."""

    @abstractmethod
    def listing(self, listing_id: uuid.UUID) -> dict | None:
        """id, host_id, type, petit_dejeuner… or None."""

    @abstractmethod
    def is_published(self, listing_id: uuid.UUID) -> bool:
        pass
