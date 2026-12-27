"""Guests of a private event (ADR-075): a household, its places and its answer. The places are set by the host; nobody
confirms more (R6). An answer creates the right to enter, by QR code or by name (R7, R15)."""
import re
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .entities import CANCELLED, PRIVATE, PUBLISHED, Event, Moment
from .entry import Pass
from .exceptions import EventRefused, TransitionRefused

NAME_MAX, NOTE_MAX, TITLE_MAX, PLACES_MAX, HOUSEHOLDS_MAX = 80, 200, 60, 20, 1000
LABEL = 'Invitation'
# The list is erased after the event
KEPT = timedelta(days=30)
ANSWERS_BEFORE, LATE_ANSWERS_BEFORE = timedelta(days=21), timedelta(days=1)

# Who gave the answer
ONLINE, HELPER, HOST, TEAM = 'online', 'helper', 'host', 'team'


@dataclass
class Household:
    event_id: uuid.UUID
    name: str
    places: int
    # What it is invited to: it never sees the other moments
    moment_ids: list[uuid.UUID]
    phone: str = ''
    # Called by the team: answers by phone, enters with its name or a paper card
    no_smartphone: bool = False
    # Someone trusted who receives the invitation and answers in its place
    helper_name: str = ''
    helper_phone: str = ''
    note: str = ''
    # Received by the protocol, without a QR code nor an answer (R26); its places include its delegation
    honour: bool = False
    title: str = ''
    table_id: uuid.UUID | None = None
    # Family or circle of friends whose quota it uses (domain/groups.py)
    group_id: uuid.UUID | None = None
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    sent_at: datetime | None = None
    reminded_at: datetime | None = None
    # None: no answer; empty: does not come
    coming: list[uuid.UUID] | None = None
    people: int = 0
    children: int = 0
    answered_at: datetime | None = None
    answered_how: str = ''
    # Prefers to be called
    call_asked_at: datetime | None = None
    # Last time it was told about a new date, a new place or a cancellation
    warned_at: datetime | None = None
    id: uuid.UUID | None = None
    created_at: datetime | None = None

    @property
    def attends(self) -> list[uuid.UUID]:
        """Moments where it is expected. A guest of honour is, even without an answer."""
        if self.coming is None:
            return self.moment_ids if self.honour else []
        return self.coming

    def _knew(self) -> list[datetime]:
        # A guest of honour is told by the host or the protocol, without an invitation recorded here
        known = (self.sent_at, self.reminded_at, self.answered_at, self.warned_at, self.created_at if self.honour else None)
        return [at for at in known if at]

    @property
    def first_told(self) -> datetime | None:
        """When it learned the date and the place; None if nothing was sent yet."""
        return min(self._knew(), default=None)

    @property
    def last_told(self) -> datetime | None:
        return max(self._knew(), default=None)

    @property
    def expected(self) -> int:
        return self.places if self.coming is None else self.people

    def held(self, moment_id: uuid.UUID) -> int:
        """Places nobody else can have. Without an answer, all of them are kept."""
        if moment_id not in self.moment_ids:
            return 0
        if self.coming is None:
            return self.places
        return self.people if moment_id in self.coming else 0


@dataclass
class Count:
    """Follow-up of one moment."""
    given: int = 0
    confirmed: int = 0
    children: int = 0
    waiting: int = 0
    waiting_households: int = 0
    # Places given back by those who do not come, or come with fewer people
    freed: int = 0


def phone(value: str) -> str:
    """International number; eight digits alone are a number of Togo. Empty if it cannot be read."""
    digits = re.sub(r'[\s.\-()/]', '', value)
    digits = re.sub(r'^00', '+', digits)
    if re.fullmatch(r'\d{8}', digits):
        digits = '+228' + digits
    elif re.fullmatch(r'228\d{8}', digits):
        digits = '+' + digits
    return digits if re.fullmatch(r'\+[1-9]\d{7,14}', digits) else ''


def same_name(name: str) -> str:
    return ' '.join(name.split()).casefold()


def answers_until(event: Event) -> datetime | None:
    """Three weeks before the first moment unless the team chose; the day before for an event created late."""
    if event.answers_until or not event.moments:
        return event.answers_until
    start = min(m.starts_at for m in event.moments)
    usual = start - ANSWERS_BEFORE
    return usual if event.created_at and usual > event.created_at + timedelta(days=7) else start - LATE_ANSWERS_BEFORE


def set_answers_until(event: Event, until: datetime) -> None:
    check_private(event)
    if not event.moments or until >= min(m.starts_at for m in event.moments):
        raise EventRefused({'answers_until': ['La date limite doit être avant le début.']})
    event.answers_until = until


def reopen_answers(event: Event, now: datetime) -> None:
    """After a new date: a guest who said yes may no longer come, and the other way round. The deadline is kept when it
    still makes sense."""
    start = min(m.starts_at for m in event.moments)
    if now < answers_until(event) < start:
        return
    choices = (start - ANSWERS_BEFORE, start - LATE_ANSWERS_BEFORE)
    event.answers_until = next((until for until in choices if until > now + timedelta(days=1)), start)


def check_list(event: Event) -> None:
    if event.kind != PRIVATE:
        raise TransitionRefused('Seul un événement privé a une liste d’invités.')


def check_private(event: Event) -> None:
    check_list(event)
    if event.status == CANCELLED:
        raise TransitionRefused('Cet événement est annulé.')


