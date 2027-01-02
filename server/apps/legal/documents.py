"""The legal documents edited in the back-office (ADR-067, ADR-097), and the rules each one sets for its changes."""
from dataclasses import dataclass

TERMS_OF_SALE = 'terms_of_sale'
LEGAL_NOTICE = 'legal_notice'


@dataclass(frozen=True)
class LegalDocument:
    title_fr: str
    title_en: str
    page_path: str
    # Article that imposes announcing an important change NOTICE_DAYS ahead, by email. None: the document is not a
    # contract, every version applies as soon as it is published
    notice_article: str | None = None


DOCUMENTS = {
    TERMS_OF_SALE: LegalDocument('Conditions générales de vente', 'Terms of sale', '/cgv', 'CGV art. 23.1'),
    LEGAL_NOTICE: LegalDocument('Mentions légales', 'Legal notice', '/mentions-legales'),
}

# An important change is announced at least 30 days ahead to the account holders. Changing this value supposes changing
# the notice article of each document first.
NOTICE_DAYS = 30


def title(document: str, language: str = 'fr') -> str:
    return DOCUMENTS[document].title_en if language == 'en' else DOCUMENTS[document].title_fr


def page_path(document: str) -> str:
    return DOCUMENTS[document].page_path


def notice_article(document: str) -> str | None:
    return DOCUMENTS[document].notice_article
