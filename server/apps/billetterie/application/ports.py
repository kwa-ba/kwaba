import uuid
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterable
from contextlib import AbstractContextManager
from datetime import datetime

from apps.billetterie.domain.changes import Change
from apps.billetterie.domain.entities import Event
from apps.billetterie.domain.entry import Device, Entry, Pass
from apps.billetterie.domain.groups import Group
from apps.billetterie.domain.guests import Household
from apps.billetterie.domain.seating import Table
from apps.billetterie.domain.invitation import GuestPhone
from apps.billetterie.domain.orders import Order
from apps.billetterie.domain.rides import Ride


class EventRepository(ABC):
    @abstractmethod
    def get(self, event_id: uuid.UUID) -> Event | None: ...

    @abstractmethod
    def of_host_link(self, link: str) -> Event | None: ...

    @abstractmethod
    def get_public(self, event_id: uuid.UUID) -> Event | None:
        """The event if it is public and published."""

    @abstractmethod
    def add(self, event: Event) -> Event: ...

    @abstractmethod
    def set_poster(self, event_id: uuid.UUID, image) -> Event | None:
        """Replaces the poster; None takes it out."""

    @abstractmethod
    def change(self, event_id: uuid.UUID, action: Callable[[Event], None]) -> Event | None:
        """Applies `action` to the event under a lock, then saves it; None if it does not exist."""

    @abstractmethod
    def add_change(self, change: Change) -> None: ...

    @abstractmethod
    def changes(self, event_id: uuid.UUID) -> list[Change]:
        """Dates and places changed since the publication, the oldest first."""


class RideRepository(ABC):
    @abstractmethod
    def of_event(self, event_id: uuid.UUID) -> list[Ride]: ...

    @abstractmethod
    def of_bookings(self, provider: str, booking_ids: list[uuid.UUID]) -> list[Ride]: ...

    @abstractmethod
    def unsettled_bookings(self, provider: str) -> list[uuid.UUID]: ...

    @abstractmethod
    def save_all(self, rides: list[Ride]) -> None: ...

    @abstractmethod
    def add(self, ride: Ride, check: Callable[[Event], None]) -> Ride | None:
        """Adds the ride if `check` accepts its event, read under a lock; None if the event does not exist."""

    @abstractmethod
    def change(self, ride_id: uuid.UUID, action: Callable[[Event, Ride, list[Ride]], None]) -> Ride | None:
        """Applies `action` to the ride and to its journey, with the event locked; None if it does not exist."""


class OrderRepository(ABC):
    """`taken` counts the tickets sold or held at `now`. The event is locked: two orders never count together."""

    @abstractmethod
    def open(self, category_id: uuid.UUID, now: datetime, create: Callable[[Event, int], Order]) -> Order | None:
        """None if the category does not exist."""

    @abstractmethod
    def get(self, token: str) -> Order | None: ...

    @abstractmethod
    def change(self, token: str, now: datetime, action: Callable[[Order, Event, int], None]) -> Order | None:
        """`action` gets what the other orders take."""

    @abstractmethod
    def taken(self, category_ids: list[uuid.UUID], now: datetime) -> dict[uuid.UUID, int]: ...

    @abstractmethod
    def of_id(self, order_id: uuid.UUID) -> Order | None: ...

    @abstractmethod
    def to_refund(self) -> list[Order]:
        """Every order whose money goes back to its buyer, refunded or not."""

    @abstractmethod
    def bought(self, event_id: uuid.UUID) -> list[Order]:
        """Orders with tickets, or whose tickets were cancelled."""

    @abstractmethod
    def to_warn(self) -> list[Order]:
        """Buyers perhaps not told yet of the last change of their event, those never tried first."""

    @abstractmethod
    def note_warning(self, order: Order, at: datetime | None, failures: int) -> None:
        """`at`: None when the e-mail did not leave."""

    @abstractmethod
    def to_send(self, now: datetime) -> list[Order]:
        """Buyers whose tickets have to be sent (orders.must_send), those never tried first."""

    @abstractmethod
    def note_sending(self, order: Order, at: datetime | None, failures: int) -> None: ...

    @abstractmethod
    def tokens_of(self, email: str, now: datetime) -> list[str]:
        """Orders of this address with tickets still useful, the latest first."""

    @abstractmethod
    def search(self, event_id: uuid.UUID, text: str, *, failed: bool) -> tuple[int, list[Order]]:
        """Paid orders by name, e-mail, phone or ticket number: how many, and the latest ones."""

    @abstractmethod
    def count_failed(self, event_id: uuid.UUID) -> int:
        """Orders whose tickets do not arrive by e-mail."""

    @abstractmethod
    def cancel_of_event(self, event_id: uuid.UUID, action: Callable[[Order], None]) -> None: ...

    @abstractmethod
    def purge(self, before: datetime) -> int: ...


