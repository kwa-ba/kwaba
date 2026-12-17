"""ADR-067: the site reads the version in force, the one announced, and a past one."""
from .conftest import SUMMARY, TEXT_FR

PAGE = '/api/v1/legal/terms_of_sale/'


def test_nothing_is_published_yet(api_client):
    assert api_client.get(PAGE).status_code == 404


def test_the_version_in_force_in_the_requested_language(api_client, publish_version):
    publish_version(minor=True)

    response = api_client.get(PAGE, {'language': 'en'})

    assert (response.data['number'], response.data['language'], response.data['upcoming']) == (1, 'en', None)
    assert response.data['headings'][0]['anchor'] == 'object'


def test_the_announced_version_is_shown_with_its_summary(api_client, publish_version):
    publish_version(minor=True)
    announced = publish_version(fr=TEXT_FR + '\n\nAjout.', minor=False)

    response = api_client.get(PAGE, {'language': 'fr'})

    assert response.data['number'] == 1
    assert response.data['upcoming'] == {'number': 2, 'effective_on': announced.effective_on,
                                         'change_summary': SUMMARY['change_summary_fr']}


def test_a_customer_reads_again_the_version_they_accepted(api_client, publish_version):
    publish_version(minor=True)

    assert api_client.get(f'{PAGE}versions/1/').data['number'] == 1
    assert api_client.get(f'{PAGE}versions/2/').status_code == 404
