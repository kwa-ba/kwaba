"""Rules of an event, without a database."""
from datetime import datetime

from .entities import CANCELLED, DRAFT, KINDS, PUBLIC, PUBLISHED, Category, Event, Moment
from .exceptions import EventRefused, TransitionRefused

TITLE_MAX, NAME_MAX, PLACE_MAX, DESCRIPTION_MAX = 120, 60, 200, 5000
CAPACITY_MAX = 100_000
MOMENTS_MAX = 10
CATEGORIES_MAX, CATEGORY_NAME_MAX = 8, 24
PERKS_MAX, PERK_MAX = 6, 40
PLACES_MAX, ORDER_MAX = 50, 20
# More, or longer, would no longer be readable on the crown
PARTNERS_MAX, PARTNER_MAX = 6, 24
# A paid ticket costs more than the smallest commission (150 F), or the organizer would receive nothing
PRICE_MIN, PRICE_MAX = 200, 10_000_000


def partners(names: list[str]) -> list[str]:
    """Names of the partners, cleaned, in the order chosen by the team."""
    names = [' '.join(name.split()) for name in names]
    names = [name for name in names if name]
    if len(names) > PARTNERS_MAX:
        raise EventRefused({'partners': [f'{PARTNERS_MAX} partenaires au maximum.']})
    if any(len(name) > PARTNER_MAX for name in names):
        raise EventRefused({'partners': [f'Un nom de partenaire a {PARTNER_MAX} caractères au maximum.']})
    if len({name.casefold() for name in names}) < len(names):
        raise EventRefused({'partners': ['Le même partenaire est écrit deux fois.']})
    return names


def _category_errors(category: Category, label: str) -> list[str]:
    errors = []
    if not 1 <= len(category.name) <= CATEGORY_NAME_MAX:
        errors.append(f'{label} : donnez un nom de {CATEGORY_NAME_MAX} caractères au maximum.')
    if category.price != 0 and not PRICE_MIN <= category.price <= PRICE_MAX:
        errors.append(f'{label} : le prix est de 0 F, ou de {PRICE_MIN} à {PRICE_MAX} F.')
    if not 1 <= category.quantity <= CAPACITY_MAX:
        errors.append(f'{label} : indiquez le nombre de billets en vente.')
    if not 1 <= category.places <= PLACES_MAX:
        errors.append(f'{label} : un billet fait entrer de 1 à {PLACES_MAX} personnes.')
    if not 1 <= category.max_per_order <= ORDER_MAX:
        errors.append(f'{label} : de 1 à {ORDER_MAX} billets par achat.')
    if len(category.perks) > PERKS_MAX or any(not 1 <= len(perk) <= PERK_MAX for perk in category.perks):
        errors.append(f'{label} : {PERKS_MAX} avantages au maximum, de {PERK_MAX} caractères chacun.')
    return errors


def _sale_errors(moment: Moment, label: str) -> list[str]:
    if len(moment.categories) > CATEGORIES_MAX:
        return [f'{label} : {CATEGORIES_MAX} catégories au maximum.']
    errors = [e for n, c in enumerate(moment.categories, 1) for e in _category_errors(c, f'{label}, catégorie {n}')]
    names = [c.name.casefold() for c in moment.categories]
    if len(set(names)) < len(names):
        errors.append(f'{label} : deux catégories portent le même nom.')
    on_sale = sum(c.quantity * c.places for c in moment.categories)
    if not errors and on_sale > moment.available:
        errors.append(f'{label} : {on_sale} places en vente pour {moment.available} disponibles.')
    return errors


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
    return errors + _sale_errors(moment, label)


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
        if event.kind != PUBLIC and any(m.categories for m in event.moments):
            found.append('Un événement privé ne vend pas de billets.')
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
    if event.kind == PUBLIC and not any(m.categories for m in event.moments):
        raise EventRefused({'moments': ['Ajoutez au moins une catégorie de billets avant de publier.']})
    event.status = PUBLISHED


def cancel(event: Event, reason: str, now: datetime, force_majeure: bool = False) -> None:
    if event.status == CANCELLED:
        raise TransitionRefused('Cet événement est déjà annulé.')
    if event.moments and all(m.ends_at <= now for m in event.moments):
        raise TransitionRefused('Cet événement est terminé : il ne peut plus être annulé.')
    event.status, event.cancelled_at, event.cancellation_reason = CANCELLED, now, reason
    event.force_majeure = force_majeure