class EntryRepository(ABC):
    """Tickets, phones of the reception and entries."""

    @abstractmethod
    def atomic(self) -> AbstractContextManager: ...

    @abstractmethod
    def event_of_link(self, link: str) -> Event | None: ...

    @abstractmethod
    def event(self, event_id: uuid.UUID, *, lock: bool = False) -> Event: ...

    @abstractmethod
    def add_passes(self, passes: Iterable[Pass]) -> None: ...

    @abstractmethod
    def numbers_of_orders(self, order_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]: ...

    @abstractmethod
    def passes_of_order(self, order_id: uuid.UUID) -> list[Pass]: ...

    @abstractmethod
    def pass_of_link(self, token: str) -> Pass | None: ...

    @abstractmethod
    def pass_to_enter(self, *, code: str | None = None, pass_id: uuid.UUID | None = None) -> Pass | None:
        """Locked until the end of the transaction."""

    @abstractmethod
    def search(self, moment_id: uuid.UUID, text: str) -> list[Pass]: ...

    @abstractmethod
    def cancel_passes(self, event_id: uuid.UUID) -> None: ...

    @abstractmethod
    def cancel_passes_of_order(self, order_id: uuid.UUID) -> None: ...

    @abstractmethod
    def device(self, token: str) -> Device | None: ...

    @abstractmethod
    def devices(self, event_id: uuid.UUID) -> list[Device]: ...

    @abstractmethod
    def add_device(self, device: Device) -> Device: ...

    @abstractmethod
    def set_device_status(self, event_id: uuid.UUID, device_id: uuid.UUID, status: str, role: str | None = None) -> bool: ...

    @abstractmethod
    def set_main(self, event_id: uuid.UUID, device_id: uuid.UUID | None) -> None:
        """One main phone by event, or none."""

    @abstractmethod
    def touch(self, device_id: uuid.UUID, at: datetime) -> None: ...

    @abstractmethod
    def list_kept(self, device_id: uuid.UUID, at: datetime, count: int) -> None: ...

    @abstractmethod
    def all_passes(self, moment_ids: list[uuid.UUID]) -> list[Pass]: ...

    @abstractmethod
    def retired_codes(self, moment_ids: list[uuid.UUID]) -> list[tuple[str, uuid.UUID]]:
        """Replaced codes, with their pass."""

    @abstractmethod
    def over_full(self, event_id: uuid.UUID) -> list[Pass]:
        """More people in than places: only possible without network."""

    @abstractmethod
    def by_hand(self, event_id: uuid.UUID, limit: int) -> list[dict]:
        """Entries by name and by exception, the latest first."""

    @abstractmethod
    def honour(self, moment_id: uuid.UUID) -> list[Pass]:
        """Guests of honour expected at this moment."""

    @abstractmethod
    def entry_of_attempt(self, attempt: uuid.UUID) -> Entry | None: ...

    @abstractmethod
    def add_entry(self, entry: Entry) -> Entry: ...

    @abstractmethod
    def undo(self, event_id: uuid.UUID, entry_id: uuid.UUID, at: datetime) -> bool: ...

    @abstractmethod
    def last_entries(self, pass_id: uuid.UUID) -> list[tuple[Entry, str]]:
        """With the name of the phone."""

    @abstractmethod
    def exceptions(self, moment_id: uuid.UUID) -> int: ...

    @abstractmethod
    def counts(self, moment_id: uuid.UUID) -> tuple[int, int]:
        """People in, people expected."""


class GuestRepository(ABC):
    """Households of the private events."""

    @abstractmethod
    def of_event(self, event_id: uuid.UUID) -> list[Household]: ...

    @abstractmethod
    def of_link(self, token: str) -> Household | None: ...

    @abstractmethod
    def add(self, households: Iterable[Household]) -> None: ...

    @abstractmethod
    def save(self, household: Household) -> None: ...

    @abstractmethod
    def set_warned(self, household_id: uuid.UUID, at: datetime) -> bool: ...

    @abstractmethod
    def tables(self, event_id: uuid.UUID) -> list[Table]: ...

    @abstractmethod
    def save_tables(self, event_id: uuid.UUID, tables: list[Table]) -> None:
        """The whole plan. The households of a table taken out are no longer placed."""

    @abstractmethod
    def groups(self, event_id: uuid.UUID) -> list[Group]: ...

    @abstractmethod
    def save_groups(self, event_id: uuid.UUID, groups: list[Group]) -> None:
        """All the groups, in this order. The households of a group taken out stay, without a group."""

    @abstractmethod
    def set_group(self, event_id: uuid.UUID, household_ids: list[uuid.UUID], group_id: uuid.UUID) -> None: ...

    @abstractmethod
    def seat(self, event_id: uuid.UUID, places: dict[uuid.UUID, uuid.UUID | None]) -> None: ...

    @abstractmethod
    def codes(self, event_id: uuid.UUID) -> list[Pass]:
        """QR codes in use, to print the paper cards."""

    @abstractmethod
    def remove(self, household_id: uuid.UUID) -> None:
        """With its passes; one already read is only cancelled."""

    @abstractmethod
    def passes(self, household_id: uuid.UUID) -> list[Pass]:
        """Locked until the end of the transaction."""

    @abstractmethod
    def save_passes(self, passes: Iterable[Pass]) -> None: ...

    @abstractmethod
    def erase(self, before: datetime) -> int:
        """Households of the events over before this date, and the names kept by their entrance."""


class InvitationRepository(ABC):
    """Phones that show a card, and its QR codes."""

    @abstractmethod
    def phones(self, household_id: uuid.UUID) -> list[GuestPhone]: ...

    @abstractmethod
    def add_phone(self, phone: GuestPhone) -> None: ...

    @abstractmethod
    def requests(self, event_id: uuid.UUID) -> list[GuestPhone]: ...

    @abstractmethod
    def set_status(self, event_id: uuid.UUID, phone_id: uuid.UUID, status: str) -> bool: ...

    @abstractmethod
    def passes(self, household_id: uuid.UUID) -> list[Pass]: ...

    @abstractmethod
    def renew(self, household_id: uuid.UUID) -> None:
        """Forgets the phones and changes the QR codes."""


class Clock(ABC):
    @abstractmethod
    def now(self) -> datetime: ...
