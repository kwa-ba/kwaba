"""Checks of what the team enters in the back-office for collections and zones (French messages, like the
back-office). Each function adds its errors to `errors` (field → messages) and returns the cleaned value."""
import re

from shared.language import translated

CODE = re.compile(r'^[a-z][a-z0-9_]{1,39}$')
COUNTRY = re.compile(r'^[A-Z]{2}$')
MAX_TEXT = 600
MAX_NOTE = 2000
MAX_LOCALITY = 80


def code(value, errors: dict) -> str:
    text = value.strip() if isinstance(value, str) else ''
    if not CODE.match(text):
        errors['code'] = ['Code de 2 à 40 caractères : minuscules, chiffres et « _ », commençant par une lettre.']
    return text


def text_in_languages(value, field: str, errors: dict, *, max_length: int = MAX_TEXT) -> dict[str, str]:
    """A translated text: {"fr": "…", "en": "…"}, in languages the API speaks."""
    if not isinstance(value, dict):
        errors[field] = ['Texte attendu par langue, par exemple {"fr": "…", "en": "…"}.']
        return {}
    unknown = translated.unknown_languages(value)
    if unknown:
        errors[field] = [f"Langue(s) inconnue(s) : {', '.join(unknown)}."]
    value = translated.cleaned(value)
    if any(len(text) > max_length for text in value.values()):
        errors[field] = [f'{max_length} caractères au plus par langue.']
    return value


def listing_types(value, known: list[str], errors: dict) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        errors['accepted_listing_types'] = ["Liste de types d'annonce attendue."]
        return []
    unknown = [v for v in value if v not in known]
    if unknown:
        errors['accepted_listing_types'] = [f"Type(s) d'annonce inconnu(s) : {', '.join(unknown)}."]
    return list(dict.fromkeys(value))


def position(value, errors: dict) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= 999:
        errors['position'] = ['Nombre entier de 0 à 999 attendu.']
        return 0
    return value


def short_text(value, field: str, errors: dict, *, max_length: int) -> str:
    if not isinstance(value, str):
        errors[field] = ['Texte attendu.']
        return ''
    if len(value.strip()) > max_length:
        errors[field] = [f'{max_length} caractères au plus.']
    return value.strip()


def country(value, errors: dict) -> str:
    text = value.strip().upper() if isinstance(value, str) else ''
    if not COUNTRY.match(text):
        errors['country'] = ['Code pays ISO à deux lettres attendu (TG, BJ…).']
    return text
