"""Texts entered in the database in several languages (ADR-046): a "translated text" is a dict language → text, such as
{"fr": "Bord de mer", "en": "Seaside"}. French is the reference: a missing translation shows the French text.

No Django here, like catalog.py: the domain of a module may use it.
"""
from collections.abc import Mapping

from . import catalog

TranslatedText = dict[str, str]


def resolve(value: Mapping[str, str] | None, language: str) -> str:
    """The text in this language, else in French, else an empty text."""
    value = value or {}
    return (value.get(language) or '').strip() or (value.get(catalog.REFERENCE) or '').strip()


def has_reference(value: Mapping[str, str] | None) -> bool:
    """True when the French text is there: the minimum to show it to anyone."""
    return bool(((value or {}).get(catalog.REFERENCE) or '').strip())


def unknown_languages(value: Mapping[str, str]) -> list[str]:
    """Languages of the value the API does not speak (no locales folder)."""
    return sorted(language for language in value if language not in catalog.languages())


def cleaned(value: Mapping[str, str]) -> TranslatedText:
    """Each text stripped, empty translations dropped."""
    return {language: text.strip() for language, text in value.items() if isinstance(text, str) and text.strip()}
