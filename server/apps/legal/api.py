"""Interface of the legal module (ADR-067), for the other modules."""
from . import cited_articles, markup, versions
from .documents import TERMS_OF_SALE, TERMS_OF_USE

__all__ = ['TERMS_OF_SALE', 'TERMS_OF_USE', 'declare_cited_article', 'in_force_uses', 'version_in_force_id']


def declare_cited_article(document: str, number: str, usage: str) -> None:
    """The module cites this article (`usage` says where, for the admin): a version without it is refused. Called
    from the module's AppConfig.ready."""
    cited_articles.declare(document, number, usage)


def version_in_force_id(document: str):
    """Id of the version the customer accepts now, to keep on the booking (CGV art. 23.1)
    or on the new account (CGU art. 1.2). None before the first
    publication."""
    version = versions.in_force(document)
    return version.id if version else None


def in_force_uses(document: str, variable: str) -> bool:
    """The version in force shows this variable: a rule published with it applies from its effective date (ADR-096)."""
    version = versions.in_force(document)
    return version is not None and markup.uses_variable(version.body_fr, variable)
