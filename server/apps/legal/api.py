"""Interface of the legal module (ADR-067), for the other modules."""
from . import cited_articles, versions
from .documents import TERMS_OF_SALE

__all__ = ['TERMS_OF_SALE', 'declare_cited_article', 'version_in_force_id']


def declare_cited_article(document: str, number: str, usage: str) -> None:
    """The module cites this article (`usage` says where, for the admin): a version without it is refused. Called
    from the module's AppConfig.ready."""
    cited_articles.declare(document, number, usage)


def version_in_force_id(document: str):
    """Id of the version the customer accepts now, to keep on the booking (CGV art. 23.1). None before the first
    publication."""
    version = versions.in_force(document)
    return version.id if version else None
