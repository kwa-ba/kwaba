"""Rules written in the code, collection by collection, for what the field definitions cannot say alone."""
from collections.abc import Callable

from . import seaside

CrossRules = Callable[[dict, dict], dict[str, str]]

CROSS_RULES: dict[str, CrossRules] = {
    'seaside': seaside.cross_rules,
}


def cross_rule_errors(collection: str, listing: dict, answers: dict) -> dict[str, str]:
    rules = CROSS_RULES.get(collection)
    return rules(listing, answers) if rules else {}
