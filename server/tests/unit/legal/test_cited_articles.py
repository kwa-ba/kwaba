"""ADR-067: an article cited by the code must stay in every new version."""
from apps.legal import cited_articles


def test_locations_declares_the_deposit_article():
    assert cited_articles.cited('terms_of_sale')['14.3'] == "retenue sur la caution d'une location"


def test_a_number_counts_only_on_its_own():
    cited_articles.declare('test_document', '14.3', 'usage')

    assert cited_articles.missing('test_document', '**14.3.** The deposit') == {}
    assert cited_articles.missing('test_document', '**14.30.** and 114.3') == {'14.3': 'usage'}
