"""The host's answers to the fields of a collection (ADR-059): checked against the definitions of their form version,
never by the database. Error codes are keys of shared.language (evasion.<code>)."""
import re
import uuid

from apps.evasion.domain.fields import (
    CHOICE,
    DOCUMENT,
    FILE_TYPES,
    NUMBER,
    PHONE,
    PHOTO,
    TEXT,
    YES_NO,
    FieldDefinition,
    FormVersion,
)

DEFAULT_MAX_TEXT = 500
DEFAULT_MAX_FILES = 6
TOGO_PREFIX = '228'
TOGO_DIGITS = 8

REQUIRED = 'field_required'
DISQUALIFYING = 'field_disqualifying'
INVALID = 'field_invalid'
TOO_LONG = 'field_too_long'
OUT_OF_RANGE = 'field_out_of_range'
UNKNOWN_CHOICE = 'field_unknown_choice'
TOO_MANY_FILES = 'field_too_many_files'
PHONE_INCOMPLETE = 'phone_incomplete'


def _is_asked(definition: FieldDefinition, answers: dict) -> bool:
    """A field that depends on a yes/no field is only asked when its parent is answered yes."""
    return not definition.depends_on or answers.get(definition.depends_on) is True


def _is_empty(value) -> bool:
    return value is None or value == '' or value == []


def normalized_phone(value: str) -> str | None:
    """« +228 90 00 00 00 » gives « +22890000000 »: the country code, then the number. A Togolese number has 8
    digits after 228; another country, 6 to 12. None when incomplete."""
    digits = re.sub(r'[\s.\-()]', '', value)
    if digits.startswith('00'):
        digits = '+' + digits[2:]
    if not re.fullmatch(r'\+\d{8,15}', digits):
        return None
    if digits[1:].startswith(TOGO_PREFIX) and len(digits) != 1 + len(TOGO_PREFIX) + TOGO_DIGITS:
        return None
    return digits


def _clean(definition: FieldDefinition, value):
    """(cleaned value, error code or None)."""
    options = definition.options
    if definition.type == TEXT:
        if not isinstance(value, str):
            return None, INVALID
        value = value.strip()
        return (value, TOO_LONG) if len(value) > options.get('max_length', DEFAULT_MAX_TEXT) else (value, None)
    if definition.type == NUMBER:
        if isinstance(value, bool) or not isinstance(value, int | float):
            return None, INVALID
        low, high = options.get('min'), options.get('max')
        if (low is not None and value < low) or (high is not None and value > high):
            return value, OUT_OF_RANGE
        return value, None
    if definition.type == YES_NO:
        return (value, None) if isinstance(value, bool) else (None, INVALID)
    if definition.type == CHOICE:
        values = value if options.get('multiple') else [value]
        if not isinstance(values, list) or not all(isinstance(v, str) for v in values):
            return None, INVALID
        if any(v not in definition.choice_codes() for v in values):
            return None, UNKNOWN_CHOICE
        return (list(dict.fromkeys(values)) if options.get('multiple') else value), None
    if definition.type in FILE_TYPES:
        if not isinstance(value, list) or not all(isinstance(v, str) and _is_uuid(v) for v in value):
            return None, INVALID
        value = list(dict.fromkeys(value))
        return (value, TOO_MANY_FILES) if len(value) > options.get('max_files', DEFAULT_MAX_FILES) else (value, None)
    if definition.type == PHONE:
        phone = normalized_phone(value) if isinstance(value, str) else None
        return (phone, None) if phone else (None, PHONE_INCOMPLETE)
    return None, INVALID


def _is_uuid(text: str) -> bool:
    try:
        uuid.UUID(text)
    except ValueError:
        return False
    return True


def check(version: FormVersion, answers: dict) -> tuple[dict, dict[str, str]]:
    """(cleaned answers, errors by field code). Unknown codes and fields not asked (their parent is not yes) are
    dropped; an empty answer is left out. A disqualifying answer hides the rest of the form, so it is then the only
    error."""
    cleaned: dict = {}
    errors: dict[str, str] = {}
    answers = answers if isinstance(answers, dict) else {}
    for definition in sorted(version.fields, key=lambda d: (d.depends_on != '', d.position)):
        if not _is_asked(definition, cleaned):
            continue
        value = answers.get(definition.code)
        if _is_empty(value):
            if definition.required:
                errors[definition.code] = REQUIRED
            continue
        value, error = _clean(definition, value)
        if error:
            errors[definition.code] = error
            continue
        cleaned[definition.code] = value
        if definition.disqualifying and value is False:
            errors[definition.code] = DISQUALIFYING
    disqualified = {code: key for code, key in errors.items() if key == DISQUALIFYING}
    return cleaned, disqualified or errors


def missing(version: FormVersion, answers: dict) -> list[str]:
    """Codes of the required fields still missing or wrong, in the order of the form (« Il manque 4 éléments »)."""
    _, errors = check(version, answers)
    return [d.code for d in sorted(version.fields, key=lambda d: d.position) if d.code in errors]


def changed_checked_fields(version: FormVersion, before: dict, after: dict) -> list[FieldDefinition]:
    """Fields checked by the agent whose answer changed."""
    return [d for d in version.checked_by_agent() if before.get(d.code) != after.get(d.code)]


def files_in(version: FormVersion, answers: dict) -> list[str]:
    """Identifiers of the files an answer points to (photos and documents)."""
    found = []
    for definition in version.fields:
        if definition.type in (PHOTO, DOCUMENT):
            found.extend(answers.get(definition.code) or [])
    return found
