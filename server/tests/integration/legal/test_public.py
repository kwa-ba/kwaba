"""ADR-067: the site reads the version in force, the one announced, and a past one."""
from .conftest import SUMMARY, TEXT_FR

PAGE = '/api/v1/legal/terms_of_sale/'


def test_the_terms_written_in_the_code_are_shown_first(api_client):
    response = api_client.get(PAGE, {'language': 'fr'})

    assert (response.data['number'], response.data['upcoming']) == (1, None)
    assert response.data['headings'][0]['anchor'] == 'objet'


def test_the_legal_notice_written_in_the_code_is_version_1(api_client):
    for language in ('fr', 'en'):
        response = api_client.get('/api/v1/legal/legal_notice/', {'language': language})

        assert (response.data['number'], str(response.data['effective_on'])) == (1, '2027-01-01')
        assert [h['anchor'] for h in response.data['headings']] == [
            'editeur', 'hebergeur', 'paiement', 'propriete', 'credits', 'signalement']


def test_an_unknown_document_is_not_found(api_client):
    assert api_client.get('/api/v1/legal/unknown/').status_code == 404


def test_the_version_in_force_in_the_requested_language(api_client, publish_version):
    publish_version(minor=True)

    response = api_client.get(PAGE, {'language': 'en'})

    assert (response.data['number'], response.data['language'], response.data['upcoming']) == (2, 'en', None)
    assert response.data['headings'][0]['anchor'] == 'object'


def test_the_announced_version_is_shown_with_its_summary(api_client, publish_version):
    publish_version(minor=True)
    announced = publish_version(fr=TEXT_FR + '\n\nAjout.', minor=False)

    response = api_client.get(PAGE, {'language': 'fr'})

    assert response.data['number'] == 2
    assert response.data['upcoming'] == {'number': 3, 'effective_on': announced.effective_on,
                                         'change_summary': SUMMARY['change_summary_fr']}


def test_a_customer_reads_again_the_version_they_accepted(api_client, publish_version):
    publish_version(minor=True)

    assert api_client.get(f'{PAGE}versions/2/').data['number'] == 2
    assert api_client.get(f'{PAGE}versions/3/').status_code == 404
