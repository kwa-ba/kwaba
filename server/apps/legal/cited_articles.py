"""Articles that other modules cite (ADR-067): a version that no longer contains one of them is refused.

A module declares the articles it cites in its AppConfig.ready, through legal.api.declare_cited_article: the legal
module never needs to know the modules.
"""
import re

_CITED: dict[str, dict[str, str]] = {}


def declare(document: str, number: str, usage: str) -> None:
    _CITED.setdefault(document, {})[number] = usage


def cited(document: str) -> dict[str, str]:
    return dict(_CITED.get(document, {}))


def missing(document: str, text: str) -> dict[str, str]:
    """Cited articles absent from the text, as {number: usage}. A number counts when it is not part of a longer
    number: "14.3" is not found in "14.30" nor in "114.3"."""
    return {number: usage for number, usage in cited(document).items()
            if not re.search(rf'(?<![\d.]){re.escape(number)}(?![\d])', text)}
