"""Date or place changed after the publication (R11, ADR-078). Links, QR codes and tickets stay valid; everyone who knew
the former date or place is told. A change keeps what it replaced, so that each person is told what changed since the
last thing they knew: moved twice, they get one message; moved then put back, none."""
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from . import rules
from .entities import CANCELLED, PUBLISHED, Event, Moment
from .exceptions import EventRefused, TransitionRefused

# A ticket is refunded on request when the day changed
REFUND = timedelta(days=30)


@dataclass
class Former:
    """Date and place of a moment before a change."""
    moment_id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    place: str


@dataclass
class Change:
    event_id: uuid.UUID
    made_at: datetime
    former: list[Former]
    made_by_id: uuid.UUID | None = None
    id: uuid.UUID | None = None


@dataclass
class News:
    """What changed in a moment for someone who knew `former`."""
    moment: Moment
    former: Former
    # Last change of this moment
    at: datetime

    @property
    def date(self) -> bool:
        return self.former.starts_at != self.moment.starts_at

    @property
    def day(self) -> bool:
        # Lomé is on UTC all year
        return self.former.starts_at.date() != self.moment.starts_at.date()

    @property
    def place(self) -> bool:
        return self.former.place != self.moment.place


@dataclass
class Wanted:
    id: uuid.UUID
    starts_at: datetime
    ends_at: datetime
    place: str = field(default='')


def move(event: Event, wanted: list[Wanted], now: datetime, by: uuid.UUID | None) -> Change:
    """Only the date and the place: never the price, the capacity nor the categories (R10)."""
    if event.status != PUBLISHED:
        raise TransitionRefused('Seul un événement publié se déplace. Un brouillon se modifie directement.')
    known = {m.id: m for m in event.moments}
    if not {w.id for w in wanted} <= known.keys():
        raise EventRefused({'moments': ['Ce moment n’existe plus. Rechargez la page.']})
    former = []
    for new in wanted:
        moment = known[new.id]
        place = ' '.join(new.place.split())
        if (moment.starts_at, moment.ends_at, moment.place) == (new.starts_at, new.ends_at, place):
            continue
        if moment.starts_at <= now:
            raise TransitionRefused(f'« {moment.name} » a déjà commencé : sa date et son lieu ne changent plus.')
        if new.starts_at <= now:
            raise EventRefused({'moments': [f'{moment.name} : choisissez une date à venir.']})
        former.append(Former(moment.id, moment.starts_at, moment.ends_at, moment.place))
        moment.starts_at, moment.ends_at, moment.place = new.starts_at, new.ends_at, place
    if not former:
        raise EventRefused({'moments': ['Changez au moins une date ou un lieu.']})
    rules.check(event)
    return Change(event_id=event.id, made_at=now, former=former, made_by_id=by)


def news(event: Event, changes: list[Change], since: datetime | None) -> list[News]:
    """What someone who knew the event at `since` does not know. None: they knew nothing."""
    if since is None:
        return []
    first: dict[uuid.UUID, Former] = {}
    last: dict[uuid.UUID, datetime] = {}
    for change in sorted(changes, key=lambda c: c.made_at):
        if change.made_at > since:
            for former in change.former:
                first.setdefault(former.moment_id, former)
                last[former.moment_id] = change.made_at
    found = [News(m, first[m.id], last[m.id]) for m in event.moments if m.id in first]
    # A new end alone moves nobody
    return [n for n in found if n.date or n.place]


def must_tell(event: Event, changes: list[Change], since: datetime | None, moment_ids: list[uuid.UUID]) -> bool:
    if since is None:
        return False
    if event.status == CANCELLED:
        return since < event.cancelled_at
    return any(n.moment.id in moment_ids for n in news(event, changes, since))
