"""The legal documents edited in the back-office (ADR-067, ADR-097), and the rules each one sets for its changes."""
from dataclasses import dataclass

TERMS_OF_SALE = 'terms_of_sale'
TERMS_OF_USE = 'terms_of_use'
PRIVACY_POLICY = 'privacy_policy'
LEGAL_NOTICE = 'legal_notice'


@dataclass(frozen=True)
class LegalDocument:
    title_fr: str
    title_en: str
    page_path: str
    # Article that imposes announcing an important change NOTICE_DAYS ahead, by email. None: the document is not a
    # contract, every version applies as soon as it is published
    notice_article: str | None = None
    # Where the accepted version is kept, explained to the admin. Empty: nobody accepts the document
    acceptance_note: str = ''


DOCUMENTS = {
    TERMS_OF_SALE: LegalDocument('Conditions générales de vente', 'Terms of sale', '/cgv', 'CGV art. 23.1',
                                 'Chaque réservation garde la version acceptée en réservant : en cas de litige, c\'est '
                                 'ce texte qui fait foi.'),
    TERMS_OF_USE: LegalDocument('Conditions générales d\'utilisation', 'Terms of use', '/cgu', 'CGU art. 14.2',
                                'Chaque compte créé par email garde la version acceptée à l\'inscription. Un client qui '
                                'refuse une nouvelle version peut fermer son compte sans frais.'),
    PRIVACY_POLICY: LegalDocument('Politique de confidentialité', 'Privacy policy', '/confidentialite',
                                  'politique de confidentialité, art. 10'),
    LEGAL_NOTICE: LegalDocument('Mentions légales', 'Legal notice', '/mentions-legales'),
}

# An important change is announced at least 30 days ahead to the account holders. Changing this value supposes changing
# the notice article of each document first.
NOTICE_DAYS = 30


def title(document: str, language: str = 'fr') -> str:
    return DOCUMENTS[document].title_en if language == 'en' else DOCUMENTS[document].title_fr


def page_path(document: str) -> str:
    return DOCUMENTS[document].page_path


def acceptance_note(document: str) -> str:
    return DOCUMENTS[document].acceptance_note


def notice_article(document: str) -> str | None:
    return DOCUMENTS[document].notice_article