def check(household: Household, event: Event) -> None:
    for name in ('name', 'helper_name', 'note', 'title'):
        setattr(household, name, ' '.join(getattr(household, name).split()))
    if not household.honour:
        household.title = ''
    errors: dict[str, list[str]] = {}
    if not 2 <= len(household.name) <= NAME_MAX:
        errors['name'] = [f'Donnez un nom de 2 à {NAME_MAX} caractères.']
    if not 1 <= household.places <= PLACES_MAX:
        errors['places'] = [f'De 1 à {PLACES_MAX} places par foyer.']
    elif household.coming and household.places < household.people:
        errors['places'] = [f'Ce foyer a déjà confirmé {household.people} personnes.']
    for name in ('phone', 'helper_phone'):
        given = getattr(household, name).strip()
        setattr(household, name, phone(given))
        if given and not getattr(household, name):
            errors[name] = ['Ce numéro est incomplet. Hors du Togo, commencez par l’indicatif, par exemple +33.']
    if household.helper_phone and not household.helper_name:
        errors['helper_name'] = ['Donnez le nom de la personne de confiance.']
    if len(household.helper_name) > NAME_MAX:
        errors['helper_name'] = [f'{NAME_MAX} caractères au maximum.']
    if len(household.note) > NOTE_MAX:
        errors['note'] = [f'{NOTE_MAX} caractères au maximum.']
    if len(household.title) > TITLE_MAX:
        errors['title'] = [f'{TITLE_MAX} caractères au maximum.']
    known = {m.id for m in event.moments}
    if not household.moment_ids or not set(household.moment_ids) <= known:
        errors['moments'] = ['Choisissez à quoi ce foyer est invité.']
    if errors:
        raise EventRefused(errors)
    household.moment_ids = [m.id for m in event.moments if m.id in household.moment_ids]
    if household.coming is not None:
        household.coming = [m for m in household.moment_ids if m in household.coming]
        if not household.coming:
            household.people = household.children = 0


def check_capacity(event: Event, households: list[Household]) -> None:
    """R1: never beyond the capacity, reserve taken out."""
    errors = []
    for moment in event.moments:
        given = sum(h.held(moment.id) for h in households)
        if given > moment.available:
            errors.append(f'{moment.name} : {given} places données pour {moment.available} disponibles.')
    if errors:
        raise EventRefused({'places': errors})


def check_publication(event: Event, households: list[Household]) -> None:
    lost = [h.name for h in households if not h.moment_ids]
    if lost:
        raise EventRefused({'guests': [f'Choisissez à quoi sont invités : {", ".join(lost[:5])}.']})
    check_capacity(event, households)


def answer(household: Household, event: Event, coming: list[uuid.UUID] | None, people: int, children: int, how: str,
           now: datetime) -> None:
    """`coming` None takes the answer back (team only). The guest answers until the deadline, the team and the host
    until the end (R7)."""
    check_private(event)
    if event.status != PUBLISHED:
        raise TransitionRefused('Publiez l’événement avant de noter les réponses.')
    if now >= max(m.ends_at for m in event.moments):
        raise TransitionRefused('Cet événement est terminé.')
    if how in (ONLINE, HELPER) and now > answers_until(event):
        raise TransitionRefused('La date limite de réponse est passée.')
    if coming is None:
        household.coming, household.people, household.children = None, 0, 0
        household.answered_at, household.answered_how = None, ''
        return
    if not set(coming) <= set(household.moment_ids):
        raise EventRefused({'coming': ['Ce foyer n’est pas invité à ce moment.']})
    if not coming:
        people = children = 0
    elif not 1 <= people <= household.places:
        raise EventRefused({'people': [f'De 1 à {household.places} personnes pour ce foyer.']})
    elif not 0 <= children <= people:
        raise EventRefused({'children': ['Il y a plus d’enfants que de personnes.']})
    household.coming = [m for m in household.moment_ids if m in coming]
    household.people, household.children = people, children
    household.answered_at, household.answered_how, household.call_asked_at = now, how, None


def controlled(household: Household, event: Event) -> list[Moment]:
    """Moments whose entrance is checked and where this household comes."""
    if event.status != PUBLISHED:
        return []
    return [m for m in event.moments if m.entry_control and m.id in household.attends]


def update_passes(household: Household, event: Event, passes: list[Pass]) -> list[Pass]:
    """Right to enter of the household, one by checked moment, for the confirmed places (R6). A code already sent stays
    the same, only its places change. Returns the passes to save."""
    known = {p.moment_id: p for p in passes}
    comes = {m.id for m in controlled(household, event)}
    for moment_id, found in known.items():
        places = household.expected if moment_id in comes else 0
        if places < found.entered:
            raise TransitionRefused(f'{found.entered} personnes de ce foyer sont déjà entrées.')
        found.holder, found.cancelled = household.name, moment_id not in comes
        if places:
            found.places = places
    created = [Pass(event_id=event.id, moment_id=moment_id, household_id=household.id, label=LABEL,
                    holder=household.name, places=household.expected) for moment_id in comes - known.keys()]
    return [*known.values(), *created]


def mark_sent(household: Household, event: Event, now: datetime) -> None:
    check_private(event)
    if event.status != PUBLISHED:
        raise TransitionRefused('Publiez l’événement avant d’envoyer les invitations.')
    if household.sent_at is None:
        household.sent_at = now
    elif household.coming is None:
        household.reminded_at = now


def count(moment: Moment, households: list[Household]) -> Count:
    total = Count()
    for h in households:
        if moment.id not in h.moment_ids:
            continue
        held = h.held(moment.id)
        total.given += held
        if h.coming is None and not h.honour:
            total.waiting += held
            total.waiting_households += 1
        else:
            total.confirmed += held
            total.children += h.children if held else 0
            total.freed += h.places - held
    return total
