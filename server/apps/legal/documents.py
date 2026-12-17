"""The legal documents edited in the back-office (ADR-067), and the rules the texts themselves set for a change."""

TERMS_OF_SALE = 'terms_of_sale'

# Code → (French title, English title, path of the public page). Lot 2 adds the terms of use and the privacy policy
DOCUMENTS = {
    TERMS_OF_SALE: ('Conditions générales de vente', 'Terms of sale', '/cgv'),
}

# CGV art. 23.1 (and CGU art. 14.2, privacy policy): an important change is announced at least 30 days ahead to the
# account holders. Changing this value supposes changing those articles first.
NOTICE_DAYS = 30


def title(document: str, language: str = 'fr') -> str:
    french, english, _ = DOCUMENTS[document]
    return english if language == 'en' else french


def page_path(document: str) -> str:
    return DOCUMENTS[document][2]
