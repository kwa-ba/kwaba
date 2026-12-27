"""Tickets and entrance (ADR-073). A code or a link never adds a right: it points to a pass, whose places are counted
once, by the server, when it is read."""
import hashlib
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .entities import PUBLISHED, Event, Moment
from .exceptions import EntryRefused

# Without 0/O nor 1/I/L: read aloud at the door
ALPHABET = '23456789ABCDEFGHJKMNPQRSTUVWXYZ'

# The reading page works around the event only: a forgotten link opens nothing
OPENS_BEFORE, CLOSES_AFTER = timedelta(hours=24), timedelta(hours=12)

WAITING, AUTHORIZED, REVOKED = 'waiting', 'authorized', 'revoked'
BY_CODE, BY_NAME, EXCEPTION = 'code', 'name', 'exception'
PHONE_END = 3
# The main phone calls the server every 20 seconds: silent for longer, it may be working alone
SILENT_AFTER = timedelta(seconds=75)
SYNC_MAX = 200
# The protocol receives the guests of honour; the reception never sees their names (R26)
RECEPTION, PROTOCOL = 'reception', 'protocol'

# Answers of a reading
ENTERED, CHOOSE, USED, CANCELLED, UNKNOWN, OTHER_MOMENT, HONOUR = (
    'entered', 'choose', 'used', 'cancelled', 'unknown', 'other_moment', 'honour')
# Reasons of a refusal, translated by the site
CLOSED, NOT_AUTHORIZED, WRONG_CODE, NO_RESERVE, WRONG_COUNT, NOT_FOUND, NOT_MAIN, MAIN_SILENT = (
    'closed', 'not_authorized', 'wrong_code', 'no_reserve', 'wrong_count', 'not_found', 'not_main', 'main_silent')


def new_number() -> str:
    return 'KB-' + ''.join(secrets.choice(ALPHABET) for _ in range(8))


def new_manager_code() -> str:
    return f'{secrets.randbelow(10**6):06}'


@dataclass
class Pass:
    """The right to enter one moment, for one or more people."""
    event_id: uuid.UUID
    moment_id: uuid.UUID
    label: str
    holder: str
    places: int
    order_id: uuid.UUID | None = None
    # Invitation of a private event
    household_id: uuid.UUID | None = None
    # In the QR code; `token` is in the link of the ticket: reading one never gives the other
    code: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    number: str = field(default_factory=new_number)
    cancelled: bool = False
    # People already in
    entered: int = 0
    # From the household, never saved with the pass
    table: int | None = None
    escort: bool = False
    honour: bool = False
    title: str = ''
    # Last digits of its phone, asked before an entry by name
    phone_end: str = ''
    id: uuid.UUID | None = None

    @property
    def left(self) -> int:
        return max(0, self.places - self.entered)


@dataclass
class Device:
    """A phone of the reception."""
    event_id: uuid.UUID
    person: str
    label: str = ''
    status: str = WAITING
    role: str = RECEPTION
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    # Told to the manager, who compares it before accepting the phone
    number: str = field(default_factory=lambda: f'{secrets.randbelow(10**4):04}')
    # The only one that goes on without network (R29)
    is_main: bool = False
    seen_at: datetime | None = None
    # Last list it kept, and its number of tickets
    list_at: datetime | None = None
    list_count: int = 0
    id: uuid.UUID | None = None


@dataclass
class Entry:
    event_id: uuid.UUID
    moment_id: uuid.UUID
    device_id: uuid.UUID
    count: int
    how: str
    at: datetime
    # Sent by the phone: the same entry sent twice on a weak network counts once
    attempt: uuid.UUID
    pass_id: uuid.UUID | None = None
    # Exception: who, and why
    name: str = ''
    reason: str = ''
    undone_at: datetime | None = None
    # Recorded by the main phone without network, sent afterwards
    offline: bool = False
    id: uuid.UUID | None = None


def check_open(event: Event, now: datetime) -> None:
    if event.status != PUBLISHED or not event.moments:
        raise EntryRefused(CLOSED)
    if not (min(m.starts_at for m in event.moments) - OPENS_BEFORE <= now
            <= max(m.ends_at for m in event.moments) + CLOSES_AFTER):
        raise EntryRefused(CLOSED)


def check_device(device: Device) -> None:
    if device.status != AUTHORIZED:
        raise EntryRefused(NOT_AUTHORIZED)


def code_key(code: str) -> str:
    """What the main phone keeps instead of a code: enough to recognise it, not to draw it again."""
    return hashlib.sha256(code.encode()).hexdigest()


def check_new_main(device: Device, current: Device | None, now: datetime, stopped: bool) -> None:
    """Two phones working alone could let the same code in twice: a silent main phone is replaced only once the
    manager says that it has stopped."""
    if device.status != AUTHORIZED or device.role != RECEPTION:
        raise EntryRefused(NOT_AUTHORIZED)
    if current and current.id != device.id and not stopped and (
            current.seen_at is None or now - current.seen_at > SILENT_AFTER):
        raise EntryRefused(MAIN_SILENT, label=current.label, person=current.person)


def offline_time(event: Event, at: datetime, sent_at: datetime, now: datetime) -> datetime:
    """Real time of an entry: the clock of the phone may be wrong, the time elapsed on it is not."""
    first = min(m.starts_at for m in event.moments) - OPENS_BEFORE
    return max(first, min(now, now - (sent_at - at)))


def find_moment(event: Event, moment_id: uuid.UUID) -> Moment:
    found = next((m for m in event.moments if m.id == moment_id), None)
    if found is None:
        raise EntryRefused(NOT_FOUND)
    return found


def read(found: Pass | None, event_id: uuid.UUID, moment_id: uuid.UUID) -> str:
    """What the reception sees. A pass of another event is unknown here: it tells nothing about it."""
    if found is None or found.event_id != event_id:
        return UNKNOWN
    if found.cancelled:
        return CANCELLED
    if found.moment_id != moment_id:
        return OTHER_MOMENT
    if found.left == 0:
        return USED
    return ENTERED if found.places == 1 else CHOOSE


def for_reception(found: Pass, text: str) -> bool:
    """A guest of honour only answers to its whole name: a few letters must not tell that it is invited."""
    names = found.holder.casefold().split()
    return not found.honour or all(word in names for word in text.casefold().split())


def check_count(found: Pass, count: int) -> None:
    if not 1 <= count <= found.left:
        raise EntryRefused(WRONG_COUNT, left=found.left)


def check_exception(moment: Moment, used: int, count: int, name: str, reason: str) -> None:
    """An exception takes places of the reserve (R9, R30), never more."""
    if not (2 <= len(name) <= 80 and 3 <= len(reason) <= 200):
        raise EntryRefused(NOT_FOUND, fields=['name', 'reason'])
    left = max(0, moment.reserve - used)
    if count < 1 or count > left:
        raise EntryRefused(NO_RESERVE, left=left)
