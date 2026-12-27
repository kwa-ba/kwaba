"""Groups of guests of a private event (ADR-082): each family or circle of friends has its own number of places, so that
none takes those of the others. Optional: without groups, only the capacity counts."""
import uuid
from dataclasses import dataclass

from .exceptions import EventRefused
from .guests import Household

GROUPS_MAX, GROUP_NAME_MAX, QUOTA_MAX = 8, 40, 100_000


@dataclass
class Group:
    name: str
    quota: int
    id: uuid.UUID | None = None


@dataclass
class GroupCount:
    households: int = 0
    given: int = 0
    confirmed: int = 0
    waiting: int = 0


def taken(household: Household) -> int:
    """Places of its group it uses: counted once, whatever the number of moments it is invited to."""
    if household.coming is None:
        return household.places
    return household.people if household.coming else 0


def count(households: list[Household], group_id: uuid.UUID | None) -> GroupCount:
    total = GroupCount()
    for h in households:
        if h.group_id != group_id:
            continue
        places = taken(h)
        total.households += 1
        total.given += places
        if h.coming is None and not h.honour:
            total.waiting += places
        else:
            total.confirmed += places
    return total


def _seats(number: int) -> str:
    return f'{number} place{"s" if number > 1 else ""}'


def check_groups(groups: list[Group], households: list[Household]) -> None:
    """A quota never goes below what is already given: the team takes guests out first."""
    for group in groups:
        group.name = ' '.join(group.name.split())
    names = [g.name.casefold() for g in groups]
    if len(groups) > GROUPS_MAX:
        raise EventRefused({'groups': [f'{GROUPS_MAX} groupes au maximum.']})
    if any(not 2 <= len(g.name) <= GROUP_NAME_MAX for g in groups):
        raise EventRefused({'groups': [f'Donnez à chaque groupe un nom de 2 à {GROUP_NAME_MAX} caractères.']})
    if len(set(names)) < len(names):
        raise EventRefused({'groups': ['Deux groupes portent le même nom.']})
    if any(not 1 <= g.quota <= QUOTA_MAX for g in groups):
        raise EventRefused({'groups': ['Donnez à chaque groupe au moins 1 place.']})
    low = [(g, given) for g in groups if g.id and (given := count(households, g.id).given) > g.quota]
    if low:
        raise EventRefused({'groups': [f'{g.name} : {_seats(given)} déjà données, le quota ne peut pas être de {g.quota}.'
                                       for g, given in low]})


def check_member(household: Household, groups: list[Group]) -> None:
    """Once there are groups, a household without one would escape every quota."""
    if household.group_id is None and groups:
        raise EventRefused({'group': ['Choisissez le groupe de ce foyer.']})
    if household.group_id is not None and household.group_id not in {g.id for g in groups}:
        raise EventRefused({'group': ['Ce groupe n’existe plus. Choisissez-en un autre.']})


def check_quotas(groups: list[Group], households: list[Household]) -> None:
    errors = [f'{g.name} : {_seats(given)} pour un quota de {g.quota}.'
              for g in groups if (given := count(households, g.id).given) > g.quota]
    if errors:
        raise EventRefused({'places': errors})
