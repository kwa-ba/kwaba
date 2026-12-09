"""What the products ask the agent to check on a listing (ADR-060).

A product (Kwa-Ba Évasion today) registers itself here at start-up, so this module never depends on it. It says how
many minutes its checks add to a visit, which grid the agent fills in, which published listings wait for a check, and
it receives the verdicts.
"""
import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass

logger = logging.getLogger(__name__)

VISIT, REMOTE = 'visit', 'remote'


class CheckRefused(Exception):
    """Verdicts refused by the product: one message per item of the grid."""

    def __init__(self, errors: dict[str, str]):
        super().__init__('Verdicts refusés.')
        self.errors = errors


@dataclass(frozen=True)
class VisitCheck:
    name: str
    # listing ids -> minutes to add to their visit
    extra_minutes: Callable[[list[str]], int]
    # listing ids -> {listing id: [items of the grid]}
    checklist: Callable[[list[str]], dict[str, list[dict]]]
    # -> {listing id: VISIT or REMOTE}: published listings waiting for a check
    pending: Callable[[], dict[str, str]]
    # (listing id, {item: verdict}, agent id) -> None; raises CheckRefused
    record: Callable[[str, dict, uuid.UUID], None]


_checks: dict[str, VisitCheck] = {}


def register(check: VisitCheck) -> None:
    _checks[check.name] = check


def extra_minutes(listing_ids) -> int:
    ids = [str(i) for i in listing_ids]
    return sum(check.extra_minutes(ids) for check in _checks.values())


def checklist(listing_ids) -> dict[str, dict[str, list[dict]]]:
    """{listing id: {product: items}}, only the listings with something to check."""
    ids = [str(i) for i in listing_ids]
    grids: dict[str, dict[str, list[dict]]] = {}
    for name, check in _checks.items():
        for listing_id, items in check.checklist(ids).items():
            if items:
                grids.setdefault(listing_id, {})[name] = items
    return grids


def pending() -> dict[str, dict[str, str]]:
    """{listing id: {product: mode}} for the published listings waiting for a check."""
    found: dict[str, dict[str, str]] = {}
    for name, check in _checks.items():
        for listing_id, mode in check.pending().items():
            found.setdefault(listing_id, {})[name] = mode
    return found


def record(listing_id, verdicts: dict, agent_id: uuid.UUID) -> None:
    """`verdicts`: {product: {item: verdict}}. Unknown products are refused; each product checks its own."""
    if not isinstance(verdicts, dict):
        raise CheckRefused({'verdicts': 'Format invalide.'})
    unknown = [name for name in verdicts if name not in _checks]
    if unknown:
        raise CheckRefused({name: 'Produit inconnu.' for name in unknown})
    for name, items in verdicts.items():
        _checks[name].record(str(listing_id), items, agent_id)
