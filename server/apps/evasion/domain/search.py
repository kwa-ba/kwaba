"""Search filters of an Evasion collection (ADR-061): `f_<field>` for the filterable fields of its current form. A
filter that is unknown, not filterable or with an invalid value is left out, so that an older app never empties the
results."""
from collections.abc import Mapping
from dataclasses import dataclass

from apps.evasion.domain.fields import CHOICE, NUMBER, YES_NO, FieldDefinition, FormVersion

PREFIX = 'f_'
# Values of one choice filter, at most
MAX_VALUES = 10

EQUALS, ANY_OF, CONTAINS, AT_LEAST, AT_MOST = 'equals', 'any_of', 'contains', 'at_least', 'at_most'


@dataclass(frozen=True)
class AnswerFilter:
    """The answer `code` must match: equal to, one of, containing (multiple choice), at least or at most."""
    code: str
    kind: str
    value: object


def _number(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def _choice_filters(definition: FieldDefinition, text: str) -> list[AnswerFilter]:
    values = [v for v in dict.fromkeys(p.strip() for p in text.split(',')[:MAX_VALUES]) if v]
    known = [v for v in values if v in definition.choice_codes()]
    if not known:
        return []
    if definition.options.get('multiple'):
        return [AnswerFilter(definition.code, CONTAINS, known)]
    return [AnswerFilter(definition.code, ANY_OF if len(known) > 1 else EQUALS,
                         known if len(known) > 1 else known[0])]


def _filters_of(definition: FieldDefinition, params: Mapping[str, str]) -> list[AnswerFilter]:
    name = PREFIX + definition.code
    if definition.type == CHOICE and params.get(name):
        return _choice_filters(definition, params[name])
    if definition.type == YES_NO and params.get(name) in ('true', 'false'):
        return [AnswerFilter(definition.code, EQUALS, params[name] == 'true')]
    if definition.type == NUMBER:
        bounds = [(AT_LEAST, _number(params.get(f'{name}_min', ''))), (AT_MOST, _number(params.get(f'{name}_max', '')))]
        return [AnswerFilter(definition.code, kind, value) for kind, value in bounds if value is not None]
    return []


def answer_filters(version: FormVersion | None, params: Mapping[str, str]) -> list[AnswerFilter]:
    if version is None:
        return []
    found = []
    for definition in version.fields:
        if definition.filterable:
            found.extend(_filters_of(definition, params))
    return found
