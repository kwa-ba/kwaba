"""Table plan of a private event (ADR-076): numbered tables, a number of seats, whole households. A table too full is a
warning, never a refusal: the team adds a chair or moves a family."""
import uuid
from dataclasses import dataclass

from .entities import Event, Moment
from .exceptions import EventRefused
from .guests import Household

TABLES_MAX, SEATS_MAX, NUMBER_MAX, ZONES_MAX, ZONE_NAME_MAX = 120, 30, 999, 8, 20


@dataclass
class Table:
    number: int
    seats: int
    # Centre on the plan, in percent of its width and of its height
    x: float
    y: float
    id: uuid.UUID | None = None


def seated_moment(event: Event) -> Moment | None:
    """The tables are those of the reception: the last moment with a checked entrance."""
    checked = [m for m in event.moments if m.entry_control] or event.moments
    return max(checked, key=lambda m: m.starts_at) if checked else None


def check_plan(tables: list[Table], zones: list[dict]) -> list[dict]:
    """Returns the zones as they are kept."""
    errors: dict[str, list[str]] = {}
    numbers = [t.number for t in tables]
    if len(tables) > TABLES_MAX:
        errors['tables'] = [f'{TABLES_MAX} tables au maximum.']
    elif len(set(numbers)) != len(numbers):
        errors['tables'] = ['Deux tables portent le même numéro.']
    elif any(not 1 <= t.number <= NUMBER_MAX or not 1 <= t.seats <= SEATS_MAX for t in tables):
        errors['tables'] = [f'Une table a un numéro de 1 à {NUMBER_MAX} et de 1 à {SEATS_MAX} places.']
    kept = [{'name': ' '.join(z['name'].split()), 'x': z['x'], 'y': z['y']} for z in zones]
    if len(kept) > ZONES_MAX or any(not 1 <= len(z['name']) <= ZONE_NAME_MAX for z in kept):
        errors['zones'] = [f'{ZONES_MAX} repères au maximum, avec un nom de {ZONE_NAME_MAX} caractères au plus.']
    if errors:
        raise EventRefused(errors)
    return kept


def propose(tables: list[Table], households: list[Household], moment: Moment) -> dict[uuid.UUID, uuid.UUID]:
    """Table of each household not placed yet, the largest ones first, never beyond the seats and never split. Only those
    who confirmed. The guests of honour are placed by hand."""
    left = {t.id: t.seats for t in tables}
    for h in households:
        if h.table_id in left:
            left[h.table_id] -= h.held(moment.id)
    waiting = [h for h in households if h.table_id is None and not h.honour and h.coming and h.held(moment.id)]
    chosen = {}
    for h in sorted(waiting, key=lambda h: (-h.held(moment.id), h.name)):
        people = h.held(moment.id)
        # The table it fills best keeps the large ones for the large families
        fitting = [t for t in tables if left[t.id] >= people]
        if fitting:
            table = min(fitting, key=lambda t: (left[t.id] - people, t.number))
            left[table.id] -= people
            chosen[h.id] = table.id
    return chosen
