"""Rules of an event, without a database."""
from datetime import datetime

from .entities import CANCELLED, DRAFT, KINDS, PUBLISHED, Event, Moment
from .exceptions import EventRefused, TransitionRefused

TITLE_MAX, NAME_MAX, PLACE_MAX, DESCRIPTION_MAX = 120, 60, 200, 5000
CAPACITY_MAX = 100_000
MOMENTS_MAX = 10


def _moment_errors(moment: Moment, label: str) -> list[str]:
    errors = []
    if not 1 <= len(moment.name) <= NAME_MAX:
        errors.append(f'{label} : donnez un nom de {NAME_MAX} caractères au maximum.')
    if not 1 <= len(moment.place) <= PLACE_MAX:
        errors.append(f'{label} : indiquez le lieu, en {PLACE_MAX} caractères au maximum.')
    if moment.ends_at <= moment.starts_at:
        errors.append(f'{label} : la fin doit être après le début.')
    if not 1 <= moment.capacity <= CAPACITY_MAX:
        errors.append(f'{label} : la capacité va de 1 à {CAPACITY_MAX} places.')
    elif not 0 <= moment.reserve < moment.capacity:
        errors.append(f'{label} : la réserve doit être plus petite que la capacité.')
    return errors


def check(event: Event) -> None:
    errors: dict[str, list[str]] = {}
    if event.kind not in KINDS:
        errors['kind'] = ['Choisissez un événement public ou privé.']
    if not 3 <= len(event.title) <= TITLE_MAX:
        errors['title'] = [f'Donnez un titre de 3 à {TITLE_MAX} caractères.']
    if len(event.description) > DESCRIPTION_MAX:
        errors['description'] = [f'{DESCRIPTION_MAX} caractères au maximum.']
    if len(event.moments) > MOMENTS_MAX:
        errors['moments'] = [f'{MOMENTS_MAX} moments au maximum.']
    else:
        found = [e for n, m in enumerate(event.moments, 1) for e in _moment_errors(m, f'Moment {n}')]
        if found:
            errors['moments'] = found
    if errors:
        raise EventRefused(errors)


def publish(event: Event, now: datetime) -> None:
    if event.status != DRAFT:
        raise TransitionRefused('Seul un brouillon peut être publié.')
    if not event.moments:
        raise EventRefused({'moments': ['Ajoutez au moins un moment avant de publier.']})
    if any(m.starts_at <= now for m in event.moments):
        raise EventRefused({'moments': ['Tous les moments doivent être à venir.']})
    event.status = PUBLISHED


def cancel(event: Event, reason: str, now: datetime, force_majeure: bool = False) -> None:
    if event.status == CANCELLED:
        raise TransitionRefused('Cet événement est déjà annulé.')
    if event.moments and all(m.ends_at <= now for m in event.moments):
        raise TransitionRefused('Cet événement est terminé : il ne peut plus être annulé.')
    event.status, event.cancelled_at, event.cancellation_reason = CANCELLED, now, reason
    event.force_majeure = force_majeure
